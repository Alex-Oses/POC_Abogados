# 2026-12-04 · @ia-opencode-ruben

## Hecho

- Rama `fix/stream-unico-y-arranque`.
- El progreso de un documento ya no se sigue con un flujo NDJSON abierto durante todo el OCR: `app.js` sondea `/progress` cada 2 s y solo pide `/pages` cuando cambia `pages_done`. Cada petición es corta; el flujo largo se quedaba colgado en el reenvío de puertos de VS Code (después de abrirlo, el navegador no volvía a enviar ni una petición) y además retenía una conexión de BD por documento.
- También se sube sin NDJSON (202 y a la cola) y se sigue el progreso del mismo modo; se elimina `readNd`/`onEvent`.
- `/documents/{id}/stream` deja de depender de `connection`: antes la conexión del pool quedaba retenida todo el OCR.
- `boot()` pide `/user/me` con tope de 10 s (`AbortSignal.timeout`/`AbortSignal.any`). Si el servidor no contesta, sale un aviso `api_timeout` con botón de reintentar en vez de dejar el logo girando para siempre.
- Clave nueva `api_timeout` en CA y ES (`static/i18n.js`).
- Recuperado el acceso a revisar mientras se transcribe: en la vista de progreso, las páginas ya transcritas son enlaces a `#revisio` (y desde ahí se vuelve con «Transcrivint →»). El backend ya admitía editar/validar en `ocr_procesando`; faltaba la navegación. Al validar no salta a una página que aún no está transcrita. Aviso en el subtítulo y `.tile.done` con cursor/mano.
- Rama `feat/revisio-ampla-i-full-a4`.
- `#revisio` usa más ancho: `main:has(.rev)` sube a `min(1760px, 96vw)`.
- La hoja del visor es A4 (210 mm) y toma la proporción real de la página (`--ratio` con `ancho`/`alto` del OCR); en pantallas estrechas vuelve a ancho completo.
- Reparto de la revisión: el original pesa más que el editor (`120px 1.2fr 1fr`, el editor queda ~10 % más estrecho) y el original llena su columna. Botones de zoom (−, %, +, 100 %) sobre el original: 50–300 % en pasos de 25, con la cabecera fija al desplazar.
- Tablas: `richtext` admite `table/thead/tbody/tr/td/th` con `colspan`/`rowspan`, y el texto plano separa celdas con tabulador y filas con salto. El PDF reconstruye las tablas del editor con `richtext.a_flowables` (párrafos + tablas), no dentro de un párrafo.
- Barra del editor: botón «Insertar tabla» (2×2; las celdas se editan como texto normal).
- Las tablas detectadas por el OCR ya no se pierden al corregir el texto: cada celda guarda su texto y `tablas.vigentes` recoloca la tabla en el texto nuevo. El visor deja de ocultarlas en cuanto hay edición.
- Imágenes: el revisor puede hacerlas más grandes/pequeñas y moverlas arriba/abajo (offset de párrafo). Ajustes en `metadatos_proceso.imagenes_layout` por página; `PATCH /pages/{n}` acepta `imagenes`, y el PDF transcrito aplica tamaño y posición. Sin flujo de texto alrededor.
- Tests: `test_richtext` cubre tabla saneada + PDF; `test_tablas` cubre la recolocación tras editar; `test_export` cubre el ancho ajustado de la imagen. Suite completa: `73 passed, 12 skipped`.
- Solo admin: en la bandeja (y en la cola de OCR) aparece un botón «Eliminar» junto a «Reintentar» cuando el documento quedó en `Error de OCR` (`_err`); pide confirmación y llama al `DELETE /documents/{id}` que ya existía (estado `eliminado`, auditoría `DOCUMENTO_ELIMINADO`).

## Siguiente

- Probar con Docker en marcha: subir un PDF largo, entrar y salir de su progreso varias veces y comprobar en la pestaña Red que no queda ninguna petición abierta (solo peticiones cortas cada 2 s).
- Repetir la prueba por `http://127.0.0.1:8000` (sin reenvío de VS Code) y por el puerto reenviado; si solo falla en el reenviado, el problema es el túnel, no la app.
- Probar en el visor: hoja A4, tabla insertada que sale en el PDF transcrito, tabla OCR que sigue tras corregir texto e imagen redimensionada/movida que cambia en el PDF.

## Bloqueos / preguntas

- En el log del usuario, tras el `/stream` de las 07:31:45 no llega ninguna petición más del navegador (la safata sondea cada 3 s), mientras el servidor sigue contestando `/health`: el que se queda mudo es el cliente, no la API.
- Sin Docker ni BD en este equipo no se ha reproducido; validada la sintaxis de los JS y los tests sin BD (`4 passed`).
