"""Corpus de tortura: PDFs e imágenes al límite, todos ficticios, con manifiesto.

Cada fichero declara qué se espera de la app: `acepta` (202), `rechaza` (4xx sin 5xx) o
`cualquiera` (solo importa que no reviente). El runner compara la respuesta real con lo
esperado: un 5xx o una caída son graves; un desacuerdo con lo esperado, medio.

    python scripts/monkey/tortura.py --check        # autocomprobación, no escribe nada
    python scripts/monkey/tortura.py                # carpeta temporal del sistema
    python scripts/monkey/tortura.py --salida D:\\tortura

Los escaneos se generan dibujando, rasterizando con PDFium y degradando con Pillow: nada
sale de la máquina ni se descarga de internet.
"""

import hashlib
import io
import json
import random
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageEnhance, ImageFilter
from generar import documento as documento_escaneado, pagina_libro, texto_documento
from reportlab.lib.colors import Color
from reportlab.lib.pagesizes import A0, A4, A6, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from transcripcion import texto_de_pdf

Entrada = tuple[str, str, str, bytes] | tuple[str, str, str, bytes, str]  # + texto esperado


def _pdf(texto: str = "Documento ficticio", paginas: int = 1, hoja=A4,
         apaisado: bool = False, giro: int = 0) -> bytes:
    """Página con el contenido y la hoja girados de verdad (giro 90/270 cambia el ancho)."""
    ancho, alto = landscape(hoja) if apaisado else hoja
    if giro in (90, 270):
        ancho, alto = alto, ancho
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(ancho, alto), pageCompression=1)
    for n in range(1, paginas + 1):
        c.saveState()
        if giro == 90:
            c.translate(ancho, 0)
            c.rotate(90)
        elif giro == 180:
            c.translate(ancho, alto)
            c.rotate(180)
        elif giro == 270:
            c.translate(0, alto)
            c.rotate(-90)
        pw, ph = (landscape(hoja) if apaisado else hoja)
        c.setFont("Helvetica", 11)
        c.drawString(40, ph - 60, f"{texto} - pagina {n}")
        c.setFont("Helvetica", 9)
        c.drawString(40, 44, f"Contenido girado {giro}° · Página {n} de {paginas}"
                     if giro else f"Página {n} de {paginas}")
        c.setLineWidth(0.8)
        c.rect(25, 25, pw - 50, ph - 50, stroke=1, fill=0)
        c.restoreState()
        c.showPage()
    c.save()
    return buf.getvalue()


def _crudo(objetos: dict[int, bytes], raiz: int = 1, xref: bool = True) -> bytes:
    """PDF a mano: permite xref roto, ciclos, /Length falso y demás estructuras hostiles."""
    out = io.BytesIO()
    offsets: dict[int, int] = {}
    out.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    for num in sorted(objetos):
        offsets[num] = out.tell()
        out.write(f"{num} 0 obj\n".encode() + objetos[num] + b"\nendobj\n")
    if xref:
        total = max(objetos) + 1
        inicio = out.tell()
        out.write(f"xref\n0 {total}\n0000000000 65535 f \n".encode())
        for num in range(1, total):
            out.write(f"{offsets.get(num, 0):010d} 00000 n \n".encode())
        out.write(f"trailer\n<< /Size {total} /Root {raiz} 0 R >>\n"
                  f"startxref\n{inicio}\n%%EOF\n".encode())
    else:
        out.write(f"trailer\n<< /Root {raiz} 0 R >>\n%%EOF\n".encode())
    return out.getvalue()


def _pagina(extra: bytes = b"", contenido: bytes = b"",
            mediabox: tuple[int, int] = (300, 300)) -> dict[int, bytes]:
    texto = contenido or b"BT /F1 12 Tf 40 40 Td (ficticio) Tj ET"
    return {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        3: b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 "
           + f"{mediabox[0]} {mediabox[1]}".encode()
           + b"] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R " + extra + b">>",
        4: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        5: b"<< /Length " + str(len(texto)).encode() + b" >>\nstream\n" + texto + b"\nendstream",
    }


def _raster(datos: bytes, dpi: int = 150) -> Image.Image:
    doc = pdfium.PdfDocument(io.BytesIO(datos))
    return doc[0].render(scale=dpi / 72).to_pil().convert("RGB")


def _pdf_de_imagen(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    ancho, alto = A4
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    iw, ih = img.size
    escala = min(ancho / iw, alto / ih)
    c.drawImage(ImageReader(img), (ancho - iw * escala) / 2, (alto - ih * escala) / 2,
                width=iw * escala, height=ih * escala)
    c.showPage()
    c.save()
    return buf.getvalue()


def _raster_a_pdf(datos: bytes, dpi: int = 150) -> bytes:
    """Vectorial de una página -> imagen -> PDF sin capa de texto, mismo tamaño de hoja."""
    img = _raster(datos, dpi=dpi)
    jpeg = io.BytesIO()
    img.save(jpeg, format="JPEG", quality=78)
    ancho, alto = (lado * 72 / dpi for lado in img.size)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pageCompression=1)
    c.setPageSize((ancho, alto))
    c.drawImage(ImageReader(io.BytesIO(jpeg.getvalue())), 0, 0, width=ancho, height=alto)
    c.showPage()
    c.save()
    return buf.getvalue()


def _imagen_sin_texto(entrada: Entrada) -> Entrada:
    """Rasteriza la entrada y conserva su texto esperado para el manifiesto."""
    ruta, esperado, nota, datos = entrada[:4]
    texto = entrada[4] if len(entrada) > 4 else texto_de_pdf(datos)
    return (ruta, esperado, nota, _raster_a_pdf(datos), texto)


def _escaneo(nombre: str = "Persona Ficticia", dinero: str = "1.234,56 EUR",
             girar: int = 0, doble_cara: bool = False) -> bytes:
    """Documento dibujado para escanear: solicitud con nómina, padrón y datos inventados."""
    ancho, alto = A4
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    if doble_cara:  # texto que se transparenta desde el reverso
        c.setFillColor(Color(0.55, 0.55, 0.55))
        c.setFont("Helvetica", 12)
        for y in range(80, int(alto), 26):
            c.drawString(40, y, "REVERSO: datos ficticios que no deben leerse")
    c.setFillColor(Color(1, 1, 1, alpha=0.82))
    c.rect(0, 0, ancho, alto, stroke=0, fill=1)
    c.setFillColor(Color(0, 0, 0))
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, alto - 70, "Solicitud de justicia gratuita (ficticia)")
    c.setFont("Helvetica", 11)
    lineas = [f"Nombre: {nombre}", "DNI: 00000000T", f"Ingresos anuales: {dinero}",
              "Unidad familiar: 3 miembros", "Domicilio: Calle Ficticia 1, 08001 Barcelona",
              "Procedimiento: ficticio", "Documentacion: nomina, IRPF y padron"]
    for i, linea in enumerate(lineas):
        c.drawString(50, alto - 110 - i * 22, linea)
    c.rect(50, 200, 200, 60, stroke=1, fill=0)
    c.drawString(55, 235, "Tabla ficticia")
    c.drawString(55, 215, "Concepto      Importe")
    c.drawString(155, 215, dinero)
    c.setFillColor(Color(0.2, 0.2, 0.2))
    c.setFont("Helvetica", 8)
    c.drawString(50, alto - 36, "JUZGADO DE PRIMERA INSTANCIA Nº 3 — FICTICIO")
    c.drawRightString(ancho - 50, alto - 36, "Procedimiento: ficticio")
    c.line(50, alto - 42, ancho - 50, alto - 42)
    c.drawString(50, 36, "Documento ficticio — no válido")
    c.drawRightString(ancho - 50, 36, "Página 1 de 1")
    c.line(50, 46, ancho - 50, 46)
    c.setFillColor(Color(0, 0, 0))
    if girar:
        c.saveState()
        c.translate(ancho / 2, 90)
        c.rotate(girar)
        c.setFont("Helvetica-Bold", 28)
        c.setFillColor(Color(0.6, 0.6, 0.6))
        c.drawCentredString(0, 0, "DOCUMENTO FICTICIO - NO VALIDO")
        c.restoreState()
    c.showPage()
    c.save()
    return buf.getvalue()


def _anotaciones(n: int) -> bytes:
    objetos = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        3: b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Contents 4 0 R /Annots [" +
           b" ".join(f"{i} 0 R".encode() for i in range(10, 10 + n)) + b"] >>",
        4: b"<< /Length 0 >>\nstream\n\nendstream",
    }
    for i in range(10, 10 + n):
        objetos[i] = b"<< /Type /Annot /Subtype /Text /Rect [0 0 1 1] >>"
    return _crudo(objetos)


def _formulario(n: int) -> bytes:
    objetos = {
        1: b"<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [" +
           b" ".join(f"{i} 0 R".encode() for i in range(10, 10 + n)) + b"] >> >>",
        2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        3: b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] >>",
    }
    for i in range(10, 10 + n):
        objetos[i] = (b"<< /FT /Tx /T (campo" + str(i).encode()
                      + b") /Rect [0 0 10 10] /DA (/Helv 8 Tf 0 g) >>")
    return _crudo(objetos)


def _familia_estructura() -> list[Entrada]:
    valido = _pdf(paginas=2)
    bomba = zlib.compress(b"\0" * 64 * 1024 * 1024, 9)
    objetos_bomba = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        3: b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] /Contents 4 0 R >>",
        4: (b"<< /Filter /FlateDecode /Length " + str(len(bomba)).encode()
            + b" >>\nstream\n" + bomba + b"\nendstream"),
    }
    anidado = b"[" * 500 + b"]" * 500
    return [
        ("estructura/pdf_1_byte.pdf", "rechaza", "sin cabecera", b"%"),
        ("estructura/pdf_truncado_25.pdf", "rechaza", "cortado al 25 %",
         valido[: len(valido) // 4]),
        ("estructura/pdf_truncado_50.pdf", "cualquiera", "cortado al 50 %",
         valido[: len(valido) // 2]),
        ("estructura/pdf_truncado_90.pdf", "cualquiera", "cortado al 90 %",
         valido[: int(len(valido) * 0.9)]),
        ("estructura/pdf_cabecera_desplazada.pdf", "cualquiera", "basura antes de %PDF",
         b"basura\n" * 100 + valido),
        ("estructura/pdf_doble_eof.pdf", "acepta", "%%EOF repetido",
         valido + b"\n%%EOF\n%%EOF\n"),
        ("estructura/pdf_xref_roto.pdf", "cualquiera", "xref con el nombre cambiado",
         valido.replace(b"xref", b"xrfe", 1)),
        ("estructura/pdf_sin_trailer.pdf", "cualquiera", "sin trailer",
         valido[: valido.rfind(b"trailer")]),
        ("estructura/pdf_length_mentiroso.pdf", "cualquiera", "/Length 4",
         valido.replace(b"/Length ", b"/Length 4", 1)),
        ("estructura/pdf_kids_ciclico.pdf", "rechaza", "árbol de páginas con ciclo",
         _crudo({1: b"<< /Type /Catalog /Pages 2 0 R >>",
                 2: b"<< /Type /Pages /Kids [2 0 R] /Count 1 >>"})),
        ("estructura/pdf_cero_paginas.pdf", "rechaza", "cero páginas",
         _crudo({1: b"<< /Type /Catalog /Pages 2 0 R >>",
                 2: b"<< /Type /Pages /Kids [] /Count 0 >>"})),
        ("estructura/pdf_objeto_duplicado.pdf", "cualquiera", "objeto 1 repetido",
         (b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
          b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n%%EOF\n")),
        ("estructura/pdf_anidamiento_500.pdf", "cualquiera", "500 arrays anidados",
         _crudo({1: b"<< /Type /Catalog /Pages 2 0 R >>",
                 2: b"<< /Type /Pages /Kids [] /Count 0 /X " + anidado + b" >>"})),
        ("estructura/pdf_bomba_flate_64mb.pdf", "cualquiera", "64 MB de ceros comprimidos",
         _crudo(objetos_bomba)),
        ("estructura/pdf_5000_anotaciones.pdf", "cualquiera", "5.000 anotaciones",
         _anotaciones(5000)),
        ("estructura/pdf_formulario_1000_campos.pdf", "cualquiera",
         "1.000 campos de formulario", _formulario(1000)),
    ]


def _familia_activo() -> list[Entrada]:
    js = b"app.alert('monkey inerte')"
    objetos_uri = _pagina(extra=b"/Annots [6 0 R] ")
    objetos_uri[6] = (b"<< /Type /Annot /Subtype /Link /Rect [0 0 100 20] "
                      b"/A << /S /URI /URI (http://127.0.0.1:9/nada) >> >>")
    objetos_adjunto = _pagina()
    objetos_adjunto[6] = b"<< /Type /EmbeddedFile /Length 0 >>\nstream\n\nendstream"
    objetos_adjunto[7] = b"<< /Type /Filespec /F (ficticio.bin) /EF << /F 6 0 R >> >>"
    objetos_adjunto[3] = objetos_adjunto[3][:-2] + b" /Names << /EmbeddedFiles << /Names " \
                                                   b"[(ficticio.bin) 7 0 R] >> >> >>"
    return [
        ("activo/pdf_javascript.pdf", "acepta", "/OpenAction con JavaScript inerte",
         _crudo(_pagina(extra=b"/OpenAction << /S /JavaScript /JS (" + js + b") >> "))),
        ("activo/pdf_js_adicional.pdf", "acepta", "/AA con JavaScript inerte",
         _crudo(_pagina(extra=b"/AA << /O << /S /JavaScript /JS (" + js + b") >> >> "))),
        ("activo/pdf_launch.pdf", "acepta", "/Launch a un ejecutable inexistente",
         _crudo(_pagina(extra=b"/OpenAction << /S /Launch /F (calc.exe) >> "))),
        ("activo/pdf_uri.pdf", "acepta", "/URI a un destino que no debe visitarse",
         _crudo(objetos_uri)),
        ("activo/pdf_adjunto.pdf", "acepta", "fichero embebido vacío",
         _crudo(objetos_adjunto)),
        ("activo/pdf_xfa.pdf", "acepta", "formulario XFA inerte",
         _crudo({1: b"<< /Type /Catalog /Pages 2 0 R /AcroForm << /XFA (ficticio) >> >>",
                 2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
                 3: b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 300] >>"})),
    ]


def _familia_polyglot() -> list[Entrada]:
    valido = _pdf()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ficticio.txt", "esto no es un PDF")
    zip_pegado = buf.getvalue()
    return [
        ("polyglot/pdf_con_zip.pdf", "cualquiera", "PDF con un ZIP pegado detrás",
         valido + zip_pegado),
        ("polyglot/pdf_con_html.pdf", "cualquiera", "PDF con HTML detrás",
         valido + b"<html><script>alert('monkey')</script></html>"),
        ("polyglot/jpg_que_es_pdf.jpg", "cualquiera", "extensión .jpg, contenido PDF", valido),
        ("polyglot/zip_que_es_jpg.jpg", "rechaza", "extensión .jpg, contenido ZIP", zip_pegado),
        ("polyglot/svg_que_es_pdf.pdf", "rechaza", "extensión .pdf, contenido SVG",
         b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>'),
        ("polyglot/gif_que_es_png.png", "rechaza", "extensión .png, contenido GIF",
         b"GIF89a" + b"\0" * 40),
        ("polyglot/base64_que_es_pdf.pdf", "rechaza", "base64 de un PDF en un .pdf",
         b"JVBERi0xLjQKJcTl8uXrCjEgMCBvYmoK"),
        ("polyglot/docx_que_es_pdf.pdf", "rechaza", "DOCX renombrado",
         b"PK\x03\x04" + b"\0" * 60),
    ]


def _lineas_ajustadas(texto: str, fuente: str, tam: float, ancho: float) -> list[str]:
    """Parte un texto en líneas que quepan en `ancho` con la fuente y tamaño dados."""
    lineas: list[str] = []
    for parrafo in str(texto).split("\n"):
        actual = ""
        for palabra in parrafo.split():
            prueba = f"{actual} {palabra}".strip()
            if not actual or stringWidth(prueba, fuente, tam) <= ancho:
                actual = prueba
            else:
                lineas.append(actual)
                actual = palabra
        lineas.append(actual)
    return lineas


def _familia_tipografia() -> list[Entrada]:
    salida: list[Entrada] = []
    for fuente in ("Helvetica", "Times-Roman", "Courier", "Helvetica-Bold"):
        for tam in (2, 6, 12, 72):
            buf = io.BytesIO()
            c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
            texto = f"{fuente} {tam}pt - Documento ficticio"
            lineas = _lineas_ajustadas(texto, fuente, tam, A4[0] - 60)
            c.setFont(fuente, tam)
            alto_total = len(lineas) * tam * 1.25
            y = A4[1] / 2 + alto_total / 2 - tam
            for linea in lineas:
                c.drawCentredString(A4[0] / 2, y, linea)
                y -= tam * 1.25
            c.setFont("Helvetica", 8)
            c.drawString(30, 30, f"{fuente} a {tam} pt")
            c.showPage()
            c.save()
            salida.append((f"tipografia/{fuente.lower().replace('-', '_')}_{tam}pt.pdf",
                           "acepta", f"{fuente} a {tam} pt", buf.getvalue()))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    y = 790.0
    for fuente in ("Helvetica", "Times-Roman", "Courier"):
        for tam in (4, 9, 28):
            texto = f"{fuente} {tam}pt - Documento ficticio"
            lineas = _lineas_ajustadas(texto, fuente, tam, A4[0] - 60)
            c.setFont(fuente, tam)
            for linea in lineas:
                c.drawString(30, y, linea)
                y -= tam * 1.22
            y -= max(12.0, tam * 0.55)
    c.showPage()
    c.save()
    salida.append(("tipografia/mezcla_9_estilos.pdf", "acepta",
                   "9 familias y tamaños mezclados, apilados sin solaparse", buf.getvalue()))
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    c.setFont("Helvetica", 10)
    c.drawString(10, 800, "A" * 4000)
    c.showPage()
    c.save()
    salida.append(("tipografia/linea_de_4000_caracteres.pdf", "acepta",
                   "una sola línea con 4.000 caracteres", buf.getvalue()))
    return [_imagen_sin_texto(e) for e in salida]


def _tabla(c, filas: int, columnas: int) -> None:
    ancho, x = 500.0, 20.0
    ancho_col = ancho / columnas
    max_texto = f"c{filas - 1}-{columnas - 1}"
    tam = min(6.0, max(2.2, ancho_col * 0.85
                       / max(0.01, stringWidth(max_texto, "Helvetica", 1))))
    c.setFont("Helvetica", tam)
    for f in range(filas):
        y = 800.0 - f * 8
        for col in range(columnas):
            c.drawString(x + col * ancho_col, y, f"c{f}-{col}")
        c.line(x, y - 2, x + ancho, y - 2)


def _pdf_con_tabla(filas: int, columnas: int) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    _tabla(c, filas, columnas)
    c.showPage()
    c.save()
    return buf.getvalue()


def _tabla_dibujada(c, filas: list[list[str]], anchos: list[float], *, x: float = 30.0,
                    y: float = 790.0, alto_fila: float | list[float] = 20.0,
                    tam: float = 8.0, relleno: float | list[float] = 4.0,
                    bordes: bool = True) -> float:
    """Tabla con anchos, alturas y relleno variables; `bordes` dibuja toda la cuadrícula."""
    xs = [x]
    for ancho in anchos:
        xs.append(xs[-1] + ancho)
    yy = y
    for i, fila in enumerate(filas):
        alto = alto_fila[i] if isinstance(alto_fila, (list, tuple)) else alto_fila
        pad = relleno[i] if isinstance(relleno, (list, tuple)) else relleno
        fuente = "Helvetica-Bold" if i == 0 else "Helvetica"
        c.setFont(fuente, tam)
        for j in range(len(anchos)):
            texto = str(fila[j]) if j < len(fila) else ""
            lineas = _lineas_ajustadas(texto, fuente, tam, anchos[j] - 2 * pad)
            ty = yy - pad - tam
            for linea in lineas:
                if ty < yy - alto + 1:
                    break
                c.drawString(xs[j] + pad, ty, linea)
                ty -= tam * 1.18
            if bordes:
                c.rect(xs[j], yy - alto, anchos[j], alto, stroke=1, fill=0)
        if not bordes:
            c.line(x, yy - alto, x + sum(anchos), yy - alto)
        yy -= alto
    return yy


def _pdf_tabla_bordes_completos() -> bytes:
    filas = [
        ["Concepto", "Importe", "Fecha", "Estado", "Observaciones"],
        ["Nómina mensual", "1.050,00", "30/11/2026", "Aportada", "Documento ficticio"],
        ["Alquiler vivienda", "650,00", "01/12/2026", "Aportado", "Contrato ficticio"],
        ["Suministros", "95,40", "05/12/2026", "Aportado", "Factura ficticia"],
        ["Otros ingresos", "184,56", "15/12/2026", "Aportado", "Justificante ficticio"],
        ["Gastos médicos", "45,00", "22/11/2026", "Pendiente", "Receta ficticia"],
        ["Préstamo familiar", "120,00", "10/10/2026", "Aportado", "Acuerdo ficticio"],
        ["Total", "2.144,96", "17/12/2026", "Ficticio", "Sin validez"],
    ]
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    _tabla_dibujada(c, filas, [110, 70, 70, 65, 185], x=45, y=780, alto_fila=28,
                    tam=8.0, relleno=4.0, bordes=True)
    c.showPage()
    c.save()
    return buf.getvalue()


def _pdf_tabla_columnas_desiguales() -> bytes:
    filas = [
        ["Nº", "Descripción (ficticia)", "Fecha", "Importe", "Observaciones"],
        ["1", "Solicitud inicial de prueba con texto largo que ocupa varias líneas",
         "01/12/2026", "1.234,56", "Documento ficticio de ejemplo"],
        ["2", "Nómina mensual", "30/11/2026", "1.050,00", "Ficticia"],
        ["3", "Justificante de alquiler de la vivienda habitual", "01/12/2026",
         "650,00", "Contrato ficticio"],
        ["4", "Factura de suministros", "05/12/2026", "95,40", "Ficticia"],
        ["5", "Certificado de empadronamiento", "17/12/2026", "0,00",
         "Solo a título de prueba"],
        ["6", "Total de la tabla", "17/12/2026", "2.144,96", "Sin validez"],
    ]
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    _tabla_dibujada(c, filas, [28, 180, 70, 60, 162], x=45, y=780, alto_fila=34,
                    tam=8.2, relleno=4.0, bordes=True)
    c.showPage()
    c.save()
    return buf.getvalue()


def _pdf_tabla_filas_irregulares() -> bytes:
    filas = [
        ["Concepto", "Detalle ficticio", "Importe", "Notas"],
        ["A", "Fila baja", "10,00", "Una línea"],
        ["B", "Fila con bastante relleno interior y texto que salta de línea",
         "20,00", "Párrafo ficticio de prueba para ver los márgenes"],
        ["C", "Fila normal", "30,00", "Cambio de altura y de relleno"],
        ["D", "Fila muy alta con texto largo\nque también tiene un salto de línea",
         "40,00", "Relleno interior grande y borde completo"],
        ["E", "Fila estrecha", "50,00", "Poco relleno"],
        ["F", "Fila media con texto que ocupa algo más de una línea en su celda",
         "60,00", "Separa visualmente las filas"],
    ]
    alturas = [26, 22, 46, 28, 64, 20, 44]
    rellenos = [6, 3, 8, 5, 14, 2, 7]
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    _tabla_dibujada(c, filas, [80, 160, 60, 200], x=45, y=780,
                    alto_fila=alturas, tam=8.2, relleno=rellenos, bordes=True)
    c.showPage()
    c.save()
    return buf.getvalue()


def _texto_en(x: float, y: float, texto: str = "Texto ficticio pegado al borde " * 20,
              x2: float | None = None) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    c.setFont("Helvetica", 9)
    if x2 is not None:
        c.setFont("Helvetica", 8)
        for i, linea in enumerate(_lineas_ajustadas(texto, "Helvetica", 8, x2 - x - 12)):
            c.drawString(x, y - i * 10, linea)
        c.setFont("Helvetica", 8)
        for i, linea in enumerate(_lineas_ajustadas(
                "Segunda columna ficticia con texto que no se sale del margen " * 6,
                "Helvetica", 8, A4[0] - x2 - 40)):
            c.drawString(x2, y - i * 10, linea)
    else:
        c.drawString(x, y, texto)
    c.showPage()
    c.save()
    return buf.getvalue()


def _pdf_dos_columnas() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    margen, hueco = 42.0, 38.0
    ancho_col = (A4[0] - 2 * margen - hueco) / 2
    texto = ("La presente comunicación ficticia se dirige a la persona interesada para "
             "comunicarle que el expediente de prueba consta de varios trámites y "
             "documentos inventados. Este párrafo se repite únicamente para llenar dos "
             "columnas de texto con un ancho real y comprobar que las líneas se ajustan "
             "sin salirse del margen ni colapsar al final. ") * 13
    lineas = _lineas_ajustadas(texto, "Helvetica", 10, ancho_col)
    mitad = (len(lineas) + 1) // 2
    for x, trozo in ((margen, lineas[:mitad]),
                     (margen + ancho_col + hueco, lineas[mitad:])):
        y = A4[1] - 78
        for linea in trozo:
            if y < 50:
                break
            c.setFont("Helvetica", 10)
            c.drawString(x, y, linea)
            y -= 13.2
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(A4[0] / 2, A4[1] - 50, "Documento ficticio a dos columnas")
    c.setFont("Helvetica", 8)
    c.drawString(margen, 30, "Documento ficticio — no válido")
    c.drawRightString(A4[0] - margen, 30, "Página 1 de 1")
    c.showPage()
    c.save()
    return buf.getvalue()


def _pdf_tabla_torcida_texto_recto(angulo: float = 8.0) -> bytes:
    """Tabla girada `angulo` grados (bordes y posiciones), pero con el texto recto."""
    import math
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    filas = [["Concepto", "Importe", "Fecha"],
             ["Nómina", "1.050,00", "30/11/2026"],
             ["Alquiler", "650,00", "01/12/2026"],
             ["Suministros", "95,40", "05/12/2026"],
             ["Total", "1.795,40", "17/12/2026"]]
    x0, y0, ancho, alto = 95.0, 430.0, 400.0, 170.0
    cx, cy = x0 + ancho / 2, y0 + alto / 2
    rad = math.radians(angulo)

    def rot(x: float, y: float) -> tuple[float, float]:
        dx, dy = x - cx, y - cy
        return (cx + dx * math.cos(rad) - dy * math.sin(rad),
                cy + dx * math.sin(rad) + dy * math.cos(rad))

    nf, nc = len(filas), len(filas[0])
    c.setLineWidth(0.8)
    for i in range(nf + 1):
        y = y0 + i * alto / nf
        c.line(*rot(x0, y), *rot(x0 + ancho, y))
    for j in range(nc + 1):
        x = x0 + j * ancho / nc
        c.line(*rot(x, y0), *rot(x, y0 + alto))
    for i, fila in enumerate(filas):
        c.setFont("Helvetica-Bold" if i == 0 else "Helvetica", 9)
        for j, texto in enumerate(fila):
            xc = x0 + (j + 0.5) * ancho / nc
            yc = y0 + (nf - i - 0.5) * alto / nf
            px, py = rot(xc, yc)
            c.drawCentredString(px, py - 3, texto)
    c.setFont("Helvetica", 9)
    c.drawCentredString(A4[0] / 2, 700, f"Tabla girada {angulo:g}° con el texto recto (ficticia)")
    c.showPage()
    c.save()
    return buf.getvalue()


def _familia_maqueta() -> list[Entrada]:
    entradas: list[Entrada] = [
        ("maqueta/tabla_2x2.pdf", "acepta", "tabla 2x2", _pdf_con_tabla(2, 2)),
        ("maqueta/tabla_50x10.pdf", "acepta", "tabla 50x10", _pdf_con_tabla(50, 10)),
        ("maqueta/tabla_1000_filas.pdf", "acepta", "tabla de 1.000 filas",
         _pdf_con_tabla(1000, 6)),
        ("maqueta/tabla_50_columnas.pdf", "acepta",
         "50 columnas con letra ajustada al ancho de columna", _pdf_con_tabla(10, 50)),
        ("maqueta/tabla_bordes_completos.pdf", "acepta",
         "tabla con todos los bordes de celda", _pdf_tabla_bordes_completos()),
        ("maqueta/tabla_columnas_desiguales.pdf", "acepta",
         "columnas de distintos anchos y textos largos", _pdf_tabla_columnas_desiguales()),
        ("maqueta/tabla_filas_irregulares.pdf", "acepta",
         "filas de alturas y relleno desiguales", _pdf_tabla_filas_irregulares()),
        ("maqueta/margen_cero.pdf", "acepta", "texto pegado al borde", _texto_en(0, 0)),
        ("maqueta/pagina_horizontal.pdf", "acepta", "A4 apaisado",
         _pdf("Documento ficticio", apaisado=True)),
        ("maqueta/pagina_girada_90.pdf", "acepta",
         "contenido girado 90° con hoja apaisada", _pdf(giro=90)),
        ("maqueta/pagina_girada_180.pdf", "acepta",
         "contenido girado 180°", _pdf(giro=180)),
        ("maqueta/pagina_girada_270.pdf", "acepta",
         "contenido girado 270° con hoja apaisada", _pdf(giro=270)),
        ("maqueta/pagina_a6.pdf", "acepta", "A6", _pdf(hoja=A6)),
        ("maqueta/pagina_a0.pdf", "acepta", "A0", _pdf(hoja=A0)),
        ("maqueta/mediabox_10x10.pdf", "cualquiera", "MediaBox de 10x10 pt",
         _crudo(_pagina(mediabox=(10, 10)))),
        ("maqueta/tabla_solo_espacios.pdf", "acepta", "columnas alineadas con espacios",
         _texto_en(40, 700, "Concepto       Importe       Fecha\nNomina         1.234,56   01/01/2026")),
        ("maqueta/dos_columnas.pdf", "acepta", "texto a dos columnas con ajuste de línea",
         _pdf_dos_columnas()),
    ]
    # mediabox_10x10 es un PDF crudo a mano que prueba un MediaBox diminuto: se deja tal cual.
    return [e if e[0] == "maqueta/mediabox_10x10.pdf" else _imagen_sin_texto(e)
            for e in entradas]


def _familia_texto_seleccionable() -> list[Entrada]:
    return [
        ("texto-seleccionable/una_pagina.pdf", "acepta",
         "PDF vectorial de una página con texto seleccionable",
         _pdf("Documento ficticio", paginas=1)),
        ("texto-seleccionable/tres_paginas.pdf", "acepta",
         "PDF vectorial de tres páginas con texto seleccionable",
         _pdf("Documento ficticio", paginas=3)),
        ("texto-seleccionable/tabla.pdf", "acepta",
         "tabla vectorial con texto seleccionable", _pdf_tabla_bordes_completos()),
        ("texto-seleccionable/dos_columnas.pdf", "acepta",
         "dos columnas vectoriales con texto seleccionable", _pdf_dos_columnas()),
    ]


def _familia_escaneo() -> list[Entrada]:
    # Los escaneos no tienen capa de texto: el esperado sale del vectorial antes de rasterizar.
    base = _raster(_escaneo(), dpi=150)
    rnd = random.Random(14)
    texto_base = texto_de_pdf(_escaneo())
    texto_doc = texto_documento(1)
    texto_dos_columnas = texto_de_pdf(_pdf_dos_columnas())
    salida: list[Entrada] = [
        ("escaneo/limpio_150.pdf", "acepta", "escaneo limpio a 150 dpi",
         _pdf_de_imagen(base), texto_base),
    ]
    for dpi in (72, 300):
        salida.append((f"escaneo/limpio_{dpi}.pdf", "acepta", f"escaneo limpio a {dpi} dpi",
                       _pdf_de_imagen(_raster(_escaneo(), dpi=dpi)), texto_base))
    for radio in (1, 3, 6):
        salida.append((f"escaneo/borroso_{radio}px.pdf", "acepta",
                       f"desenfoque gaussiano de {radio} px",
                       _pdf_de_imagen(base.filter(ImageFilter.GaussianBlur(radio))),
                       texto_base))
    for angulo in (5, 15):
        salida.append((f"escaneo/girado_{angulo}grados.pdf", "acepta", f"girado {angulo} grados",
                       _pdf_de_imagen(base.rotate(angulo, expand=True, fillcolor="white")),
                       texto_base))
    salida += [
        ("escaneo/perspectiva.pdf", "acepta", "perspectiva de escaneo móvil",
         _pdf_de_imagen(base.transform(base.size, Image.Transform.QUAD,
                                       data=(0, 0, 30, 9, base.width + 20, 0,
                                             base.width, base.height - 12),
                                       resample=Image.Resampling.BICUBIC, fillcolor="white")),
         texto_base),
        ("escaneo/ruido_sal_y_pimienta.pdf", "acepta", "8.000 píxeles de ruido",
         _pdf_de_imagen(_con_ruido(base, rnd)), texto_base),
        ("escaneo/contraste_bajo.pdf", "acepta", "contraste al 30 %",
         _pdf_de_imagen(ImageEnhance.Contrast(base).enhance(0.3)), texto_base),
        ("escaneo/muy_oscuro.pdf", "acepta", "exposición al 35 %",
         _pdf_de_imagen(ImageEnhance.Brightness(base).enhance(0.35)), texto_base),
        ("escaneo/fondo_gris.pdf", "acepta", "fondo gris, sin blanco",
         _pdf_de_imagen(ImageEnhance.Brightness(base).enhance(0.75)), texto_base),
        ("escaneo/jpeg_calidad_10.pdf", "acepta", "JPEG al 10 %",
         _pdf_de_imagen(_jpeg(base, 10)), texto_base),
        ("escaneo/texto_transparentado.pdf", "acepta",
         "texto del reverso visible a través del papel",
         _pdf_de_imagen(_raster(_escaneo(doble_cara=True))), texto_base),
        ("escaneo/marca_de_agua.pdf", "acepta", "marca de agua y sello",
         _pdf_de_imagen(_raster(_escaneo(girar=35))),
         texto_de_pdf(_escaneo(girar=35))),
        ("escaneo/dos_columnas_escaneado.pdf", "acepta",
         "dos columnas escaneadas con líneas ajustadas",
         _pdf_de_imagen(_raster(_pdf_dos_columnas())), texto_dos_columnas),
        ("escaneo/nombre_con_espacios.pdf", "acepta", "nombre compuesto y partículas",
         _pdf_de_imagen(_raster(_escaneo(nombre="Maria de la O Garcia Lopez"))),
         texto_de_pdf(_escaneo(nombre="Maria de la O Garcia Lopez"))),
        ("escaneo/importe_con_euro.pdf", "acepta", "importes con punto y coma",
         _pdf_de_imagen(_raster(_escaneo(dinero="12.000,50 EUR"))),
         texto_de_pdf(_escaneo(dinero="12.000,50 EUR"))),
        ("escaneo/dpi_72_minimo.pdf", "acepta", "72 dpi, ilegible por diseño",
         _pdf_de_imagen(base.resize((base.width // 2, base.height // 2))), texto_base),
        ("escaneo/encabezado_pie_3_paginas.pdf", "acepta",
         "3 páginas A4 con encabezado, pie y número de página",
         documento_escaneado(paginas=3, seed=31),
         texto_documento(3)),
        ("escaneo/manchas_humedad.pdf", "acepta", "manchas de humedad y leve giro",
         documento_escaneado(seed=32, giro=0.5, manchas=6), texto_doc),
        ("escaneo/sombra_lomo.pdf", "acepta", "sombra del lomo del escáner",
         documento_escaneado(seed=33, giro=-0.8, sombra=True), texto_doc),
        ("escaneo/reverso_muy_visible.pdf", "acepta", "reverso transparentado al 35 %",
         documento_escaneado(seed=34, giro=0.3, reverso=0.35), texto_doc),
        ("escaneo/fotocopia_tenue.pdf", "acepta", "fotocopia tenue, desenfocada y con JPEG 40",
         documento_escaneado(seed=35, fondo=0.8, borroso=1.2, jpeg=40), texto_doc),
        ("escaneo/torcido_2_grados.pdf", "acepta", "página girada 2 grados",
         documento_escaneado(seed=36, giro=2.0), texto_doc),
        ("escaneo/libro_pagina_izquierda.pdf", "acepta",
         "efecto libro: página izquierda con perspectiva y sombra en el lomo derecho",
         pagina_libro("izquierda"),
         texto_documento(1, "Libro ficticio — página izquierda")),
        ("escaneo/libro_pagina_derecha.pdf", "acepta",
         "efecto libro: página derecha con perspectiva y sombra en el lomo izquierdo",
         pagina_libro("derecha"),
         texto_documento(1, "Libro ficticio — página derecha")),
        ("escaneo/tabla_torcida_5grados.pdf", "acepta",
         "escaneo torcido 5° con tabla: tabla y texto girados con la página",
         documento_escaneado(seed=41, giro=5.0, manchas=2), texto_doc),
        ("escaneo/tabla_torcida_texto_recto.pdf", "acepta",
         "tabla girada 8° (bordes y posiciones) con el texto recto",
         _pdf_de_imagen(_raster(_pdf_tabla_torcida_texto_recto(8.0))),
         texto_de_pdf(_pdf_tabla_torcida_texto_recto(8.0))),
    ]
    return salida


def _con_ruido(img: Image.Image, rnd: random.Random) -> Image.Image:
    copia = img.copy()
    for _ in range(8000):
        x, y = rnd.randrange(copia.width), rnd.randrange(copia.height)
        copia.putpixel((x, y), rnd.choice([(0, 0, 0), (255, 255, 255)]))
    return copia


def _jpeg(img: Image.Image, calidad: int) -> Image.Image:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=calidad)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def _png(ancho: int, alto: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (ancho, alto), "white").save(buf, format="PNG")
    return buf.getvalue()


def _familia_imagen() -> list[Entrada]:
    cmyk = io.BytesIO()
    Image.new("CMYK", (200, 100), (0, 0, 0, 0)).save(cmyk, format="JPEG")
    alfa = io.BytesIO()
    Image.new("RGBA", (200, 100), (255, 255, 255, 0)).save(alfa, format="PNG")
    grande = io.BytesIO()
    Image.new("RGB", (4000, 4000), "white").save(grande, format="JPEG")
    return [
        ("imagen/jpeg_cmyk.jpg", "acepta", "JPEG CMYK sin perfil", cmyk.getvalue()),
        ("imagen/png_con_alfa.png", "acepta", "PNG transparente", alfa.getvalue()),
        ("imagen/png_1x1.png", "acepta", "imagen de 1 píxel", _png(1, 1)),
        ("imagen/png_10000x10.png", "acepta", "10000x10 px desproporcionado", _png(10000, 10)),
        ("imagen/jpeg_4000x4000.jpg", "acepta", "4.000x4.000 px", grande.getvalue()),
    ]


def todas() -> list[Entrada]:
    return (_familia_estructura() + _familia_activo() + _familia_polyglot()
            + _familia_tipografia() + _familia_maqueta()
            + _familia_texto_seleccionable() + _familia_escaneo()
            + _familia_imagen())


def generar(salida: Path) -> Path:
    entradas = todas()
    rutas = [e[0] for e in entradas]
    if len(rutas) != len(set(rutas)):
        raise SystemExit("nombres repetidos en el corpus de tortura")
    manifiesto = {}
    for entrada in entradas:
        ruta, esperado, nota, datos = entrada[:4]
        texto = entrada[4] if len(entrada) > 4 else texto_de_pdf(datos)
        destino = salida / ruta
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(datos)
        manifiesto[ruta] = {"esperado": esperado, "nota": nota, "bytes": len(datos),
                            "sha256": hashlib.sha256(datos).hexdigest()}
        if texto and esperado != "rechaza":
            manifiesto[ruta]["texto"] = texto
    fichero = salida / "manifiesto.json"
    fichero.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2), encoding="utf-8")
    total = sum(m["bytes"] for m in manifiesto.values()) / 1024 / 1024
    print(f"{len(manifiesto)} ficheros ({total:.1f} MB) y {fichero}")
    return fichero


def _check() -> None:
    assert _pdf().startswith(b"%PDF")
    crudo = _crudo(_pagina())
    assert crudo.startswith(b"%PDF") and b"startxref" in crudo
    assert _anotaciones(5).count(b"/Type /Annot") == 5
    assert _formulario(5).count(b"/FT /Tx") == 5
    img = _raster(_escaneo(), dpi=72)
    assert img.mode == "RGB" and img.size[0] > 100
    assert _pdf_de_imagen(img).startswith(b"%PDF")
    estructura, activo, polyglot = (_familia_estructura(), _familia_activo(),
                                   _familia_polyglot())
    assert (len(estructura), len(activo), len(polyglot)) == (16, 6, 8)
    tipografia = _familia_tipografia()
    assert len(tipografia) == 18
    assert all(e[1] == "acepta" and len(e) == 5 and e[4].strip() for e in tipografia)
    assert all(not texto_de_pdf(e[3]).strip() for e in tipografia)
    maqueta = _familia_maqueta()
    assert len(maqueta) == 17
    vectoriales = [e for e in maqueta if e[0] != "maqueta/mediabox_10x10.pdf"]
    assert len(vectoriales) == 16
    assert all(e[1] == "acepta" and len(e) == 5 and e[4].strip() for e in vectoriales)
    assert all(not texto_de_pdf(e[3]).strip() for e in vectoriales)
    mediabox = next(e for e in maqueta if e[0] == "maqueta/mediabox_10x10.pdf")
    assert mediabox[1] == "cualquiera" and texto_de_pdf(mediabox[3]).strip() == "ficticio"
    seleccionable = _familia_texto_seleccionable()
    assert len(seleccionable) == 4
    assert all(e[1] == "acepta" and texto_de_pdf(e[3]).strip() for e in seleccionable)
    assert "Documento ficticio" in texto_de_pdf(seleccionable[0][3])
    assert texto_de_pdf(seleccionable[1][3]).count("Documento ficticio") == 3
    assert "Concepto" in texto_de_pdf(seleccionable[2][3])
    assert "dos columnas" in texto_de_pdf(seleccionable[3][3]).lower()
    escaneos = _familia_escaneo()
    assert len(escaneos) == 30
    assert all(len(e) == 5 and e[4] for e in escaneos)  # todos con texto esperado
    assert "justicia gratuita" in escaneos[0][4].lower()
    assert len(_familia_imagen()) == 5
    rutas = [e[0] for e in todas()]
    assert len(rutas) == len(set(rutas)) == 104
    girada = pdfium.PdfDocument(io.BytesIO(_pdf(giro=90)))[0]
    assert girada.get_size()[0] > girada.get_size()[1]
    assert "Documento ficticio" in girada.get_textpage().get_text_range()
    assert _jpeg(img, 10).mode == "RGB"
    print("ok: estructura, escaneo, tipografía, maquetación, texto seleccionable e imagen")


def main(argv: list[str]) -> int:
    if "--check" in argv:
        _check()
        return 0
    salida = Path(argv[argv.index("--salida") + 1]) if "--salida" in argv else (
        Path(tempfile.gettempdir()) / "monkey-tortura")
    salida.mkdir(parents=True, exist_ok=True)
    generar(salida)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
