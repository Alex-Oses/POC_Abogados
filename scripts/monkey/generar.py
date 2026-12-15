"""Genera el corpus de ficheros rotos y los textos extremos del monkey test.

Plan: vault/Proyecto/Pruebas de mono (monkey testing).md. No toca la app ni la base de
datos: solo escribe ficheros en una carpeta temporal fuera del repo (regla 1 del plan).

    python scripts/monkey/generar.py                 # corpus completo
    python scripts/monkey/generar.py --salida C:\\temp\\monkey
    python scripts/monkey/generar.py --enorme        # añade un PDF de 500 MB (ocupa disco)
    python scripts/monkey/generar.py --check         # autocomprobación, no escribe nada

Los datos son ficticios; no se sube ningún fichero generado al repositorio.
"""

import io
import struct
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path

from PIL import Image
from reportlab.lib import pdfencrypt
from reportlab.pdfgen import canvas


def pdf(paginas: int = 1) -> bytes:
    """PDF válido y mínimo; sirve de base para truncarlo o rellenarlo."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for n in range(1, paginas + 1):
        c.drawString(72, 800, f"Documento ficticio, pagina {n}")
        c.showPage()
    c.save()
    return buf.getvalue()


def pdf_linea_larga(caracteres: int = 4000) -> bytes:
    """PDF de una página con una sola línea sin espacios: el peor caso para la interfaz."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(20, 800, "L" * caracteres)
    c.showPage()
    c.save()
    return buf.getvalue()


def pdf_marca(marca: str) -> bytes:
    """PDF de una página con una marca única: dos ficheros que solo cambian en el texto."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(72, 800, f"Documento ficticio: {marca}")
    c.showPage()
    c.save()
    return buf.getvalue()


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


def corpus() -> dict[str, bytes]:
    valido = pdf(2)
    return {
        "pdf_0_bytes.pdf": b"",
        "pdf_truncado.pdf": valido[: len(valido) // 2],
        "pdf_cifrado.pdf": pdf_cifrado(),
        "pdf_con_javascript.pdf": pdf_con_javascript(),
        "pdf_1000_paginas.pdf": pdf(1000),
        "png_cmyk.png": png_color_no_soportado(),
        "jpg_exif_girado.jpg": jpg_exif_girado(),
        "jpg_que_es_zip.jpg": zip_llamado_jpg(),
        "svg_renombrado.pdf": b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"/>',
        "texto_10000.txt": texto_largo().encode(),
        "texto_control.txt": texto_control().encode("utf-8"),
        "texto_bidi.txt": TEXTO_BIDI.encode(),
        "texto_emoji.txt": TEXTO_EMOJI.encode(),
    }


# Qué se espera de la app con cada fichero: `acepta` (202), `rechaza` (4xx sin 5xx) o
# `cualquiera` (un 415 o un 202 valen; lo que no vale es un 5xx).
ESPERADO = {
    "pdf_0_bytes.pdf": "rechaza",
    "pdf_truncado.pdf": "cualquiera",
    "pdf_cifrado.pdf": "rechaza",
    "pdf_con_javascript.pdf": "cualquiera",
    "pdf_1000_paginas.pdf": "acepta",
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
    assert c["pdf_1000_paginas.pdf"].startswith(b"%PDF")
    assert c["png_cmyk.png"][:8] == b"\x89PNG\r\n\x1a\n"
    assert c["jpg_exif_girado.jpg"][:2] == b"\xff\xd8"
    assert c["jpg_que_es_zip.jpg"][:4] == b"PK\x03\x04"
    assert c["svg_renombrado.pdf"].startswith(b"<svg")
    assert len(texto_largo(10_000)) == 10_000
    assert pdf_linea_larga().startswith(b"%PDF")
    assert pdf_marca("a") != pdf_marca("b")
    assert "\u202e" in TEXTO_BIDI and "\x00" in texto_control()
    assert len(enorme(1)) == 1024 * 1024
    print(f"ok: {len(c)} ficheros del corpus y los textos extremos")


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
