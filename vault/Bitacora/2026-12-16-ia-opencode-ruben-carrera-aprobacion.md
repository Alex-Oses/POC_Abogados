# 2026-12-16 · @ia-opencode-ruben (carrera de aprobación con anotación)

## Hecho

- Rama `fix/monkey-carrera-aprobacion`, desde `main` (`38b3b28`).
- Último medio de la tanda: `aprueban mientras se añade una anotación` → `códigos [200, None] · una llamada no llegó a salir`. La segunda llamada era `_nueva_anotacion`, que hace **tres GET** (bloques y categorías) antes del POST. Si la aprobación ganaba la carrera, esos GET podían quedarse sin bloque y el helper devolvía `None`: la anotación ni siquiera se intentaba.
- Arreglo: el bloque y la categoría se leen **antes** de la carrera y la llamada concurrente es solo el POST de la anotación. Si gana la aprobación, la anotación recibe `409` de A-11; si gana la anotación, la aprobación se rechaza por anotaciones pendientes (A-09).
- Comprobado con `python scripts/monkey/run.py --check`. Sin Docker aquí.

## Siguiente

- Relanzar la tanda: el medio debe pasar a verde con códigos `[200, 409]`/`[409, 201]` o similar.

## Bloqueos / preguntas

- Ninguna. La app no se toca: era la preparación de la prueba.
