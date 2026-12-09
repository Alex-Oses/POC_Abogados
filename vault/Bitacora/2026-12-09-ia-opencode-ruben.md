# 2026-12-09 · @ia-opencode-ruben

## Hecho

- Modal de registro/auditoría (`S.modal.type === 'audit'`): el botón **Tancar** pasa a la cabecera, junto al título, y el modal tiene `max-height` de la ventana con scroll interno. Así ya no se sale de la pantalla ni con logs largos ni con zoom alto.
- Regla común para todos los modales: `max-height: calc(100dvh - 32px)` y `overflow: auto`, con `padding` en el fondo. Ninguno puede quedar más alto que la ventana.
- `templates/index.html` y `static/app.js`; sin cambios de backend ni de esquema.

## Siguiente

- Probarlo en el navegador con un `detalle` de auditoría muy largo y a 125-150 % de zoom.

## Bloqueos / preguntas

- No se ha podido verificar visualmente aquí: no hay Docker ni la app arrancada en este equipo.
