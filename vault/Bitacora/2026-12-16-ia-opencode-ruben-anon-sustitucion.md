# 2026-12-16 · @ia-opencode-ruben (anonimizar: la sustitución larga no cabía)

## Hecho

- Rama `fix/anonimizar-sustitucion-larga`, desde `main` (`187220b`).
- **El grave de la tanda del 16/12**: anonimizar la línea de 4.000 caracteres devolvía `500` con `StringDataRightTruncation: value too long for type character varying(500)`. Con `modo: censurar`, `sustitucion()` (`backend/app/services/anonymize.py:85`) devuelve **un `█` por cada carácter** del original, y `anotaciones_entidad.texto_sustitucion` era `VARCHAR(500)`. `texto_original` ya era `TEXT`: solo fallaba la sustitución.
- Arreglo: la columna pasa a `TEXT` en `V6` de PostgreSQL y de MariaDB. Sin tocar lógica: el export y el visor siguen leyendo `texto_sustitucion` y las decisiones confirmadas lo siguen exigiendo (devolver `NULL` habría roto `decidir`, que responde `422`).
- Esto explica también los dos «graves» de interfaz de la misma tanda: `anonimizacion_texto_largo` y `dos_a_la_vez` abren ese mismo documento y esperan `.anon .doc`, que nunca aparece porque el `POST /anonymize` moría con `500`.
- Prueba nueva en `backend/tests/test_anonymize_sin_bd.py`: `censurar` sobre 4.000 caracteres devuelve 4.000 `█`. `pytest tests`: 114 pasan, 12 saltan.

## Siguiente

- Relanzar la tanda: deben caer los tres graves (el de anonimizar y los dos de interfaz).

## Bloqueos / preguntas

- **La columna se ha cambiado en la migración, no con un `ALTER`.** Una base de datos ya creada (la del servidor) sigue con `VARCHAR(500)` hasta que se recree o se le aplique a mano `ALTER TABLE anotaciones_entidad ALTER COLUMN texto_sustitucion TYPE TEXT;`. Es la misma regla que se usó con `V15` (se edita la migración y se recrea); si el servidor tiene datos que conservar, hace falta el `ALTER`.
- Con `TEXT`, una entidad de 4.000 caracteres guarda 4.000 `█` en la fila. Es tolerable, pero es el mismo tema de [[0026-que-guarda-cada-version]]: quizá «censurar» no debería materializar el relleno y los lectores deberían calcularlo desde los offsets (ya lo hacen cuando la sustitución es nula). No se cambia aquí para no romper `decidir`.
