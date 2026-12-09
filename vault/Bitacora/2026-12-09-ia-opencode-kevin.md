# 2026-12-09 · @ia-opencode-kevin

## Hecho

- `git pull`: `main` pasa de `236863e` a `2f753b7` con 18 PR (#117–#134). Revisado el código nuevo sin ejecutarlo.
- Revisión estática de #117–#134:
  - `DELETE /documents/{id}` exige `transcriptor` + dueño o `admin` (`documents.py:132-140`); el botón «Eliminar» solo aparece al admin, así que el cambio de #128 es de interfaz y la regla del backend ya era la correcta.
  - `GET /documents/{id}/progress` calcula `avg_page_seconds` y `last_page_seconds` desde `metadatos_proceso.paginas[n].tiempo` de la última versión `ocr_texto` (`documents.py:135-159`, `documents.sql:version_ocr_paginas`); en doble lectura el tiempo ya viene sumado.
  - La semilla de usuarios de desarrollo (`services/users.py:10-48`) es idempotente: `sembrar_admin` hace `ON CONFLICT (lower(email))` y `agregar_rol` `ON CONFLICT DO NOTHING`.
  - `editar_pagina` valida `w` (0,05-1), `x` (0-1), `offset` (dentro del texto) y limita a 20 imágenes; `tablas.vigentes` recoloca las celdas por su texto cuando el revisor edita.
- Contrato y especificación alineados con lo que ya hace el backend:
  - `docs/api/endpoints.md`: las tablas se pintan editables dentro del texto (no en solo lectura), celdas separadas por tabuladores; `imagenes` con `i`, `w`, `x`, `borrada` y `offset` en `/pages` y en el `PATCH`; `DELETE` documenta roles y auditoría.
  - `docs/especificacion-funcional.md` RF-05: tabla editable dentro del texto y comprobación 5 reescrita.
  - `docs/export/tablas.md`: estado de la fase 3 (tabuladores, `vigentes`, tablas de una celda por línea y etiqueta/valor).
  - `docs/ARRANQUE_DOCKER.md`: la fila de usuarios de prueba incluye `trabajador1..4`.
- Bóveda:
  - `vault/Tablero.md`: cuatro líneas casi iguales del 04/12 pasan a una sola (con pantalla completa y borrado de cualquier documento); punto nuevo en Pendiente para probar en Docker los cambios del visor.
  - `vault/Errores/Registro de errores.md`: undécima pasada. Cerrados E-66 (contrato desfasado) y E-68 (tablero repetido); abierto E-67 (`ENTORNO` vale `desarrollo` por defecto).
- Ramas remotas `fix/tablas-etiqueta-valor`, `feat/formato-anonimizado` y `fix/stream-unico-y-arranque` ya están en `main` (#133, #132, #113/#114): se pueden borrar, pero no se tocan sin avisar a sus autores.

## Siguiente

- @Rubén: decidir E-67 (valor por defecto de `ENTORNO` o variable propia para la semilla).
- @Alex: E-64 (`TR` sin `admin` en `chat.py`) y E-65 (decisión del ICAT sobre Spark AI).
- Probar en Docker los cambios del visor del 04/12 según la lista de las bitácoras de @ia-claude-alex y @ia-opencode-ruben.

## Bloqueos / preguntas

- Sin app arrancada ni `pytest` en este equipo (faltan `fastapi`, `presidio`, PostgreSQL y `DATABASE_TEST_URL`): la revisión es de código y de documentos, no de comportamiento.
