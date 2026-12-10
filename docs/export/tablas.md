# Tablas en la reconstrucción del PDF — plan

**Estado:** implementado con el detector de la decisión [0023](../../vault/Decisiones/0023-tablas-detector-paddleocr-vl.md) (`pdfplumber` si la página tiene capa de texto; si no, PaddleOCR-VL `Table Recognition:`); almacenamiento, offsets, hash y export según este plan. Fase 3 hecha y ampliada: el visor pinta la tabla **editable dentro del texto** (ya no en solo lectura), las celdas se copian separadas por tabuladores, `vigentes` recoloca la rejilla cuando el revisor corrige el texto y `parece_tabla`/`rejilla` reconocen también tablas de una celda por línea, etiqueta/valor y (desde el 09/12) tablas de prosa sin cifras y filas separadas por una línea en blanco. Varias tablas por página y celdas combinadas en horizontal (`spans`) soportadas; las combinadas en vertical salen como celdas vacías.
**Fecha:** 03/12/2026.
**Autor:** @ia-opencode-ruben (propuesta para @Rubén).
**Decisión:** [0022](../../vault/Decisiones/0022-tablas-pdf.md).
**Relacionado:** [`docs/export/pdf.md`](pdf.md) (reconstrucción y estructura), decisión [0007](../../vault/Decisiones/0007-generacion-pdf-final.md).

## 1. Problema

Hoy el OCR crea **un bloque por página** (`etiqueta='text'`, bbox de página completa). PaddleOCR-VL devuelve texto sin coordenadas ni estructura, y el export parte ese texto por párrafos. Una tabla acaba como líneas sueltas: se pierden filas, columnas, cabecera y alineación.

`docs/export/pdf.md` ya prevé tablas en la estructura, pero **no están implementadas**. El trabajo tiene tres partes: **detectar**, **guardar** y **reconstruir**.

## 2. Fase 0 · Medir antes de elegir motor

Reunir 10–15 documentos reales con tablas (nóminas, IRPF, contratos, notificaciones) y clasificarlos:

| Tipo | Qué condiciona |
|---|---|
| PDF con capa de texto | Se puede usar la capa del PDF, sin OCR extra |
| Escaneo con líneas | Detectable con OpenCV y las cajas de RapidOCR ya instaladas |
| Escaneo sin líneas (borderless) | Caso difícil; decidir si se aborda o se degrada a texto |
| Celdas combinadas | Decidir si la primera versión las soporta o las marca como no soportadas |

Criterio de éxito: conservar filas, columnas, cabecera y texto de cada celda, y que la anonimización siga funcionando dentro de la tabla.

## 3. Fase 1 · Modelo de datos

Sin migración: se guarda en `versiones_documento.metadatos_proceso->'tablas'` (JSONB), que ya existe. Un objeto por tabla.

```json
{
  "version": 1,
  "pagina": 3,
  "bloque_id": "uuid",
  "hash_contenido": "sha256:...",
  "origen": "pdfplumber | opencv+rapidocr",
  "confianza": 0.86,
  "bbox": { "x": 70.9, "y": 400.0, "ancho": 450.0, "alto": 120.0 },
  "rango": { "inicio": 1200, "fin": 1450 },
  "filas": 3,
  "columnas": 2,
  "cabecera": true,
  "celdas": [
    { "f": 0, "c": 0, "bbox": { "x": 70.9, "y": 400.0, "ancho": 120.0, "alto": 20.0 },
      "inicio": 1200, "fin": 1215, "texto": "Concepto" }
  ]
}
```

- El `bbox` va en **píxeles**, como `bloques_layout`; el export lo convierte a puntos.
- `inicio`/`fin` son offsets dentro del `contenido` del bloque de página. Las anotaciones existentes siguen siendo válidas.
- `hash_contenido` detecta si el revisor editó el texto después de detectar la tabla. Si no coincide, la tabla se ignora, se exporta como texto y se deja un aviso.
- No se crea tabla nueva en la base de datos.

## 4. Fase 2 · Detección

Nuevo `backend/app/services/tablas.py` con `detectar(png, texto, pdf, numero)`. Orden de intentos:

1. **PDF con capa de texto:** `pdfplumber` (MIT) para localizar tablas por líneas y texto. Vía más fiable, sin OCR extra.
2. **Escaneo con líneas:** OpenCV detecta líneas horizontales y verticales, construye la rejilla y rellena cada celda con las cajas de RapidOCR, ya instalado para localizar avisos.
3. **Sin líneas o confianza baja:** no se inventa la tabla. Se guarda el texto como hasta ahora y se marca confianza baja.
4. **Escaneo sin líneas:** desde el 04/12 (0023) esta pasada ya no es opcional: si la página no tiene capa de texto y el filtro barato `parece_tabla` acepta el contenido, se pide `Table Recognition:` al modelo y la rejilla se reconstruye en OTSL.

`parece_tabla` existe para no gastar una llamada por página: acepta importes u horarios en una ventana de 6 líneas, 6+ líneas cortas con cifras en una ventana de 8, 5+ líneas cortas junto a una larga (tabla de etiquetas y celdas de prosa) o, desde el 09/12, cada tramo con una fila y columnas de prosa separadas por líneas en blanco.

Se ejecuta **en la ingesta**, después de `procesar_pagina` y antes de cerrar la página. Es coste de OCR, no de export.

## 5. Fase 3 · Revisión en pantalla

Para poder comprobar la detección:

- `GET /documents/{id}/pages` añade `tablas` por página.
- El visor dibuja un borde discontinuo y una etiqueta «Tabla 3×2 · 86 %».
- El revisor ve las celdas, pero **no las edita** en la primera versión.
- Si la detección es mala, puede marcar «no es tabla» y el export la trata como texto.

Es opcional si se va directo al export, pero sin ello no hay forma de validar la detección.

## 6. Fase 4 · Export

Cambiar `paginas_marcadas` para que devuelva **elementos**, no solo texto:

- `antes`: párrafos normales.
- `tabla`: filas, columnas y celdas.
- `despues`: párrafos normales.

Para cada celda: filtrar las anotaciones que caen en su rango, llamar a `marcar` con los offsets corregidos y crear un `Paragraph`.

La tabla se pinta con `reportlab.platypus.Table` o `LongTable`:

- `grid` para las líneas.
- Cabecera repetida en cada página (`repeatRows=1`).
- Anchos proporcionales al `bbox` de las columnas.
- Si no cabe, se parte y sigue en la página siguiente.
- Si no se puede construir, se degrada a párrafos y se apunta en `metadatos_proceso.export.avisos`.

## 7. Fase 5 · Pruebas y aceptación

- Detección: tabla con líneas, sin líneas, con cabecera, página sin tabla.
- Export: se conservan filas y columnas; las celdas llevan las sustituciones; no aparece el texto original.
- Regresión: documento sin tablas genera el mismo PDF que antes.
- Determinismo: dos exportaciones dan el mismo SHA-256.
- Edición: si cambia el texto de la página, la tabla se invalida y no se pinta mal.
- Rendimiento: detección < 300 ms/página en CPU; export de 20 páginas con tablas < 2 s.

## 8. Dos caminos

| | Vía ligera (recomendada) | Vía robusta |
|---|---|---|
| Motor | `pdfplumber` + OpenCV + RapidOCR | PP-Structure o `docling` |
| Cubre | PDFs digitales y escaneos con líneas | También borderless y tablas complejas |
| Coste | Bajo; dependencia pequeña | Modelo/dependencia pesada, más CPU/GPU e imagen Docker mayor |
| Riesgo | Tablas sin líneas se degradan a texto | Más lento y más difícil de desplegar en la VM |

Empezar por la **vía ligera** y dejar la robusta como mejora si los documentos reales la necesitan. El formato guardado es el mismo; solo cambia el detector.

## 9. Decisiones pendientes

1. ¿Vía ligera primero o directamente la robusta?
2. ¿La primera versión soporta celdas combinadas o se marcan como no soportadas y se degradan a texto?
3. ¿El revisor puede corregir la tabla en pantalla o basta con verla y descartarla?
4. ¿Se reprocesan los documentos existentes con una nueva versión de OCR o solo aplica a documentos nuevos?
