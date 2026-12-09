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
_NUMERO = re.compile(r"\d{1,2}[:.h]\d{2}|\d[\d.]*,\d+|\d+(?:,\d+)?\s?%|\b\d{3,}\b")
_CIFRA = re.compile(r"\d")
_CELDA = re.compile(r"<(fcel|ecel|lcel|ucel|xcel)>([^<]*)")
MAX_SALTO = 200  # caracteres máximos entre una celda y la siguiente en el texto
PARECIDO = 0.8  # las dos pasadas del modelo difieren a veces en una letra («dedicibles»)


_COLUMNAS = re.compile(r"\t+| {3,}")


def bloques_columnas(texto: str) -> list[dict]:
    """Tablas que el OCR ya deja alineadas en columnas (tabulador o 3+ espacios entre celdas):
    3+ líneas seguidas con el mismo número (2+) de celdas. Sin pasada extra del modelo y con el
    texto exacto de cada celda."""
    bloques: list[dict] = []
    actual: list[list[str]] = []

    def cerrar():
        if len(actual) >= 3:
            bloques.append({"filas": [list(f) for f in actual]})

    for linea in texto.splitlines():
        celdas = [c.strip() for c in _COLUMNAS.split(linea.strip())]
        if len(celdas) < 2 or not all(celdas):
            cerrar()
            actual = []
            continue
        if actual and len(celdas) != len(actual[0]):
            cerrar()
            actual = []
        actual.append(celdas)
    cerrar()
    return bloques


def huella(contenido: str) -> str:
    return "sha256:" + hashlib.sha256(contenido.encode()).hexdigest()


def parece_tabla(texto: str) -> bool:
    """Candidata a tabla si hay 3+ líneas con 2+ importes, porcentajes, códigos u horarios en una
    ventana de 6; 6+ líneas cortas (una celda por línea) y 3+ con cifras en una ventana de 8; o
    5+ líneas cortas junto a una larga (tabla de texto: columna de etiquetas y celdas de prosa).
    Lo segundo cubre las tablas que el OCR aplana con un enter entre columnas."""
    densas: list[bool] = []
    cortas: list[tuple[bool, bool]] = []
    mezcla: list[tuple[bool, bool]] = []
    for linea in texto.splitlines():
        densas = (densas + [len(_NUMERO.findall(linea)) >= 2])[-6:]
        if sum(densas) >= 3:
            return True
        palabras = len(linea.split())
        cortas = (cortas + [(palabras <= 4, bool(_CIFRA.search(linea)))])[-8:]
        if len(cortas) == 8 and sum(c for c, _ in cortas) >= 6 and sum(n for _, n in cortas) >= 3:
            return True
        mezcla = (mezcla + [(palabras <= 5, palabras >= 8)])[-8:]
        if len(mezcla) == 8 and sum(c for c, _ in mezcla) >= 5 and any(l for _, l in mezcla):
            return True
    return False


def _tramos(lineas: list[str]) -> list[list[str]]:
    tramos: list[list[str]] = []
    actual: list[str] = []
    for linea in lineas:
        if linea:
            actual.append(linea)
        elif actual:
            tramos.append(actual)
            actual = []
    if actual:
        tramos.append(actual)
    return tramos


def _partir_celda(linea: str) -> list[str] | None:
    """«≡ Congruente con» → [«≡», «Congruente con»]: corta en el primer espacio fuera de
    paréntesis, solo si el prefijo es corto. None si no hay dónde partir."""
    fondo = 0
    for i, c in enumerate(linea):
        if c in "([{":
            fondo += 1
        elif c in ")]}":
            fondo = max(0, fondo - 1)
        elif c == " " and not fondo:
            if i <= 15 and linea[i + 1:].strip():
                return [linea[:i], linea[i + 1:].strip()]
            return None
    return None


def _filas_por_tramos(tramos: list[list[str]]) -> list[list[str]] | None:
    """Tabla con un enter entre columnas y una línea en blanco entre filas: cada tramo es una
    fila. El número de columnas sale del tramo más ancho; si una fila trae una celda pegada a la
    anterior (el OCR une dos celdas cortas en la misma línea), se parte por la etiqueta corta."""
    if not 4 <= len(tramos) <= 200:
        return None
    cols = max(len(t) for t in tramos)
    if not 2 <= cols <= 5:
        return None
    if sum(1 for t in tramos if len(t) in (cols, cols - 1)) < 4:
        return None
    if sum(1 for t in tramos if len(t[-1].split()) >= 8) < 3:  # columna de prosa
        return None
    if sum(1 for t in tramos if len(t[0].split()) <= 5) < 4:  # primera columna corta
        return None
    filas = []
    for t in tramos:
        fila = list(t)
        if len(t) == cols - 1:
            partes = _partir_celda(t[0])
            if not partes:
                return None
            fila = partes + t[1:]
        if len(fila) != cols:
            return None
        filas.append(fila)
    return filas


def rejilla(texto: str) -> list[dict]:
    """Tablas que el OCR aplana con una celda por línea (un enter entre columnas): infiere el
    número de columnas por el patrón de cifras (cada fila son N líneas seguidas) en vez de
    suponer 2. Cubre lo que el OTSL devuelve en una sola columna. Antes, una tabla con las filas
    separadas por una línea en blanco: cada tramo es una fila."""
    tramos = _tramos([l.strip() for l in texto.splitlines()])
    filas = _filas_por_tramos(tramos)
    if filas:
        return [{"filas": filas}]
    bloques: list[dict] = []
    for tramo in tramos:
        n = len(tramo)
        mejor: tuple[int, list[list[str]]] | None = None
        for p in range(2, min(6, n) + 1):
            if n % p or n // p < 3:
                continue
            filas = [tramo[i:i + p] for i in range(0, n, p)]
            # Las cifras de una columna (sin la primera fila, que suele ser cabecera) la delatan.
            duras = sum(1 for c in range(p) if all(_CIFRA.search(f[c]) for f in filas[1:]))
            if duras and (mejor is None or duras > mejor[0]):
                mejor = (duras, filas)
        if mejor:
            bloques.append({"filas": mejor[1]})
    return bloques


def bloques_otsl(otsl: str) -> list[dict]:
    """Tablas de la salida OTSL, en orden: {"filas", "spans"}. Una fila que es una sola celda a
    todo lo ancho (título o párrafo que el modelo mete como fila) corta la tabla. Las combinadas
    parciales se quedan: la celda «lcel» va vacía y se apunta el tramo (fila, col_ini, col_fin)."""
    bloques: list[dict] = []
    actual: dict = {"filas": [], "spans": []}

    def cerrar():
        if len(actual["filas"]) >= 2:
            bloques.append(actual)

    for linea in otsl.split("<nl>"):
        celdas = _CELDA.findall(linea)
        llenas = [k for k, _ in celdas if k in ("fcel", "ecel")]
        if len(celdas) < 2 or len(llenas) < 2 and all(k == "lcel" for k, _ in celdas[1:]):
            cerrar()
            actual = {"filas": [], "spans": []}
            continue
        if actual["filas"] and len(celdas) != len(actual["filas"][0]):
            cerrar()
            actual = {"filas": [], "spans": []}
        f = len(actual["filas"])
        fila = []
        for c, (k, t) in enumerate(celdas):
            fila.append(t.strip() if k == "fcel" else "")
            if k == "lcel" and c:  # se une a la celda de la izquierda
                if actual["spans"] and actual["spans"][-1][0] == f and actual["spans"][-1][2] == c - 1:
                    actual["spans"][-1][2] = c
                else:
                    actual["spans"].append([f, c - 1, c])
        actual["filas"].append(fila)
    cerrar()
    return bloques


def filas_otsl(otsl: str) -> list[list[str]]:
    """Filas del bloque de tabla más largo (compatibilidad)."""
    return max(bloques_otsl(otsl), key=lambda b: len(b["filas"]), default={"filas": []})["filas"]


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


def ubicar(contenido: str, filas: list[list[str]], desde: int = 0) -> dict | None:
    """Cada celda como tramo [inicio, fin) del contenido, en orden de lectura desde `desde`.
    None si falta una."""
    if not filas:
        return None
    plano, pos = _plano(contenido), desde
    celdas = []
    for f, fila in enumerate(filas):
        for c, texto in enumerate(fila):
            if not texto:
                celdas.append({"f": f, "c": c, "texto": "", "inicio": None, "fin": None})
                continue
            i, fin = _buscar(plano, _plano(texto), pos)
            if i < 0:  # OCR en orden de columnas: la celda puede estar antes de la anterior
                i, fin = _buscar(plano, _plano(texto), desde)
            if i < 0 or (i >= pos and i - pos > MAX_SALTO):
                return None
            pos = max(pos, fin)
            celdas.append({"f": f, "c": c, "texto": texto, "inicio": i, "fin": fin})
    llenas = [x for x in celdas if x["inicio"] is not None]
    if not llenas:
        return None
    inicio = contenido.rfind("\n", 0, min(x["inicio"] for x in llenas)) + 1
    fin = contenido.find("\n", max(x["fin"] for x in llenas))
    return {"version": 1, "origen": "paddleocr-vl", "filas": len(filas), "columnas": len(filas[0]),
            "cabecera": True, "rango": {"inicio": inicio, "fin": len(contenido) if fin < 0 else fin},
            "celdas": celdas, "hash_contenido": huella(contenido)}


def tablas_pdfplumber(pdf: bytes, numero: int) -> list[list[list[str]]]:
    """Tablas de la página según la capa de texto del PDF, de arriba abajo."""
    import io

    import pdfplumber

    with pdfplumber.open(io.BytesIO(pdf)) as documento:
        candidatas = documento.pages[numero - 1].extract_tables()
    salida = []
    for filas in candidatas or []:
        filas = [[" ".join((c or "").split()) for c in f] for f in filas]
        if len(filas) >= 2 and len(filas[0]) >= 2:
            salida.append(filas)
    return salida


def _encadenar(contenido: str, bloques: list[dict], origen: str) -> list[dict]:
    """Ubica cada tabla detrás de la anterior; la que no casa se descarta (sale como texto)."""
    salida, pos = [], 0
    for b in bloques:
        t = ubicar(contenido, b["filas"], pos)
        if t:
            salida.append({**t, "origen": origen, "spans": b.get("spans", [])})
            pos = t["rango"]["fin"]
    return salida


def detectar(png: bytes, contenido: str, leer, pdf: bytes | None = None, numero: int = 1) -> list[dict]:
    """`leer(png, prompt)` -> (segundos, texto). Con `pdf` (página con capa de texto) prueba
    antes pdfplumber; si no sirve, PaddleOCR-VL solo si la página parece una tabla."""
    if pdf is not None:
        try:
            halladas = _encadenar(contenido, [{"filas": f} for f in tablas_pdfplumber(pdf, numero)], "pdfplumber")
        except Exception:  # noqa: BLE001 - PDF raro: se sigue con el modelo
            halladas = []
        if halladas:
            return halladas
    halladas = _encadenar(contenido, bloques_columnas(contenido), "columnas")
    if halladas:
        return halladas
    if not parece_tabla(contenido):
        return []
    _, otsl = leer(png, PROMPT)
    halladas = _encadenar(contenido, bloques_otsl(otsl), "paddleocr-vl")
    if halladas:
        return halladas
    # El modelo a veces devuelve una celda por línea y se pierde la rejilla: se emparejan.
    return _encadenar(contenido, rejilla(contenido), "rejilla")


def _filas_de(t: dict) -> list[list[str]]:
    filas = [["" for _ in range(t["columnas"])] for _ in range(t["filas"])]
    for c in t.get("celdas") or []:
        if c["f"] < len(filas) and c["c"] < len(filas[0]):
            filas[c["f"]][c["c"]] = c.get("texto") or ""
    return filas


def con_tabs(contenido: str, halladas: list[dict]) -> tuple[str, list[dict]]:
    """Sustituye el hueco entre celdas por un tabulador y recoloca los tramos en el texto nuevo.
    Así la tabla de la transcripción se copia en columnas (Excel, Word) sin perder la rejilla."""
    if not halladas:
        return contenido, halladas
    piezas, salida, pos = [], [], 0
    for t in sorted(halladas, key=lambda x: x["rango"]["inicio"]):
        ini, fin = t["rango"]["inicio"], t["rango"]["fin"]
        if ini < pos:  # solapadas: no debería ocurrir, se queda la primera
            continue
        piezas.append(contenido[pos:ini])
        base = sum(len(x) for x in piezas)
        filas = [["" for _ in range(t["columnas"])] for _ in range(t["filas"])]
        for c in t["celdas"]:
            if c["inicio"] is not None:
                filas[c["f"]][c["c"]] = contenido[c["inicio"]:c["fin"]].strip()
        celdas, lineas, cursor = [], [], base
        for f, fila in enumerate(filas):
            if f:
                lineas.append("\n")
                cursor += 1
            for c, texto in enumerate(fila):
                if c:
                    lineas.append("\t")
                    cursor += 1
                celdas.append({"f": f, "c": c, "texto": texto,
                               "inicio": cursor if texto else None,
                               "fin": cursor + len(texto) if texto else None})
                lineas.append(texto)
                cursor += len(texto)
        piezas.append("".join(lineas))
        salida.append({**t, "celdas": celdas, "rango": {"inicio": base, "fin": cursor}})
        pos = fin
    piezas.append(contenido[pos:])
    nuevo = "".join(piezas)
    for t in salida:
        t["hash_contenido"] = huella(nuevo)
    return nuevo, salida


def vigentes(tablas: list[dict] | None, contenido: str) -> list[dict]:
    """Tablas que siguen valiendo. Si el texto se editó, se recolocan las celdas (guardadas en el
    metadato) en el texto nuevo; las que ya no casan se descartan."""
    h = huella(contenido)
    salida = []
    for t in tablas or []:
        if t.get("hash_contenido") == h:
            salida.append(t)
            continue
        filas = _filas_de(t)
        if not any(any(f) for f in filas):
            continue  # tabla antigua sin texto de celda: no se puede recolocar
        nuevo = ubicar(contenido, filas)
        if nuevo:
            nuevo["origen"] = t.get("origen")
            nuevo["spans"] = t.get("spans") or []
            salida.append(nuevo)
    return salida
