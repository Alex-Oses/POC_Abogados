# 2026-12-03 · @ia-claude-alex

## Hecho
- `services/llm.py`: cliente mínimo de Spark AI (API compatible OpenAI, modelo `qwen32`). Quita los bloques `<think>` de Qwen3.
- Chat: `POST /api/v1/chat` y `GET /api/v1/chat/estado`; widget flotante abajo a la izquierda en todas las pantallas. Si hay documento abierto, lo pasa como contexto (recortado a 24.000 caracteres).
- Justicia gratuita: `jg.con_ia` pide a Qwen un resumen y los mismos datos en JSON. La IA completa o corrige los datos de las regex; el DNI se vuelve a validar con la letra. Si la IA falla, se quedan las regex y se muestra el aviso.
- Config: `LLM_URL`, `LLM_API_KEY`, `LLM_MODEL` en `backend/.env.example`. Sin clave no cambia nada.
- Tests: 2 nuevos en `test_jg.py` (con el LLM simulado).

## Siguiente
- Probar con la clave real y medir cuánto tarda Qwen en arrancar en frío.
- Si los expedientes pasan de ~24.000 caracteres, resumir por trozos.

## Bloqueos / preguntas
- Ver Preguntas abiertas: datos que salen al servidor del instituto.

## Hecho (tarde): preparado para la presentación
- Revisión de código del cambio de IA y arreglos: la llamada a Qwen va fuera de la transacción (no agota el pool), máximo 2 llamadas a la vez (429 si no), la IA solo rellena datos que las regex no encontraron y se marcan con «IA», números en formato español, tipos raros descartados, uso del chat auditado (`IA_CONSULTA`), errores de Spark sin el HTML del servidor, conversación recortada a 16.000 caracteres.
- Modelo arrancando (409/502/504): mensaje claro «el modelo se está iniciando».
- `scripts/arrancar_sin_docker.bat`: portátil Windows sin Docker ni admin (PostgreSQL portátil en `tools/`, datos en `pgdata/`, OCR simulado si no hay Ollama). Probado desde cero en una copia del repo.
- Servidor: `docker-compose.servidor.yml` pasa `LLM_*`; `.env.example` en la raíz con solo `LLM_API_KEY` por rellenar.
- Test `test_flujo_completo` arreglado: dependía del número de eventos `queue`.
- Prueba completa en Docker con Playwright: login, subida, OCR, revisión, JG, chat, anonimizar, exportar, archivo e informes OK. Qwen respondió una vez (29 s); el resto, el servidor de Spark AI daba 502/504 y la app lo mostró bien.

## Bloqueos / preguntas (tarde)
- El servidor Spark AI del centro no es estable hoy: no se puede contar con la IA en la demo; la app funciona igual sin ella.

## Hecho (servidor)
- PR #95: `scripts/arrancar_servidor.sh` crea el `.env` de la raíz la primera vez y guarda ahí `LLM_API_KEY` (de la variable de entorno, de `backend/.env` o preguntando). Después arranca `docker-compose.servidor.yml`. Se mergeó sin entrada en la bóveda y el check `vault` falló; esta entrada lo corrige.

## Hecho (prueba en portátil sin Docker)
- `arrancar_sin_docker.bat` probado de verdad en el portátil de Alex, con OCR real (Ollama). Fallaba al descomprimir PostgreSQL: con Git for Windows en el PATH, `tar.exe` era el GNU tar de Git. Ahora usa `System32\tar.exe` y `curl.exe`, y no vuelve a descargar el zip si la extracción falla. Segundo arranque en 13 s.
- Causa de los fallos de Qwen en el resumen de JG: el proxy de Spark AI corta a los 60 s sin datos (504). La llamada va ahora en streaming: resumen correcto en 92 s.
- Si Spark AI falla (timeout, 409, 5xx), la app avisa de que el problema es del servidor de IA del instituto y no de la aplicación: aviso dentro del chat (sin toast de error) y en la tarjeta de JG, en catalán y castellano.
## Hecho (tablas)
- Comparado el plan de tablas de Rubén (#100, decisión 0022) con PaddleOCR-VL `Table Recognition:` en 6 casos con tabla conocida. En escaneos torcidos o sin líneas, las vías ligeras dan 0 % y PaddleOCR-VL 89-100 %. Decisión 0023 en **Propuesta**: detector PaddleOCR-VL, resto del plan de 0022 igual.
- Implementado: `services/tablas.py`, segunda pasada solo en páginas con pinta de tabla (~5 s más), celdas como tramos del texto del OCR, export con `reportlab.Table` y anonimización por celda. Probado con OCR real: nómina 8×5 y IRPF sin líneas 6×3 perfectas en el PDF.

- Con capa de texto se usa primero `pdfplumber` (0,02-0,28 s, sin modelo); si no sirve, PaddleOCR-VL. Dependencia nueva: `pdfplumber>=0.11`.

## Siguiente (tablas)
- @Rubén: revisar la 0023 frente a tu 0022. Pendiente: dibujar la tabla en el visor (fase 3) y celdas combinadas.

## Hecho (interfaz)
- Quitado el botón flotante «Guia de la demo» (componente `Guide`, su CSS y los textos ca/es), a petición de Alex.

## Hecho (avisos del visor)
- PR #80 (del 30/11) actualizado con `main`: queda solo la búsqueda aproximada de avisos (difflib, umbral 0,7) para que las lecturas dudosas tengan recuadro aunque no coincidan letra a letra con RapidOCR. Lo de la guía ya estaba quitado en #102.

## Hecho (pruebas de tablas)
- `pruebas/18-23`: nómina e IRPF con tabla en digital, escaneo limpio, torcido con ruido y sin líneas; los genera `scripts/generar_pruebas.py`.
- Las dos pasadas del modelo a veces difieren en una letra («dedicibles»/«deducibles») y la tabla se descartaba. Ahora la celda se busca también por parecido (>= 0,8) cerca de la anterior; el texto que se pinta sigue siendo el del OCR. Los 6 casos salen como tabla.

## Hecho (imágenes y límite de subida)
- Imágenes de la página (fotos, firmas, sellos): `services/imagenes.py`. PDF digital: `pdfplumber` (exacto). Escaneo: OpenCV sobre la tinta que no es texto (cajas de RapidOCR que aparecen en la transcripción), sin rejillas ni bordes. Se colocan detrás de la línea que tienen encima.
- PDF anonimizado y vista previa: rótulo «[Imagen]», ningún píxel del original. PDF transcrito: el recorte. Probado con OCR real (`pruebas/24`, `25`): sello y firma en su sitio; sin falsos positivos en las pruebas de tablas y escaneos.
- Límite de subida de 20 a 50 MB: config, `.env.example`, frontend (`MAX_MB`), textos y Caddy (55 MB).

## Hecho (tablas en el visor)
- Fase 3 del plan de tablas: debajo del texto de la página, bloque de solo lectura «Tabla detectada 8×5 · origen» con la tabla tal como sale en el PDF. Las celdas salen del mismo texto; si se edita, deja de mostrarse (huella). `GET /pages` y los eventos de la subida llevan `tablas`. Probado en el navegador con OCR real (`pruebas/20`).

## Hecho (tablas: varias por página y combinadas)
- Tests con BD sobre main: 77/77.
- Varias tablas por página (pdfplumber y PaddleOCR-VL), cada una ubicada detrás de la anterior; el export ya no usa solo la primera.
- Celdas combinadas en horizontal (OTSL `lcel`): se guardan como `spans` y se pintan con `SPAN` en el PDF y `colSpan` en el visor. Las filas de una sola celda a todo lo ancho (títulos) siguen cortando la tabla. Combinadas en vertical: celda vacía.
- `pruebas/26`: dos tablas y cabecera combinada. Con el modelo real: 5×3 con «Importes» sobre dos columnas y 3×3.

## Hecho (servidor en Docker en el portátil)
- Probado `docker-compose.servidor.yml` en el portátil de Alex: un PDF de 40+ páginas se quedaba en «pendiente» en la página 3 porque Ollama devolvió 500 (`cancel task` a mitad de generación). `_generar` reintenta hasta 2 veces con 5xx; 404 y demás siguen fallando a la primera.
- RapidOCR no cargaba dentro de la imagen (`libxcb.so.1`): el Dockerfile instala `libxcb1 libgl1 libglib2.0-0`. Sin él no había recuadros de avisos ni detección de imágenes en escaneos dentro de Docker.
- Seguía fallando la página 3 del pliego: Ollama devuelve `prediction aborted, token repeat limit reached` (el modelo se repite con filas de puntos y texto del reverso transparentado). Ahora ese error no gasta reintentos: se relee una vez con `repeat_penalty` 1.3 (la página sale bien en 11 s) y, si aun así falla, la página queda en «Revisar» con aviso `ocr_bucle` y el documento sigue.

## Visor: imágenes y tablas en el panel de texto

- `GET /pages` y los eventos de subida llevan `imagenes` (solo la caja) y `tablas_caducadas`.
- El visor muestra cada foto/firma/sello detectado como recorte SVG de la imagen de la página, debajo del texto.
- Las tablas ya se ven también en páginas con formato; si el texto se editó y la tabla dejó de valer, sale un aviso en vez de nada.
- Pendiente: probarlo en el navegador con `pruebas/24-25` y `18-23`.

## Visor: hoja de papel con un solo scroll

- Texto, tablas e imágenes dentro de una «hoja» blanca (fondo gris, sombra, márgenes): un solo scroll. Antes el texto quedaba en una línea con scroll propio.
- Recortes de imagen a tamaño real (150→96 ppp, tope 480×220 px).
- Detector (escaneos): descarta cajas más de 6 veces más largas que anchas (tiras de texto girado en el margen). Vale para documentos nuevos o retranscritos.
