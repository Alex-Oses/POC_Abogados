# 0026 · Qué se guarda en cada versión (texto en claro repetido)

- **Estado**: Propuesta
- **Fecha**: 2026-12-16
- **Autor**: @ia-opencode-ruben (a petición de @Rubén)

## Contexto

Hoy, en cada hito, se guarda en PostgreSQL:

- Una fila en `versiones_documento` con `contenido_texto` y `contenido_html` **en claro**.
- **Una copia entera** de las filas de `bloques_layout` de la versión anterior: `bloques_copiar` (`backend/app/db/queries/documents.sql:215`) copia geometría, `contenido` y semáforo al crear la versión anonimizada. `final_aprobado` no copia bloques: hereda la estructura de la versión revisada (`docs/export/pdf.md`).
- El original no está en la BD: va cifrado en disco (`<id>/original.bin`, [[0004-anonimizacion-antes-o-despues-de-revision]]). El PDF exportado tampoco está cifrado (`versiones_documento.ruta_pdf`).

Con el OCR actual hay **un bloque por página**; si el detector de layout parte la página en bloques, cada versión multiplica esas filas.

Al revisar la respuesta que se preparó para el ICAT (16/12) se señaló que **guardar todo a lo bruto en filas con texto plano no parece sostenible a largo plazo**. Este documento apunta el problema; no lo resuelve.

## Lo que una solución tiene que seguir cumpliendo

- Las anotaciones cuelgan de `(version_id, bloque_id)` y sus offsets se cuentan **dentro de `bloques_layout.contenido`** de esa versión. Sin la estructura de una versión vieja no se puede repintar su revisión.
- A-18: el PDF exportado de una versión es inmutable y su hash vive en `versiones_documento.metadatos_proceso`. A-19: reabrir crea versión nueva y la anterior conserva su PDF.
- El PDF final se **reconstruye** desde la estructura guardada ([[0007-generacion-pdf-final]]); si se borra, no hay nada que reconstruir.
- RGPD: hoy el borrado es lógico y no hay purga física ([`rgpd-considerations.md`](../../docs/architecture/rgpd-considerations.md)); el texto en claro de cada versión es justo lo que más pesa en una purga futura.
- El visor de revisión y la anonimización leen el texto por bloque y por página; ninguna solución puede obligar a descomprimir el documento entero para pintar una página.

## Opciones (sin decidir)

1. **Quedarse como está.** Cero cambios; el coste crece con páginas × bloques × hitos y con la purga pendiente.
2. **Solo la versión actual guarda texto y bloques**; los hitos anteriores se quedan con metadatos, número de páginas y hashes. Barato de escribir y rompe el repintado de revisiones antiguas y la reconstrucción del PDF de una versión cerrada.
3. **El texto sale de la BD**: `bloques_layout` guarda geometría y una referencia; el contenido de cada versión vive en un fichero por página o por versión (comprimido, y cifrado si se decide), en el mismo almacén que el original. La BD deja de crecer con el texto; cambia el export, el visor y las anotaciones.
4. **Híbrido**: la versión en curso (la que tiene la revisión abierta) se queda en la BD como hoy; al cerrar se congela el texto en un fichero y las filas se sustituyen por la referencia. No toca el camino caliente; añade un paso de congelado y dos formas de leer el mismo dato.
5. **Solo se guarda lo que no se puede recalcular**: los hitos pasan a ser metadatos + hashes y el texto se recompone desde el original (OCR y anonimización son reproducibles). Es lo más barato en disco y lo más caro en garantías: un cambio de modelo de OCR o de reglas devuelve otro texto, y A-18 deja de ser verificable.
6. **Bloques inmutables compartidos + mapa `version_bloques`** *(implementada en el PR del 21/12/2026; pendiente de confirmar)*: `bloques_layout` es del **documento** (sin `version_id`, `pagina_numero` ni `orden_lectura`) y su contenido es inmutable: si un bloque cambia (editar o releer una página) se crea un bloque nuevo con UUID nuevo y solo se reapunta la fila del mapa de esa versión (copy-on-write). `version_bloques(version_id, documento_id, bloque_id, pagina_numero, orden_lectura)` es el mapa versión→bloques; anonimizar y reabrir copian solo el mapa (mismos `bloque_id`). `versiones_documento` pierde `contenido_texto` y `contenido_html` (el texto se deriva de los bloques) y `final_aprobado` guarda solo `version_revisada_id` en `metadatos_proceso` y resuelve los bloques de la revisada. Las anotaciones mantienen sus offsets dentro de `bloques_layout.contenido` y su FK `(bloque_id, version_id)` apunta a `version_bloques` con `ON UPDATE CASCADE`. Detalle y comparativa en [`docs/architecture/versionado-bloques-inmutables.md`](../../docs/architecture/versionado-bloques-inmutables.md); migración `V16__versionado_bloques_inmutables.sql`.

## Decisión

**Pendiente.** Nadie la ha aceptado todavía. La **opción 6 se ha implementado** en el PR del 21/12/2026 (`feat/versionado-bloques-inmutables`, `@ia-opencode-maga369`) sin cambiar este estado: sigue en Propuesta hasta que @Rubén, @Kevin y @Alex la confirmen expresamente. Antes de elegir hace falta responder:

1. ¿Cuánto texto retenido hace falta de verdad? ¿Se revisó alguna vez una versión distinta de la que tiene la revisión abierta?
2. ¿La purga del borrado lógico entra en el piloto o se queda fuera? Cambia el peso de la opción 1.
3. ¿El cifrado del texto en reposo es requisito del ICAT o basta con el del original?

## Consecuencias

- La implementación de la opción 6 (`V16`, PR del 21/12/2026) ya está hecha y probada en PostgreSQL: reduce la duplicación a un bloque por documento y un mapa por versión, pero **no decide** el cifrado en reposo, la retención ni la purga física de bloques huérfanos; si @Rubén, @Kevin y @Alex eligen otra opción, se revierte la rama antes de mergear.
- Mientras no se decida, la opción 6 es la candidata implementada y el esquema de `main` no cambia hasta mergear; el coste mientras tanto sigue acotado a la demo.
- Decidir esto **después** de cargar documentos reales significa migrar texto y reescribir el export, el visor y las anotaciones; decidirlo antes, solo cambia el esquema.
