# 2026-12-17 · @ia-opencode-ruben (excluir ficheros del monkey)

## Hecho

- Rama `feat/monkey-excluir-ficheros`, desde `main`.
- Nueva variable `MONKEY_EXCLUIR` (nombres o trozos de ruta separados por comas) que `scripts/monkey/run.py` aplica en `subir_corpus`: los ficheros que casan no se suben (`pdf_100_paginas.pdf`, `tabla_1000_filas.pdf`, etc.). El informe indica en la cabecera qué se ha excluido y el JSON lo guarda en `excluidos`.
- Pasada por `docker-compose.monkey.yml` y documentada en `scripts/monkey/README.md` y la cabecera de `scripts/monkey/ejecutar.sh`, con el ejemplo para la tanda real:
  `MONKEY_EXCLUIR=pdf_100_paginas.pdf bash scripts/monkey/ejecutar.sh real`.
- Autocomprobación en `run.py --check` para `_excluida`; `python -m py_compile` y `--check` en verde.
- `MONKEY_MANTENER=1` ahora deja de verdad la app encendida al terminar: antes `docker compose up --abort-on-container-exit` paraba los contenedores aunque el trap no los borrara. En ese modo se construyen las imágenes, se levantan `db`, `app`, `stub` y `preview` con `up -d`, y el test corre en un contenedor desechable con `run --rm --no-deps monkey`; al acabar imprime la URL, el usuario de prueba y el `down -v` para parar.
- `scripts/monkey/COMANDOS.md`: solo comandos del monkey con sus opciones (mocks/real, exclusiones, mantener encendida, espera, UI, enorme, fuzz, puerto y limpieza). Enlazado desde el README.

## Siguiente

- Medir la tanda real con el corpus recortado (sin el PDF de 100 páginas ni, si se quiere, las tablas de 1.000 filas) y ajustar `MONKEY_ESPERA_OCR`.

## Bloqueos / preguntas

- Sin Docker en local no se ha lanzado el compose; el cambio solo se ha comprobado con `--check`.
