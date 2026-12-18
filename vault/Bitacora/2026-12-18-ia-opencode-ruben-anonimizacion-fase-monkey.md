# 2026-12-18 · @ia-opencode-ruben (fase de anonimización del monkey)

## Hecho

- Rama `feat/monkey-anonimizacion` (desde `feat/monkey-corpus-escaneado` #179 + merge de `feat/deteccion-anonimizacion-24-categorias` #180).
- `scripts/monkey/sensibles.py` (nuevo): corpus ficticio de 16 PDFs sensibles escaneados solo-imagen (cada una de las 24 categorías en >=2 documentos, con repeticiones en cabecera/tabla/pie/cuerpo) + 2 trampas de frases inocentes, modos rotados entre los 6 y manifiesto con ocurrencias exactas, modo y texto esperado; `--check` valida PDFs sin capa de texto, cobertura y que `detectores.detectar()` encuentra las categorías de regla y no las trampas.
- `scripts/monkey/anonimizacion.py` (nuevo): fase completa por documento (subir -> esperar OCR -> páginas OCR -> anonimizar -> anotaciones -> comprobar detección/modos/sustituciones/solapes -> abrir y tomar revisión -> crear la anotación manual en la versión vigente -> decidir todas -> aprobar con `If-Match` -> `plain-text` -> export PDF con verificación de `X-Document-Hash` -> fugas en texto plano y PDF -> informe `informe-anonimizacion-AAAA-MM-DD-HHMM.md/.json` separado). Un fallo de detección, falso positivo, fuga o error de flujo es defecto; `tachar` conserva el original con `AVISO_TACHADO` y se valida el aviso.
- `scripts/monkey/run.py`: flag `MONKEY_ANONIMIZACION=1` (solo con OCR real y `CALIDAD_OCR`), llamada a la fase, línea en el resumen e informe principal, y salida 1 si hay defectos.
- `docker-compose.monkey.yml` (flag a 0 por defecto) y `docker-compose.monkey.real.yml` (flag a 1 por defecto).
- `scripts/monkey/README.md` y `COMANDOS.md`: fase, flag, informe separado y excepción de `tachar`.

## Pruebas

- `backend\.venv\Scripts\python.exe scripts/monkey/sensibles.py --check` (desde `scripts/monkey`): ok.
- `backend\.venv\Scripts\python.exe scripts/monkey/anonimizacion.py --check`: ok.
- `backend\.venv\Scripts\python.exe scripts/monkey/run.py --check`: ok.
- `py_compile` de `sensibles.py`, `anonimizacion.py`, `run.py`, `transcripcion.py`, `informe.py`: ok.
- `pytest -q` en `backend`: 180 passed, 12 skipped (BD sin `DATABASE_TEST_URL`).
- `ruff check app tests` en `backend`: 1 hallazgo preexistente en `tests/test_ocr_pagina.py` (PIE807), ninguno en los ficheros tocados.

## Bloqueos / preguntas

- Presidio/spaCy no están instalados en el venv local: la tanda real del monkey en Docker con OCR real y `MONKEY_ANONIMIZACION=1` queda pendiente de ejecutarla.
