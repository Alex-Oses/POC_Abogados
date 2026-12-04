"""Imágenes en la página: detección y export (rótulo al anonimizar, recorte al transcribir)."""
from pathlib import Path

import pypdfium2 as pdfium

from app.services import export, imagenes, ocr
from tests.test_tablas import OCR as OCR_NOMINA

PRUEBAS = Path(__file__).resolve().parents[2] / "pruebas"
TEXTO = ("Juzgado de Primera Instancia 3 de Tarragona\nProcedimiento ordinario nº 456/2026\n"
         "Cédula de notificación a Laura Martín Soler, domiciliada en calle Ficticia 12, Tarragona\n"
         "Lo que se notifica a los efectos oportunos. Tarragona, 2 de diciembre de 2026.\n"
         "Firmado: la letrada de la Administración de Justicia")


def _pagina(nombre):
    pdf = (PRUEBAS / nombre).read_bytes()
    return pdf, ocr.una_pagina(pdf, "application/pdf", 1)


def _detrás_de(r):
    return [TEXTO[:i["offset"]].rsplit("\n", 1)[-1][-10:].strip() for i in r]


def test_pdf_digital_sello_y_firma_en_su_sitio():
    pdf, pag = _pagina("24_imagenes_digital.pdf")
    r = imagenes.detectar(pag["png"], TEXTO, pdf, 1)
    assert _detrás_de(r) == ["Tarragona", "e de 2026."]


def test_escaneo_detecta_firma_aunque_rapidocr_la_lea_como_texto():
    _, pag = _pagina("25_imagenes_escaneo.pdf")
    r = imagenes.detectar(pag["png"], TEXTO, None, 1, rapid=lambda: ocr._lineas(pag["png"]))
    assert _detrás_de(r) == ["Tarragona", "e de 2026."]


def test_tabla_escaneada_no_es_imagen():
    _, pag = _pagina("20_tabla_nomina_escaneo_ruido.pdf")
    # Con la transcripción real, todas las líneas de RapidOCR se reconocen como texto.
    assert imagenes.detectar(pag["png"], OCR_NOMINA, None, 1, rapid=lambda: ocr._lineas(pag["png"])) == []


def _texto_pdf(pdf):
    return "".join(p.get_textpage().get_text_range() for p in pdfium.PdfDocument(pdf))


def test_anonimizado_lleva_rotulo_y_transcrito_el_recorte():
    _, pag = _pagina("24_imagenes_digital.pdf")
    im = {"pagina": 1, "bbox": {"x": 150, "y": 380, "ancho": 312, "alto": 312}}
    anon = export.componer([["antes", {"imagen": im}, "después"]], True)
    assert "[Imagen]" in _texto_pdf(anon)
    trans = export.componer([["antes", {"imagen": im}, "después"]], False,
                            recorte=lambda n, b: imagenes.recorte(pag["png"], b))
    assert "[Imagen]" not in _texto_pdf(trans) and len(trans) > len(anon)  # lleva la imagen


def test_cajas_se_pueden_guardar_en_json():
    import json
    _, pag = _pagina("25_imagenes_escaneo.pdf")
    json.dumps(imagenes.detectar(pag["png"], TEXTO, None, 1, rapid=lambda: ocr._lineas(pag["png"])))


def test_tabla_con_texto_dentro_no_es_imagen():
    # Tres líneas de texto real dentro de la mancha: es una tabla, no una foto o firma.
    caja = lambda x, y: [[x, y], [x + 50, y], [x + 50, y + 10], [x, y + 10]]
    rapid = [(caja(110, 110 + 20 * k), "Importe", 0.9) for k in range(3)]
    assert imagenes._lineas_dentro(rapid, 100, 100, 200, 100) == 3
    assert imagenes._lineas_dentro(rapid, 400, 100, 200, 100) == 0
