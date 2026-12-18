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

## Calidad OCR, timeout de IA y portada

- `scripts/monkey/transcripcion.py` (nuevo): extrae el texto de PDFs vectoriales con PDFium, normaliza (minúsculas, sin acentos ni signos), compara con F1 de 4-gramas (tolera otro orden de columnas/tablas y errores aislados de OCR) y lee las páginas transcritas por la API (`bloques[].texto` sin duplicar `texto`). Autochequeo `--check`.
- `generar.py`: `texto_documento()` y `textos_corpus()` dan el texto esperado de los escaneos del corpus base. `tortura.py`: las entradas de escaneo llevan el texto del vectorial de origen y `manifiesto.json` guarda `texto` cuando lo hay (reverso transparentado no cuenta).
- `run.py`: con `MONKEY_CALIDAD_OCR=1` (activado en `docker-compose.monkey.real.yml`) y umbral `MONKEY_CALIDAD_MIN` (0.6) añade filas a la sección `calidad` del informe y a la cabecera; solo con `ocr_completado`. Se apaga con `MONKEY_CALIDAD_OCR=0`. En mocks no se ejecuta.
- `run.py`: `dos preguntan a la IA a la vez` y la comprobación de JG usan `MONKEY_ESPERA_IA` (960 s por defecto = 3 rondas × 300 s) en vez de cortar a los 300 s; `MONKEY_ESPERA_IA` también está en el compose.
- `templates/index.html`: `.doc-t` y `.doc-s` parten en cualquier punto (`overflow-wrap:anywhere`) para que un nombre de 250 caracteres no ensanche la portada. `ui.py` añade `_portada()` y comprueba en Chromium que no hay scroll horizontal con ese nombre.
- `scripts/monkey/README.md` y `COMANDOS.md`: documentados los nuevos ajustes y el modo real.

## Pruebas

- `python -m py_compile` a todos los `scripts/monkey/*.py`: OK.
- `python scripts/monkey/transcripcion.py --check`, `generar.py --check`, `tortura.py --check`, `run.py --check`: OK.
- `tortura.py --salida <temp>`: 100 ficheros, manifiesto con `texto` en 77 entradas con capa de texto.
- No se ha lanzado el monkey real ni con Docker en local; la portada y la carrera de IA se comprobarán en la tanda real.

## Corpus escaneado (tipografía/maquetación), texto seleccionable e informe por temas

- `scripts/monkey/tortura.py`: `tipografia/` (18) y `maqueta/` (16; `mediabox_10x10.pdf` sigue crudo por diseño) pasan a imagen-solo rasterizando con Pillow y conservando su texto esperado en el 5.º elemento de `Entrada` (va a `manifiesto.json`). Nueva familia vectorial `texto-seleccionable/` con 4 PDFs (`una_pagina`, `tres_paginas`, `tabla`, `dos_columnas`). `todas()` y `_check()` cubren recuentos (104 entradas únicas en tortura), ausencia de texto extraíble en las rasterizadas y coherencia de la nueva familia.
- `scripts/monkey/informe.py` (nuevo): genera `informe-monkey-AAAA-MM-DD-HHMM.md` y su `.json` solo con OCR real (`MONKEY_CALIDAD_OCR=1`, nunca en mocks), agrupado por temas (volumen, escaneos y encabezados, defectos, tablas/maquetación, tipografías, texto seleccionable, estructura, maliciosos y efectos en la app, imágenes y auxiliares). Incluye resumen por tema, tabla por documento (F1, caracteres esperados/transcritos, páginas, T total, T OCR, T/página, cabecera/pie), peores/mejores, tiempos, hallazgos y recomendaciones. Autochequeo `--check`.
- `scripts/monkey/transcripcion.py`: `_metricas`, `detalle_documento`, `medir` devuelven el detalle por documento (marcas de cabecera/pie, contraste mínimo, palabras dudosas, tablas/imágenes, tiempos); `medir` y su `--check` ampliados.
- `scripts/monkey/run.py`: mide `T total` desde la subida hasta el estado final, funde el detalle en la fila de subida, guarda el motivo de riesgo del manifiesto y sonda `/health` tras `activo/`, `polyglot/` y `estructura/`; llama a `informe.generar` al terminar si hay OCR real.
- `scripts/monkey/README.md`: corpus actualizado (104 ficheros de tortura) y documentado el nuevo informe.

## Pruebas

- `python -m py_compile` de `run.py`, `informe.py`, `transcripcion.py`, `tortura.py` y `generar.py`: OK.
- `generar.py --check`, `transcripcion.py --check`, `informe.py --check`, `run.py --check` y `tortura.py --check`: OK.
- `tortura.py --check` y regeneración de `local/monkey-pdfs/`: `tipografia/` y `maqueta/` (16) sin texto extraíble y con `texto` en el manifiesto; `texto-seleccionable/` con texto extraíble.
- No se ha lanzado el monkey real ni el compose (sin Docker en local); el informe solo se valida en la tanda real del usuario.
