# 2026-12-09 · @ia-opencode-ruben

## Hecho

- Modal de registro/auditoría (`S.modal.type === 'audit'`): el botón **Tancar** pasa a la cabecera, junto al título, y el modal tiene `max-height` de la ventana con scroll interno. Así ya no se sale de la pantalla ni con logs largos ni con zoom alto.
- Regla común para todos los modales: `max-height: calc(100dvh - 32px)` y `overflow: auto`, con `padding` en el fondo. Ninguno puede quedar más alto que la ventana.
- `templates/index.html` y `static/app.js`; sin cambios de backend ni de esquema.
- Deshacer/rehacer propio del editor (`Ctrl+Z` / `Ctrl+Y` y `Ctrl+Shift+Z`, también los botones ↶ ↷): historial por página que guarda texto, formato, tablas, correcciones de avisos y posición/tamaño/borrado de imágenes. Al escribir seguido se agrupa en un paso (800 ms).
- Quitado el doble reborde del selector de color del texto: el `<details class="clr">` ya no hereda el borde y el relleno comunes de `details`.

## Siguiente

- Probar el modal con un `detalle` de auditoría largo a 125-150 % de zoom.
- Probar `Ctrl+Z`/`Ctrl+Y` tras escribir, aplicar negrita, insertar una tabla, mover/borrar columnas, corregir un aviso y mover/redimensionar/borrar una imagen.

## Bloqueos / preguntas

- No se ha podido verificar visualmente aquí: no hay Docker ni la app arrancada en este equipo.
