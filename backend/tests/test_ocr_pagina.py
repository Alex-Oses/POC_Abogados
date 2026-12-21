"""Doble lectura en paralelo y tapado de imágenes antes del OCR."""
import io
import threading
import time

import pytest

from app.services import ocr

PUNTOS = [[110, 110], [210, 110], [210, 130], [110, 130]]


def _png_mancha_y_texto():
    from PIL import Image, ImageDraw

    im = Image.new("RGB", (300, 300), "white")
    dibujo = ImageDraw.Draw(im)
    for x in range(100, 200, 10):  # foto/sello: trama densa, no una línea larga (eso sería tabla)
        for y in range(100, 200, 10):
            dibujo.rectangle((x, y, x + 5, y + 5), fill="black")
    dibujo.rectangle((10, 10, 290, 22), fill="black")  # tira de texto (fina: no es imagen)
    salida = io.BytesIO()
    im.save(salida, "PNG")
    return salida.getvalue()


def test_tapar_blanquea_la_imagen_y_respeta_el_texto():
    from PIL import Image

    png = _png_mancha_y_texto()
    tapada = ocr.imagenes.tapar(png, list)
    assert tapada != png
    im = Image.open(io.BytesIO(tapada)).convert("L")
    assert im.getpixel((150, 150)) == 255  # la mancha queda en blanco
    assert im.getpixel((150, 16)) == 0     # la tira de texto sigue ahí


def test_tapar_no_blanquea_una_zona_con_texto_dentro():
    # Una mancha con una línea de RapidOCR dentro es un bloque de texto, no una imagen.
    png = _png_mancha_y_texto()
    assert ocr.imagenes.tapar(png, lambda: [(PUNTOS, "texto", 0.9)]) == png


def _pagina():
    return {"png": b"png", "ancho": 100, "alto": 100, "capa": ""}


def _sin_dependencias(monkeypatch):
    monkeypatch.setattr(ocr, "contraste", lambda png: 200)
    monkeypatch.setattr(ocr, "calentar", lambda png: None)
    monkeypatch.setattr(ocr, "sin_transparencia", lambda png: (png, False))
    monkeypatch.setattr(ocr, "variante", lambda png: png)
    monkeypatch.setattr(ocr, "_lineas", lambda png: [])
    monkeypatch.setattr(ocr.imagenes, "tapar", lambda png, rapid: png)
    monkeypatch.setattr(ocr.imagenes, "detectar", lambda *a, **k: [])


def test_doble_lectura_lanza_las_dos_pasadas_a_la_vez(monkeypatch):
    _sin_dependencias(monkeypatch)
    candado, estado = threading.Lock(), {"activos": 0, "pico": 0}

    def leer_falso(png, temperatura=0, capa="", prompt="OCR:"):
        with candado:
            estado["activos"] += 1
            estado["pico"] = max(estado["pico"], estado["activos"])
        time.sleep(0.05)
        with candado:
            estado["activos"] -= 1
        return 0.05, "texto"

    monkeypatch.setattr(ocr, "leer", leer_falso)
    r = ocr.procesar_pagina(_pagina(), 1, True, None)

    assert estado["pico"] == 2  # las dos lecturas coinciden en el tiempo
    assert r["texto"] == "texto"


def test_lectura_simple_hace_una_sola_pasada(monkeypatch):
    _sin_dependencias(monkeypatch)
    llamadas = []

    def leer_falso(png, temperatura=0, capa="", prompt="OCR:"):
        llamadas.append(temperatura)
        return 0.05, "texto"

    monkeypatch.setattr(ocr, "leer", leer_falso)
    r = ocr.procesar_pagina(_pagina(), 1, False, None)

    assert llamadas == [0] and r["texto"] == "texto"


def test_cajas_se_calculan_tras_colocar_los_tabuladores(monkeypatch):
    # La caja y la pista deben salir del mismo texto final que el `diferencias` guardado.
    _sin_dependencias(monkeypatch)
    monkeypatch.setattr(ocr, "leer", lambda *a, **k: (0.05, "Importe 25 euros"))
    monkeypatch.setattr(ocr, "_leer_variante", lambda *a, **k: (0.05, "Importe 26 euros"))
    monkeypatch.setattr(ocr.tablas, "detectar",
                        lambda *a, **k: [{"rango": {"inicio": 0, "fin": 7}, "filas": 1, "columnas": 2}])
    monkeypatch.setattr(ocr.tablas, "con_tabs",
                        lambda texto, tabs: (texto.replace("Importe ", "Importe\t"), tabs))
    vistas = {}

    def localizar_varios(png, pdf, numero, textos, pistas=None):
        vistas.update(textos=textos, pistas=pistas)
        return [{"x": 1.0, "y": 2.0, "ancho": 3.0, "alto": 4.0}] * len(textos)

    monkeypatch.setattr(ocr, "localizar_varios", localizar_varios)
    r = ocr.procesar_pagina(_pagina(), 1, True, None)

    dudas = [s for s in r["diferencias"] if s["diff"]]
    assert len(dudas) == 1 and dudas[0]["t"] == "25 "
    assert dudas[0]["bbox"] == {"x": 1.0, "y": 2.0, "ancho": 3.0, "alto": 4.0}
    avisos = [a for a in r["avisos"] if a["tipo"] == "doble_lectura"]
    assert [a["bbox"] for a in avisos] == [{"x": 1.0, "y": 2.0, "ancho": 3.0, "alto": 4.0}]
    assert vistas["textos"] == ["25", "26"]
    assert vistas["pistas"][0]["pos"] == pytest.approx(0.5938)
    assert vistas["pistas"][0]["antes"] == "Importe"
    assert vistas["pistas"][0]["despues"] == "euros"
