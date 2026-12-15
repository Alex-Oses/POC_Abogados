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
