# 2026-12-18 · @ia-opencode-ruben (detección de las 24 categorías)

## Hecho

- Rama `feat/deteccion-anonimizacion-24-categorias`, desde `main` (`94da85f`).
- `backend/app/services/detectores.py` (nuevo): capa determinista de regex + contexto para las 14 categorías de V11 sin reconocedor en Presidio (`FECHA_NACIMIENTO`, `SEXO`, `NUM_COLEGIADO`, `DATOS_BIOMETRICOS`, `DATOS_GENETICOS`, `SALUD`, `ORIGEN_RACIAL`, `RELIGION`, `SINDICATO`, `ORIENTACION_SEXUAL`, `CONDENAS_PENALES`, `MENORES`, `PERSONAS_DISCAPACIDAD`, `VICTIMAS_VIOLENCIA`) y pasaporte (`PASAPORTE` → `DNI_NIE`). Campos con etiqueta: se marca el valor; texto corrido: la expresión que revela el dato. Gana la categoría más específica en solapes (p. ej. `DATOS_GENETICOS` sobre `SALUD`).
- `backend/app/services/anonymize.py`: `MAPA` se construye con `MAPA_PRESIDIO` + reglas + pasaporte; `detectar()` mezcla las entidades de Presidio con las reglas y resuelve solapes por puntuación y longitud; las categorías semánticas no se propagan a otras páginas por coincidencia literal (`NO_REPETIR`).
- `backend/app/services/presidio.py`: `CATEGORIAS_ANONIMIZACION` pasa de 6 a las 24 categorías de V11, etiqueta `[CODIGO]`; `MAPA_PRESIDIO` centraliza entidad → categoría; el fallback regex cubre DNI/NIE, email, IBAN, teléfono, matrícula, catastral, IP y NUSS.
- Tests: `backend/tests/test_detectores.py` (44 positivos con tramo exacto, 17 negativos, cobertura de las 14 + pasaporte, prioridad y ausencia de solapes), `test_presidio.py` actualizado a las 24 y `test_anonymize_sin_bd.py` con la mezcla de reglas en `detectar()`.
- Plan acordado guardado en `%TEMP%\opencode\plan-anonimizacion-24-categorias.md` (fuera del repo) para la fase 2 del monkey.

## Pruebas

- `backend\.venv\Scripts\python.exe -m pytest tests/test_detectores.py tests/test_presidio.py tests/test_anonymize_sin_bd.py -q`: 69 passed.
- `backend\.venv\Scripts\python.exe -m pytest -q`: 178 passed, 12 skipped (tests de BD sin `DATABASE_TEST_URL`).
- `ruff check` sobre los ficheros tocados: OK.
- Presidio/spaCy no están instalados en el venv local: la integración con el motor real de Presidio y el modelo `es_core_news_md` queda para Docker/la tanda real. La capa de reglas y el fallback sí se han probado aquí.

## Bloqueos / preguntas

- Falta la PR 2 (fase del monkey): corpus `sensibles.py` de 16 PDFs con manifiesto, `anonimizacion.py`, flag `MONKEY_ANONIMIZACION=1`, informe separado y flujo completo con OCR real, según el plan guardado.
