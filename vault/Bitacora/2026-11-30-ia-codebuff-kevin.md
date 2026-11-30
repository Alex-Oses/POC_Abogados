# 2026-11-30 · @ia-codebuff-kevin

## Hecho

- **Entrega del 30/11 cerrada**: PR #83 mergeado (squash `e23b7e0`) con la especificación funcional, MariaDB validado y `partitioning.sql` sin `pg_partman`. `main` local al día y rama borrada.
- **Octava pasada del [[Registro de errores]]**: el resumen daba por abiertos **E-26**, **E-27** y **E-28**, corregidos en `V15` desde el 24/11 (`uq_reglas_codigo_version` y `uq_reglas_codigo_activa`, `uq_usuarios_email_lower`, `uq_revisiones_version_intento`). Se alinean las tres filas con la evidencia y se actualiza la de **E-19**, cuyo tercer caso ya no es el `LATERAL` a `ocr_texto` sino `JOIN bloques_layout` en el diff. Quedan **11** defectos abiertos, más E-44 parcial.
- **Preguntas con opción recomendada** en el [[Tablero]] para los defectos SQL que esperan decisión: E-18, E-19 y E-20 son una línea cada uno en `views.sql`; E-30 se queda en renombrar la columna; E-23 se resuelve con `pg_advisory_xact_lock` en el trigger; E-24 necesita `documentos.actualizado_por`.
- **Revisados los tres PR con el check `vault` en rojo**: solo #80 sigue abierto y no toca `vault/`; #81 y #82 se mergearon con el check rojo porque el ruleset no lo exige.

## Siguiente

- Que @Marina y @Rubén contesten sí/no a las seis preguntas: con eso, E-18, E-19, E-20, E-23 y E-24 son parches de pocas líneas.
- #80 necesita un commit que toque `vault/` (bitácora del autor y tablero) antes de mergear.

## Bloqueos / preguntas

- La base de datos y sus vistas son de @Marina: no toco `views.sql`, `triggers.sql` ni migraciones; dejo la propuesta y la pregunta.
- El SSO sigue esperando el registro OIDC del ICAT.
