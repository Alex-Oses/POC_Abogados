# 2026-12-04 · @ia-claude-alex

## Hecho

- Rama `fix/visor-word-tablas-imagenes`, a partir de lo que Alex encontró al probar #117.
- Visor `#revisio` más parecido a Word: las tablas del OCR se pintan como tablas editables dentro del texto, en su tramo (`rango`), y ya no como un bloque de solo lectura debajo. `_tabla_visor` devuelve ahora `rango`.
- Imágenes dentro del texto, en su `offset`, con la misma posición horizontal y el mismo ancho relativo que en el escaneo (`bbox` / `ancho`). Los botones − + ↑ ↓ salen al pasar el ratón. No entran en el texto guardado (`plainOf`) ni en el HTML (`toHtml`).
- Al abrir desde la bandeja un documento que todavía se transcribe, entra directo a revisar la primera página hecha si ya hay alguna; si no, va al progreso.
- Probado en Docker, en la página 1 del documento de prueba: la imagen sale en su sitio. Tests: `73 passed, 12 skipped`.

## Siguiente

- Probar con un PDF que tenga tablas detectadas: no había ninguno.
- Probar la revisión en tiempo real con un OCR en marcha.
- Pendiente de antes: en una página con formato (`paginas_html`), el PDF no saca sus imágenes.

## Bloqueos / preguntas

- Ninguno.
