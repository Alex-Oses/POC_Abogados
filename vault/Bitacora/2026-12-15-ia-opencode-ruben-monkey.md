# 2026-12-15 · @ia-opencode-ruben (monkey)

## Hecho

- Rama `feat/monkey-ui`, desde `main` (`97756a8`, el PR #160 ya fusionado). Sin ejecutar el monkey (aquí no hay Docker).
- **Interfaz de verdad** (`scripts/monkey/ui.py`): Chromium sin pantalla contra la app del compose de mono. Login por el formulario, subida por `#pdfFile`, espera al OCR y a la revisión; anonimización del PDF con una línea de 4.000 caracteres sin espacios, midiendo cuántos píxeles se sale la página; dos pestañas (trabajador1 y trabajador2) pulsando la misma entidad. Recoge los `pageerror` de JavaScript.
- **Evidencia**: cada hallazgo medio o grave deja un **PNG** en `salida-monkey/`, enlazado desde la tabla del informe y anotado en el JSON. La prueba de los dos revisores deja **traza** de Playwright solo si falla (`playwright show-trace`). Capturas y trazas se borran con el resto de artefactos (decisión [[0025-monkey-test-aislado]]).
- **Runner** `run.py`, los cinco fallos de la tanda del 15/12:
  1. el esperado se buscaba por nombre de fichero y el manifiesto usa `familia/fichero`: ahora por ruta, así que las 88 filas de tortura dicen algo;
  2. el fuzz nunca ejecutaba (`--max-examples` no existe en schemathesis 3.x): `--hypothesis-max-examples`;
  3. el modo estaba fijo en `simple`: ahora `doble`, el de la app;
  4. un 202 solo significa «encolado»: se espera al estado final del OCR de cada documento (`MONKEY_ESPERA_OCR`);
  5. los 7 nombres hostiles llevaban los mismos bytes y 6 daban 409 duplicado: ahora `pdf(1 + i)`.
- **Permisos** (`roles`): sin sesión y transcriptor contra `/reviews`, `/documents/{id}/reviews` y `/documents/{id}/annotations` (deben dar 401/403); revisor y admin contra `/reviews` y `/admin/users`.
- **Concurrencia** (`carreras`), con dos clientes reales sobre el mismo documento: dos `PATCH` a la misma página, dos `POST …/reviews` y dos `claim` simultáneos. Que los dos ganen es grave: la base quedaría en un estado que la app no sabe pintar. También se crea a mano una anotación que cubre los 4.000 caracteres, para que la interfaz tenga algo que pintar.
- **Imagen del monkey**: Chromium con sus librerías (`playwright install --with-deps chromium`), `PLAYWRIGHT_BROWSERS_PATH` fijo y `HOME=/tmp` (el contenedor va `read_only`). Interruptores nuevos en el compose: `MONKEY_UI`, `MONKEY_ESPERA_OCR`.
- **CSS**: `overflow-wrap:anywhere` en `.pop`, `.anon .doc` y `.msg`, y `.pop` con `max-height` y scroll; las etiquetas de los botones del aviso de doble lectura se cortan a 80 caracteres. Es el bug confirmado: en Revisió, `alt` entero dentro de un `.btn` con `white-space:nowrap` sacaba la página de la pantalla.
- `ejecutar.sh` acepta `real`/`mock` y lee `MONKEY_REAL` y las claves de los `.env` (el de la raíz gana), sin exportar nada a mano.
- README y `run.py --check` (clasificación de gravedad) al día.

## Siguiente

- Lanzar en el servidor: `bash scripts/monkey/ejecutar.sh` y revisar el informe con las capturas.
- Si sale medio el árbol cíclico (`estructura/pdf_kids_ciclico` responde 202) o alguno de permisos, al Tablero.
- Queda del plan: suite de anonimización (6 modos y comprobador de fugas), justicia gratuita y el resto del monkey de interfaz (zoom 400 %, red caída, clics aleatorios, `axe-core`).

## Bloqueos / preguntas

- No se ha ejecutado nada contra la app: aquí no hay Docker. Validado en local con `py_compile`, imports, `generar.py --check`, `run.py --check` y el YAML de los dos compose.
- El tag `alpine/socat:1.8.0.0` del `preview` sigue sin verificar.
- Chromium añade ~400 MB a la imagen del monkey; si molesta, `MONKEY_UI=0` lo salta.

## 2026-12-15 (segunda parte) · carreras

### Hecho

- Ampliadas las pruebas de concurrencia de `run.py` de 4 llamadas sueltas a **26 casos** (`_carrera`):
  - subidas: el mismo fichero dos veces (debe quedar uno) y el mismo nombre con otro contenido (deben quedar dos);
  - OCR: dos cancelaciones, dos reintentos, dos borrados, borrado mientras otro edita;
  - edición: dos ediciones de la misma página, dos relecturas (`/pages/{n}/ocr`), dos exportaciones y exportación mientras se edita;
  - revisión: dos anonimizaciones, dos exportaciones del anonimizado, dos aperturas, dos `claim`, dos `assign`, cierre con la misma marca `If-Match`, dos reaperturas y `claim`+`assign` sobre la revisión nueva;
  - anotaciones: dos decisiones sobre la misma, decisión y borrado, dos borrados, y aprobación mientras se añade una anotación (A-09);
  - sistema: dos cambios de la misma clave de configuración, dos cierres de sesión, dos preguntas a la IA y dos comprobaciones de justicia gratuita.
- Cada carrera se valora por **lo que queda en la base** (versiones, revisiones, dueño, decisión final, documento borrado), no solo por el código HTTP. 5xx o conexión cortada es grave; ganar dos donde solo puede ganar uno (dos revisiones abiertas, dos cierres, dos versiones o dos documentos idénticos) también.
- Los tokens se guardan por cuenta (`cabeceras_de`): el login cuesta un bcrypt y el tope por IP es de 10.
- `generar.py` gana `pdf_marca`, para que dos subidas simultáneas puedan tener bytes distintos sin chocar con el corpus.
- `Dockerfile`: `python:3.12-slim` no trae `libatomic1` y el Node que lleva dentro el driver de Playwright no arranca sin ella (`exit code 127` al construir). Se instala antes de `playwright install --with-deps chromium`.
- README con la tabla de las 24 carreras y `run.py --check` al día.

### Bloqueos / preguntas

- Dos cosas no se pueden provocar de forma fiable con el OCR simulado y quedan como «no aplica» si el orden no acompaña: cancelar con el documento aún en cola (el mock termina en menos de un segundo) y el estado intermedio del reintento.
- Las carreras se lanzan en hilos, así que dependen del pool de conexiones y del `threadpool` de FastAPI; con un solo worker ya chocan de verdad. Con `workers > 1` hay más ventana y más posibilidades de destapar la carrera.

## 2026-12-15 (tercera parte) · primera tanda en el servidor

### Hecho

- El runner se caía en la carrera de A-09 (`aprueban mientras se añade una anotación`) con `AttributeError: 'NoneType' object has no attribute 'status_code'`: `_nueva_anotacion` devuelve `None` cuando no encuentra bloque o categoría, y `_codigos` daba por hecho que toda llamada vuelve con una respuesta. Ahora usa `getattr` y esa carrera se anota como media («una llamada no llegó a salir») en vez de tumbar toda la tanda. Un 5xx o una excepción siguen siendo graves.
- Corpus base: el PDF de 1.000 páginas baja a **100** (`pdf_100_paginas.pdf`) y el de **2.000 páginas de tortura se elimina** (`estructura/pdf_2000_paginas.pdf`): eran los dos documentos que se comían el tiempo de la tanda sin destapar nada nuevo.
- `run.py --check` cubre los dos casos nuevos (llamada con `None` y `_codigos`).

### Bloqueos / preguntas

- Con los dos PDF gigantes fuera, el documento más caro de la tanda pasa a ser el de 100 páginas del corpus base; `MONKEY_ENORME=1` (500 MB) sigue siendo opcional.
- El arreglo de `libatomic1` no entró en `main` con el PR #161: va aparte en el PR #162.
