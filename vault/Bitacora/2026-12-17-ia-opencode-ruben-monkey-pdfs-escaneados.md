# 2026-12-17 · @ia-opencode-ruben (PDFs del monkey como escaneos)

## Hecho

- Rama `feat/monkey-corpus-escaneado`, desde `main` (`94da85f`).
- `scripts/monkey/generar.py`: los PDF normales pasan por el escáner: PDF vectorial → rasterizado con PDFium → degradado con Pillow → PDF solo de imagen (sin capa de texto). Por defecto A4 vertical, Helvetica (métricas de Arial), encabezado (`JUZGADO DE PRIMERA INSTANCIA Nº 3 — FICTICIO`), pie con `Página N de M` y `Documento ficticio — no válido`, giro leve, reverso transparentado en espejo, manchas de humedad, sombra del lomo, desenfoque, grano, fondo y JPEG.
- `generar.corpus()`: `pdf_100_paginas.pdf` (100 páginas a 120 dpi, ~26 MB) y `pdf_marca` / `pdf()` escaneados; 5 variantes escaneadas nuevas: limpio, torcido, manchas, doble cara y fotocopia tenue.
- `scripts/monkey/tortura.py`: `_escaneo` con encabezado y pie; 6 entradas nuevas en `tortura/escaneo/` (3 páginas con encabezado/pie, manchas, sombra del lomo, reverso al 35 %, fotocopia tenue, giro de 2°). Estructura, activos, polyglot, tipografía y maqueta siguen en vectorial a propósito.
- `scripts/monkey/README.md`: nota de cómo se generan los escaneados.
- `local/monkey-pdfs/` (ignorado por git) regenerado: 112 PDFs (45,7 MB) y `README.md` con clasificación, avisos, cómo se genera cada uno y lo esperado.

## Pruebas

- `python -m py_compile scripts/monkey/generar.py scripts/monkey/tortura.py`: OK.
- `python scripts/monkey/generar.py --check`: OK (18 ficheros; comprueba que el escaneado no tiene texto extraíble).
- `python scripts/monkey/tortura.py --check`: OK.
- `python scripts/monkey/run.py --check`: OK.

## Pendiente / límites

- Los tests unitarios del backend (`backend/tests`) siguen generando sus PDF con capa de texto porque con `OCR_MOCK=1` el mock lee esa capa; no se han tocado.
- No se ha lanzado el monkey real (sin Docker en local).
