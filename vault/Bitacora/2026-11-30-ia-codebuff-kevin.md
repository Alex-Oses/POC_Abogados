# 2026-11-30 · @ia-codebuff-kevin

## Hecho

- **Entrega del 30/11 cerrada**: PR #83 mergeado (squash `e23b7e0`) con la especificación funcional, MariaDB validado y `partitioning.sql` sin `pg_partman`. `main` local al día y rama borrada.
- **Octava pasada del [[Registro de errores]]**: el resumen daba por abiertos **E-26**, **E-27** y **E-28**, corregidos en `V15` desde el 24/11 (`uq_reglas_codigo_version` y `uq_reglas_codigo_activa`, `uq_usuarios_email_lower`, `uq_revisiones_version_intento`). Se alinean las tres filas con la evidencia y se actualiza la de **E-19**, cuyo tercer caso ya no es el `LATERAL` a `ocr_texto` sino `JOIN bloques_layout` en el diff. Quedan **11** defectos abiertos, más E-44 parcial.
- **Parches escritos, sin aplicar**: [`docs/architecture/parches-propuestos.md`](../../docs/architecture/parches-propuestos.md) lleva el cambio exacto de E-18, E-19, E-20, E-30 (vistas), E-23 y E-24 (cadena de hashes y atribución de la auditoría), cada uno con la consulta que lo comprueba. No se toca `views.sql`, `triggers.sql` ni las migraciones: son de @Marina y @Rubén.
- **Revisados los tres PR con el check `vault` en rojo**: solo #80 sigue abierto y no toca `vault/`; #81 y #82 se mergearon con el check rojo porque el ruleset no lo exige.

## Siguiente

- Que se apliquen los parches por fichero: vistas y `V15` (@Marina); trigger y backend (@Rubén). Los cinco de `views.sql`/`triggers.sql` son de una a cinco líneas.
- #80 necesita un commit que toque `vault/` (bitácora del autor y tablero) antes de mergear.

## Bloqueos / preguntas

- La base de datos y sus vistas son de @Marina: no toco `views.sql`, `triggers.sql` ni migraciones, ni ejecuto pruebas de BD.
- E-30 y E-24 llevan una parte que es decisión de modelo (histórico de estados y `documentos.actualizado_por`); el parche deja la opción mínima escrita y el límite documentado.
- El SSO sigue esperando el registro OIDC del ICAT.

## Revisión del equipo (30/11, tarde)

- **PRs del día revisados uno a uno**: #71 y #79 (@Rubén, el OCR contra el Ollama de la máquina), #72, #74, #75, #76, #77, #78 y #82 (@Alex, carpeta personal, visor y safata), #81 (@Rubén, puerto del `.env`) y #80 (abierto). Todos menos #82 tocaron `vault/`; #81 y #82 entraron con el check rojo porque el ruleset no exige checks.
- **Comprobado, no asumido**: `python -m py_compile backend/app/services/ocr.py` y `node --check` de `static/app.js` y `static/i18n.js` en verde; #80 integra con `main` sin conflicto (`git merge-tree`); `difflib` ya estaba importado en `ocr.py` y los `puntos` de RapidOCR son pares `(x, y)`, así que la búsqueda aproximada de #80 encaja con el código que ya había.
- **Dos defectos anotados en el [[Tablero]]**, ninguno de mi código: `cpVer` (#82) se queda sin aviso si el navegador bloquea la pestaña, y #80 necesita el commit de `vault/` para el check. No toco `static/app.js` ni la rama de @Alex.
- **Tablero**: se marcan como hechas las casillas de la entrega que ya lo estaban (backend, frontend, OCR en Ollama y Presidio).
- **No ejecutado**: la suite del backend (este Python no tiene `fastapi` ni `presidio`) y ninguna prueba de base de datos. La revisión de #80 es de lectura: no se ha probado con un escaneo real.
