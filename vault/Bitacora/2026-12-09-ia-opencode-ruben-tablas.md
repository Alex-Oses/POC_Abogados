# 2026-12-09 · @ia-opencode-ruben (tablas)

## Hecho

- **Tablas de texto sin cifras no se detectaban**: el filtro barato `parece_tabla` solo aceptaba páginas con importes/horarios o líneas cortas **con cifras**, así que una tabla de 3 columnas de prosa (símbolo → cómo se lee → qué significa) nunca llegaba a preguntar al modelo y salía como texto plano.
- Nueva regla: en una ventana de 8 líneas, 5+ líneas cortas (≤5 palabras) junto a 1+ línea larga (≥8 palabras). Cubre las tablas de etiqueta + celda de prosa sin disparar en páginas de párrafos normales (todas las líneas largas).
- `bloques_otsl` → `ubicar` → `con_tabs` ya funcionaban: el fallo era solo la puerta de entrada. Test nuevo con una tabla inventada de 3 columnas y 5 filas que comprueba detección, celdas, tabuladores y reubicación al editar.
- **Filas separadas por línea en blanco**: si el OCR deja cada celda en su línea, una línea en blanco entre filas y pega dos celdas cortas («≡ Congruente con»), `rejilla` ahora reconstruye la tabla: cada tramo es una fila, el número de columnas sale del tramo más ancho y la celda pegada se parte por la etiqueta corta del principio (primer espacio fuera de paréntesis). El resto sale con tabulador entre columnas, enter entre filas y sin la línea en blanco.
- Test inventado de ese caso (5 filas, una con dos celdas pegadas) y test negativo: párrafos de prosa con líneas en blanco no se convierten en tabla.
- `backend/app/services/tablas.py`, `backend/tests/test_tablas.py`. Sin cambios de esquema.

## Siguiente

- Probar en la app con la captura real (tabla de congruencias) y con una página de prosa para confirmar que no se hacen llamadas de más.

## Bloqueos / preguntas

- No verificado con el modelo real: en este equipo no hay PaddleOCR-VL. La reconstrucción determinista cubre las filas separadas por línea en blanco; si el OCR partiera una celda de prosa en varias líneas dentro de una fila, este rescate no la reconstruye.
