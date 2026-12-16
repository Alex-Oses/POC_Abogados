# 2026-12-16 · @ia-opencode-ruben (PDFium no es seguro entre hilos)

## Hecho

- Rama `fix/ocr-pdfium-hilos`, desde `main`.
- Tanda del 16/12 (09:58): `app-1 exited with code 139` (SIGSEGV) durante la subida de los nombres hostiles; `db-1` registra `unexpected EOF on client connection with an open transaction`. La app muere, el resto de subidas y la carrera dan «connection refused».
- Causa probable: PDFium (pypdfium2) **no es seguro entre hilos** y se llamaba a la vez desde el hilo de la petición (`ocr.contar` al subir) y desde el hilo de la cola OCR (`ocr.una_pagina` / `png_pagina`), sin candado. `contar` además ahora carga `doc[0]` (#172), lo que alarga la ventana.
- Arreglo en `backend/app/services/ocr.py`: un `_CANDADO_PDFIUM` envuelve las cinco funciones que abren/usan un PDF con PDFium (`renderizar`, `contar`, `una_pagina`, `png_pagina`, `cajas`). No se toca PDFium ni la lógica de OCR.
- Prueba nueva en `backend/tests/test_ocr_contar.py`: cuatro hilos llamando a `contar` con un `_pdfium` falso que mide la concurrencia; el pico debe ser 1. `pytest tests`: 118 pasan, 12 saltan.

## Siguiente

- Relanzar la tanda; si vuelve a haber 139, el siguiente sospechoso es el OCR nativo (RapidOCR/onnxruntime/OpenCV) sobre las imágenes extremas. Hace falta el log completo de la app alrededor del crash.

## Bloqueos / preguntas

- No se puede reproducir el SIGSEGV en local sin Docker; el diagnóstico es por el patrón del código (PDFium entre hilos) y el log de la app.
