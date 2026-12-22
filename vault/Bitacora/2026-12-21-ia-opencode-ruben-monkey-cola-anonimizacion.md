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

## Segunda pasada (tanda real del 21/12)

- Tanda `local/monkey-test-21122026` (commit `8cf3a90`, solo anonimización): 65/66 detectadas (recall 0,985), 0 falsos positivos, 0 solapes, 0 fallos de flujo ni atascos; 3 defectos por un único FN de `NOMBRE_PERSONA` (`María López García` en `sensible_02.pdf`) con fuga en texto y PDF.
- `backend/app/services/detectores.py`: regla de `NOMBRE_PERSONA` tras «Nombre completo / nombre y apellidos» (Presidio a veces solo marca la etiqueta).
- `backend/app/services/anonymize.py`: la propagación de datos vistos usa `_coincidencias()`, tolerante a mayúsculas, tildes y espacios del OCR en vez de coincidencia literal; tests en `test_detectores.py` y `test_anonymize_sin_bd.py`.
- `scripts/monkey/run.py`: en `MONKEY_SOLO_ANONIMIZACION=1` no genera el informe de calidad vacío; `scripts/monkey/informe.py` rotula «Sin avance del OCR».
- Rama `fix/monkey-nombre-propagacion` (desde `origin/main` `8cf3a90`). `pytest -q`: 185 passed, 12 skipped; `run.py --check`, `sensibles.py --check`, `anonimizacion.py --check` y `ruff` de los ficheros tocados: ok.
- Pendiente de repetir la tanda real en Docker para confirmar que `sensible_02.pdf` queda en 66/66.

## Remarcado de incoherencias OCR

- Ramas `fix/remarcar-doble-lectura` (#194), `fix/remarcado-ocr-imagen-primero` (#195) y `fix/remarcado-sin-falso-positivo` (#197); la recuperación de la línea omitida va en `fix/rapidocr-lineas-unclip`, desde `origin/main`.
- `ocr.py`: con pistas busca primero en la imagen y usa la capa PDF como respaldo; compara vecinos normalizados entre líneas y acepta coincidencia literal cercana aunque el contexto no se pueda puntuar. Con contexto, descarta aproximadas no confirmadas y literales lejanos: si RapidOCR 1.4.4 omite la línea correcta (como en la página 4 del BOE, donde devuelve líneas sin espacios) se devuelve `None` en vez de marcar «Dicha asociación».
- `documents.py`, API y `static/app.js`: pistas opcionales compatibles con los clientes antiguos; el frontend calcula posición/contexto y recalcula cajas de avisos de doble lectura ya guardados, sin alterar la transcripción. Si no encuentra caja, permite reintentar al pasar el cursor. Contrato actualizado en `docs/api/endpoints.md`.
- Tests añadidos para ocurrencias repetidas por posición/contexto, coincidencia aproximada frente a exacta, contexto entre líneas y capa PDF, salida real de rapidocr 1.4.4 sin línea correcta, literal cercano con palabras fundidas, números cortos y coherencia de cajas tras tabular tablas.
- Validación: `pytest backend/tests -q` (197 passed, 13 skipped), Ruff y `node --check static/app.js`; reproducida la salida del servidor con rapidocr 1.4.4 en entorno temporal: devuelve `None`, `x=506.7,y=1418` y `x=205,y=1442` para los tres avisos.
- Playwright, `localhost:8010`, BOE página 4: confirmado que el frontend hace un POST nuevo en cada carga y que el servidor devuelve la caja errónea con «Dicha asociación» (`x=267.5,y=1270`) porque rapidocr 1.4.4 no detecta la línea que contiene «asociaciones.». La transcripción no se modificó.
- Pendiente desplegar #197 y la recuperación con `unclip_ratio=2.2` de `fix/rapidocr-lineas-unclip`; después comprobar en `localhost:8010` las tres cajas.

## ETA en la safata

- `static/app.js`: la ETA de la safata saltaba hacia arriba en cada sondeo porque `loadList` crea objetos nuevos y reiniciaba `pagesAt`; `marcaPaginas` conserva la marca del documento anterior mientras `pages_done` no cambie. Ahora la ETA siempre se muestra mientras `ocr_procesando` (también en la primera página): usa la media/last-page si existe y, sin referencia, muestra `~`; en `#processant` igual.

## 0026 aceptada

- @Rubén, @Kevin y @Alex aceptan la opción 6 de [[0026-que-guarda-cada-version]] (bloques inmutables compartidos y mapa `version_bloques`, `V16` mergeada en #183). La decisión pasa a **Aceptada**; se actualizan `versionado-bloques-inmutables.md`, `README.md`, `docs/pendientes.md` y el Tablero. Cifrado en reposo, retención y purga física de bloques huérfanos quedan como trabajo futuro.
