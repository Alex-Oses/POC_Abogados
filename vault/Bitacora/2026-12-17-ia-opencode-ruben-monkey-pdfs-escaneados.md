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

## Correcciones tras la revisión visual

- `tipografia/`: los tamaños de 72 pt ya parten en varias líneas y no se salen de la hoja; `mezcla_9_estilos.pdf` apila los 9 estilos con salto de línea y separación, sin solapes.
- `maqueta/dos_columnas.pdf`: dos columnas reales con ajuste de palabra y ancho propio; también se usa en `escaneo/dos_columnas_escaneado.pdf`.
- `maqueta/pagina_girada_90/180/270.pdf`: se gira el contenido y la hoja de verdad (90/270 intercambian ancho y alto); el texto se puede extraer y se ve girado.
- Tablas: fuente ajustada al ancho de columna en la de 50 columnas; nuevas `tabla_bordes_completos.pdf` (cuadrícula completa), `tabla_columnas_desiguales.pdf` y `tabla_filas_irregulares.pdf` (anchos, alturas y relleno variables). La tabla del corpus base también lleva cuadrícula completa.
- `escaneo/`: nuevas `libro_pagina_izquierda.pdf` y `libro_pagina_derecha.pdf` (perspectiva y sombra del lomo, izquierda y derecha), `tabla_torcida_5grados.pdf` (página y tabla giradas juntas) y `tabla_torcida_texto_recto.pdf` (tabla girada con texto recto).
- `local/monkey-pdfs/` regenerado: 119 PDFs (47,0 MB).
