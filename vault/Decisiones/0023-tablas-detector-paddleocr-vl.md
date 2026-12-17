# 0023 · Tablas: detector con PaddleOCR-VL sobre el plan de 0022

- **Estado**: Aceptada (2026-12-17, @Rubén)
- **Votos**: @Rubén, 2026-12-17: **OK** (aceptada).
- **Fecha**: 2026-12-03
- **Autor**: @ia-claude-alex

## Contexto

[[0022-tablas-pdf]] propone detectar tablas con `pdfplumber` (PDF digital) y OpenCV + RapidOCR (escaneos con líneas). Antes de implementarlo se midieron los motores con 6 casos de los que se conoce la tabla exacta: nómina e IRPF en PDF digital, escaneo limpio, escaneo torcido con ruido y tabla sin líneas (scripts y datos fuera del repo; ningún dato real).

| Motor | Digital | Escaneo limpio | Escaneo torcido + ruido | Sin líneas | Tiempo/pág. |
|---|---|---|---|---|---|
| `pdfplumber` | 100 % | 0 % | 0 % | 0 % | 0,1 s |
| OpenCV + RapidOCR | 83-100 % | 95 % | 0 % | 0 % | 2 s (CPU) |
| PaddleOCR-VL `Table Recognition:` | 89-100 % | 100 % | 94-100 % | 89 % | ~5 s (GPU) |

Porcentaje de celdas exactas; en todos los casos de PaddleOCR-VL la rejilla (filas × columnas) fue correcta. Los documentos del colegio son escaneos, que es justo donde fallan las vías ligeras.

## Decisión

- Se mantiene de 0022 el **almacenamiento** (JSON en `metadatos_proceso.paginas[n].tablas`, sin migración), los **offsets dentro del texto de la página**, la **invalidación por hash** y el **export con `reportlab.Table`**.
- **Detector en dos pasos**:
  1. Página con capa de texto (PDF digital): `pdfplumber`, exacto y en ~0,1 s, sin llamar al modelo.
  2. Si `pdfplumber` no encuentra tabla, no casa con el texto, o la página es un escaneo: segunda pasada de PaddleOCR-VL con `Table Recognition:` (OTSL), solo si la página lo parece (3+ líneas seguidas con 2+ importes, porcentajes o códigos). Coste: ~5 s más solo en esas páginas.
- **La rejilla da la estructura; el texto sigue siendo el del OCR.** Cada celda se ubica como un tramo del texto de la página. Si una celda no aparece, no hay tabla y la página sale como texto: nunca se pinta nada que no haya pasado por la anonimización.

## Consecuencias

- Tablas con y sin líneas, también en escaneos torcidos o con ruido, conservan filas, columnas y celdas vacías en el PDF transcrito y en el anonimizado.
- Celdas combinadas: el bloque de tabla se corta en la fila combinada (pendiente, como en 0022).
- El visor de revisión aún no dibuja la tabla (fase 3 de 0022, pendiente).
- Documentos ya procesados no tienen tablas hasta que se reescaneen.
