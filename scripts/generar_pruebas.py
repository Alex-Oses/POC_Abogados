"""Genera documentos de prueba variados en pruebas/ (todo ficticio, AGENTS.md: nunca datos reales).

Uso:  backend/.venv/Scripts/python scripts/generar_pruebas.py      (Linux: backend/.venv/bin/python)

DNI con letra válida pero inventados; IBAN con formato español de ejemplo.
Sin PyMuPDF (AGPL): se compone con ReportLab y se rasteriza con pypdfium2.
"""

import io
import random
from pathlib import Path

from PIL import Image, ImageFilter

SALIDA = Path(__file__).resolve().parents[1] / "pruebas"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]

DNI = "Documento Nacional de Identidad\nNombre: Laura Martín Soler\nDNI 87654321X\nNacimiento: 01/02/1985"
PADRON = ("Volante de empadronamiento\nPadrón municipal de Tarragona\n"
          "Domicilio: calle Ficticia 12, 43001 Tarragona\nConviven 3 personas en el domicilio")
IRPF = "Declaración IRPF modelo 100 ejercicio 2025\nBase imponible general 14.250,75\nCuota líquida 1.020,00"
BIENES = "Certificado de bienes\nRegistro de la propiedad de Tarragona\nSin titularidad catastral a su nombre"
JUZGADO = ("Juzgado de Primera Instancia 3 de Tarragona\nProcedimiento ordinario nº 456/2026\n"
           "Cédula de notificación a Laura Martín Soler, domiciliada en calle Ficticia 12, Tarragona")
CONTRATO = ("Contrato de arrendamiento de vivienda\nReunidos de una parte Pere Vidal Roca, DNI 11111111H,\n"
            "y de otra Laura Martín Soler, DNI 87654321X.\nLas partes acuerdan la cláusula primera:\n"
            "renta mensual de 650,00 euros, que se ingresará en la cuenta ES91 2100 0418 4502 0005 1332.\n"
            "Teléfono de contacto 600 123 456 · correo laura.ficticia@example.com")
CATALAN = ("SOL·LICITUD DE JUSTÍCIA GRATUÏTA\nNom: Jordi Ficticio Puig\nDNI 12345678Z\n"
           "Ingressos: 9.800 EUR\nDomicili a carrer Major 7, Reus")


def nomina(mes: str) -> str:
    return (f"Nómina {mes} 2026\nRecibo de salarios de Laura Martín Soler\n"
            "Total devengado 1.350,00\nLíquido a percibir 1.187,40")


def _pdf_bytes(paginas: list[str], color=(0.0, 0.0, 0.0)) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    lienzo = canvas.Canvas(buffer, pagesize=A4)
    alto = A4[1]
    for texto in paginas:
        lienzo.setFillColorRGB(*color)
        y = alto - 90
        for linea in texto.split("\n"):
            lienzo.drawString(72, y, linea)
            y -= 16
        lienzo.showPage()
    lienzo.save()
    return buffer.getvalue()


def pdf(nombre: str, paginas: list[str], color=(0.0, 0.0, 0.0)) -> None:
    (SALIDA / nombre).write_bytes(_pdf_bytes(paginas, color))


def _rasterizar(datos: bytes, dpi: int = 150) -> Image.Image:
    import pypdfium2 as pdfium

    doc = pdfium.PdfDocument(datos)
    try:
        return doc[0].render(scale=dpi / 72).to_pil().convert("L")
    finally:
        doc.close()


def imagen(texto: str, *, girar=0.0, ruido=0, desenfoque=0.0, gris=0) -> Image.Image:
    """Renderiza el texto y lo «escanea»: giro, ruido y desenfoque como un escáner barato."""
    img = _rasterizar(_pdf_bytes([texto], (gris / 255,) * 3))
    if ruido:
        rnd = random.Random(7)
        px = img.load()
        for _ in range(img.width * img.height * ruido // 100):
            x, y = rnd.randrange(img.width), rnd.randrange(img.height)
            px[x, y] = rnd.choice((0, 255))
    if desenfoque:
        img = img.filter(ImageFilter.GaussianBlur(desenfoque))
    return img.rotate(girar, expand=True, fillcolor=255) if girar else img


def pdf_escaneado(nombre: str, imagenes: list[Image.Image]) -> None:
    """PDF solo imagen, sin capa de texto (como un escáner real)."""
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    lienzo = canvas.Canvas(buffer)
    for img in imagenes:
        b = io.BytesIO()
        img.convert("RGB").save(b, "PNG")
        b.seek(0)
        ancho = img.width * 72 / 150
        alto = img.height * 72 / 150
        lienzo.setPageSize((ancho, alto))
        lienzo.drawImage(ImageReader(b), 0, 0, width=ancho, height=alto)
        lienzo.showPage()
    lienzo.save()
    (SALIDA / nombre).write_bytes(buffer.getvalue())


TABLA_NOMINA = [["Concepto", "Unidades", "Precio", "Devengos", "Deducciones"],
                ["Salario base", "30", "38,00", "1.140,00", ""], ["Plus convenio", "30", "5,00", "150,00", ""],
                ["Plus transporte", "1", "60,00", "60,00", ""], ["Contingencias comunes", "", "4,70 %", "", "63,45"],
                ["Desempleo", "", "1,55 %", "", "20,93"], ["IRPF", "", "5,79 %", "", "78,22"],
                ["Total", "", "", "1.350,00", "162,60"]]
TABLA_IRPF = [["Casilla", "Concepto", "Importe"], ["0003", "Rendimientos del trabajo", "16.200,00"],
              ["0013", "Gastos deducibles", "1.033,20"], ["0435", "Base imponible general", "14.250,75"],
              ["0545", "Cuota íntegra", "1.894,32"], ["0610", "Resultado de la declaración", "-312,45"]]


def pdf_tabla(nombre: str, titulo: str, filas: list[list[str]], rejilla=True, escaneo=False, ruido=False) -> None:
    """Tabla (decisión 0023): PDF digital o escaneado, con o sin líneas, torcido y con ruido."""
    import pypdfium2 as pdfium
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    estilo = getSampleStyleSheet()
    tabla = Table(filas, hAlign="LEFT")
    reglas = [("FONT", (0, 0), (-1, 0), "Helvetica-Bold"), ("ALIGN", (1, 1), (-1, -1), "RIGHT")]
    if rejilla:
        reglas.append(("GRID", (0, 0), (-1, -1), 0.8, colors.black))
    tabla.setStyle(TableStyle(reglas))
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4).build([
        Paragraph(titulo, estilo["Title"]), Paragraph("Trabajadora: Laura Martín Soler · DNI 87654321X", estilo["Normal"]),
        Spacer(1, 14), tabla, Spacer(1, 14), Paragraph("Líquido a percibir: 1.187,40 €", estilo["Normal"])])
    if not escaneo:
        (SALIDA / nombre).write_bytes(buffer.getvalue())
        return
    hoja = pdfium.PdfDocument(buffer.getvalue())[0].render(scale=200 / 72).to_pil().convert("L")
    if ruido:
        hoja = hoja.rotate(1.2, fillcolor=255).filter(ImageFilter.GaussianBlur(0.7))
        hoja = Image.blend(hoja, Image.effect_noise(hoja.size, 40).convert("L"), 0.12)
    hoja.convert("RGB").save(SALIDA / nombre, "PDF", resolution=200)


def _sello_y_firma() -> tuple[Image.Image, Image.Image]:
    """Sello redondo con texto y firma a mano alzada, inventados."""
    from PIL import ImageDraw

    sello = Image.new("RGB", (260, 260), "white")
    d = ImageDraw.Draw(sello)
    d.ellipse((10, 10, 250, 250), outline=(30, 60, 160), width=8)
    d.ellipse((45, 45, 215, 215), outline=(30, 60, 160), width=4)
    d.text((70, 120), "JUZGADO N.3", fill=(30, 60, 160))
    firma = Image.new("RGB", (360, 140), "white")
    d = ImageDraw.Draw(firma)
    rnd = random.Random(7)
    puntos = [(20 + i * 8, 70 + rnd.randint(-45, 45)) for i in range(42)]
    d.line(puntos, fill=(20, 20, 20), width=4, joint="curve")
    return sello, firma


def pdf_con_imagenes(nombre: str, escaneo: bool) -> None:
    """Notificación con sello y firma: rótulo «[Imagen]» al anonimizar, recorte al transcribir."""
    import pypdfium2 as pdfium
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    sello, firma = _sello_y_firma()
    buffer = io.BytesIO()
    lienzo = canvas.Canvas(buffer, pagesize=A4)
    alto = A4[1]
    for i, linea in enumerate(JUZGADO.splitlines()):
        lienzo.drawString(72, alto - 90 - i * 18, linea)
    lienzo.drawImage(ImageReader(sello), 72, alto - 330, 150, 150)
    lienzo.drawString(72, alto - 360, "Lo que se notifica a los efectos oportunos. Tarragona, 2 de diciembre de 2026.")
    lienzo.drawImage(ImageReader(firma), 72, alto - 470, 216, 84)
    lienzo.drawString(72, alto - 490, "Firmado: la letrada de la Administración de Justicia")
    lienzo.showPage()
    lienzo.save()
    if not escaneo:
        (SALIDA / nombre).write_bytes(buffer.getvalue())
        return
    hoja = pdfium.PdfDocument(buffer.getvalue())[0].render(scale=200 / 72).to_pil().convert("L")
    hoja = hoja.rotate(0.8, fillcolor=255).filter(ImageFilter.GaussianBlur(0.6))
    hoja = Image.blend(hoja, Image.effect_noise(hoja.size, 40).convert("L"), 0.1)
    hoja.convert("RGB").save(SALIDA / nombre, "PDF", resolution=200)


def pdf_dos_tablas(nombre: str) -> None:
    """Dos tablas en la misma página y una cabecera combinada («Importes» sobre dos columnas), escaneado."""
    import pypdfium2 as pdfium
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    estilo = getSampleStyleSheet()
    rejilla = [("GRID", (0, 0), (-1, -1), 0.8, colors.black), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold")]
    t1 = Table([["Concepto", "Importes", ""], ["", "Base", "Cuota"], ["Alquiler", "650,00", "136,50"],
                ["Suministros", "120,00", "25,20"], ["Total", "770,00", "161,70"]], hAlign="LEFT")
    t1.setStyle(TableStyle(rejilla + [("SPAN", (1, 0), (2, 0)), ("FONT", (0, 1), (-1, 1), "Helvetica-Bold")]))
    t2 = Table([["Casilla", "Concepto", "Importe"], ["0003", "Rendimientos del trabajo", "16.200,00"],
                ["0435", "Base imponible general", "14.250,75"]], hAlign="LEFT")
    t2.setStyle(TableStyle(rejilla))
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4).build([
        Paragraph("Resumen de gastos del expediente 456/2026", estilo["Title"]), t1, Spacer(1, 18),
        Paragraph("Datos fiscales de Laura Martín Soler", estilo["Normal"]), Spacer(1, 8), t2])
    hoja = pdfium.PdfDocument(buffer.getvalue())[0].render(scale=200 / 72).to_pil().convert("L")
    hoja = Image.blend(hoja.rotate(0.6, fillcolor=255), Image.effect_noise(hoja.size, 40).convert("L"), 0.08)
    hoja.convert("RGB").save(SALIDA / nombre, "PDF", resolution=200)


def main() -> None:
    SALIDA.mkdir(exist_ok=True)
    pdf("01_dni.pdf", [DNI])
    pdf("02_nomina_enero.pdf", [nomina("enero")])
    pdf("03_padron.pdf", [PADRON])
    pdf("04_irpf.pdf", [IRPF])
    pdf("05_notificacion_juzgado.pdf", [JUZGADO])
    pdf("06_contrato_datos_personales.pdf", [CONTRATO])
    pdf("07_solicitud_catalan.pdf", [CATALAN])
    # Justicia gratuita completa: todos los requeridos y 12 nóminas.
    pdf("08_expediente_jg_completo.pdf", [DNI, PADRON, IRPF, BIENES, JUZGADO] + [nomina(m) for m in MESES])
    # Incompleto: faltan bienes y 9 nóminas.
    pdf("09_expediente_jg_incompleto.pdf", [DNI, PADRON, IRPF, JUZGADO] + [nomina(m) for m in MESES[:3]])
    # Página casi blanca: el semáforo la marca ilegible.
    pdf("10_pagina_ilegible.pdf", [DNI, BIENES], color=(0.93, 0.93, 0.93))
    pdf("11_largo_20_paginas.pdf", [f"Página {i} del expediente 456/2026\n{CONTRATO}" for i in range(1, 21)])
    # Escaneos sin capa de texto: limpio, torcido con ruido y muy degradado.
    pdf_escaneado("12_escaneo_limpio.pdf", [imagen(JUZGADO)])
    pdf_escaneado("13_escaneo_torcido_ruido.pdf", [imagen(CONTRATO, girar=2.5, ruido=2)])
    pdf_escaneado("14_escaneo_degradado.pdf", [imagen(DNI, desenfoque=2.2, ruido=6, gris=150)])
    imagen(PADRON, girar=-1.5, ruido=1).save(SALIDA / "15_padron_foto.jpg", quality=70)
    imagen(DNI).save(SALIDA / "16_dni.png")
    (SALIDA / "17_no_es_pdf.pdf").write_bytes(b"esto no es un PDF")  # debe rechazarse (415)
    # Tablas (decisión 0023): digital -> pdfplumber; escaneos (también sin líneas) -> PaddleOCR-VL.
    pdf_tabla("18_tabla_nomina_digital.pdf", "Nómina enero 2026", TABLA_NOMINA)
    pdf_tabla("19_tabla_nomina_escaneo.pdf", "Nómina enero 2026", TABLA_NOMINA, escaneo=True)
    pdf_tabla("20_tabla_nomina_escaneo_ruido.pdf", "Nómina enero 2026", TABLA_NOMINA, escaneo=True, ruido=True)
    pdf_tabla("21_tabla_irpf_digital.pdf", "Declaración IRPF 2025", TABLA_IRPF)
    pdf_tabla("22_tabla_irpf_escaneo_ruido.pdf", "Declaración IRPF 2025", TABLA_IRPF, escaneo=True, ruido=True)
    pdf_tabla("23_tabla_irpf_sin_lineas_escaneo.pdf", "Declaración IRPF 2025", TABLA_IRPF, rejilla=False, escaneo=True)
    # Imágenes (sello y firma): digital -> pdfplumber; escaneo -> OpenCV sin texto ni rejillas.
    pdf_con_imagenes("24_imagenes_digital.pdf", escaneo=False)
    pdf_con_imagenes("25_imagenes_escaneo.pdf", escaneo=True)
    # Dos tablas en la misma página y una cabecera combinada.
    pdf_dos_tablas("26_dos_tablas_combinada_escaneo.pdf")
    print(f"{len(list(SALIDA.iterdir()))} ficheros en {SALIDA}")


if __name__ == "__main__":
    main()
