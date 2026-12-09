# 2026-12-09 · @ia-opencode-ruben (logs)

## Hecho

- **Filtros del registro de auditoría**: por fechas (des de / fins a) y por tipo de evento: exportar, anonimizar, revisión, OCR, documentos, justicia gratuita y consultas a la IA. Cada tipo agrupa varios códigos de evento en el frontend (`EV_TIPOS`).
- **Paginación de 100 en 100** con botón «Carregar-ne més», que muestra cuántos quedan. Antes se pedían 200 de golpe y no había forma de seguir.
- Backend: `GET /audit` acepta `eventos` repetido (`?eventos=PDF_EXPORTADO&eventos=ANONIMIZACION_IA`) y lo aplica en `audit.sql` con `a.evento = ANY(%(eventos)s)`. `desde`/`hasta`/`page`/`limit` ya existían.
- Filtro de usuario (solo admin) se conserva y ahora convive con los demás; cualquier cambio de filtro vuelve a la página 1.
- `static/app.js`, `static/i18n.js`, `templates/index.html`, `backend/app/api/v1/catalog.py`, `backend/app/db/queries/audit.sql`. Sin cambios de esquema.

## Siguiente

- Probarlo en el navegador: filtrar por rango de fechas, por tipo y pulsar «Carregar-ne més» hasta agotar.

## Bloqueos / preguntas

- No verificado visualmente: en este equipo no hay Docker ni la app arrancada.
