"""Genera el corpus de ficheros rotos y los textos extremos del monkey test.

Plan: vault/Proyecto/Pruebas de mono (monkey testing).md. No toca la app ni la base de
datos: solo escribe ficheros en una carpeta temporal fuera del repo (regla 1 del plan).

Los PDF normales se generan como un escaneo real: PDF vectorial -> imagen -> PDF solo de
imagen (sin capa de texto), con papel A4 vertical, Helvetica (métricas de Arial),
encabezado, pie con número de página y los defectos típicos de un escáner (leve giro,
manchas, reverso transparentado, borroso, ruido de grano, compresión JPEG).

    python scripts/monkey/generar.py                 # corpus completo
    python scripts/monkey/generar.py --salida C:\\temp\\monkey
    python scripts/monkey/generar.py --enorme        # añade un PDF de 500 MB (ocupa disco)
    python scripts/monkey/generar.py --check         # autocomprobación, no escribe nada

Los datos son ficticios; no se sube ningún fichero generado al repositorio.
"""

import io
import random
import struct
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter
from reportlab.lib import pdfencrypt
from reportlab.lib.colors import Color
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

import transcripcion


# --- Escaneo ficticio: PDF -> imagen -> PDF -------------------------------------------

_PALABRAS_REVERSO = ("expediente", "solicitud", "documento", "ficticio", "pagina", "fecha",
                     "importe", "firma", "sello", "registro", "diligencia", "resolucion",
                     "notificacion", "comparecencia", "testimonio")


def _rasterizar(datos: bytes, dpi: int = 150) -> list[Image.Image]:
    doc = pdfium.PdfDocument(io.BytesIO(datos))
    return [doc[i].render(scale=dpi / 72).to_pil().convert("RGB") for i in range(len(doc))]


def _pdf_de_imagenes(paginas: list[Image.Image], dpi: int = 150) -> bytes:
    """Un PDF por página con la imagen a tamaño completo: no queda capa de texto."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pageCompression=1)
    for img in paginas:
        jpeg = io.BytesIO()
        img.save(jpeg, format="JPEG", quality=78)
        ancho, alto = (lado * 72 / dpi for lado in img.size)
        c.setPageSize((ancho, alto))
        c.drawImage(ImageReader(io.BytesIO(jpeg.getvalue())), 0, 0,
                    width=ancho, height=alto)
        c.showPage()
    c.save()
    return buf.getvalue()


def _pagina_reverso(rnd: random.Random, tamano: tuple[int, int], dpi: int) -> Image.Image:
    """Cara de atrás ficticia: texto denso que se transparenta en espejo."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setFont("Helvetica", 10)
    for y in range(45, 800, 19):
        c.drawString(40, y, " ".join(rnd.choice(_PALABRAS_REVERSO)
                                     for _ in range(rnd.randint(4, 8))))
    c.showPage()
    c.save()
    return _rasterizar(buf.getvalue(), dpi)[0].transpose(
        Image.Transpose.FLIP_LEFT_RIGHT).resize(tamano)


def _manchas(img: Image.Image, rnd: random.Random, n: int) -> Image.Image:
    capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    for _ in range(n):
        x, y = rnd.randrange(img.width), rnd.randrange(img.height)
        r = rnd.randrange(img.width // 22, img.width // 6)
        d.ellipse((x - r, y - r * 0.7, x + r, y + r * 0.7),
                  fill=(120, 95, 55, rnd.randint(18, 42)))
    capa = capa.filter(ImageFilter.GaussianBlur(img.width / 120))
    return Image.alpha_composite(img.convert("RGBA"), capa).convert("RGB")


def escanear_pagina(img: Image.Image, rnd: random.Random, dpi: int = 150, *,
                    giro: float | None = None, reverso: float = 0.13, manchas: int = 0,
                    borroso: float = 0.6, grano: int = 14, fondo: float = 0.96,
                    jpeg: int = 75, sombra: bool = False,
                    reverso_img: Image.Image | None = None) -> Image.Image:
    """Aplica al raster de una página los defectos típicos de un escaneo."""
    if reverso:
        blanco = Image.new("RGB", img.size, "white")
        if reverso_img is None or reverso_img.size != img.size:
            reverso_img = _pagina_reverso(rnd, img.size, dpi)
        img = ImageChops.multiply(img, Image.blend(
            blanco, reverso_img, reverso))
    angulo = rnd.uniform(0.25, 1.1) * rnd.choice((-1, 1)) if giro is None else giro
    if angulo:
        img = img.rotate(angulo, resample=Image.Resampling.BICUBIC, expand=False,
                         fillcolor=(250, 250, 247))
    if manchas:
        img = _manchas(img, rnd, manchas)
    if fondo != 1:
        img = ImageEnhance.Brightness(img).enhance(fondo)
    if sombra:  # sombra del lomo: banda oscura degradada en el borde izquierdo
        ancho_sombra = max(12, img.width // 20)
        gris = Image.new("RGB", img.size, "white")
        d = ImageDraw.Draw(gris)
        for x in range(ancho_sombra):
            gris.paste(int(60 + 195 * x / ancho_sombra),
                       (x, 0, x + 1, img.height))
        img = ImageChops.multiply(img, gris)
    if borroso:
        img = img.filter(ImageFilter.GaussianBlur(borroso))
    if grano:
        ruido = Image.effect_noise(img.size, grano)
        img = ImageChops.overlay(img, Image.merge("RGB", (ruido, ruido, ruido)))
    if jpeg:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=jpeg)
        img = Image.open(io.BytesIO(buf.getvalue())).convert("RGB")
    return img


def escaneado(pdf_vectorial: bytes, seed: int = 0, dpi: int = 150, **opciones) -> bytes:
    """Pasa un PDF por el 'escáner': rasteriza, degrada y reconstruye sin capa de texto."""
    rnd = random.Random(seed)
    imagenes = _rasterizar(pdf_vectorial, dpi)
    reverso = (None if not opciones.get("reverso", 0.13)
               else _pagina_reverso(rnd, imagenes[0].size, dpi))
    paginas = [escanear_pagina(img, rnd, dpi, reverso_img=reverso, **opciones)
               for img in imagenes]
    return _pdf_de_imagenes(paginas, dpi)


def _cuerpo_primera(c: canvas.Canvas, titulo: str, marca: str = "") -> None:
    ancho, alto = A4
    c.setFillColor(Color(0.08, 0.08, 0.08))
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(ancho / 2, alto - 88, titulo[:72])
    if marca:
        c.setFont("Helvetica-Bold", 12)
        c.drawCentredString(ancho / 2, alto - 110, f"Referencia: {marca}"[:90])
        y = alto - 140
    else:
        c.setFont("Helvetica", 10)
        c.drawCentredString(ancho / 2, alto - 108, "Documento de prueba · datos ficticios")
        y = alto - 140
    c.setFont("Helvetica", 11)
    lineas = [
        "Nombre y apellidos: Persona Ficticia de Prueba",
        "DNI/NIE: 00000000T",
        "Domicilio: Calle Ficticia 1, 08001 Barcelona",
        "Unidad familiar: 3 miembros",
        "Ingresos anuales: 1.234,56 EUR",
        "Procedimiento: ficticio de prueba",
        "Documentación aportada: nómina, IRPF y padrón (ficticios)",
    ]
    for linea in lineas:
        c.drawString(55, y, linea)
        y -= 21
    y -= 10
    c.setFont("Helvetica-Bold", 11)
    c.drawString(55, y, "Relación de ingresos y gastos (ficticia)")
    y -= 18
    filas = [("Concepto", "Importe (EUR)", "Fecha"),
             ("Nómina mensual", "1.050,00", "30/11/2026"),
             ("Alquiler vivienda", "650,00", "01/12/2026"),
             ("Suministros", "95,40", "05/12/2026"),
             ("Otros ingresos", "184,56", "15/12/2026")]
    c.setFont("Helvetica", 10)
    for i, (concepto, importe, fecha) in enumerate(filas):
        cy = y - i * 18
        c.drawString(60, cy, concepto)
        c.drawRightString(310, cy, importe)
        c.drawString(345, cy, fecha)
    c.setStrokeColor(Color(0.2, 0.2, 0.2))
    c.setLineWidth(0.8)
    c.rect(52, y - 80, 370, 90, stroke=1, fill=0)
    # Cuadrícula completa de la tabla (bordes de todas las celdas).
    for i in range(1, len(filas)):
        ly = y + 10 - i * 18
        c.line(52, ly, 422, ly)
    for cx in (250, 325):
        c.line(cx, y + 10, cx, y - 80)
    y -= len(filas) * 18 + 30
    c.setFont("Helvetica", 11)
    parrafo = [
        "Hechos: la persona solicitante manifiesta que no dispone de medios suficientes",
        "para litigar y aporta la documentación económica que se relaciona. Todo el",
        "contenido de este documento es inventado y sirve solo para probar el sistema.",
        "Se solicita el reconocimiento del derecho a la asistencia jurídica gratuita.",
    ]
    for linea in parrafo:
        c.drawString(55, y, linea)
        y -= 20
    y -= 14
    c.drawString(330, y, "En Barcelona, a 17 de diciembre de 2026 (ficticio)")
    c.drawString(360, y - 45, "Firma: Persona Ficticia de Prueba")


def _cuerpo_continuacion(c: canvas.Canvas, n: int) -> None:
    ancho, alto = A4
    c.setFillColor(Color(0.08, 0.08, 0.08))
    c.setFont("Helvetica", 11)
    y = alto - 95
    for i in range(28):
        linea = (f"{n}.{i + 1} Cláusula ficticia de prueba número {n}.{i + 1}: "
                 "el contenido de este párrafo es inventado y no tiene validez.")
        c.drawString(55, y, linea)
        y -= 21
    c.setFont("Helvetica-Bold", 11)
    c.drawString(55, y - 12, f"Fin de la página {n} del documento ficticio.")


def _documento_vector(paginas: int, titulo: str, marca: str = "") -> bytes:
    ancho, alto = A4
    total = max(1, paginas)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    for n in range(1, total + 1):
        c.setFillColor(Color(0.15, 0.15, 0.15))
        c.setFont("Helvetica", 8)
        c.drawString(50, alto - 40, "JUZGADO DE PRIMERA INSTANCIA Nº 3 — FICTICIO")
        c.drawRightString(ancho - 50, alto - 40, "Procedimiento: ficticio")
        c.setStrokeColor(Color(0.35, 0.35, 0.35))
        c.setLineWidth(0.5)
        c.line(50, alto - 46, ancho - 50, alto - 46)
        c.drawString(50, 38, "Documento ficticio — no válido")
        c.drawRightString(ancho - 50, 38, f"Página {n} de {total}")
        c.line(50, 48, ancho - 50, 48)
        if n == 1:
            _cuerpo_primera(c, titulo, marca)
        else:
            _cuerpo_continuacion(c, n)
        c.showPage()
    c.save()
    return buf.getvalue()


def _perspectiva(destino: list[tuple[float, float]],
                 origen: list[tuple[float, float]]) -> list[float]:
    """Coeficientes PIL PERSPECTIVE que llevan las esquinas de `destino` a `origen`."""
    a, b = [], []
    for (x, y), (u, v) in zip(destino, origen):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        b.append(u)
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        b.append(v)
    n = 8
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(a[r][i]))
        a[i], a[piv] = a[piv], a[i]
        b[i], b[piv] = b[piv], b[i]
        d = a[i][i]
        for j in range(i, n):
            a[i][j] /= d
        b[i] /= d
        for r in range(n):
            if r != i and a[r][i]:
                f = a[r][i]
                for j in range(i, n):
                    a[r][j] -= f * a[i][j]
                b[r] -= f * b[i]
    return b


def pagina_libro(lado: str = "derecha", dpi: int = 150) -> bytes:
    """Escaneo ficticio con la perspectiva de una página de libro abierto.

    El texto y la tabla siguen la curvatura del papel: el borde del lomo (derecha en
    página izquierda, izquierda en página derecha) queda comprimido y con sombra.
    """
    if lado not in ("izquierda", "derecha"):
        raise ValueError("lado debe ser 'izquierda' o 'derecha'")
    vector = _documento_vector(1, f"Libro ficticio — página {lado}")
    img = _rasterizar(vector, dpi)[0]
    ancho, alto = img.size
    margen_x, margen_y = int(ancho * 0.022), int(alto * 0.012)
    if lado == "derecha":  # lomo a la izquierda
        destino = [(int(ancho * 0.11), int(alto * 0.075)),
                   (int(ancho * 0.085), int(alto * 0.925)),
                   (ancho - margen_x, alto - margen_y),
                   (ancho - margen_x, margen_y)]
    else:  # lomo a la derecha
        destino = [(margen_x, margen_y),
                   (margen_x, alto - margen_y),
                   (int(ancho * 0.915), int(alto * 0.925)),
                   (int(ancho * 0.89), int(alto * 0.075))]
    origen = [(0, 0), (0, alto), (ancho, alto), (ancho, 0)]
    coeffs = _perspectiva(destino, origen)
    pagina = img.transform((ancho, alto), Image.Transform.PERSPECTIVE, coeffs,
                           Image.Resampling.BICUBIC, fillcolor=(246, 244, 239))
    # Sombra del lomo y ligero oscurecimiento hacia la curvatura.
    sombra = Image.new("RGBA", pagina.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(sombra)
    ancho_sombra = int(ancho * 0.16)
    for i in range(ancho_sombra):
        frac = 1 - i / ancho_sombra
        alfa = int(120 * frac ** 2)
        x = i if lado == "derecha" else ancho - 1 - i
        d.line([(x, 0), (x, alto)], fill=(25, 22, 18, alfa))
    pagina = Image.alpha_composite(pagina.convert("RGBA"), sombra).convert("RGB")
    return _pdf_de_imagenes([pagina], dpi)


def documento(paginas: int = 1, titulo: str = "Solicitud de justicia gratuita (ficticia)",
              marca: str = "", seed: int = 0, dpi: int = 150,
              **opciones_escaneo) -> bytes:
    """Escaneo ficticio de A4 vertical y Helvetica (métricas de Arial), con encabezado,
    pie con 'Página N de M' y defectos de escáner."""
    vector = _documento_vector(paginas, titulo, marca)
    return escaneado(vector, seed=seed, dpi=dpi, **opciones_escaneo)


# --- Corpus base ----------------------------------------------------------------------

def pdf(paginas: int = 1) -> bytes:
    """PDF válido (escaneado) de una o varias páginas; sirve para truncarlo o rellenarlo."""
    seed = zlib.crc32(f"pdf-{paginas}".encode())
    if paginas > 10:  # 100 páginas: 120 dpi y menos grano para que generar no se eternice
        return documento(paginas=paginas, seed=seed, dpi=120, giro=0.45,
                         reverso=0.10, grano=8, jpeg=70)
    return documento(paginas=paginas, seed=seed)


def pdf_linea_larga(caracteres: int = 4000) -> bytes:
    """PDF de una página con una sola línea sin espacios: el peor caso para la interfaz."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(20, 800, "L" * caracteres)
    c.showPage()
    c.save()
    return buf.getvalue()


def pdf_marca(marca: str) -> bytes:
    """PDF escaneado de una página con una marca única: dos ficheros que solo cambian en ella."""
    return documento(titulo="Documento ficticio", marca=marca,
                     seed=zlib.crc32(marca.encode("utf-8")))


def pdf_cifrado(clave: str = "clave-ficticia") -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, encrypt=pdfencrypt.StandardEncryption(clave))
    c.drawString(72, 800, "Documento ficticio cifrado")
    c.showPage()
    c.save()
    return buf.getvalue()


def pdf_con_javascript() -> bytes:
    """PDF crudo con una acción JavaScript; no hace falta que sea impecable."""
    cuerpo = (b"%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R "
              b"/OpenAction << /S /JavaScript /JS (app.alert('monkey')) >> >>endobj\n"
              b"2 0 obj<< /Type /Pages /Kids [] /Count 0 >>endobj\n"
              b"trailer<< /Root 1 0 R >>\n%%EOF")
    return cuerpo


def png_color_no_soportado() -> bytes:
    """PNG con tipo de color 5 (no existe, como un CMYK que PNG no admite)."""
    def trozo(tipo: bytes, datos: bytes) -> bytes:
        return (struct.pack(">I", len(datos)) + tipo + datos
                + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", 10, 10, 8, 5, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + trozo(b"IHDR", ihdr) + trozo(b"IEND", b"")


def jpg_exif_girado() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (40, 20), "white")
    exif = Image.Exif()
    exif[274] = 6  # orientación: girar 90°
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def zip_llamado_jpg() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ficticio.txt", "esto es un ZIP, no una imagen")
    return buf.getvalue()


TEXTO_EMOJI = "Acta \U0001F4C4\U0001F469\u200D\U0001F4BB e\u0301 \u200b fin"
TEXTO_BIDI = "Factura 123 \u202e abc \u202c\u05e9\u05dc\u05d5\u05dd \u0645\u0631\u062d\u0628\u0627"


def texto_largo(n: int = 10_000) -> str:
    return ("palabra " * (n // 8 + 1))[:n]


def texto_control() -> str:
    return "inicio" + "".join(chr(i) for i in range(0x20)) + "fin"


# Extras escaneados (variantes típicas de escáner) para el corpus base.
CORPUS_ESCANEO = {
    "pdf_escaneado_limpio.pdf": dict(seed=11, giro=0, reverso=0, grano=12, fondo=1.0),
    "pdf_escaneado_torcido.pdf": dict(seed=12, giro=1.8, reverso=0.16),
    "pdf_escaneado_manchas.pdf": dict(seed=13, giro=0.6, manchas=5, reverso=0.12),
    "pdf_escaneado_doble_cara.pdf": dict(seed=14, giro=-0.7, reverso=0.32, sombra=True),
    "pdf_escaneado_fotocopia.pdf": dict(seed=15, giro=0.4, fondo=0.82, borroso=1.1,
                                        jpeg=45),
}


def corpus() -> dict[str, bytes]:
    valido = pdf(2)
    datos: dict[str, bytes] = {
        "pdf_0_bytes.pdf": b"",
        "pdf_truncado.pdf": valido[: len(valido) // 2],
        "pdf_cifrado.pdf": pdf_cifrado(),
        "pdf_con_javascript.pdf": pdf_con_javascript(),
        "pdf_100_paginas.pdf": pdf(100),
        "png_cmyk.png": png_color_no_soportado(),
        "jpg_exif_girado.jpg": jpg_exif_girado(),
        "jpg_que_es_zip.jpg": zip_llamado_jpg(),
        "svg_renombrado.pdf": b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>',
        "texto_10000.txt": texto_largo().encode(),
        "texto_control.txt": texto_control().encode("utf-8"),
        "texto_bidi.txt": TEXTO_BIDI.encode(),
        "texto_emoji.txt": TEXTO_EMOJI.encode(),
    }
    for nombre, opciones in CORPUS_ESCANEO.items():
        opciones = dict(opciones)
        datos[nombre] = documento(seed=opciones.pop("seed"), **opciones)
    return datos


def texto_documento(paginas: int = 1,
                    titulo: str = "Solicitud de justicia gratuita (ficticia)") -> str:
    """Texto que el OCR real debería transcribir de un escaneo hecho con `documento()`."""
    return transcripcion.texto_de_pdf(_documento_vector(paginas, titulo))


def textos_corpus() -> dict[str, str]:
    """Texto que el OCR real debería transcribir de cada escaneo del corpus base."""
    base = texto_documento(1)
    return {**{nombre: base for nombre in CORPUS_ESCANEO},
            "pdf_100_paginas.pdf": texto_documento(100)}


# Qué se espera de la app con cada fichero: `acepta` (202), `rechaza` (4xx sin 5xx) o
# `cualquiera` (un 415 o un 202 valen; lo que no vale es un 5xx).
ESPERADO = {
    "pdf_0_bytes.pdf": "rechaza",
    "pdf_truncado.pdf": "cualquiera",
    "pdf_cifrado.pdf": "rechaza",
    "pdf_con_javascript.pdf": "cualquiera",
    "pdf_100_paginas.pdf": "acepta",
    "pdf_escaneado_limpio.pdf": "acepta",
    "pdf_escaneado_torcido.pdf": "acepta",
    "pdf_escaneado_manchas.pdf": "acepta",
    "pdf_escaneado_doble_cara.pdf": "acepta",
    "pdf_escaneado_fotocopia.pdf": "acepta",
    "png_cmyk.png": "cualquiera",
    "jpg_exif_girado.jpg": "acepta",
    "jpg_que_es_zip.jpg": "rechaza",
    "svg_renombrado.pdf": "rechaza",
    "texto_10000.txt": "rechaza",
    "texto_control.txt": "rechaza",
    "texto_bidi.txt": "rechaza",
    "texto_emoji.txt": "rechaza",
}


def enorme(mb: int = 500) -> bytes:
    """PDF válido rellenado con ceros hasta `mb`; el plan lo pide para probar el límite."""
    datos = pdf(1)
    return datos + b"\0" * (mb * 1024 * 1024 - len(datos))


def _check() -> None:
    c = corpus()
    assert c["pdf_0_bytes.pdf"] == b""
    assert c["pdf_truncado.pdf"].startswith(b"%PDF")
    assert c["pdf_cifrado.pdf"].startswith(b"%PDF")
    assert c["pdf_100_paginas.pdf"].startswith(b"%PDF")
    # Escaneados: solo imagen (sin texto extraíble) y con bytes distintos entre sí.
    assert b"/Image" in c["pdf_escaneado_limpio.pdf"]
    doc = pdfium.PdfDocument(io.BytesIO(c["pdf_escaneado_limpio.pdf"]))
    assert not "".join(doc[i].get_textpage().get_text_range()
                       for i in range(len(doc))).strip()
    assert c["pdf_escaneado_limpio.pdf"] != c["pdf_escaneado_torcido.pdf"]
    textos = textos_corpus()
    assert set(textos) == {"pdf_100_paginas.pdf", *CORPUS_ESCANEO}
    assert "justicia gratuita" in textos["pdf_escaneado_limpio.pdf"].lower()
    assert "Cláusula ficticia" in textos["pdf_100_paginas.pdf"]
    assert c["pdf_escaneado_manchas.pdf"] != c["pdf_escaneado_doble_cara.pdf"]
    assert c["png_cmyk.png"][:8] == b"\x89PNG\r\n\x1a\n"
    assert c["jpg_exif_girado.jpg"][:2] == b"\xff\xd8"
    assert c["jpg_que_es_zip.jpg"][:4] == b"PK\x03\x04"
    assert c["svg_renombrado.pdf"].startswith(b"<svg")
    assert len(texto_largo(10_000)) == 10_000
    assert pdf_linea_larga().startswith(b"%PDF")
    assert pdf_marca("a") != pdf_marca("b")
    assert "\u202e" in TEXTO_BIDI and "\x00" in texto_control()
    assert len(enorme(1)) == 1024 * 1024
    print(f"ok: {len(c)} ficheros del corpus (escaneados imagen-solo) y textos extremos")


def main(argv: list[str]) -> int:
    if "--check" in argv:
        _check()
        return 0
    salida = Path(tempfile.gettempdir()) / "monkey-corpus"
    if "--salida" in argv:
        salida = Path(argv[argv.index("--salida") + 1])
    salida.mkdir(parents=True, exist_ok=True)
    for nombre, datos in corpus().items():
        (salida / nombre).write_bytes(datos)
    if "--enorme" in argv:
        (salida / "pdf_500_mb.pdf").write_bytes(enorme())
    print(f"{len(list(salida.iterdir()))} ficheros en {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
