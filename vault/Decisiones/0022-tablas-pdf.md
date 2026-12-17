# 0022 · Tablas en la reconstrucción del PDF

- **Estado**: Aceptada (2026-12-17, @Rubén)
- **Votos**: @Rubén, 2026-12-17: **OK** (aceptada).
- **Fecha**: 2026-12-03
- **Autor**: @ia-opencode-ruben (propuesta para @Rubén)

## Contexto

El PDF final se reconstruye desde texto y bloques, pero hoy el OCR deja **un bloque por página** y una tabla acaba como líneas sueltas: se pierden filas, columnas, cabecera y alineación. `docs/export/pdf.md` ya prevé tablas en la estructura, pero no están implementadas. Hace falta decidir cómo se detectan, dónde se guardan y cómo se reconstruyen.

## Decisión

- **Detectar en la ingesta**, no en el export: `pdfplumber` para PDFs con capa de texto y OpenCV + RapidOCR para escaneos con líneas. Si no hay líneas o la confianza es baja, la tabla se degrada a texto; no se inventa.
- **Guardar en `versiones_documento.metadatos_proceso->'tablas'`** (JSONB), sin migración: página, `bloque_id`, `bbox` en píxeles, rango de offsets, rejilla de celdas, confianza, origen y `hash_contenido`.
- **Offsets dentro del bloque de página**, para que las anotaciones y sustituciones existentes sigan siendo válidas.
- **Invalidar por hash**: si el revisor edita el texto, la tabla no se pinta y se avisa; se exporta como texto.
- **Export con `reportlab`**: `Table`/`LongTable`, rejilla, cabecera repetida y anchos proporcionales. Si no se puede construir, se degrada a párrafos y se apunta en `metadatos_proceso.export.avisos`.
- **Primera versión ligera**: PDFs digitales y escaneos con líneas. La vía robusta (PP-Structure/`docling`) queda como mejora si los documentos reales la exigen.

Detalle completo en [`docs/export/tablas.md`](../../docs/export/tablas.md).

## Consecuencias

- Se conservan tablas y celdas anonimizadas sin crear tablas nuevas en la base de datos.
- Las tablas sin líneas en escaneos seguirán saliendo como texto hasta que se adopte un detector de layout pesado.
- Hay que mantener el detector y sus pruebas con documentos reales.
- Quedan pendientes: celdas combinadas, edición en pantalla y si se reprocesan documentos existentes.
