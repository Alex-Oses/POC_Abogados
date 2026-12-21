# 2026-12-21 · @ia-opencode-ruben (monkey: cola única, solo anonimización y calidad de detección)

## Hecho

- Rama `feat/monkey-cola-anonimizacion-calidad` (desde `main` `0de8625`).
- `backend/app/services/detectores.py`: regla de pasaporte sin etiqueta `\b[A-Z]{3}\d{6,8}\b` (score 0.95, gana el solape a Presidio `PERSON`) para que `XAB123456` y `PAB1234567` se detecten aunque el OCR pierda «Pasaporte».
- `backend/app/services/anonymize.py`: `ETIQUETAS` y `_etiqueta()` descartan candidatos de Presidio cuyo texto sea una etiqueta de campo normalizada (`Orientación`, `Teléfono`, `Matrícula`, etc.) y los pasaportes sin etiqueta que Presidio marque como `PERSON`; tests nuevos en `test_detectores.py` y `test_anonymize_sin_bd.py`.
- `scripts/monkey/run.py`: `esperar_ocrs()` espera a todos los documentos encolados a la vez; el plazo es de inactividad global (estado o `pages_done`) y no un tope por documento; `esperar_ocr` delega en ella. `subir_corpus` sube todo el lote antes de esperar; también se esperan los nombres hostiles y los documentos aceptados de las carreras de subida. Flag `MONKEY_SOLO_ANONIMIZACION=1` (exige OCR real) que ejecuta solo la fase de anonimización, sin corpus base/tortura, interfaz ni fuzzing. El fuzz pide un token nuevo justo antes de lanzar schemathesis (antes usaba el del inicio de la tanda, caducado: mayoría de 401). Autocomprobación de `esperar_ocrs` en `--check`.
- `scripts/monkey/anonimizacion.py`: sube los 18 documentos primero, espera al OCR en lote con `esperar_ocrs` y después procesa cada uno; `_procesar_documento` recibe `doc_id`, estado, tiempo de OCR y error de subida ya resueltos.
- `scripts/monkey/ui.py`: `_abrir_anonimitzar()` entra en la vista de anonimización aunque el documento abra en revisión (causa de los dos fallos de UI de la tanda del 18/12, donde el documento de interfaz no llegó a OCR completado por el atasco de la cola); la espera del OCR usa `MONKEY_ESPERA_OCR`.
- `docker-compose.monkey.yml`: pasa `MONKEY_SOLO_ANONIMIZACION` (por defecto 0).
- `scripts/monkey/README.md` y `COMANDOS.md`: nueva semántica de `MONKEY_ESPERA_OCR`, flag solo anonimización, cola única y fuzz con token nuevo.

## Pruebas

- `python scripts/monkey/run.py --check`, `anonimizacion.py --check`, `sensibles.py --check`: ok.
- `python -m py_compile` de `run.py`, `anonimizacion.py`, `ui.py`: ok.
- `backend\.venv\Scripts\python.exe -m pytest -q`: 183 passed, 12 skipped.
- `ruff check` de los ficheros backend tocados: ok.

## Bloqueos / preguntas

- Presidio/spaCy no están instalados en local: la validación real de la detección y de la cola queda para la próxima tanda en Docker (`MONKEY_SOLO_ANONIMIZACION=1 bash scripts/monkey/ejecutar.sh real` para solo anonimización).
