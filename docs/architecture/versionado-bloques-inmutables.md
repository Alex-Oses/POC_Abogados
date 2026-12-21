# Versionado «solo cambios»: bloques inmutables compartidos

> Implementa la opción 6 de [[0026-que-guarda-cada-version]] (sigue en **Propuesta** hasta que
> @Rubén, @Kevin y @Alex la confirmen). Migración: `V16__versionado_bloques_inmutables.sql`
> (PostgreSQL) y su equivalente `mariadb/migrations/V16__versionado_bloques_inmutables.sql`.

## 1. Qué pasaba (antes de V16)

Cada vez que se creaba una versión (`ocr_texto`, `anonimizado_ia`, `final_aprobado`…) se repetía
el texto del documento de dos formas:

1. `versiones_documento` guardaba `contenido_texto` y `contenido_html` —una copia completa del
   texto en claro por hito—.
2. `bloques_layout` pertenecía a una versión (`version_id`) y tenía ahí la página y el orden de
   lectura. Al anonimizar, `bloques_copiar` hacía un `INSERT … SELECT` de **todas** las filas de
   la versión anterior con UUID nuevos, duplicando geometría, contenido y semáforo. Al reabrir un
   aprobado se repetía la copia.

Consecuencias:

- **Crecimiento multiplicativo**: texto y bloques crecen como versiones × páginas × bloques.
  Con un bloque por página ya había una copia completa del texto por hito; con detector de layout
  el número de filas se multiplica por bloque.
- **Dos fuentes de verdad**: `versiones_documento.contenido_texto` se recalculaba con
  `version_texto_recalcular` tras editar un bloque o insertar páginas. Un fallo de sincronización
  dejaba la versión y sus bloques diciendo cosas distintas.
- **Coste de mantener**: cada nuevo flujo debía copiar texto y bloques, recalcular el texto
  agregado y recordar que `final_aprobado` no debía duplicar bloques.
- **Peso para RGPD**: el texto en claro se multiplicaba por hito, justo lo que cuestionaba la
  respuesta al ICAT (0026). La purga futura tendría que borrar N copias del mismo texto.

Lo que **sí** hacía falta conservar: cada versión cerrada debe poder repintarse y reconstruirse
(A-18, A-19), las anotaciones cuentan offsets dentro del `contenido` de su bloque, y las
versiones antiguas no pueden cambiar cuando se edita la actual.

## 2. Qué se ha hecho (V16)

Se separa **el contenido** (inmutable, del documento) de **su disposición en cada versión**
(mapa pequeño y versionado).

```text
documentos 1 ── N versiones_documento
      │                  │
      │ 1                │ 1
      │                  │
      │ N                │ N
bloques_layout ◄── N version_bloques
      │  (id, documento_id)   (version_id, bloque_id, pagina_numero, orden_lectura)
      │
      └─ anotaciones_entidad (bloque_id, version_id) → version_bloques (ON UPDATE CASCADE)
```

### 2.1. Tablas

- **`bloques_layout`** pasa a ser del **documento**, no de la versión:
  - gana `documento_id` (FK a `documentos`, `ON DELETE CASCADE`);
  - pierde `version_id`, `pagina_numero` y `orden_lectura` (y sus únicos/FK viejos);
  - conserva geometría, etiqueta, `contenido`, `calidad_semaforo`, `puntos`, etc.;
  - una fila es **inmutable**: nunca se hace `UPDATE` de su contenido. Si un bloque cambia
    (editar o releer una página), se inserta un bloque nuevo con UUID nuevo y se reapunta el mapa.
- **`version_bloques`** nace como mapa versión → bloques:
  - `PRIMARY KEY (version_id, bloque_id)` y `UNIQUE (bloque_id, version_id)` (esta última para
    la FK de anotaciones);
  - `UNIQUE (version_id, pagina_numero, orden_lectura)` — dentro de una versión, cada posición
    es única;
  - `pagina_numero > 0`, `orden_lectura >= 0`;
  - FKs compuestas `(version_id, documento_id) → versiones_documento (id, documento_id)` y
    `(bloque_id, documento_id) → bloques_layout (id, documento_id)`, ambas `ON DELETE CASCADE`.
    Así no se puede mezclar un bloque de otro documento en una versión.
- **`versiones_documento`** pierde `contenido_texto` y `contenido_html`. El texto de una versión
  se **deriva** siempre de su mapa:
  `string_agg(bl.contenido, E'\n\n' ORDER BY vb.pagina_numero, vb.orden_lectura)`.
  `final_aprobado` no tiene filas en `version_bloques`: guarda en
  `metadatos_proceso->>'version_revisada_id'` la versión revisada y todas las lecturas resuelven
  esa versión. `GET /documents/{id}/versions/{numero}` devuelve `contenido_texto` derivado y
  `contenido_html: null`.
- **`anotaciones_entidad`**: su FK compuesta `(bloque_id, version_id)` ahora referencia
  `version_bloques (bloque_id, version_id)` con `ON UPDATE CASCADE` y `ON DELETE CASCADE`. Si el
  mapa de la versión se reapunta a un bloque nuevo, la anotación sigue al bloque nuevo
  automáticamente (sus offsets siguen contando dentro de `bloques_layout.contenido`).

### 2.2. Copy-on-write en la aplicación

- `bloque_insertar` crea el bloque y la fila del mapa en una sola CTE.
- `bloque_derivar` (editar página y releer página) crea un bloque nuevo con la misma geometría y
  el contenido/semáforo nuevos, y hace `UPDATE version_bloques SET bloque_id = nuevo.id` solo en
  la fila de la versión indicada. Las demás versiones que compartían el bloque antiguo siguen
  apuntando a él, intacto.
- `bloques_copiar` (anonimizar y reabrir) ya no copia bloques: inserta solo las filas del mapa
  desde la última versión `ocr_texto` al destino. Mismos `bloque_id`, mismo texto, cero
  duplicación.
- Se elimina `version_texto_recalcular`; no hay texto agregado que mantener.
- `docs_listar` hace FTS sobre `bloques_layout.contenido` a través de `version_bloques`, con
  índice GIN `to_tsvector('spanish', contenido)`, resolviendo `final_aprobado → version_revisada_id`
  igual que las demás lecturas. Se mantiene que un documento exportado no devuelve fragmento.
- Las vistas `v_documento_actual`, `v_entidades_pendientes_revision` y `v_entidad_detalle_diff`
  derivan el texto y/o leen `version_bloques.pagina_numero`.

### 2.3. Migración de datos existentes (V16)

1. Añade `documento_id` a `bloques_layout`, lo rellena desde `versiones_documento` y lo hace
   `NOT NULL`.
2. Crea `version_bloques` y la rellena desde los bloques existentes, **conservando sus UUID**.
3. Suelta la FK vieja de anotaciones y las columnas/únicos de versión de `bloques_layout`.
4. Para versiones anteriores a V14 que tenían `contenido_texto` pero **ningún** bloque, crea un
   bloque sintético por versión (`etiqueta='text'`, geometría mínima, semáforo verde) y su fila
   en el mapa, para no perder ese texto. Se salta `final_aprobado` con `version_revisada_id`
   porque ya se resuelve contra su revisada.
5. Recoloca la FK de anotaciones contra `version_bloques` y elimina
   `versiones_documento.contenido_texto`/`contenido_html`.
6. Crea el índice GIN de búsqueda y sube `version_esquema_bd` a `16`.

La migración se probó sobre una copia con datos heredados: versiones con `contenido_texto` sin
bloques, versiones con bloques (UUID conservados), un `final_aprobado` con `version_revisada_id` y
anotaciones enlazadas. También se aplicó `views.sql` detrás.

## 3. Por qué esta es la mejor solución (frente a las otras de 0026)

| Opción de 0026 | Por qué no se eligió |
|---|---|
| 1. Quedarse igual | Es la que crece como versiones × bloques y la que duplica texto en claro por hito. No resuelve nada. |
| 2. Solo la versión actual guarda texto y bloques | Rompe A-18/A-19 y el repintado de revisiones antiguas: sin la estructura de una versión vieja no se puede explicar ni reconstruir su PDF ni revisar sus anotaciones. |
| 3. Sacar todo el texto a ficheros por página/versión | Cambio grande de almacenamiento, cifrado y claves; se pierde la atomicidad transaccional entre metadatos, anotaciones y texto; sigue habiendo una copia por versión si no se content-addresse. Dejaría el visor y la anonimización leyendo de dos almacenes. |
| 4. Híbrido con congelado | Mantiene dos representaciones (BD viva + fichero congelado), un paso de congelado y dos caminos de lectura; más código y más puntos de fallo. |
| 5. Recalcular desde el original | El OCR/anonimización no es determinista entre modelos y reglas: A-18 deja de ser verificable. Además cuesta OCR repetido. |

La opción 6 (este cambio) es la mejor porque:

- **Elimina la duplicación en el origen**: un bloque existe una sola vez por documento y las
  versiones solo guardan un mapa de referencias (página + orden). Anonimizar/reabrir no copia ni
  texto ni geometría.
- **Mantiene una sola fuente de verdad transaccional**: el texto derivado se calcula de los
  bloques; no hay `contenido_texto` que recalcular ni que pueda desincronizarse.
- **Conserva intacta toda la historia** (A-18/A-19): cada versión sigue teniendo su mapa, y un
  bloque antiguo permanece para la versión que lo referencia; las anotaciones siguen ancladas a
  su bloque.
- **Es el mínimo cambio estructural que resuelve el problema** sin introducir otro almacén, otro
  formato ni otro pipeline. El backend, las vistas y las consultas se adaptan a la derivación,
  pero el contrato de la API no cambia (mismos endpoints y campos).
- **No cierra puertas**: si más adelante 0026 decide cifrar o externalizar, el bloque inmutable es
  la unidad natural para cifrar/mover/comprimir o purgar sin tocar el mapa de versiones.
- **Rendimiento adecuado**: la búsqueda sigue usando un índice GIN sobre los bloques, las páginas
  se leen por `version_bloques` y la derivación de texto se hace con un `string_agg` ordenado
  sobre las pocas filas del mapa de una versión.

Costes asumidos: los bloques sustituidos por ediciones quedan huérfanos (append-only) hasta que
una purga futura los recoja; la purga/retention física del documento y el cifrado del texto en
reposo siguen siendo las preguntas abiertas de 0026 (esta migración no las decide). Derivar texto
con `string_agg` añade una lectura agregada frente a leer una columna, aceptable frente al ahorro
de duplicación y al tamaño de los documentos del piloto.

## 4. Cómo comprobarlo

- **Tests de integración** (`backend/tests/test_versionado_bloques_bd.py`, requieren
  `DATABASE_TEST_URL` con V16):
  - editar una página crea un bloque nuevo y reapunta solo su versión; el bloque viejo queda
    intacto y existe un bloque más;
  - anonimizar comparte exactamente los mismos `bloque_id` sin crear bloques nuevos;
  - un reapuntado del mapa mueve la anotación por `ON UPDATE CASCADE` y no afecta a la otra
    versión;
  - `final_aprobado` no tiene filas en `version_bloques`, no existe
    `versiones_documento.contenido_texto`/`contenido_html`, y `GET /versions/{n}` deriva el texto
    de la revisada;
  - la búsqueda FTS encuentra el documento por el texto editado tanto con la versión OCR como con
    la `final_aprobado` vigente, y no lo encuentra por texto que solo estaba en una versión
    antigua;
  - `v_documento_actual` deriva el texto;
  - el borrado físico del documento deja a cero `bloques_layout` y `version_bloques` (cascada).
- **Suite general**: `pytest backend/tests -q` con PostgreSQL local (`DATABASE_TEST_URL`). El
  único fallo conocido es `test_flujo_completo` sobre la página 6 (contraste/semáforo), que ya
  falla en `main` sin estos cambios.
- **Migración V16 con datos heredados**: probada manualmente sobre una base V15 con versiones,
  bloques y anotaciones; `version_esquema_bd = 16` y `views.sql` se aplica limpio.
- **MariaDB**: `V16`, `views.sql` y `triggers.sql` adaptados por paridad, revisados por lectura;
  el equipo no tiene MariaDB 11.4 en este entorno, pendiente de ejecutar cuando se retome esa
  segunda opción (ver `mariadb/README.md`, punto 12).
