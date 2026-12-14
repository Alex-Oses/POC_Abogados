# 2026-12-14 · @ia-opencode-ruben (monkey)

## Hecho

- Preparado el monkey test según [[Pruebas de mono (monkey testing)]], sin ejecutar ninguna sesión: rama `chore/monkey-preparacion`.
- `scripts/monkey/generar.py`: corpus de ficheros rotos (PDF vacío, truncado, cifrado, con JavaScript y de 1.000 páginas; PNG con color no soportado; JPEG con EXIF girado; ZIP renombrado a `.jpg`; SVG renombrado a `.pdf`) y textos extremos (10.000 caracteres, control, bidi, emoji). Escribe fuera del repo y `--check` se autocomprueba sin escribir.
- `scripts/monkey/sesion.py`: abre el informe de una sesión con commit, `docker compose ps` y la tabla del punto 6 del plan.
- `scripts/monkey/requirements.txt`: `schemathesis`, `hypothesis` y Playwright aparte, para no meterlos en la imagen de la app.
- `scripts/monkey/README.md`: entorno, cuentas, comandos por capa, orden de sesiones y qué hacer con los hallazgos.
- `docker-compose.monkey.yml` + `scripts/monkey/ejecutar.sh`: ejecución automática en una copia aislada. Proyecto de Compose `icat-monkey`, PostgreSQL en **tmpfs** (desaparece al parar), almacenamiento temporal, `127.0.0.1:8012` para verla en el navegador (sin chocar con 8010/8443) y sin leer `backend/.env`; `OCR_MOCK=1`, cuentas ficticias. El contenedor `monkey` espera a `/health`, entra como transcriptor, sube el corpus a `POST /transform/document`, fuzzea con schemathesis y escribe el informe en `salida-monkey/` (ignorada por git). Devuelve 1 si hay algún 5xx. La app real y su base de datos no se tocan.

## Siguiente

- Ejecutar la sesión 1 (contratos + subida) en el entorno Docker de desarrollo, con datos ficticios.
- Los 500 y las fugas que salgan, al [[Tablero]] como tarea; medios y leves, en lista aparte.

## Bloqueos / preguntas

- No se ha probado contra la app: aquí no hay Docker ni base de datos. `generar.py --check` y `sesion.py` (solo escribe el informe) sí se han ejecutado.
