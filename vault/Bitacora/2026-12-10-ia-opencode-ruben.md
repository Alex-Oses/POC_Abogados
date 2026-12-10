# 2026-12-10 · @ia-opencode-ruben

## Hecho

- **Segundos de la cola**: el tiempo transcurrido de una transcripción se quedaba congelado entre sondeos (el `elapsed_seconds` del servidor solo llega con `/progress`, y la lista se refresca cada 3 s con algo en marcha). Ahora `Queue` repinta cada segundo y muestra `elapsed + segundos desde que llegó la respuesta`. Cuando llega una respuesta nueva, `elapsedAt` se reinicia y el valor del servidor manda siempre, sin sumar de más.
- ETA y porcentaje siguen usando los datos del servidor: no se tocan.
- `static/app.js`; sin cambios de backend ni de esquema.
- **Quitar formato en tablas**: `execCommand('removeFormat')` no deshace una tabla, así que el ⨯ ahora hace el trabajo a mano: si la selección contiene una tabla entera, la cambia por un párrafo por fila con las celdas separadas por un espacio (el texto se queda; con el cursor dentro o media tabla, solo limpia el formato del texto). Después reselecciona lo nuevo y aplica `removeFormat` al resto.
- **Tamaño real en la barra**: el desplegable de tamaño usaba el tamaño del contenedor del ancla y solo pintaba valores de la lista; si el texto era de 13 o 15 px se quedaba en blanco. Ahora `tamSeleccion` mide el primer carácter de la selección y la opción se añade sola aunque no esté en la lista.
- **Tab escribe espaciado**: `Tab` en el editor inserta un tabulador (`insertText`) en vez de saltar el foco; `Mayús+Tab` sigue saliendo, para que el teclado no quede atrapado. El texto plano guarda el tabulador; en el PDF ReportLab lo colapsa a un espacio.
- **Ctrl+B/I/U sin mover el cursor**: los atajos de formato se aplican en el propio editor y se restaura la selección después, así que ni el cursor ni el desplazamiento cambian; el cambio pasa por el historial de la página.
- **Alineación** (L, C, R, J en la barra): se alinea el párrafo de la selección. En una página de texto plano el navegador alinearía la página entera, así que la línea se envuelve antes en un `<div>` (`formatBlock`); después se borra el `\n` que el bloque duplica para que el texto plano no gane líneas en blanco. `text-align` se admite en el saneador (`richtext.py`), viaja al HTML y el PDF pinta cada bloque en su `Paragraph` con su `alignment`; las celdas de tabla también lo respetan.
- **El contenedor no arrancaba** (`ModuleNotFoundError: No module named 'httpx'`): `backend/app/services/llm.py` importa `httpx`, pero estaba solo en el extra `dev` de `backend/pyproject.toml` y la imagen hace `pip install /app/backend` sin extras. Pasa a `dependencies` (es dependencia de ejecución: la usa el chat y `TestClient` de las pruebas) y sale del extra `dev`. Un solo fichero, sin cambios de código.
- **`/docs` legible**: los 59 endpoints llevan `summary` en español (antes Swagger titulaba con el nombre de la función: «Listar», «Editar Pagina») y su docstring, si lo había, sigue saliendo como descripción. El esquema declara el **Bearer** (`securitySchemes` + `security` global): sin eso el botón «Authorize» no existe y Swagger no puede llamar a nada; `/health` y el login se marcan sin token. Además el título de la API, una descripción y los 7 grupos con su descripción. Solo metadatos: ningún endpoint ni respuesta cambia. `backend/tests/test_routes_loaded.py` comprueba que toda operación tiene resumen único y que el Bearer y las dos excepciones están.

## Siguiente

- Comprobarlo en el navegador con un documento en `ocr_procesando`: el contador debe subir 1, 2, 3… y no dar saltos ni quedarse atrás cuando llega el sondeo.
- Probar el ⨯ con una tabla OCR convertida a tabla real: seleccionar entera, ⨯ y comprobar que quedan párrafos con el texto; luego Ctrl+Z debe devolver la tabla.
- Probar Tab, Ctrl+B y las cuatro alineaciones en una página de texto plano y en una con formato; ver el PDF exportado para confirmar que la alineación se pinta.

## Bloqueos / preguntas
- No verificado en navegador: en este equipo no hay Docker ni la app arrancada.
