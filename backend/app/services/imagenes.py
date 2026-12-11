"""Imágenes dentro de la página (fotos, firmas, sellos, logos).

El PDF se reconstruye desde el texto, así que las imágenes se perdían sin avisar. Se detectan en
la ingesta y se colocan detrás de la línea de texto que tienen encima:
- PDF anonimizado: solo el rótulo «[Imagen]». Una firma o una foto son datos personales y el
  export no lleva ningún píxel del original.
- PDF transcrito (sin anonimizar, se genera al pedirlo): el recorte de la imagen.

Detección: PDF con capa de texto -> pdfplumber (exacto). Escaneo -> OpenCV: manchas grandes que
no son texto (cajas de RapidOCR tapadas) ni rejillas de tabla ni bordes de página.
"""

import difflib
import io
import unicodedata

MIN_LADO = 60  # px a 150 ppp: unos 1 cm; menos es ruido, viñetas o iconos
MIN_AREA = 0.012  # fracción de la página
MAX_AREA = 0.6  # más que esto es la página entera (fondo, sombra del escáner)
MAX_PROPORCION = 6  # más alargado es una tira de texto girado en el margen, no foto/firma/sello


def _caja(x0, y0, x1, y1) -> dict:
    # float(): OpenCV da np.int32, que json.dumps no sabe guardar en los metadatos.
    return {"x": round(float(x0), 1), "y": round(float(y0), 1),
            "ancho": round(float(x1 - x0), 1), "alto": round(float(y1 - y0), 1)}


def _digital(pdf: bytes, numero: int, escala: float) -> tuple[list[dict], list[tuple[str, float]]]:
    import pdfplumber

    with pdfplumber.open(io.BytesIO(pdf)) as documento:
        pagina = documento.pages[numero - 1]
        cajas = [_caja(i["x0"] * escala, i["top"] * escala, i["x1"] * escala, i["bottom"] * escala)
                 for i in pagina.images]
        lineas = [(ln["text"], ln["bottom"] * escala) for ln in pagina.extract_text_lines()]
        area = pagina.width * pagina.height * escala * escala
    return [c for c in cajas if min(c["ancho"], c["alto"]) >= MIN_LADO
            and c["ancho"] * c["alto"] <= MAX_AREA * area], lineas


def _llano(texto: str) -> str:
    """Sin tildes, minúsculas y sin espacios: RapidOCR pega palabras y pierde tildes."""
    return "".join(unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower().split())


def _es_texto(caja_texto: str, plano: str) -> bool:
    """La caja de RapidOCR es texto de verdad si su lectura está en la transcripción del modelo.
    Una firma la lee como «WWWM», que no aparece: se trata como imagen."""
    t = _llano(caja_texto)
    if len(t) < 2:
        return False
    m = difflib.SequenceMatcher(None, plano, t, autojunk=False).find_longest_match(0, len(plano), 0, len(t))
    return m.size >= 0.6 * len(t)


MAX_LINEAS = 3  # cajas de texto real dentro de la mancha a partir de las cuales es una tabla


def _lineas_dentro(rapid: list, x: float, y: float, w: float, h: float) -> int:
    """Cajas de texto (ya validadas) cuyo centro cae dentro del rectángulo."""
    n = 0
    for caja, _, _ in rapid:
        cx = sum(p[0] for p in caja) / len(caja)
        cy = sum(p[1] for p in caja) / len(caja)
        n += x <= cx <= x + w and y <= cy <= y + h
    return n


def _escaneo(png: bytes, rapid: list, contenido: str | None,
             max_lineas: int = MAX_LINEAS) -> tuple[list[dict], list[tuple[str, float]]]:
    """Manchas que son imagen. Con `contenido` (la transcripción) se descartan las que el modelo
    sí leyó como texto; con `None` se usa la geometría: cualquier mancha sin líneas dentro."""
    import cv2
    import numpy as np

    if contenido is not None:
        plano = _llano(contenido)
        rapid = [r for r in rapid if _es_texto(r[1], plano)]

    gris = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    alto, ancho = gris.shape
    tinta = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    for caja, _, _ in rapid:  # fuera el texto: lo que queda son imágenes, líneas y ruido
        xs, ys = [int(p[0]) for p in caja], [int(p[1]) for p in caja]
        tinta[max(0, min(ys) - 4):max(ys) + 4, max(0, min(xs) - 4):max(xs) + 4] = 0
    # Rejillas de tabla: líneas largas horizontales y verticales
    lineas = cv2.morphologyEx(tinta, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (ancho // 25, 1))) | \
        cv2.morphologyEx(tinta, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, alto // 40)))
    manchas = cv2.morphologyEx(tinta, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (25, 25)))
    n, _, stats, _ = cv2.connectedComponentsWithStats(manchas)
    cajas = []
    for x, y, w, h, _ in stats[1:n]:
        if min(w, h) < MIN_LADO or not MIN_AREA <= w * h / (ancho * alto) <= MAX_AREA                 or max(w, h) > MAX_PROPORCION * min(w, h):
            continue
        if x <= 5 or y <= 5 or x + w >= ancho - 5 or y + h >= alto - 5:  # borde o sombra del escáner
            continue
        zona, rectas = tinta[y:y + h, x:x + w], lineas[y:y + h, x:x + w]
        total = int(np.count_nonzero(zona))
        if not total or np.count_nonzero(zona & ~rectas) < 0.3 * total:  # casi todo líneas: tabla o marco
            continue
        if _lineas_dentro(rapid, x, y, w, h) >= max_lineas:  # tabla o bloque de texto, no foto/firma/sello
            continue
        cajas.append(_caja(x, y, x + w, y + h))
    texto =[(t, max(p[1] for p in caja)) for caja, t, _ in rapid]
    return cajas, texto


def tapar(png: bytes, rapid) -> bytes:
    """Blanquea las imágenes antes del OCR.

    El modelo recibe la página entera y, sin esto, transcribe lo que hay dentro de fotos, sellos
    y firmas (o se inventa texto). Solo se tapan las manchas sin ninguna línea de texto dentro.
    """
    cajas, _ = _escaneo(png, rapid(), None, max_lineas=1)  # con una sola línea dentro, no se tapa
    if not cajas:
        return png
    import cv2
    import numpy as np

    imagen = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    for c in cajas:
        x, y = int(c["x"]), int(c["y"])
        imagen[y:y + int(c["alto"]), x:x + int(c["ancho"])] = 255
    ok, salida = cv2.imencode(".png", imagen)
    return salida.tobytes() if ok else png


def _offset(contenido: str, lineas: list[tuple[str, float]], arriba: float) -> int:
    """Fin de la línea del contenido que corresponde a la última línea de texto encima de la imagen.
    Sin línea encima: 0 (principio). Si no se encuentra: final de la página."""
    encima = [t for t, fondo in sorted(lineas, key=lambda x: x[1]) if fondo <= arriba + 5 and t.strip()]
    if not encima:
        return 0
    propias, pos = contenido.split("\n"), 0
    finales = []
    for linea in propias:
        pos += len(linea)
        finales.append(pos)
        pos += 1
    llanas = [_llano(p) for p in propias]
    parecida = difflib.get_close_matches(_llano(encima[-1]), llanas, n=1, cutoff=0.6)
    if not parecida:
        return len(contenido)
    return finales[llanas.index(parecida[0])]


def detectar(png: bytes, contenido: str, pdf: bytes | None = None, numero: int = 1,
             escala: float = 150 / 72, rapid=None) -> list[dict]:
    """`rapid()` devuelve las líneas de RapidOCR del escaneo (ya calculadas en la ingesta)."""
    if pdf is not None:
        cajas, lineas = _digital(pdf, numero, escala)
    elif rapid is not None:
        cajas, lineas = _escaneo(png, rapid(), contenido)
    else:
        return []
    return [{"bbox": c, "offset": _offset(contenido, lineas, c["y"])} for c in sorted(cajas, key=lambda c: c["y"])]


def recorte(png: bytes, bbox: dict) -> bytes:
    from PIL import Image

    im = Image.open(io.BytesIO(png))
    salida = io.BytesIO()
    im.crop((int(bbox["x"]), int(bbox["y"]), int(bbox["x"] + bbox["ancho"]), int(bbox["y"] + bbox["alto"]))) \
        .convert("RGB").save(salida, "PNG")
    return salida.getvalue()
