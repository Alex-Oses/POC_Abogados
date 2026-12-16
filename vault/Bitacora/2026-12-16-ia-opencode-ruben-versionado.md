# 2026-12-16 · @ia-opencode-ruben (qué guarda cada versión: apuntado el problema)

## Hecho

- Va en la rama del informe del SSO (`docs/investigacion-sso`, PR #167) por indicación de @Rubén, aunque no tenga que ver con el SSO.
- **El problema**: al revisar la respuesta que se había preparado para el ICAT (16/12) se señaló que guardar todo a lo bruto en filas con texto plano no es sostenible a largo plazo. Comprobado en el código: cada hito guarda `versiones_documento.contenido_texto` y `contenido_html` en claro, y la versión anonimizada **copia todas las filas** de `bloques_layout` de la anterior (`bloques_copiar`, `backend/app/db/queries/documents.sql:215`); `final_aprobado` no copia bloques. Con el OCR actual hay un bloque por página; si el layout parte la página, se multiplica.
- Nueva decisión **en propuesta** [[0026-que-guarda-cada-version]]: qué hay que seguir cumpliendo (offsets por bloque y versión, A-18/A-19, PDF reconstruible, RGPD, lector por página) y **cinco salidas sin elegir**: quedarse igual; solo la versión actual con texto; texto fuera de la BD con referencia; híbrido (congelar al cerrar la revisión); o solo metadatos y hashes recomponiendo desde el original.
- Sin tocar código, migraciones ni contrato: mientras siga en propuesta, la BD es la misma.
- Actualizado lo que afirmaba el modelo sin decirlo: [[Base de datos]] (sección nueva, pendiente de decidir), `docs/pendientes.md` (riesgo 6), `docs/architecture/rgpd-considerations.md` (§1, minimización) y dos líneas en el [[Tablero]] (pendiente y pregunta abierta a @Rubén y @Kevin).

## Siguiente

- Que @Rubén y @Kevin contesten las tres preguntas de 0026 antes de cargar documentos reales: decidirlo después obliga a migrar texto y reescribir export, visor y anotaciones.

## Bloqueos / preguntas

- No he medido el peso real por documento (páginas × bloques × hitos): no hay una BD de desarrollo con documentos reales a mano y el corpus del monkey es sintético. La decisión no depende solo del número, pero el número ayuda a ponerla en prioridad.
- Tampoco he comprobado si alguna vez se consultó una versión antigua que no fuera la que tiene la revisión abierta; de eso depende que la opción 2 (solo la versión actual) sea viable.
