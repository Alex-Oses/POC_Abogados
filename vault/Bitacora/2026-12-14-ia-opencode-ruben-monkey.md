# 2026-12-14 · @ia-opencode-ruben (monkey)

## Hecho

- Preparado el monkey test según [[Pruebas de mono (monkey testing)]], sin ejecutar ninguna sesión: rama `chore/monkey-preparacion`.
- `scripts/monkey/generar.py`: corpus de ficheros rotos (PDF vacío, truncado, cifrado, con JavaScript y de 1.000 páginas; PNG con color no soportado; JPEG con EXIF girado; ZIP renombrado a `.jpg`; SVG renombrado a `.pdf`) y textos extremos (10.000 caracteres, control, bidi, emoji). Escribe fuera del repo y `--check` se autocomprueba sin escribir.
- `scripts/monkey/sesion.py`: abre el informe de una sesión con commit, `docker compose ps` y la tabla del punto 6 del plan.
- `scripts/monkey/requirements.txt`: `schemathesis`, `hypothesis` y Playwright aparte, para no meterlos en la imagen de la app.
- `scripts/monkey/README.md`: entorno, cuentas, comandos por capa, orden de sesiones y qué hacer con los hallazgos.

## Siguiente

- Ejecutar la sesión 1 (contratos + subida) en el entorno Docker de desarrollo, con datos ficticios.
- Los 500 y las fugas que salgan, al [[Tablero]] como tarea; medios y leves, en lista aparte.

## Bloqueos / preguntas

- No se ha probado contra la app: aquí no hay Docker ni base de datos. `generar.py --check` y `sesion.py` (solo escribe el informe) sí se han ejecutado.
