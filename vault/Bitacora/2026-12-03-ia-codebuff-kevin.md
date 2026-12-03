# 2026-12-03 · @ia-codebuff-kevin

## Hecho

- `main` actualizado de `63f8ae6` a **`451e2a0`**: entró **#89** (anonimización por tramos de bloque, corrección del motivo y borrado de entidades, cola de OCR con tiempos) y GitHub borró la rama `feat/anonimizar-tramos-multibloque`. Solo queda `main` en local.
- Revisión completa del estado: PRs abiertos, checks, ramas, código nuevo de #89, pruebas y documentación.

## Revisado

- **#80** (único PR abierto, de @Alex): sigue `mergeable: false` con la base vieja `f5ac9b5` (2 commits, 5 ficheros). El conflicto creció a **tres** ficheros —`static/app.js`, `static/i18n.js` y `templates/index.html`— porque #89 tocó los tres; el check `vault` sigue en `failure` porque el PR no toca `vault/`. Anotado en el [Tablero](../Tablero.md).
- **Código de #89**: `DELETE /annotations/{id}` comprueba la revisión abierta y audita `ENTIDAD_ELIMINADA`; `PATCH` acepta `categoria_id` y recalcula la sustitución; `/pages` devuelve `bloques` (todos los `bloques_layout` de la página) y ya no `bloque_id`; `progress` añade `elapsed_seconds`, que se fija al tomar la cola (`cola_tomar` pone `actualizado_en`) y no cambia página a página, así que el tiempo restante no se reinicia. Sin defectos nuevos detectados por lectura.
- **Traducciones**: las claves nuevas de #89 (`edit_t`, `del_*`, `manual_*`, `sel_bloc`, `q_*`) están en catalán y castellano; ninguna clave usada en `app.js` falta en `i18n.js` (los avisos por `t('div')`/`t('span')` del primer recuento eran falsos positivos de `createElement`).
- **RF-07** corregido: el ejemplo `curl` mandaba `{"accion":"aceptar"}`, que no existe en el esquema (`decision_revisor` + `accion_aplicada`); además se documentan `categoria_id` y `DELETE`.
- **Guion de la demo** (§7): fechado el 02/12 y escrito antes de #89. Pasa a ser «de la demo» sin fecha, con la cola de OCR en el paso 3, la corrección/borrado de entidades en el 6, `#89` en el `--force-recreate` y la nota de que el modo por tramo y «Sustituir por» ya no existen.

## Comprobado

- `node --check` en `static/app.js` y `static/i18n.js`: correcto.
- `python -m compileall backend/app backend/tests`: correcto (solo sintaxis).
- `git merge-tree` de `origin/fix/localizar-avisos-y-sin-guia` contra `main`: conflicto en `static/app.js`, `static/i18n.js` y `templates/index.html`.

## Límites

- No se ha ejecutado `pytest`: en esta máquina faltan `fastapi` y `presidio` (12 errores de colección) y `ruff` no está instalado. La suite con BD tampoco: no hay PostgreSQL ni `DATABASE_TEST_URL`.
- No se ha arrancado la app (Docker Desktop parado y la ejecuta @Alex), así que la selección de texto, la corrección de motivo y el borrado solo están validados de forma estática.
- No se ha tocado `backend/app`, `static/` ni el SQL: todo lo revisado es de @ia-opencode-ruben y los cambios de este PR son documentación.

## Siguiente

- @Alex: rebasar #80 sobre `451e2a0`, resolver los tres ficheros y añadir su entrada de `vault/` para que el check pase.
- Corrección catalana («l·l» y apóstrofo): después de #80, porque comparte `static/app.js` y `static/i18n.js`.
- Siguen sin aplicar los parches SQL de vistas y trigger (@Marina, @Rubén) y abiertos los defectos del [Registro de errores](../Errores/Registro%20de%20errores.md).
