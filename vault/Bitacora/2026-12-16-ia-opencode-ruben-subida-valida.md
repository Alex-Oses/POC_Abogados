# 2026-12-16 · @ia-opencode-ruben (subida: rechazar lo que el OCR no puede abrir)

## Hecho

- Rama `fix/subida-valida-fichero`, desde `main` (`187220b`).
- La tanda del 16/12 dejaba `png_cmyk.png` y `estructura/pdf_kids_ciclico.pdf` aceptados con `202` y luego eternamente en `pendiente`: `ocr.contar()` daba 1 página a cualquier imagen sin abrirla y en PDF solo miraba `len(doc)`, sin cargar la primera página. Confirmado en local con el `venv` del backend: `ocr.una_pagina` revienta con `UnidentifiedImageError` (PNG) y `PdfiumError: Failed to load page` (PDF con `/Kids` cíclico).
- Arreglo en `ocr.contar()`: las imágenes se abren con `_imagen()` y los PDF cargan `doc[0]` (la primera página) antes de contar. Un fichero así se rechaza en la subida con `415 FORMATO_NO_SOPORTADO` («No se puede abrir el fichero»), igual que ya ocurría con un PDF ilegible, en vez de entrar en la cola y morir en el OCR.
- Pruebas nuevas en `backend/tests/test_ocr_contar.py` (PNG válido, PNG que PIL no abre, PDF con árbol de páginas cíclico). `pytest tests`: 116 pasan, 12 saltan.

## Siguiente

- La fila `pdf_kids_ciclico` del monkey sigue esperando «rechaza»: ahora debe dar `415` en vez de `202`. El `png_cmyk.png` es «cualquiera»: con `415` también vale.

## Bloqueos / preguntas

- La carrera `dos suben el mismo fichero a la vez` (`[None, 202]`) no se diagnostica aquí: el PR del monkey (#171) ya copia la excepción a la nota; a la espera de la próxima tanda.
- `docs/architecture/migrations/V6` (`texto_sustitucion` a `TEXT`) va en su propio PR (#170), no en este.
