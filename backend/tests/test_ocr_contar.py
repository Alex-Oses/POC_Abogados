"""La validación de la subida (`contar`) rechaza lo que el OCR no podría renderizar."""

import io
import threading
import time

import pypdfium2 as pdfium
import pytest
from PIL import Image, UnidentifiedImageError

from app.services import ocr


def test_png_valido_cuenta_una_pagina():
    buf = io.BytesIO()
    Image.new("RGB", (10, 10), "white").save(buf, format="PNG")
    assert ocr.contar(buf.getvalue(), "image/png") == 1


def test_png_que_pil_no_abre_se_rechaza_en_la_subida():
    # Color type 5 no existe en PNG (el `png_cmyk.png` del monkey): antes se aceptaba y el
    # OCR lo dejaba eternamente en `pendiente`.
    with pytest.raises(UnidentifiedImageError):
        ocr.contar(b"\x89PNG\r\n\x1a\n" + b"\x00" * 20, "image/png")


def test_pdf_con_arbol_de_paginas_ciclico_se_rechaza_en_la_subida():
    # El `pdf_kids_ciclico.pdf` del monkey: pdfium cuenta una página pero no la carga.
    cuerpo = (b"%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
              b"2 0 obj<< /Type /Pages /Kids [2 0 R] /Count 1 >>endobj\ntrailer<< /Root 1 0 R >>\n%%EOF")
    with pytest.raises(pdfium.PdfiumError):
        ocr.contar(cuerpo, "application/pdf")


def test_dos_hilos_no_usan_pdfium_a_la_vez(monkeypatch):
    # La subida (contar) y la cola OCR (una_pagina) corren en hilos distintos; PDFium no es
    # seguro entre hilos y su uso simultáneo tumbaba la app con SIGSEGV.
    candado, estado = threading.Lock(), {"activos": 0, "pico": 0}

    class _Doc:
        def __len__(self):
            with candado:
                estado["activos"] += 1
                estado["pico"] = max(estado["pico"], estado["activos"])
            time.sleep(0.05)
            with candado:
                estado["activos"] -= 1
            return 1

        def __getitem__(self, indice):
            return None

        def close(self):
            pass

    monkeypatch.setattr(ocr, "_pdfium", lambda datos: _Doc())
    hilos = [threading.Thread(target=ocr.contar, args=(b"%PDF", "application/pdf"))
             for _ in range(4)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert estado["pico"] == 1
