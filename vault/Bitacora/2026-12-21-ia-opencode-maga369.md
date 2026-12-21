# 2026-12-21 · @ia-opencode-maga369 (versionado «solo cambios»: bloques inmutables y mapa `version_bloques`)

## Hecho

- Rama `feat/versionado-bloques-inmutables`, desde `main` (`0de8625`). Implementa la **opción 6** de [[0026-que-guarda-cada-version]], que sigue en **Propuesta** hasta confirmación de @Rubén, @Kevin y @Alex.
- **Esquema (`V16`)**: `bloques_layout` pasa a ser del documento (`documento_id`, FK a `documentos`) y pierde `version_id`, `pagina_numero` y `orden_lectura`; es inmutable (si cambia contenido/semáforo se crea un bloque nuevo y se reapunta el mapa). Nueva tabla `version_bloques (version_id, documento_id, bloque_id, pagina_numero, orden_lectura)` con PK `(version_id, bloque_id)`, únicos `(version_id, pagina_numero, orden_lectura)` y `(bloque_id, version_id)`, y FKs compuestas a `versiones_documento (id, documento_id)` y `bloques_layout (id, documento_id)`. `versiones_documento` pierde `contenido_texto` y `contenido_html`; `final_aprobado` guarda solo `version_revisada_id` y resuelve los bloques de la revisada. La FK `(bloque_id, version_id)` de `anotaciones_entidad` pasa a apuntar a `version_bloques` con `ON UPDATE CASCADE` y `ON DELETE CASCADE`.
- **Migración PostgreSQL** `docs/architecture/migrations/V16__versionado_bloques_inmutables.sql`: conserva los UUID de bloque existentes, rellena `version_bloques`, crea un bloque sintético para versiones anteriores a V14 con `contenido_texto` sin bloques (salvo `final_aprobado` con `version_revisada_id`), añade índice GIN FTS sobre `to_tsvector('spanish', bloques_layout.contenido)` y sube `version_esquema_bd` a `16`. Probada sobre copia heredada (`icat_mig_test`): se conservan UUID, se crean 2 bloques sintéticos y `views.sql` se aplica limpio.
- **Backend**: `documents.sql`/`annotations.sql` derivan el texto de los bloques vía `version_bloques` (resolviendo `version_revisada_id` en `final_aprobado`), el FTS busca sobre `bloques_layout.contenido`, `bloque_derivar` hace copy-on-write y `bloques_copiar` solo copia el mapa. `documents.py`, `anonymize.py` y `reviews.py` dejan de copiar o recalcular texto; `GET /documents/{id}/versions/{numero}` devuelve `contenido_texto` derivado y `contenido_html: null`. Vistas `views.sql` y `scripts/comprobar_bd.py` adaptados.
- **MariaDB (segunda opción)**: `mariadb/migrations/V16__versionado_bloques_inmutables.sql`, `views.sql`, `triggers.sql` y `README.md` adaptados por paridad (FULLTEXT en vez de GIN, `GROUP_CONCAT` para derivar texto, `sp_insert_version_documento` sin parámetros de texto). **No ejecutado** en este entorno: no hay MariaDB instalado; queda documentado como pendiente de validar cuando se retome esa opción.
- **Documentación**: nuevo `docs/architecture/versionado-bloques-inmutables.md` (qué pasaba, solución, por qué frente a las opciones 1–5, costes, pruebas y estado MariaDB); actualizados `architecture/README.md`, `data-dictionary.md`, `rgpd-considerations.md`, `mariadb/README.md`, `docs/api/endpoints.md`, `docs/export/pdf.md`, `docs/pendientes.md`, `README.md`, `backend/README.md`, `docs/GUIA_SERVIDOR.md`, `docs/especificacion-funcional.md`, `docker-compose.yml`, scripts y cabeceras de triggers.
- **Tests**: nuevo `backend/tests/test_versionado_bloques_bd.py` (integración PostgreSQL): copy-on-write, mapa compartido al anonimizar, cascada `ON UPDATE` de la anotación, derivación de texto por versión y de `final_aprobado`, FTS resolviendo la revisada, `v_documento_actual` y cascada por borrado físico. Actualizados `test_anonymize_sin_bd.py` y `test_cola_ocr_bd.py` por la retirada de `contenido_texto`/`contenido_html`.

## Pruebas

- Sin BD: `backend\.venv\Scripts\python.exe -m pytest backend\tests -q` → 180 passed (los tests de BD se saltan sin `DATABASE_TEST_URL`).
- Con BD (`DATABASE_TEST_URL=postgresql://postgres:postgres@127.0.0.1:55433/icat_test`, PostgreSQL 16.16 con V16 + `views.sql`): `test_versionado_bloques_bd.py` → 1 passed; suite completa → 191 passed, 1 failed (`test_flujo_completo`, fallo preexistente en `main` por la página 6 marcada `ok` en vez de `ilegible`, fuera del alcance de esta rama).
- `views.sql` aplicado sobre `icat_test` tras V16; `V16` aplicada sobre `icat_mig_test` con datos heredados.

## Siguiente

- Que @Rubén, @Kevin y @Alex confirmen la opción 6 (o elijan otra) y revisen el PR; al mergear, la decisión 0026 pasa a Aceptada con la modificación de estado.
- Cuando se retome MariaDB, ejecutar `V16`, `views.sql` y `triggers.sql` sobre MariaDB 11.4 y documentar el resultado.
- Siguen abiertas en 0026 las preguntas de cifrado en reposo, retención y purga física de bloques huérfanos.

## Bloqueos / preguntas

- `gh` CLI no está instalado en el entorno; el PR se abre por la API de GitHub con las credenciales de git si están disponibles.
- El fallo de `test_flujo_completo` (página 6) ya existe en `main` y no se ha tocado en esta rama.
