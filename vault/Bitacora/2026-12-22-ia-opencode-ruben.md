# 2026-12-22 · @ia-opencode-ruben

## Hecho

- Rama `fix/rapidocr-lineas-unclip` (desde `origin/main` `64082ef`).
- Causa de que la primera palabra («asociaciones.») del BOE p. 4 no se marcara: `rapidocr-onnxruntime` 1.4.4 (PP-OCRv4) omite esa línea con `unclip_ratio` 1.6 por defecto; no es un resto de caché del navegador ni de la transcripción. El `POST /locate` devolvía la caja de «Dicha asociación» porque era la única candidata aproximada.
- `backend/app/services/ocr.py`: `_lineas` acepta `ratio` (clave de caché por imagen y ratio) y `localizar_varios` reintenta una pasada con `unclip_ratio=2.2` solo si queda algún texto sin caja; con 1.4.4 recupera la línea «Alega que es una asociación… asociaciones.» y con 1.2.3 local también encuentra el plural.
- Tests: `test_lineas_pasa_unclip_ratio_a_rapidocr` y `test_localizar_varios_reintenta_con_otra_expansion_si_falta_la_linea`.

## Iconos de alineación

- Rama `fix/iconos-alineacion` (desde `origin/main`).
- `static/app.js`: los botones L/C/R/J de la barra de formato se sustituyen por iconos SVG de cuatro barras (izquierda, centro, derecha, justificar) y `st` lee la alineación del bloque de la selección para marcar el botón activo (`aria-pressed`).
- `templates/index.html`: estilos `.fmt button.ali` para centrar el SVG y heredar el color activo.
## ETA de la safata

- Rama `fix/eta-safata-marca-paginas` (desde `origin/main` `f48a2ab`).
- Causa: `/documents` ya devuelve `pages_done` en cada elemento, así que al recrear `S.docs` en `loadList` el objeto nuevo ya tenía `d.pages_done === done`; `marcaPaginas` no entraba en el `if` y dejaba `d.pagesAt` sin definir. Con `done > 0`, `etaSeg` tomaba `enCurso = 0` y la ETA no descontaba la página en curso (el tiempo transcurrido sí avanzaba porque `elapsedAt` se fija siempre).
- `static/app.js`: `marcaPaginas` conserva `pagesAt` del objeto anterior si `pages_done` no cambia y lo inicializa también cuando el objeto nuevo ya trae `pages_done` pero no `pagesAt`; al cambiar `pages_done` se reinicia la marca.
- Verificación con Node extrayendo `marcaPaginas`/`etaSeg`: ETA 80 → 77 → 75 en 5 s con el mismo `pages_done`, y se reinicia al completar página; `node --check static/app.js` ok.

## Cierres del tablero (22/12, @Rubén)

- El **registro de auditoría con filtros y paginación** (#141) y el **deshacer/rehacer del editor** (#140) quedan dados por buenos tras la prueba en el navegador.
- **Visor del 04/12** probado en Docker el mismo día; se cierra.
- **Despliegue**: el servidor de prueba no necesita conectar el frontend (redirección de puertos de VS Code); el de Azure quedó instalado y probado con `docker-compose.servidor.yml`, el de desarrollo y el de los monkey. Se cierran ambos.
- **SSO del ICAT**: no habrá registro OIDC porque es una POC. Queda documentado que la opción ideal sería el SSO (opción 1 de [[SSO del ICAT]]) y que el diseño está montado para soportarlo, pero se desarrolla con la opción actual (cuentas locales, opción 3) salvo que el ICAT decida lo contrario. Anotado en [[0009-identidad]].

## Pruebas

- `pytest backend/tests -q`: 199 passed, 13 skipped.
- `ruff check backend/app/services/ocr.py backend/tests/test_ocr_ollama.py` y `node --check static/app.js`: ok.
- Reproducida la imagen real de la página 4 con 1.4.4 y 1.2.3: las tres cajas salen correctas (`asociaciones.` ≈ `x=910,y=1242`; `asociaciones` ≈ `x=507,y=1418`; `procedimiento»;` ≈ `x=205,y=1442`). Integrado en `main` (`f48a2ab`) y confirmado por el usuario en el servidor.

## Siguiente

- Desplegar y comprobar visualmente en `localhost:8010` que la primera marca está sobre «asociaciones.» y las otras dos siguen bien; comprobar también los iconos de alineación de `fix/iconos-alineacion`.
- Desplegar `fix/eta-safata-marca-paginas` y comprobar en `localhost:8010` que la ETA de la safata baja cada segundo.

## Bloqueos / preguntas

- Ninguno.
