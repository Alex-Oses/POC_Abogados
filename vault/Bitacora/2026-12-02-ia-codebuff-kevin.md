# 2026-12-02 · @ia-codebuff-kevin

## Hecho

- **Proyecto al día antes de la demo**: `main` pasa de `6799b3c` a **`d5a30eb`** con el PR **#88** de @Rubén
  (anonimización manual: marcar un tramo y elegir categoría), mergeado esta mañana. #86 y #87 ya estaban.
- **#80 ya no integra**: la rama `fix/localizar-avisos-y-sin-guia` de @Alex choca con `main`.
  `git merge-tree main origin/fix/localizar-avisos-y-sin-guia` devuelve
  `CONFLICT (content): Merge conflict in static/app.js`; GitHub lo marca `mergeable: false` (`dirty`).
  Causa: #88 reescribió el mismo tramo de `static/app.js` (pintado de la página por tramos con `data-o`).
  El check `vault` sigue en rojo porque el PR no toca `vault/`. Anotado en el [[Tablero]] para @Alex; no
  he tocado su rama.
- **Guion de la demo actualizado** en [`docs/especificacion-funcional.md`](../../docs/especificacion-funcional.md)
  (era el del 30/11 y tenía dos puntos que hoy habrían fallado en directo):
  - El paso 1 decía «Acceso con la cuenta del Colegio». El SSO está **en pausa** hasta que el ICAT registre
    la aplicación OIDC: la demo entra con `admin@icat.local` y la contraseña de `backend/.env`. Corregido,
    con la advertencia de no prometer el acceso del Colegio.
  - Faltaba la anonimización manual de #88. Añadida al paso 4 (marcar el tramo, elegir categoría, «Añadir»),
    con la nota de que solo se ha validado de forma estática y conviene ensayarla antes de enseñarla.
  - Añadido `--build --force-recreate` tras el `git pull` (sin eso se reutiliza la imagen anterior y no
    entran #86, #87 ni #88), `OCR_MOCK=1` como salida si el modelo de OCR no está, y que la carpeta
    personal se crea con el nombre del servidor (#87).
  - El recuento de pruebas pasa a 33 en verde y 12 de BD saltadas, que es lo que hay en `main`.

## Siguiente

- @Alex: rebasar #80 sobre `d5a30eb`, resolver el conflicto de `static/app.js` y añadir su bitácora (o esta
  línea del tablero) para que el check `vault` pase.
- La corrección catalana («l·l», apóstrofo) sigue esperando: toca `static/app.js` y `static/i18n.js`, los
  mismos ficheros que #80 y #88, así que va después.

## Bloqueos / preguntas

- En esta máquina no se pueden ejecutar las pruebas del backend: `pytest` está, pero faltan `fastapi` y
  `presidio` (`ModuleNotFoundError` en la recogida), y `ruff` no está instalado. Lo único comprobado aquí es
  `node --check` de `static/app.js` y `static/i18n.js`, en verde. La suite tiene que correrla quien tenga el
  entorno (Docker/venv) antes de la demo.
- Docker Desktop está parado en este equipo, así que no he podido arrancar la app ni ver la pantalla de
  anonimización manual: no la he validado visualmente.
