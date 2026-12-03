"""Tablas (decisiones 0022 y 0023): estructura con pdfplumber o PaddleOCR-VL, texto del OCR.

PDF con capa de texto: pdfplumber (exacto, 0,1 s). Si no encuentra tabla o no casa con el
texto, o la página es un escaneo, PaddleOCR-VL.

La pasada «OCR:» aplana las tablas (pierde celdas vacías y columnas). En las páginas que lo
parecen se hace una segunda pasada «Table Recognition:» que devuelve la rejilla en OTSL. Cada
celda se ubica como un tramo (offsets) del texto de la página, así la anonimización y la
doble lectura siguen trabajando sobre el mismo texto. Si una celda no se encuentra, la tabla
no se guarda y la página se exporta como texto: nunca se pinta nada fuera de esos tramos.
"""

import difflib
import hashlib
import re
import unicodedata

PROMPT = "Table Recognition:"
_NUMERO = re.compile(r"\d[\d.]*,\d+|\d+(?:,\d+)?\s?%|\b\d{3,}\b")
_CELDA = re.compile(r"<(fcel|ecel|lcel|ucel|xcel)>([^<]*)")
MAX_SALTO = 200  # caracteres máximos entre una celda y la siguiente en el texto
PARECIDO = 0.8  # las dos pasadas del modelo difieren a veces en una letra («dedicibles»)


def huella(contenido: str) -> str:
    return "sha256:" + hashlib.sha256(contenido.encode()).hexdigest()


def parece_tabla(texto: str) -> bool:
    """3+ líneas seguidas con 2+ importes, porcentajes o códigos: candidata a tabla (barato)."""
    seguidas = 0
    for linea in texto.splitlines():
        seguidas = seguidas + 1 if len(_NUMERO.findall(linea)) >= 2 else 0
        if seguidas >= 3:
            return True
    return False


def filas_otsl(otsl: str) -> list[list[str]]:
    """Bloque de filas de tabla más largo: filas sin celdas combinadas, 2+ celdas y mismo ancho.
    Las filas con combinadas (títulos y párrafos que el modelo mete como filas) lo cortan."""
    mejor: list[list[str]] = []
    actual: list[list[str]] = []
    for linea in otsl.split("<nl>"):
        celdas = _CELDA.findall(linea)
        combinada = any(k in ("lcel", "ucel", "xcel") for k, _ in celdas)
        fila = [t.strip() if k == "fcel" else "" for k, t in celdas]
        if combinada or len(fila) < 2 or (actual and len(fila) != len(actual[0])):
            actual = [] if combinada or len(fila) < 2 else [fila]
        else:
            actual.append(fila)
        if len(actual) > len(mejor):
            mejor = list(actual)
    return mejor if len(mejor) >= 2 else []


def _plano(texto: str) -> str:
    """Minúsculas y sin tildes conservando la longitud (para buscar con offsets válidos)."""
    return "".join((unicodedata.normalize("NFKD", c)[:1] or c).lower()[:1] or c for c in texto)


def _buscar(plano: str, celda: str, pos: int) -> tuple[int, int]:
    """Tramo [i, j) de la celda desde `pos`: exacto o, si no, el más parecido cerca (>= PARECIDO).
    Los offsets siempre son del texto del OCR, que es lo que se pinta y se anonimiza."""
    i = plano.find(celda, pos)
    if i >= 0:
        return i, i + len(celda)
    mejor, tramo = 0.0, (-1, -1)
    for inicio in range(pos, min(pos + MAX_SALTO, len(plano))):
        for largo in (len(celda) - 1, len(celda), len(celda) + 1):
            r = difflib.SequenceMatcher(None, plano[inicio:inicio + largo], celda).ratio()
            if r > mejor:
                mejor, tramo = r, (inicio, inicio + largo)
    return tramo if mejor >= PARECIDO else (-1, -1)


def ubicar(contenido: str, filas: list[list[str]]) -> dict | None:
    """Cada celda como tramo [inicio, fin) del contenido, en orden de lectura. None si falta una."""
    plano, pos = _plano(contenido), 0
    celdas = []
    for f, fila in enumerate(filas):
        for c, texto in enumerate(fila):
            if not texto:
                celdas.append({"f": f, "c": c, "inicio": None, "fin": None})
                continue
            i, fin = _buscar(plano, _plano(texto), pos)
            if i < 0 or (celdas and i - pos > MAX_SALTO):
                return None
            pos = fin
            celdas.append({"f": f, "c": c, "inicio": i, "fin": fin})
    llenas = [x for x in celdas if x["inicio"] is not None]
    if not llenas:
        return None
    inicio = contenido.rfind("\n", 0, llenas[0]["inicio"]) + 1
    fin = contenido.find("\n", llenas[-1]["fin"])
    return {"version": 1, "origen": "paddleocr-vl", "filas": len(filas), "columnas": len(filas[0]),
            "cabecera": True, "rango": {"inicio": inicio, "fin": len(contenido) if fin < 0 else fin},
            "celdas": celdas, "hash_contenido": huella(contenido)}


def filas_pdfplumber(pdf: bytes, numero: int) -> list[list[str]]:
    """Tabla más grande de la página según la capa de texto del PDF; [] si no hay."""
    import io

    import pdfplumber

    with pdfplumber.open(io.BytesIO(pdf)) as documento:
        candidatas = documento.pages[numero - 1].extract_tables()
    filas = max(candidatas or [[]], key=len)
    filas = [[" ".join((c or "").split()) for c in f] for f in filas]
    return filas if len(filas) >= 2 and len(filas[0]) >= 2 else []


def detectar(png: bytes, contenido: str, leer, pdf: bytes | None = None, numero: int = 1) -> list[dict]:
    """`leer(png, prompt)` -> (segundos, texto). Con `pdf` (página con capa de texto) prueba
    antes pdfplumber; si no sirve, PaddleOCR-VL solo si la página parece una tabla."""
    if pdf is not None:
        try:
            tabla = ubicar(contenido, filas_pdfplumber(pdf, numero))
        except Exception:  # noqa: BLE001 - PDF raro: se sigue con el modelo
            tabla = None
        if tabla:
            return [{**tabla, "origen": "pdfplumber"}]
    if not parece_tabla(contenido):
        return []
    _, otsl = leer(png, PROMPT)
    tabla = ubicar(contenido, filas_otsl(otsl))
    return [tabla] if tabla else []


def vigentes(tablas: list[dict] | None, contenido: str) -> list[dict]:
    """Tablas que siguen valiendo: si el texto se editó tras el OCR, la huella no casa."""
    return [t for t in tablas or [] if t.get("hash_contenido") == huella(contenido)]
