# 2026-12-22 · @ia-codebuff-kevin

## Hecho

- Repo al día: `main` pasa de `0de8625` a `95411b3` (#182–#195, 21 y 22/12), sin PRs abiertos.
- `vault/Tablero.md`: añadidos a **Hecho** los seis PR del 11/12 (#153–#158) que faltaban, uno por línea:
  - #153: el 500 incluye `error.detalle` con `ENTORNO=desarrollo`; en producción sigue «Fallo interno».
  - #154: justicia gratuita con `version_id` guardado como texto y detección solo al pulsar «Detectar documentación» o «Recalcular».
  - #155: segunda clave de Spark AI para justicia gratuita (`LLM_API_KEY_JG`) y tope de 2 llamadas por grupo.
  - #156: OCR con imágenes tapadas antes de leer (`imagenes.tapar()`) y doble lectura en paralelo.
  - #157: detección en dos pasos (regex y después IA) y protección ante resultados tardíos.
  - #158: IA de justicia gratuita en segundo plano (`?fondo=true`) con sondeo cada 5 s.
- Revisado #156: no tocó `vault/` (ni bitácora ni tablero), así que incumplía AGENTS.md; su PR avisa de que una página de solo imagen puede quedarse sin texto.
- Comprobaciones estáticas: `python -m compileall -q backend scripts investigacion`, `python -m compileall -q scripts/monkey`, `node --check static/app.js` y `node --check static/i18n.js` → todos con salida 0.

## Siguiente

- Aplicar `V16` (y después `views.sql` y `triggers.sql`) a cualquier base ya creada; una base nueva en Docker la aplica sola. Pasar `scripts/comprobar_bd.py` para ver `version_esquema_bd = 16`.
- Avisar a @Marina antes de aplicar `V16` en su base: borra `contenido_texto`, `contenido_html` y columnas de versión de `bloques_layout`.
- Sigue pendiente el registro OIDC del ICAT (SSO en pausa) y, en bases viejas, el `ALTER` de `texto_sustitucion` a `TEXT`.
- Repetir la tanda real del monkey en Docker para confirmar 66/66 tras el arreglo de #184.

## Bloqueos / preguntas

- La app no se ejecuta en este entorno: sin PostgreSQL, Docker con la app ni Spark AI real. `pytest` no se puede correr aquí.
