"""OCR con PaddleOCR-VL por Ollama (0001). Lógica traída de `ocr_web_app.py`.

Trabaja con bytes en memoria: ninguna página del original queda en claro en disco.
"""

import base64
import difflib
import io
import json
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from app.core.config import settings
from app.core.logging import log
from app.services import imagenes, tablas

DPI = 150
_CANDADO_PDFIUM = threading.Lock()  # PDFium no es seguro entre hilos (subida y cola OCR a la vez)
_MOCK = ("Don Juan Pérez García, con DNI 12345678Z y domicilio en Barcelona, "
         "solicita justicia gratuita. IBAN ES91 2100 0418 4502 0005 1332.")


def _pdfium(datos: bytes):
    """PDF abierto con pypdfium2 (Apache-2.0/BSD-3): PDFium no impone la AGPL de PyMuPDF."""
    import pypdfium2 as pdfium

    return pdfium.PdfDocument(datos)


def _png_de(pagina, escala: float) -> tuple[bytes, int, int]:
    pil = pagina.render(scale=escala).to_pil()
    salida = io.BytesIO()
    pil.save(salida, "PNG")
    return salida.getvalue(), pil.width, pil.height


def _capa(pagina) -> str:
    textpage = pagina.get_textpage()
    try:
        return textpage.get_text_range()
    finally:
        textpage.close()


def _imagen(datos: bytes) -> dict:
    """JPG/PNG sueltos: una sola página, sin capa de texto, convertida a PNG."""
    from PIL import Image

    with Image.open(io.BytesIO(datos)) as im:
        ancho, alto = im.size
        salida = io.BytesIO()
        im.convert("RGB").save(salida, "PNG")
    return {"png": salida.getvalue(), "ancho": ancho, "alto": alto, "capa": ""}


def renderizar(datos: bytes, mime: str) -> list[dict]:
    """Una entrada por página: PNG a 150 dpi, tamaño en píxeles y capa de texto (si hay)."""
    if mime != "application/pdf":
        return [_imagen(datos)]
    with _CANDADO_PDFIUM:
        doc = _pdfium(datos)
        paginas = []
        try:
            for indice in range(len(doc)):
                pagina = doc[indice]
                png, ancho, alto = _png_de(pagina, DPI / 72)
                paginas.append({"png": png, "ancho": ancho, "alto": alto, "capa": _capa(pagina)})
        finally:
            doc.close()
    return paginas


def contar(datos: bytes, mime: str) -> int:
    """Valida al subir: una imagen que no se abre o una página que no carga se rechaza luego
    en el OCR, y el documento se queda en `pendiente` con error."""
    if mime != "application/pdf":
        _imagen(datos)
        return 1
    with _CANDADO_PDFIUM:
        doc = _pdfium(datos)
        try:
            paginas = len(doc)
            if paginas:
                doc[0]  # pdfium puede contar un árbol de páginas que no sabe cargar
            return paginas
        finally:
            doc.close()


def una_pagina(datos: bytes, mime: str, numero: int) -> dict:
    """Como `renderizar`, pero solo la página `numero` (la cola no carga todo el PDF en PNG)."""
    if mime != "application/pdf":
        if numero != 1:
            raise IndexError("La imagen tiene una sola página")
        return _imagen(datos)
    with _CANDADO_PDFIUM:
        doc = _pdfium(datos)
        try:
            pagina = doc[numero - 1]
            png, ancho, alto = _png_de(pagina, DPI / 72)
            return {"png": png, "ancho": ancho, "alto": alto, "capa": _capa(pagina)}
        finally:
            doc.close()


def png_pagina(datos: bytes, mime: str, numero: int) -> bytes:
    if mime != "application/pdf":
        return _imagen(datos)["png"] if numero == 1 else b""
    with _CANDADO_PDFIUM:
        doc = _pdfium(datos)
        try:
            if not 1 <= numero <= len(doc):
                return b""
            return _png_de(doc[numero - 1], DPI / 72)[0]
        finally:
            doc.close()


def contraste(png: bytes) -> int:
    """Distancia entre la tinta (percentil 0,05 %) y el papel (99,5 %), 0-255."""
    from PIL import Image

    hist = Image.open(io.BytesIO(png)).convert("L").histogram()
    total = sum(hist)
    acc, lo, hi = 0, None, 255
    for nivel, n in enumerate(hist):
        acc += n
        if lo is None and acc >= total * 0.0005:
            lo = nivel
        if acc >= total * 0.995:
            hi = nivel
            break
    return int(hi - (lo or 0))


# Bases de Ollama que se prueban si la configurada no tiene red. El contenedor no siempre puede
# nombrar al host: en Docker rootless `host.docker.internal` no resuelve y 10.0.2.2 (RootlessKit /
# slirp4netns) es la máquina. Solo se usan cuando la de OLLAMA_URL falla al conectar.
def _pasarela() -> str | None:
    """El host visto desde el contenedor es la pasarela por defecto: 172.x.0.1 en una red de
    Compose (no siempre 172.17.0.1) o 10.0.2.2 con slirp4netns. Sin /proc/net/route, nada."""
    try:
        with open("/proc/net/route", encoding="ascii") as fichero:
            for linea in fichero.readlines()[1:]:
                campos = linea.split()
                if campos[1] == "00000000":  # destino 0.0.0.0 = ruta por defecto
                    return "http://{}:11434".format(
                        ".".join(str(int(campos[2][i:i + 2], 16)) for i in (6, 4, 2, 0)))
    except (OSError, IndexError, ValueError):
        pass
    return None


_BASES_DEL_HOST = tuple(b for b in ("http://host.docker.internal:11434", _pasarela(),
                                    "http://10.0.2.2:11434", "http://172.17.0.1:11434",
                                    "http://127.0.0.1:11434") if b)
_ACTIVA: str | None = None  # la que respondió: se prueba primero a partir de ahí
_CANDADO_BASE = threading.Lock()


def _bases() -> list[str]:
    vista = settings.ollama_url.rstrip("/")
    return [vista] + [b for b in _BASES_DEL_HOST if b != vista]


class BucleOcr(RuntimeError):
    """Ollama cortó la lectura porque el modelo repetía el mismo token (filas de puntos, texto
    del reverso transparentado...). Con los mismos parámetros falla siempre igual."""


def _generar(cuerpo: dict, timeout: int = 300, intentos: int = 3) -> dict:
    """POST /api/generate con reintentos si Ollama da 5xx: a veces cancela una generación a
    medias («cancel task», 500) y un fallo suelto tumbaba el documento entero."""
    for intento in range(intentos):
        try:
            return _generar_una(cuerpo, timeout)
        except urllib.error.HTTPError as error:
            detalle = error.read().decode("utf-8", "ignore") if error.fp else ""
            if "repeat" in detalle:  # determinista: reintentar igual no sirve
                raise BucleOcr(detalle) from error
            if error.code < 500 or intento == intentos - 1:
                raise
            log.warning("ocr_ollama_reintento", extra={"detalle": f"HTTP {error.code}, intento {intento + 2}"})
            time.sleep(2 * (intento + 1))
    raise RuntimeError("inalcanzable")


def _generar_una(cuerpo: dict, timeout: int) -> dict:
    """POST /api/generate; si la base configurada no tiene red, prueba las del host."""
    global _ACTIVA
    bases = ([_ACTIVA] if _ACTIVA else []) + [b for b in _bases() if b != _ACTIVA]
    ultimo: Exception | None = None
    for base in bases:
        peticion = urllib.request.Request(base + "/api/generate", json.dumps(cuerpo).encode(),
                                          {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(peticion, timeout=timeout) as r:
                respuesta = json.loads(r.read())
        except urllib.error.HTTPError:
            raise  # Ollama contesta (404 de modelo, 500…): cambiar de IP no arregla nada
        except urllib.error.URLError as error:  # DNS o conexión rechazada
            ultimo = error
            continue
        if base != _ACTIVA:
            with _CANDADO_BASE:
                _ACTIVA = base
            log.info("ocr_ollama_conectado", extra={"detalle": base})
        return respuesta
    log.error("ocr_ollama_sin_respuesta", extra={"detalle": ", ".join(bases)})
    raise ultimo or RuntimeError("Ollama no responde en ninguna base")


def leer(png: bytes, temperatura: float = 0, capa: str = "", prompt: str = "OCR:") -> tuple[float, str]:
    if settings.ocr_mock:
        time.sleep(settings.ocr_mock_delay)  # simula la lentitud del modelo en pruebas
        # Sin modelo: se usa la capa de texto del PDF si existe, para probar con contenido real.
        texto = capa.strip() or _MOCK
        if temperatura > 0:
            texto = texto.replace("domicilio", "domicilo").replace("solicita", "solicito")
        return 0.05, texto
    cuerpo = {
        "model": settings.ocr_model,
        "prompt": prompt,
        "images": [base64.b64encode(png).decode()],
        "stream": False,
        "options": {"temperature": temperatura, "num_ctx": 4096, "repeat_penalty": 1.05,
                    "num_predict": 1500},
    }
    inicio = time.time()
    try:
        respuesta = _generar(cuerpo)
    except BucleOcr:
        # Una sola vez con más penalización: las páginas normales siguen con 1.05 (mejor CER).
        log.warning("ocr_bucle_reintento", extra={"detalle": f"repeat_penalty 1.3, prompt {prompt}"})
        cuerpo["options"] = {**cuerpo["options"], "repeat_penalty": 1.3}
        respuesta = _generar(cuerpo)
    return time.time() - inicio, respuesta.get("response", "").strip()


CAPA_MIN = 30  # caracteres (sin espacios) de capa de texto para fiarse de ella y no pasar el OCR
TINTA_MAX = 165  # gris más claro que se considera tinta de la propia cara (0 negro, 255 blanco)
BLANCA = 0.0005  # fracción de píxeles de tinta por debajo de la cual la página está en blanco


def sin_transparencia(png: bytes) -> tuple[bytes, bool]:
    """Escaneo sin el texto del reverso que se transparenta: ese texto sale gris claro y el
    modelo lo leía como si fuera de esta cara. Se blanquea todo lo que es más claro que la
    tinta real (umbral entre papel y tinta, nunca por encima de TINTA_MAX). Devuelve el PNG
    limpio y si la página ha quedado en blanco (solo había transparencia o nada)."""
    from PIL import Image

    im = Image.open(io.BytesIO(png)).convert("L")
    hist, total = im.histogram(), im.width * im.height

    def percentil(q: float) -> int:
        acumulado = 0
        for valor, n in enumerate(hist):
            acumulado += n
            if acumulado >= q * total:
                return valor
        return 255

    papel, tinta = percentil(0.9), percentil(0.002)
    corte = min(tinta + 0.55 * (papel - tinta), papel - 60, TINTA_MAX)
    limpia = im.point(lambda v: 255 if v > corte else v)
    oscuros = sum(hist[: int(corte) + 1])
    salida = io.BytesIO()
    limpia.save(salida, "PNG")
    return salida.getvalue(), oscuros < BLANCA * total


def variante(png: bytes) -> bytes:
    """Misma página preparada de otra forma para la segunda lectura."""
    from PIL import Image, ImageOps

    im = Image.open(io.BytesIO(png)).convert("L")
    im = im.resize((int(im.width * 1.35), int(im.height * 1.35)), Image.LANCZOS)
    salida = io.BytesIO()
    ImageOps.autocontrast(im, cutoff=1).save(salida, "PNG")
    return salida.getvalue()


def _leer_variante(png: bytes, capa: str) -> tuple[float, str]:
    """Segunda lectura de A-24; se lanza en paralelo con la primera."""
    return leer(variante(png), 0.3, capa)


_LINEAS: dict[str, list] = {}  # shortcut: caché en memoria por hash de la imagen; se pierde al reiniciar
_CANDADO = threading.Lock()  # una sola pasada de RapidOCR a la vez; quien llega después espera y reutiliza


def _lineas(png: bytes, ratio: float = 1.6) -> list:
    import hashlib

    clave = (hashlib.sha256(png).hexdigest(), ratio)
    if clave not in _LINEAS:
        with _CANDADO:
            if clave not in _LINEAS:
                from rapidocr_onnxruntime import RapidOCR

                _LINEAS[clave] = RapidOCR()(png, unclip_ratio=ratio)[0] or []
    return _LINEAS[clave]


def calentar(png: bytes) -> None:
    """Precalcula en segundo plano las líneas de RapidOCR de un escaneo (recuadro instantáneo)."""
    def tarea():
        try:
            _lineas(png)
        except Exception:  # noqa: BLE001 - sin caché, `locate` lo calcula al pedirlo
            log.warning("rapidocr_precalculo_fallido")
    threading.Thread(target=tarea, daemon=True).start()


def _norm_mapa(texto: str) -> tuple[str, list[int]]:
    """Minúsculas sin tildes ni signos y, por cada letra, su posición en `texto`."""
    letras, mapa = [], []
    for k, ch in enumerate(texto or ""):
        for d in unicodedata.normalize("NFKD", ch):
            if unicodedata.combining(d):
                continue
            for c in d.lower():
                if c.isalnum():
                    letras.append(c)
                    mapa.append(k)
    return "".join(letras), mapa


def _norm(texto: str) -> str:
    return _norm_mapa(texto)[0]


def _palabras_norm(texto: str) -> list[str]:
    return [n for n in (_norm(t) for t in re.findall(r"\S+", texto or "")) if n]


def _tam_png(png: bytes) -> tuple[int, int] | None:
    if len(png) >= 24 and png[:8] == b"\x89PNG\r\n\x1a\n":
        ancho = int.from_bytes(png[16:20], "big")
        alto = int.from_bytes(png[20:24], "big")
        if ancho and alto:
            return ancho, alto
    return None


def _pista_texto(texto: str, inicio: int, fin: int) -> dict:
    """Pista para localizar: fracción en la transcripción y palabras vecinas."""
    antes = re.findall(r"\S+", texto[:inicio])[-6:]
    despues = re.findall(r"\S+", texto[fin:])[:6]
    return {"pos": round(((inicio + fin) / 2) / max(len(texto), 1), 4),
            "antes": " ".join(antes), "despues": " ".join(despues)}


def _pistas_diferencias(texto: str, diff: list[dict]) -> list[dict | None]:
    salida, cursor = [], 0
    for s in diff:
        t = s.get("t", "")
        i = texto.find(t, cursor) if t else -1
        if i < 0:
            i = min(cursor, len(texto))
        fin = min(i + len(t), len(texto))
        salida.append(_pista_texto(texto, i, fin) if s.get("diff") else None)
        cursor = fin
    return salida


def _datos_pista(pista: dict | None) -> tuple[float | None, str, str]:
    pista = pista or {}
    pos = pista.get("pos")
    try:
        pos = min(1.0, max(0.0, float(pos))) if pos is not None else None
    except (TypeError, ValueError):
        pos = None
    antes = "".join(_palabras_norm(pista.get("antes") or ""))[-24:]
    despues = "".join(_palabras_norm(pista.get("despues") or ""))[:24]
    return pos, antes, despues


def _ctx_score(n: str, i: int, j: int, antes: str, despues: str) -> float | None:
    scores = []
    if antes:
        real = n[max(0, i - len(antes)):i]
        scores.append(difflib.SequenceMatcher(None, real, antes, autojunk=False).ratio())
    if despues:
        real = n[j:j + len(despues)]
        scores.append(difflib.SequenceMatcher(None, real, despues, autojunk=False).ratio())
    return min(scores) if scores else None


def _ctx_score_tokens(tokens: list[tuple[str, int, int]], i: int, j: int,
                      antes: list[str], despues: list[str]) -> float | None:
    if not antes and not despues:
        return None
    inicio = next((k for k, (_, a, b) in enumerate(tokens) if b > i), len(tokens))
    fin = inicio
    while fin < len(tokens) and tokens[fin][1] < j:
        fin += 1
    scores = []
    if antes:
        reales = [t[0] for t in tokens[max(0, inicio - len(antes)):inicio] if len(t[0]) <= 24]
        if not reales:
            return None
        scores.append(difflib.SequenceMatcher(None, antes[-len(reales):], reales,
                                               autojunk=False).ratio())
    if despues:
        reales = [t[0] for t in tokens[fin:fin + len(despues)] if len(t[0]) <= 24]
        if not reales:
            return None
        scores.append(difflib.SequenceMatcher(None, despues[:len(reales)], reales,
                                               autojunk=False).ratio())
    return min(scores) if scores else None


def _elegir(cands: list[dict], pos: float | None) -> dict | None:
    if not cands:
        return None
    for c in cands:
        c["dist"] = abs(c["y"] - pos) if pos is not None else 0.0
    confirmados = [c for c in cands if c["ctx"] is not None and c["ctx"] >= 0.65]
    if any(c["ctx"] is not None for c in cands):
        # Con contexto, una coincidencia aproximada no confirmada no debe ganar por cercanía;
        # un literal sin confirmar solo vale cerca de la altura de la transcripción.
        if pos is not None:
            validos = [c for c in cands if c in confirmados
                       or (not c["aprox"] and abs(c["y"] - pos) <= 0.05)]
        else:
            validos = confirmados or [c for c in cands if not c["aprox"]]
    else:
        validos = [c for c in cands if not c["aprox"] or c["ratio"] >= 0.7
                   or c in confirmados]
    if not validos:
        return None
    if pos is not None:
        distancia = min(c["dist"] for c in validos)
        # Cerca de la altura esperada, evita que una raíz similar gane a la palabra exacta.
        exactos_cercanos = [c for c in validos if not c["aprox"] and c["dist"] <= distancia + 0.025]
        if exactos_cercanos:
            exactos_confirmados = [c for c in exactos_cercanos if c in confirmados]
            return min(exactos_confirmados or exactos_cercanos,
                       key=lambda c: (c["dist"], -(c["ctx"] or 0)))
        cerca = [c for c in validos if c in confirmados]
        if cerca:
            return min(cerca, key=lambda c: (c["dist"], -(c["ctx"] or 0), -c["ratio"]))
        return min(validos, key=lambda c: (c["dist"], -(c["ctx"] or 0), -c["ratio"]))
    if confirmados:
        return max(confirmados, key=lambda c: (c["ctx"] or 0, c["ratio"]))
    if any(c["ctx"] is not None for c in validos):
        return max(validos, key=lambda c: (c["ctx"] or 0, c["ratio"]))
    return max(validos, key=lambda c: c["ratio"])


def _bbox_puntos(puntos, largo_linea: int, mapa: list[int], i: int, j: int) -> dict:
    xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
    x0, x1 = min(xs), max(xs)
    n = len(mapa)
    a = mapa[i] / max(largo_linea, 1) if n and i < n else 0.0
    b = 1.0 if j >= n else ((mapa[j - 1] + 1) / max(largo_linea, 1) if n and j else a)
    return {"x": round(x0 + (x1 - x0) * a, 1), "y": round(min(ys), 1),
            "ancho": round((x1 - x0) * (b - a), 1), "alto": round(max(ys) - min(ys), 1)}


def _tokens_mapa(texto: str, normalizado: str, mapa: list[int], offset: int = 0) -> list[tuple[str, int, int]]:
    tokens, cursor = [], 0
    for m in re.finditer(r"\S+", texto):
        while cursor < len(mapa) and mapa[cursor] < m.start():
            cursor += 1
        inicio = cursor
        while cursor < len(mapa) and mapa[cursor] < m.end():
            cursor += 1
        if inicio < cursor:
            tokens.append((normalizado[inicio:cursor], offset + inicio, offset + cursor))
    return tokens


def _preparar_lineas(png: bytes, lineas: list) -> list[dict]:
    tam = _tam_png(png)
    alto = tam[1] if tam else None
    if not alto:
        alto = max((max(p[1] for p in pts) for pts, _, _ in lineas if pts), default=1) or 1
    salida = []
    for puntos, linea, _conf in lineas:
        if not puntos:
            continue
        n, mapa = _norm_mapa(linea)
        ys = [p[1] for p in puntos]
        salida.append({"puntos": puntos, "n": n, "mapa": mapa, "linea": linea,
                       "largo": len(linea),
                       "y": ((min(ys) + max(ys)) / 2) / alto})
    contexto, offset, tokens = "".join(ln["n"] for ln in salida), 0, []
    for ln in salida:
        ln["contexto"], ln["offset"] = contexto, offset
        tokens.extend(_tokens_mapa(ln["linea"], ln["n"], ln["mapa"], offset))
        offset += len(ln["n"])
    for ln in salida:
        ln["tokens"] = tokens
    return salida


def _cand_linea(ln: dict, i: int, j: int, ratio: float, aprox: bool,
                antes: str, despues: str,
                palabras: tuple[list[str], list[str]] | None = None) -> dict:
    inicio = ln["offset"] + i
    ctx = (_ctx_score_tokens(ln["tokens"], inicio, inicio + j - i, *palabras)
           if palabras else None)
    if ctx is None:
        ctx = _ctx_score(ln["contexto"], inicio, inicio + j - i, antes, despues)
    return {"bbox": _bbox_puntos(ln["puntos"], ln["largo"], ln["mapa"], i, j),
            "y": ln["y"], "ctx": ctx, "ratio": ratio, "aprox": aprox}


def _exactos_lineas(prep: list[dict], buscado: str, antes: str, despues: str,
                    palabras: tuple[list[str], list[str]] | None = None) -> list[dict]:
    cands = []
    if not buscado:
        return cands
    for ln in prep:
        n, start = ln["n"], 0
        while True:
            i = n.find(buscado, start)
            if i < 0:
                break
            cands.append(_cand_linea(ln, i, i + len(buscado), 1.0, False,
                                     antes, despues, palabras))
            start = i + 1
    return cands


def _aproximados_lineas(prep: list[dict], buscado: str, antes: str, despues: str,
                        palabras: tuple[list[str], list[str]] | None = None) -> list[dict]:
    largo = len(buscado)
    if largo < 3:
        return []
    largos = sorted({x for x in (largo - 1, largo, largo + 1) if x >= 3})
    cands = []
    for ln in prep:
        n = ln["n"]
        locales = []
        for L in largos:
            if L > len(n):
                continue
            for i in range(len(n) - L + 1):
                j = i + L
                r = difflib.SequenceMatcher(None, n[i:j], buscado, autojunk=False).ratio()
                if r < 0.5:
                    continue
                # Penaliza la diferencia de longitud: un trozo más corto no gana por parecerse
                # a la mitad de la palabra.
                score = r * (L + largo) / (2 * max(L, largo))
                locales.append((score, i, j))
        if not locales:
            continue
        locales.sort(key=lambda x: (-x[0], abs((x[2] - x[1]) - largo), x[1], x[2]))
        vistos = set()
        for r, i, j in locales:
            if (i, j) in vistos or len(vistos) >= 2:
                continue
            vistos.add((i, j))
            cands.append(_cand_linea(ln, i, j, r, True, antes, despues, palabras))
    return cands


def _localizar_lineas(png: bytes, lineas: list, texto: str, pista: dict | None) -> dict | None:
    texto = texto.strip()
    buscado = _norm(texto)
    if not buscado:
        return None
    prep = _preparar_lineas(png, lineas)
    if not prep:
        return None
    pos, antes, despues = _datos_pista(pista)
    pista = pista or {}
    previas = _palabras_norm(pista.get("antes") or "")[-3:]
    siguientes = _palabras_norm(pista.get("despues") or "")[:3]
    palabras_contexto = (previas, siguientes) if previas or siguientes else None
    exactos = _exactos_lineas(prep, buscado, antes, despues, palabras_contexto)
    aproximados = _aproximados_lineas(prep, buscado, antes, despues, palabras_contexto)
    # Con posición, incluye errores de OCR aunque exista una coincidencia literal en otra zona.
    caja = _elegir(exactos + aproximados, pos) if pos is not None else _elegir(exactos, None)
    if caja:
        return caja["bbox"]
    if pos is None:
        caja = _elegir(aproximados, None)
        if caja:
            return caja["bbox"]
    palabras_busqueda = sorted({w for w in _palabras_norm(texto) if len(w) >= 3},
                               key=len, reverse=True)[:4]
    if len(_palabras_norm(texto)) > 1 and palabras_busqueda:
        cands = []
        for w in palabras_busqueda:
            cands.extend(_exactos_lineas(prep, w, antes, despues, palabras_contexto))
        caja = _elegir(cands, pos)
        if caja:
            return caja["bbox"]
    return None


def _caja_texto(textpage, inicio: int, fin: int, alto_pt: float, escala: float) -> dict | None:
    """Caja en píxeles de la capa de texto (coordenadas PDF: origen abajo)."""
    maximo = max(textpage.count_chars() - 1, 0)
    inicio, fin = max(0, min(inicio, maximo)), max(0, min(fin, maximo))
    x0, y0, x1, y1 = textpage.get_charbox(inicio)
    x2, y2, x3, y3 = textpage.get_charbox(fin)
    izq, der = min(x0, x2), max(x1, x3)
    abajo, arriba = min(y0, y2), max(y1, y3)
    return {"x": round(izq * escala, 1), "y": round((alto_pt - arriba) * escala, 1),
            "ancho": round((der - izq) * escala, 1), "alto": round((arriba - abajo) * escala, 1)}


def _localizar_capa(datos: tuple, texto: str, pista: dict | None) -> dict | None:
    textpage, norm_capa, mapa_capa, alto_pt, escala, tokens = datos
    buscado = _norm(texto.strip())
    if not buscado:
        return None
    pos, antes, despues = _datos_pista(pista)
    pista = pista or {}
    previas = _palabras_norm(pista.get("antes") or "")[-3:]
    siguientes = _palabras_norm(pista.get("despues") or "")[:3]
    palabras = (previas, siguientes) if previas or siguientes else None
    alto_px = max(alto_pt * escala, 1)

    def candidatos(b: str) -> list[dict]:
        cands, start = [], 0
        while True:
            i = norm_capa.find(b, start)
            if i < 0:
                break
            j = i + len(b)
            fin = mapa_capa[j - 1] if j <= len(mapa_capa) else len(norm_capa)
            caja = _caja_texto(textpage, mapa_capa[i], fin, alto_pt, escala)
            if caja:
                ctx = _ctx_score_tokens(tokens, i, j, *palabras) if palabras else None
                if ctx is None:
                    ctx = _ctx_score(norm_capa, i, j, antes, despues)
                cands.append({"bbox": caja,
                              "y": (caja["y"] + caja["alto"] / 2) / alto_px,
                              "ctx": ctx, "ratio": 1.0, "aprox": False})
            start = i + 1
        return cands

    caja = _elegir(candidatos(buscado), pos)
    if caja:
        return caja["bbox"]
    palabras = sorted({w for w in _palabras_norm(texto) if len(w) >= 3},
                      key=len, reverse=True)[:4]
    if len(_palabras_norm(texto)) > 1 and palabras:
        cands = []
        for w in palabras:
            cands.extend(candidatos(w))
        caja = _elegir(cands, pos)
        if caja:
            return caja["bbox"]
    return None


def localizar_varios(png: bytes, pdf: bytes | None, numero: int, textos: list[str],
                     pistas: list[dict | None] | None = None) -> list[dict | None]:
    """Caja en píxeles de cada texto: línea OCR de la imagen o capa de texto del PDF.

    Con pista se localiza primero en la imagen: sus cajas corresponden al escaneo que se ve y
    el contexto puede distinguir una lectura OCR de otra aparición en la capa PDF.
    """
    textos = list(textos)
    pistas = list(pistas or [])
    salida = [None] * len(textos)
    lineas = None

    # Los avisos ya llevan contexto de la transcripción; úsalo contra la página visible antes
    # de consultar una capa PDF que puede contener texto antiguo o una lectura distinta.
    for k, texto in enumerate(textos):
        pista = pistas[k] if k < len(pistas) else None
        if pista is None or not (texto or "").strip():
            continue
        try:
            if lineas is None:
                lineas = _lineas(png)
            salida[k] = _localizar_lineas(png, lineas, texto, pista)
        except Exception:  # noqa: BLE001 - sin caja se prueba la capa PDF
            salida[k] = None

    if pdf and any(caja is None for caja in salida):
        try:
            with _CANDADO_PDFIUM:
                doc = _pdfium(pdf)
                try:
                    pagina = doc[numero - 1]
                    alto_pt = pagina.get_height()
                    textpage = pagina.get_textpage()
                    try:
                        texto_capa = textpage.get_text_range()
                        norm_capa, mapa_capa = _norm_mapa(texto_capa)
                        tokens = _tokens_mapa(texto_capa, norm_capa, mapa_capa)
                        datos = (textpage, norm_capa, mapa_capa, alto_pt, DPI / 72, tokens)
                        for k, texto in enumerate(textos):
                            if salida[k] is not None or not (texto or "").strip():
                                continue
                            pista = pistas[k] if k < len(pistas) else None
                            try:
                                salida[k] = _localizar_capa(datos, texto, pista)
                            except Exception:  # noqa: BLE001 - sin caja se prueba el escaneo
                                salida[k] = None
                    finally:
                        textpage.close()
                finally:
                    doc.close()
        except Exception:  # noqa: BLE001 - sin capa de texto el aviso sigue valiendo
            log.warning("localizar_pdf_fallo", extra={"detalle": f"pagina {numero}"})

    for k, texto in enumerate(textos):
        if salida[k] is not None or not (texto or "").strip():
            continue
        try:
            if lineas is None:
                lineas = _lineas(png)
            pista = pistas[k] if k < len(pistas) else None
            salida[k] = _localizar_lineas(png, lineas, texto, pista)
        except Exception:  # noqa: BLE001 - sin caja el aviso sigue valiendo
            salida[k] = None

    # PP-OCRv4 (rapidocr 1.4.x) omite alguna línea con unclip_ratio 1.6; una segunda pasada
    # más expansiva la recupera solo cuando falta alguna caja (p. ej. BOE p. 4).
    faltan = [k for k, texto in enumerate(textos) if salida[k] is None and (texto or "").strip()]
    if faltan:
        try:
            alternativas = _lineas(png, 2.2)
        except Exception:  # noqa: BLE001 - sin caja se queda como está
            alternativas = []
        if alternativas:
            for k in faltan:
                try:
                    pista = pistas[k] if k < len(pistas) else None
                    salida[k] = _localizar_lineas(png, alternativas, textos[k], pista)
                except Exception:  # noqa: BLE001 - sin caja el aviso sigue valiendo
                    salida[k] = None
    return salida


def localizar(png: bytes, pdf: bytes | None, numero: int, texto: str,
              pista: dict | None = None) -> dict | None:
    """Caja en píxeles de `texto` en la página: capa de texto del PDF o, en escaneos,
    líneas de RapidOCR (PaddleOCR-VL no da coordenadas) con la palabra situada por proporción."""
    return localizar_varios(png, pdf, numero, [texto], [pista])[0]


_RELLENO = re.compile(r"[\s.·…_]+")


def diferencias(a: str, b: str) -> list[dict]:
    """Trozos del primer texto marcando los que no coinciden con la segunda lectura."""
    ta = re.findall(r"\S+\s*", a)
    tb = re.findall(r"\S+\s*", b)
    ka = [t.strip() for t in ta]
    kb = [t.strip() for t in tb]
    unidos: list[dict] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=ka, b=kb).get_opcodes():
        t = "".join(ta[i1:i2])
        otro = "" if tag == "equal" else " ".join(kb[j1:j2])
        # Puntos de relleno de un índice («.....25» / «... 25»): cuántos haya no es una duda.
        diff = tag != "equal" and _RELLENO.sub("", t) != _RELLENO.sub("", otro)
        if unidos and unidos[-1]["diff"] == diff:
            unidos[-1]["t"] += t
            if diff:
                unidos[-1]["other"] = (unidos[-1]["other"] + " " + otro).strip()
        else:
            unidos.append({"t": t, "diff": diff, "other": otro})
    return [s for s in unidos if s["t"]]


def procesar_pagina(pagina: dict, numero: int, doble: bool, pdf: bytes | None) -> dict:
    """Semáforo de calidad, OCR y, en doble lectura (A-24), las diferencias con su caja."""
    c = contraste(pagina["png"])
    legible = c >= settings.contraste_minimo
    t, texto, diff, texto2 = 0.0, "", None, None
    avisos: list[dict] = []
    escaneo = legible and not pagina["capa"].strip()
    if escaneo:
        calentar(pagina["png"])  # en paralelo con el modelo: no frena el flujo
    png_ocr, en_blanco = pagina["png"], False
    if escaneo:  # lo que se transparenta del reverso no se lee (con capa de texto no hace falta)
        try:
            png_ocr, en_blanco = sin_transparencia(pagina["png"])
        except Exception:  # noqa: BLE001 - sin limpieza se lee la imagen tal cual
            log.warning("transparencia_fallo", extra={"detalle": f"pagina {numero}"})
        if not en_blanco:
            try:
                # Fotos, sellos y figuras fuera antes de leer: el modelo las transcribía como texto.
                png_ocr = imagenes.tapar(png_ocr, lambda: _lineas(pagina["png"]))
            except Exception:  # noqa: BLE001 - sin tapar se lee la página tal cual
                log.warning("imagenes_tapado_fallo", extra={"detalle": f"pagina {numero}"})
    capa = pagina["capa"].replace("\r\n", "\n").replace("\r", "\n").strip()
    if len("".join(capa.split())) >= CAPA_MIN:
        # PDF con texto seleccionable: se copia tal cual. Exacto e instantáneo; sin modelo ni
        # segunda lectura (no hay nada que dudar).
        texto, legible = capa, True
    elif legible and en_blanco:
        avisos.append({"tipo": "pagina_en_blanco",
                       "mensaje": "Página en blanco (como mucho, texto del reverso transparentado): no se transcribe"})
    elif legible:  # página mala: el modelo inventaría texto, así que no se lee
        # A-24: la segunda lectura es independiente: otra imagen (más resolución, gris y
        # contraste estirado). Con la misma imagen el modelo repite la lectura palabra a palabra.
        # Se lanza a la vez que la primera: misma calidad, la mitad de espera.
        pool = ThreadPoolExecutor(max_workers=1) if doble else None
        segunda = pool.submit(_leer_variante, png_ocr, pagina["capa"]) if pool else None
        try:
            t, texto = leer(png_ocr, 0, pagina["capa"])
        except BucleOcr:  # una página así no tumba el documento: queda para revisar
            avisos.append({"tipo": "ocr_bucle", "mensaje": "El modelo no pudo leer esta página (se "
                           "repetía en bucle): transcríbela a mano o vuelve a escanearla"})
        texto2 = None
        if segunda is not None:
            try:
                t2, texto2 = segunda.result()  # si la primera falló, se espera igual para cerrar
                if texto:
                    t += t2
                else:
                    texto2 = None
            except BucleOcr:
                log.warning("ocr_bucle_segunda_lectura", extra={"detalle": f"pagina {numero}"})
            except Exception:  # noqa: BLE001 - una segunda lectura fallida no tumba la página
                log.warning("ocr_segunda_lectura_fallo", extra={"detalle": f"pagina {numero}"})
            finally:
                pool.shutdown(wait=False)
    else:
        avisos.append({"tipo": "contraste_bajo",
                       "mensaje": f"Contraste {c} < {settings.contraste_minimo}: volver a escanear"})
    tabs: list[dict] = []
    if legible and texto and not settings.ocr_mock:
        # Segunda pasada solo si la página parece una tabla (decisión 0023). Un fallo aquí no
        # tumba la página: se queda como texto.
        try:
            inicio = time.time()
            tabs = tablas.detectar(pagina["png"], texto, lambda png, p: leer(png, 0, prompt=p),
                                   pdf if pagina["capa"].strip() else None, numero)
            if tabs:  # celdas separadas por tabulador en la transcripción (se copia en columnas)
                texto, tabs = tablas.con_tabs(texto, tabs)
            t += time.time() - inicio
        except Exception:  # noqa: BLE001
            log.warning("tablas_fallo", extra={"detalle": f"pagina {numero}"})
    if texto2 is not None:
        # Después de las tablas: el texto puede haber cambiado y las pistas y cajas deben casar
        # con el `diferencias` que se guarda.
        diff = diferencias(texto, texto2)
        dudas = [(k, s) for k, s in enumerate(diff) if s["diff"]]
        if dudas:
            pistas_diff = _pistas_diferencias(texto, diff)
            textos, pistas = [], []
            for k, s in dudas:
                for candidato in (s["t"], s["other"]):
                    textos.append((candidato or "").strip())
                    pistas.append(pistas_diff[k])
            rects = localizar_varios(pagina["png"], pdf, numero, textos, pistas)
            for n, (k, s) in enumerate(dudas):
                rect = rects[2 * n] or rects[2 * n + 1]
                s["bbox"] = rect
                aviso = {"tipo": "doble_lectura",
                         "mensaje": f"Lectura dudosa: «{s['t'].strip()}» / «{s['other']}»"}
                if rect:
                    aviso["bbox"] = rect
                avisos.append(aviso)
    imgs: list[dict] = []
    if legible and texto:
        # Fotos, firmas, sellos: rótulo en el PDF anonimizado y recorte en el transcrito.
        try:
            rapid = (lambda: _lineas(pagina["png"])) if escaneo and not settings.ocr_mock else None
            imgs = [{**i, "hash_contenido": tablas.huella(texto)} for i in imagenes.detectar(
                pagina["png"], texto, pdf if pagina["capa"].strip() else None, numero, DPI / 72, rapid)]
        except Exception:  # noqa: BLE001
            log.warning("imagenes_fallo", extra={"detalle": f"pagina {numero}"})
    estado = "ilegible" if not legible else ("revisar" if avisos else "ok")
    return {"numero": numero, "contraste": c, "estado": estado, "leida_ocr": legible, "tablas": tabs,
            "imagenes": imgs,
            "texto": texto, "diferencias": diff, "avisos": avisos, "tiempo": round(t, 2),
            "ancho": pagina["ancho"], "alto": pagina["alto"]}
