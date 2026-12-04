# 2026-12-04 · @ia-opencode-ruben

## Hecho

- Rama `fix/stream-unico-y-arranque`.
- Arreglado el cuelgue del frontend al entrar y salir de un documento en transcripción: `followDoc` abría un flujo NDJSON (`/documents/{id}/stream`) por cada visita y **no cerraba el anterior**. Cada flujo dejaba una conexión viva (el navegador admite ~6 por origen), así que tras varias visitas la safata y los documentos dejaban de responder.
- Ahora solo hay **un flujo abierto**: al abrir otro documento o subir uno nuevo se aborta el anterior (`AbortController` + `stopFollow()`); el `AbortError` ya no se pinta como error del documento. El OCR no se detiene: la cola sigue en el servidor.
- `boot()` pide `/user/me` con tope de 10 s (`api(..., { timeout })` con `AbortSignal.timeout`/`AbortSignal.any`). Si el servidor no contesta, sale un aviso `api_timeout` con botón de reintentar en vez de dejar el logo girando para siempre.
- Claves nuevas `api_timeout` en CA y ES (`static/i18n.js`).

## Siguiente

- Probar con Docker en marcha: subir un PDF largo, entrar y salir de su progreso varias veces y comprobar que la safata sigue respondiendo y que solo hay un `/stream` abierto (pestaña Red).
- Confirmar en el entorno real si el `localhost:8010` reenvía todo el origen a `127.0.0.1:8000`; si no, usar directamente `:8000`.

## Bloqueos / preguntas

- Sin Docker ni BD en este equipo no se ha podido reproducir el cuelgue ni probar el flujo real; solo se ha validado la sintaxis de `static/app.js` e `i18n.js`.
