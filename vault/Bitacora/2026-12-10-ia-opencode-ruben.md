# 2026-12-10 · @ia-opencode-ruben

## Hecho

- **Segundos de la cola**: el tiempo transcurrido de una transcripción se quedaba congelado entre sondeos (el `elapsed_seconds` del servidor solo llega con `/progress`, y la lista se refresca cada 3 s con algo en marcha). Ahora `Queue` repinta cada segundo y muestra `elapsed + segundos desde que llegó la respuesta`. Cuando llega una respuesta nueva, `elapsedAt` se reinicia y el valor del servidor manda siempre, sin sumar de más.
- ETA y porcentaje siguen usando los datos del servidor: no se tocan.
- `static/app.js`; sin cambios de backend ni de esquema.

## Siguiente

- Comprobarlo en el navegador con un documento en `ocr_procesando`: el contador debe subir 1, 2, 3… y no dar saltos ni quedarse atrás cuando llega el sondeo.

## Bloqueos / preguntas

- No verificado en navegador: en este equipo no hay Docker ni la app arrancada.
