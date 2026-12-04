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
- Pruebas de tablas e imágenes: `test_richtext` cubre tabla saneada + PDF; `test_tablas` cubre la recolocación tras editar; `test_export` cubre el ancho ajustado de la imagen.
- Tabla desde una selección: al pulsar «Insertar tabla» con texto seleccionado ya no se sustituye; se construyen las filas (una por línea) y las columnas según el espaciado (tabuladores, 2+ espacios, `|` o espacios simples si todas las líneas tienen las mismas palabras) y el texto queda dentro de cada celda. Con el cursor en una tabla salen los controles de columna: añadir a la derecha, borrar, mover izquierda/derecha y color de fondo (que el PDF también aplica con `BACKGROUND` en `richtext`).
- Solo admin: en la bandeja (y en la cola de OCR) aparece un botón «Eliminar» junto a «Reintentar» cuando el documento quedó en `Error de OCR` (`_err`); pide confirmación y llama al `DELETE /documents/{id}` que ya existía (estado `eliminado`, auditoría `DOCUMENTO_ELIMINADO`).
- Revisión: barra separadora arrastrable entre el original y el editor (25-80 % del ancho; también con ←/→ cuando tiene el foco). La columna de páginas se pliega con una pestaña que sobresale de su borde derecho; al ocultarla solo queda esa flecha. En la cabecera, el botón «Página siguiente» avanza una página (deshabilitado en la última). El reparto se mantiene mientras dure la sesión.
- Solo admin: el botón «Eliminar» aparece en todas las filas de la bandeja y del archivo, sea cual sea el estado del documento (ya no solo con «Error de OCR»); pide confirmación y llama al `DELETE /documents/{id}` que ya existía (estado `eliminado`, auditoría `DOCUMENTO_ELIMINADO`).
- Revisión: barra separadora arrastrable entre el original y el editor (25-80 % del ancho; también con ←/→ cuando tiene el foco) y la columna de páginas se puede ocultar/mostrar desde la cabecera. El reparto se mantiene mientras dure la sesión.
- Pantalla completa del original: el botón ⤢ del visor entra y sale de pantalla completa con la Fullscreen API (Esc también sale, y el estado se repinta) y el porcentaje de zoom pasa a ser un botón para volver al 100 %.
- La hoja del editor mantiene el ancho A4 (210 mm) al mover el separador: no se encoge ni refluye el texto. Si el panel queda más estrecho que la hoja, el panel hace scroll horizontal; en móvil (<900 px) sigue a ancho completo.
- ETA de la cola: media de segundos por página ya hecha (80 %) + la última página (20 %), por las que faltan. `/progress` añade `avg_page_seconds` y `last_page_seconds` leídos de `metadatos_proceso.paginas[n].tiempo`; en doble lectura ese `tiempo` ya suma las dos pasadas, así que no se multiplica. Sin cambios de esquema.
- Usuarios de desarrollo por rol: además del admin (tres roles), con `ENTORNO=desarrollo` el arranque siembra `transcriptor@<dominio>`, `revisor@<dominio>` y `trabajador1..4@<dominio>` (todos con transcriptor + revisor, sin admin) con la misma contraseña del admin; en `produccion` solo se siembra el admin. Sin cambios de esquema. `scripts/usuarios_dev.sh` saca esas cuentas de `backend/.env` (admin + usuarios de prueba).
- Tests: `test_sin_bd` cubre `_tiempos_ocr` (orden por página y descarte de las que no tienen tiempo) y la semilla de usuarios de desarrollo (admin + un usuario por rol + trabajador1..4 en desarrollo; solo el admin en producción); `test_richtext` cubre el fondo de columna de una tabla. Suite completa: `78 passed, 12 skipped`.
- Tablas y tabuladores: cuando el OCR detecta una tabla, `tablas.con_tabs` sustituye el hueco entre celdas por un tabulador y recoloca los tramos en el texto nuevo; la transcripción se copia en columnas y sigue casando con `vigentes` al editarla. En doble lectura se recalcula el diff con el texto tabulado. `test_con_tabs` comprueba filas, celdas vacías y offsets. Suite completa: `82 passed, 12 skipped`. Sin cambios de esquema.
- Tablas con una celda por línea: `parece_tabla` ya no exige 3 líneas numéricas seguidas; cuenta las que haya en una ventana de 6 y reconoce horarios (`9:00`). Así se lanza el reconocimiento de tabla en horarios etiqueta/valor y el editor reconstruye la rejilla en vez de dejarla como líneas sueltas. También el botón de la barra de formato se ve como **«Taula»/«Tabla»** y los colores de texto se abren en un desplegable al pulsar «A», dejando sitio a la tabla. Suite completa: `84 passed, 12 skipped`. Sin cambios de esquema.

## Siguiente

- Probar con Docker en marcha: subir un PDF largo, entrar y salir de su progreso varias veces y comprobar en la pestaña Red que no queda ninguna petición abierta (solo peticiones cortas cada 2 s).
- Repetir la prueba por `http://127.0.0.1:8000` (sin reenvío de VS Code) y por el puerto reenviado; si solo falla en el reenviado, el problema es el túnel, no la app.
- Probar en el visor: hoja A4, tabla insertada que sale en el PDF transcrito, tabla OCR que sigue tras corregir texto e imagen redimensionada/movida que cambia en el PDF.
- Probar la tabla desde selección: seleccionar varias líneas con columnas separadas por tabuladores/espacios, pulsar «Insertar tabla» y comprobar que el texto queda repartido en celdas; luego añadir, borrar, mover columnas y cambiar el fondo, y verlo en el PDF transcrito.
- Probar una tabla OCR, también una con una celda por línea (por ejemplo, un horario): al transcribir debe salir como tabla real, las celdas separadas por tabuladores (copiar a Excel las pega en columnas) y la tabla debe seguir saliendo en el PDF; editarla y validarla no debe perder la rejilla.
- Probar la barra de formato: el botón «Taula/Tabla» debe verse y abrir el desplegable de colores de texto solo al pulsar «A», sin perder la selección al elegir un color.
- Probar la barra separadora (arrastrar y teclado ←/→) y el botón «Páginas» para ocultar/mostrar la columna; comprobar que en móvil (`<900 px`) el separador no aparece y que al arrastrar la hoja del editor no cambia de tamaño (scroll horizontal si no cabe).
- Probar la barra separadora (arrastrar y teclado ←/→), la pestaña lateral para plegar/mostrar las páginas y el botón «Página siguiente»; comprobar que al plegar solo queda la flecha, que en la última página «Página siguiente» se deshabilita y que en móvil (`<900 px`) el separador no aparece y que al arrastrar la hoja del editor no cambia de tamaño (scroll horizontal si no cabe).
- Probar la pantalla completa del original (⤢): debe llenar la pantalla, salir con el mismo botón y con Esc, y el porcentaje debe volver al 100 % al pulsarlo.
- Probar el ETA con un documento largo (simple y doble lectura): comparar `~mm:ss` con el tiempo real de las últimas páginas; con menos de una página hecha no hay estimación.
- Probar que el admin ve «Eliminar» en cualquier documento (también aprobado/exportado, no solo en error) y que pide confirmación antes de borrarlo.
- Entrar con `transcriptor@icat.local` y `revisor@icat.local` (misma contraseña del admin) y comprobar que cada uno ve solo lo suyo; en el servidor (`ENTORNO=produccion`) esas cuentas no deben existir.

## Bloqueos / preguntas

- En el log del usuario, tras el `/stream` de las 07:31:45 no llega ninguna petición más del navegador (la safata sondea cada 3 s), mientras el servidor sigue contestando `/health`: el que se queda mudo es el cliente, no la API.
- Sin Docker ni BD en este equipo no se ha reproducido; validada la sintaxis de los JS y los tests sin BD (`4 passed`).
