# 2026-12-04 · @ia-claude-alex

## Hecho

- Rama `fix/visor-word-tablas-imagenes`, a partir de lo que Alex encontró al probar #117.
- Visor `#revisio` más parecido a Word: las tablas del OCR se pintan como tablas editables dentro del texto, en su tramo (`rango`), y ya no como un bloque de solo lectura debajo. `_tabla_visor` devuelve ahora `rango`.
- Imágenes dentro del texto, en su `offset`, con la misma posición horizontal y el mismo ancho relativo que en el escaneo (`bbox` / `ancho`). Los botones − + ↑ ↓ salen al pasar el ratón. No entran en el texto guardado (`plainOf`) ni en el HTML (`toHtml`).
- Al abrir desde la bandeja un documento que todavía se transcribe, entra directo a revisar la primera página hecha si ya hay alguna; si no, va al progreso.
- Probado en Docker, en la página 1 del documento de prueba: la imagen sale en su sitio. Tests: `73 passed, 12 skipped`.

- Segunda rama, `fix/imagenes-libres-tablas-transparencia`:
  - Imágenes libres en la hoja: se arrastran (cae en la línea más cercana y con el margen donde se suelta), se redimensionan desde la esquina y se quitan (✕) o recuperan. En `imagenes_layout` se guardan `w` (ancho como fracción de la columna), `x` (margen) y `borrada`, y el PDF los aplica. Sustituyen a `ancho_pct`.
  - El detector de imágenes descarta las manchas con 3 o más líneas de texto real dentro (`_lineas_dentro`): eran tablas.
  - Bordes de las celdas en negro, en el visor y en el PDF.
  - Texto del reverso transparentado: `ocr.sin_transparencia` blanquea antes del OCR el gris más claro que la tinta (corte ≤ 165). Una página que solo tenía transparencia se marca `pagina_en_blanco` y no se transcribe.
  - Tests: `77 passed, 12 skipped`.

- Tercera rama, `fix/tablas-columnas-relleno-capa`:
  - Tablas que el OCR deja alineadas en columnas (tabulador o 3+ espacios, 3+ filas): `tablas.bloques_columnas`, sin pasada extra del modelo. Antes la del horario (`8:00 – 15:30`) no se detectaba porque `parece_tabla` solo mira importes.
  - Los puntos de relleno de un índice («.....25» / «... 25») ya no cuentan como diferencia en la doble lectura.
  - Un PDF con texto seleccionable (≥ 30 caracteres de capa) se copia tal cual, sin modelo ni segunda lectura.
  - Tests: `79 passed, 12 skipped`, más uno nuevo de la capa. Sin reconstruir Docker ni volver a subir el PDF: Alex pidió parar las pruebas.

## Siguiente

- Ajustar `TINTA_MAX` si algún original con tinta muy clara pierde texto.

- Probar con un PDF que tenga tablas detectadas: no había ninguno.
- Probar la revisión en tiempo real con un OCR en marcha.
- Pendiente de antes: en una página con formato (`paginas_html`), el PDF no saca sus imágenes.

## Bloqueos / preguntas

- Ninguno.
