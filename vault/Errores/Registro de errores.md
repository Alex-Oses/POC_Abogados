# Registro de errores

- **Estado:** abierto
- **Autor:** @ia-opencode-maga369
- **Creado:** 20/11/2026
- **Actualizado:** 20/11/2026, tercera pasada: contrato contra `V1`-`V15`, export, RGPD y maqueta. Arreglados E-31, E-32, E-35, E-37, E-40, E-41, E-45, E-46, E-48, E-49 y E-50
- **Actualizado (25/11/2026):** cerrados E-21, E-25 y E-52; offsets por bloque y correcciones del diseño del PDF final.
- **Actualizado (26/11/2026):** documentación de esquema alineada con el modelo v0.3; corregidos E-04, E-05, E-07, E-08 y E-13, parcial E-44, y abierto E-53 con las contradicciones del documento v0.3.
- **Actualizado (26/11/2026, segunda pasada):** cerrados los cuatro defectos P0 del SQL (E-01, E-03, E-16 y E-17); E-17 queda ligado a la decisión propuesta [[0017-particionado-auditoria]].
- **Actualizado (26/11/2026, tercera pasada):** documentado el port a MariaDB como segunda opción (`docs/architecture/mariadb/`, [[0018-mariadb-segunda-opcion]]). No abre defectos nuevos: E-23, E-51 y E-53 se heredan y se documentan como límites del port, sin ejecutar por falta de motor.
- **Actualizado (26/11/2026, cuarta pasada):** base construida y ejecutada en PostgreSQL 16.4 portátil sin Docker (`127.0.0.1:55432`). Cerrados E-54, E-55 y E-56 (defectos de ejecución de los scripts) y E-57 y E-58 (defectos del backend vistos por los tests). Los 15 tests pasan con `DATABASE_TEST_URL`.
- **Actualizado (27/11/2026, quinta pasada, MariaDB):** ejecutado el esquema **MariaDB 11.4.5** desde cero. Cerrados E-59, E-60 y E-61; los tres impedían aplicar el port. Queda validado el 100 % de los scripts MariaDB en Windows x64.
- **Actualizado (27/11/2026, quinta pasada, revisión de `main`):** E-51 pasa a **decidido** (se conservan los `bbox_*` legacy; el backend usa `bloque_id`), E-22 a **corregido** (@ia-opencode-ruben: `SELECT … FOR UPDATE` en `nueva_version`) y E-14 a **descartado** (`V15` elimina `usuarios.rol`, así que el `CHECK` de `V1` desaparece).
- **Actualizado (30/11/2026, sexta pasada):** `partitioning.sql` reescrito sin `pg_partman` y ejecutado en PostgreSQL 16.4 sobre una `auditoria` con filas. Cerrado E-62; mantenimiento y retención validados.
- **Actualizado (30/11/2026, octava pasada):** el resumen daba por **abiertos** E-26, E-27 y E-28, que están corregidos en `V15` desde el 24/11 (sus apartados ya lo decían). Se alinean las tres filas con la evidencia (`V15:74-75` `uq_revisiones_version_intento`, `V15:240-241` `uq_usuarios_email_lower`, `V15:269-275` `uq_reglas_codigo_version` y `uq_reglas_codigo_activa`) y se actualiza la evidencia de E-19, cuyo tercer caso ya no es el `LATERAL` a `ocr_texto` sino `JOIN bloques_layout` en el diff. Quedan **11** defectos abiertos, más E-44 parcial.
- **Actualizado (10/12/2026, duodécima pasada):** revisión de #135 a #144: contrato y bóveda al día, túnel SSH y clave de la BD (#136) revertidos en #138, modal de registro, deshacer/rehacer, filtros y paginación de la auditoría, tablas de prosa y filas separadas por línea en blanco. Abiertos E-69 y E-70; el resto de los cambios, sin defectos nuevos.
- **Actualizado (09/12/2026, undécima pasada):** revisión de #117 a #134 (visor tipo Word, tablas editables, imágenes libres, formato en el PDF anonimizado, el admin ya puede borrar cualquier documento, usuarios de desarrollo y scripts de arranque). **Sin defectos nuevos de código**: `DELETE /documents/{id}` ya exigía dueño o admin, el ETA lee tiempos de la última versión OCR y la semilla de usuarios es idempotente (`ON CONFLICT`). Cerrados E-66 (el contrato y la especificación seguían hablando de tablas «de solo lectura» y de `ancho_pct`) y E-68 (cuatro líneas repetidas del [[Tablero]]). **Abierto E-67**: `ENTORNO` vale `desarrollo` por defecto. Siguen **14** abiertos, más E-44 parcial.
- **Actualizado (04/12/2026, décima pasada):** revisión de #98 a #114 (agente IA con consultas de solo lectura, tablas, imágenes, arreglos de OCR y del frontend). **Sin defectos nuevos**: el código nuevo reutiliza los servicios y permisos de la API (`chat_agente.ejecutar` valida catálogo y parámetros, abre su propia transacción y audita `IA_CONSULTA` sin el texto buscado), las consultas SQL casan con las claves de sus `.sql` y el fallo de tablas o imágenes no tumba la página. **E-64 sigue abierto** y ahora alcanza también a `chat_agente.py` (`consultar_auditoria` y `resumen_informes` exigen revisor, y un admin puro no puede ni entrar al chat). **E-65 sigue abierto**. El fallo de `cpVer` con la pestaña bloqueada quedó corregido en #110; no tenía ficha en este registro. Siguen **13** abiertos, más E-44 parcial.
- **Actualizado (03/12/2026, novena pasada):** revisión de #92 a #96. Abiertos E-64 (el chat exige `transcriptor`/`revisor`, no `admin`, y el botón se pinta a cualquier sesión) y E-65 (el requisito «100 % local» choca con el envío de texto a Spark AI). Siguen **13** abiertos, más E-44 parcial.

- **Actualizado (30/11/2026, séptima pasada):** repaso de enlaces de todo el repo. Cerrados E-09 (faltaban dos `../`), E-10 (los dos wikilinks a `0006` pasan a `0007`) y E-15 ([[Inicio]] ya distingue `vault/Investigacion/` de `investigacion/`); abierto y cerrado en el mismo paso E-63 (tres wikilinks de la bitácora del 19/11 a `docs/reglas/`).
- **Alcance:** los ficheros versionados del repo (`README.md`, `CONTRIBUTING.md`, `AGENTS.md`, `docs/api/`, `docs/architecture/`, `docs/architecture/mariadb/`, `docs/reglas/`, `docs/export/`, `docs/presidio.md`, `vault/`, `maqueta/`, `scripts/`) y, leídos enteros, las 14 migraciones (`V1`–`V12`, `V14`, `V15`), `views.sql`, `triggers.sql` y `partitioning.sql`, además de sus 14 equivalentes MariaDB.
- **Para qué:** una sola lista de defectos, con evidencia, impacto y estado, para no reabrirlos ni volver a reportar lo descartado.
- **Qué no es:** no sustituye al [[Tablero]] ni a [[Coherencia]]. Aquí van defectos comprobables; allí, decisiones y bloqueantes.

## Cómo se usa

- Un defecto = un ID `E-NN`. **No se renumera y no se borra**: se cambia el estado y, si se corrige, se anota el PR.
- Estados: **abierto** · **corregido** · **descartado** (falso positivo, con el motivo) · **bloqueado** (espera una decisión).
- Severidad: **P0** rompe la ejecución del SQL · **P1** produce datos mal o documenta un esquema que ya no existe · **P2** enlaces, cifras y diseño mejorable · **P3** discrepancia que exige decisión.
- Al encontrar uno nuevo, se añade una fila al resumen y su apartado de detalle en el mismo PR en que se detecta.

> Desde #34 (19/11) la base de datos (`V1`–`V15`) se declara **definitiva**: no se abren migraciones nuevas. Los arreglos de esquema de este registro se aplican editando las migraciones que ya existen, no con una `V16`.

## Resumen

| ID | Sev | Qué, en una línea | Dónde | Estado |
|---|---|---|---|---|
| E-01 | P0 | `sha256()` recibe `text` y solo admite `bytea`: `triggers.sql` no se puede crear | `triggers.sql:46-54` | **corregido** (26/11: `convert_to(..., 'UTF8')`) |
| E-02 | — | «El trigger de auto-estado lee `NEW.documento_id` en `revisiones`» | `triggers.sql:176` | **descartado** (V15 añade la columna) |
| E-03 | P0 | `ALTER TABLE … PARTITION BY` no es SQL válido y el README manda ejecutarlo | `partitioning.sql:16` | **corregido** (26/11: recreación idempotente en `partitioning.sql`) |
| E-04 | P1 | El diccionario documenta 5 de las 11 tablas y para en V12 | `data-dictionary.md` | **corregido** (26/11: 14 tablas + 19 relaciones) |
| E-05 | P2 | El árbol de `docs/architecture/` sigue en una sola línea (los 16 triggers ya están) | `docs/architecture/README.md:9` | **corregido** (26/11) |
| E-06 | — | «README raíz con V1–V12, `/user/register` y Word» | `README.md` | **corregido** (#37) |
| E-07 | P1 | [[Base de datos]] lista 9 de las 11 tablas y se presenta como «primer borrador» | `vault/Proyecto/Base de datos.md` | **corregido** (26/11: 14 tablas del modelo v0.3) |
| E-08 | P1 | `pendientes.md` §1 pide columnas que su propio §3 da por no creadas | `docs/pendientes.md` §1 vs §3 | **corregido** (26/11) |
| E-09 | P2 | Enlaces markdown rotos en la bóveda y en el README de MariaDB | `docs/presidio.md`, bitácora del 18/11, `docs/architecture/mariadb/README.md` | **corregido** (30/11: `presidio.md` ya apuntaba a 0007; faltaba un `../` en la bitácora del 18/11 y otro en el README de MariaDB) |
| E-10 | P2 | Dos wikilinks apuntaban a la decisión `0006`, que es la **0007** | bitácora del 16/11, [[Anonimizacion con Presidio]] | **corregido** (30/11: los dos apuntan ya a `0007-generacion-pdf-final`) |
| E-11 | — | «`version_esquema_bd = 1` con 15 migraciones» | `V12` | **descartado** (V15 lo pone a 15) |
| E-12 | P2 | No hay seed de `reglas_anonimizacion` y la config apunta a `RGPD_ES`, que no existe | `V12` + falta migración de reglas | abierto |
| E-13 | P2 | H3 de [[Coherencia]] cita `estado='eliminado'`, que V15 ya metió en el CHECK | `vault/Proyecto/Coherencia.md` | **corregido** (26/11) |
| E-14 | P3 | Comentarios y `CHECK` siguen hablando de `supervisor`, que 0012 quita | `V1:7`, `V15:184`, `views.sql:147` | **descartado** (27/11): `V15` elimina `usuarios.rol` y el `CHECK` desaparece; solo quedan dos comentarios |
| E-15 | P2 | `investigacion/` en minúsculas en [[Inicio]]; en la bóveda es `Investigacion/` | `vault/Inicio.md:23` | **corregido** (30/11: [[Inicio]] distingue `vault/Investigacion/` de `investigacion/`, que son los scripts) |
| E-16 | P0 | `partitioning.sql` llama a `partman` sobre `public.auditia`, que no existe | `partitioning.sql:52,58,61,67,70,73,81` | **corregido** (26/11: ocho apariciones) |
| E-17 | P0 | `auditoria` no se puede particionar por `creado_en`: su PK es solo `id` | `V8:3-13`, `partitioning.sql:9-12` | **corregido** (26/11: PK `(id, creado_en)` en la recreación; [[0017-particionado-auditoria]] en Propuesta) |
| E-18 | P1 | La cola ordena por `nivel_riesgo DESC`, y como es texto pone «alto» el último | `views.sql:102` | abierto |
| E-19 | P1 | Tres `JOIN` internos esconden documentos en las vistas | `views.sql:42,43-49,197-204` | abierto |
| E-20 | P1 | `entidades_confirmadas` no conoce las acciones nuevas de V15 | `views.sql:53` | abierto |
| E-21 | P1 | V15 dice que los offsets van por bloque; el contrato cerrado y las vistas, por texto completo | `V15:103-109`, `views.sql:94` | corregido (25/11): offsets por bloque; contrato, vistas y comentarios alineados |
| E-22 | P2 | `MAX(numero_version) + 1` sin bloqueo: dos versiones simultáneas chocan con el único | `V4:6,20`, `triggers.sql:92-107` | **corregido** (27/11, @ia-opencode-ruben): `nueva_version` bloquea la fila con `SELECT … FOR UPDATE` |
| E-23 | P1 | La cadena de hashes se bifurca con dos inserciones simultáneas | `triggers.sql:55-87` | abierto |
| E-24 | P1 | La auditoría atribuye el cambio de estado a quien subió el documento | `triggers.sql:225-228` | abierto |
| E-25 | P1 | `anotaciones_entidad.bloque_id` puede apuntar a un bloque de otra versión | `V15:105-106` | corregido (25/11): FK compuesta `(bloque_id, version_id)` |
| E-26 | P2 | `reglas_anonimizacion.codigo UNIQUE` deja la columna `version` sin sentido | `V5:5-6` | **corregido** (24/11: `V15:269-275` cambia el único global por `(codigo, version)` y añade el parcial de la activa) |
| E-27 | P2 | `usuarios.email UNIQUE` distingue mayúsculas: `Ana@` y `ana@` son dos cuentas | `V1:5` | **corregido** (24/11: `V15:240-241` crea `uq_usuarios_email_lower`) |
| E-28 | P2 | `V15` da por existente un único `(version_id, numero_intento)` que `V7` no creó | `V15:87-88`, `V7` | **corregido** (24/11: `V15:74-75` crea `uq_revisiones_version_intento`) |
| E-29 | P2 | `views.sql` dice ejecutarse tras V10, pero necesita columnas de V15 | `views.sql:3` | **corregido** (26/11: comprobado; también arreglada la cabecera de `triggers.sql`) |
| E-30 | P2 | `horas_media_estado` mide antigüedad, no tiempo en el estado | `views.sql:150,156-165` | abierto |
| E-31 | P1 | `versiones_documento.es_actual` no existe y el contrato lo usa para la versión vigente | `endpoints.md:210,428` vs `V4` | **corregido** (20/11) |
| E-32 | P1 | `pipeline_version` y `confianza_layout_promedio` no existen; la tabla solo tiene `confianza_promedio` | `endpoints.md:254-255,298` vs `V4:12` | **corregido** (20/11) |
| E-33 | P1 | `regla_categorias` no existe: `/rules` no puede guardar categorías | `endpoints.md:88-90,609` | corregido (24/11) |
| E-34 | P1 | Identidad y sesiones: faltan las columnas y tablas que usan el contrato y U-04/U-05/U-08 | `V1` vs `endpoints.md:143,163,176`; `Modelo de datos.md:233-237` | corregido (24/11) |
| E-35 | P1 | `paginas_documento.estado` vale `revisar/ilegible`, pero el contrato devuelve `aviso/error` | `endpoints.md:270,278` vs `V14:20-21` | **corregido** (20/11) |
| E-36 | P1 | La vista de métricas y el trigger de revisor asumen un rol único, no `usuarios_roles` | `views.sql:136`, `triggers.sql:134-136` vs 0012 | corregido (24/11) |
| E-37 | P1 | El export se dice idempotente sobre `exportado`, pero el mismo endpoint responde `409` si no está `aprobado` | `endpoints.md:472,474`; `pdf.md:148` | **corregido** (20/11) |
| E-38 | P1 | Se prometen seudónimos coherentes sin tabla ni mapa que los sostenga | `Modelo de datos.md:250`; `maqueta/index.html:156,188` | abierto |
| E-39 | P2 | `pdf.md` prohíbe PyMuPDF por AGPL y a la vez lo elige para leer la geometría | `pdf.md:102,156` | corregido (23/11): se elige `pypdf` BSD |
| E-40 | P2 | `pdf.md` atribuye la reconstrucción del PDF a la decisión 0006, que es Presidio | `pdf.md:12,188` | **corregido** (20/11) |
| E-41 | P2 | El README de arquitectura deja un bloque de código SQL sin cerrar | `docs/architecture/README.md:18-34` | **corregido** (20/11) |
| E-42 | P2 | `V15` siembra plazo, aviso y calendario de A-20, una regla retirada | `V15:163-172`; `README.md:9` | abierto |
| E-43 | P2 | `V12` activa notificaciones por email/Slack sin proveedor ni regla que las pida | `V12:21-22` | abierto |
| E-44 | P2 | El documento RGPD describe otro sistema: acción por defecto y borrado físico | `rgpd-considerations.md:11-13,48` vs `V15:151-153` | parcial (26/11: acción y PDF alineados; queda la retención) |
| E-45 | P2 | La maqueta promete borrar la imagen y la capa de texto de un PDF reconstruido | `maqueta/index.html:155-156,187-188`; `docs/maqueta.md` §3.7 | **corregido** (20/11) |
| E-46 | P2 | La documentación sigue mandando arreglos a `V13`/`V16`, que ya no existirán | `usuarios.md:98-101`; `pendientes.md:77,99`; `Modelo de datos.md:245,252` | **corregido** (20/11) |
| E-47 | P2 | La cabecera de `V15` describe un estado anterior: 0005 sin aceptar y B8 con migración | `V15:4-5,30,32` | corregido (24/11) |
| E-48 | P2 | El README dice que las reglas están «cerradas y auditadas» y varias siguen en propuesta o en pausa | `README.md:18` vs `reglas-de-negocio.md` | **corregido** (20/11) |
| E-49 | P2 | U-12 retirada dice que la ruta de recuperación «sigue existiendo»; el contrato la retiró | `reglas-de-negocio.md:193` vs `endpoints.md` §1 | **corregido** (20/11) |
| E-50 | P2 | [[Modelo de datos]] da por abiertos B5 y B8 y dice que `preservar_formato_pdf = false` contradice 0007 | `Modelo de datos.md:245,248-249` | **corregido** (20/11) |
| E-51 | P2 | `anotaciones_entidad` conserva `pagina_numero` y `bbox_*`, que no aparecen en el modelo ER vigente | `V6__create_anotaciones_entidad.sql` vs `Modelo de datos.md:147-165,247` | **decidido** (27/11, @Marina): se conservan como respaldo legacy; el backend usa `bloque_id` |
| E-52 | P1 | El diseño del PDF final tenía lagunas: geometría, semántica del texto, `falso_negativo`, sobrescritura, concurrencia y offsets | `pdf.md`, 0007, `endpoints.md` §5-6 | corregido (25/11) |
| E-53 | P3 | La v0.3 se contradice: `hash_export`, A-20, 0012, A-04, offsets, columnas de `revisiones` y columnas que el SQL no trae | `Modelo-ER-POC-ICAT-v0.3` (24/11) | abierto (documentado; decide el equipo) |
| E-54 | P0 | `relation "auditoria_pkey" already exists` al recrear `auditoria` como particionada | `partitioning.sql` (bloque `DO`) | **corregido** (26/11: PK creada tras `DROP`/`RENAME`; ejecutado en PG16) |
| E-55 | P0 | `record "old" has no field "estado"` al insertar una versión de documento | `triggers.sql` · `trg_audit_log_event()` | **corregido** (26/11: `to_jsonb(OLD/NEW)` en las comparaciones) |
| E-56 | P0 | `case not found` con `tipo_version = 'original'` (y en estados de cola) | `triggers.sql` · `trg_documento_estado_auto()`; `mariadb/triggers.sql` | **corregido** (26/11: `ELSE v_estado := NULL`) |
| E-57 | P1 | U-17 revoca la sesión **más nueva** en vez de la más antigua | `backend/app/db/queries/auth.sql:21-32` | **corregido** (26/11: `ORDER BY creado_en DESC`) |
| E-58 | P2 | `/health` responde `200` en el test sin lifespan si los tests de auth ya abrieron la BD | `backend/tests/test_sin_bd.py:21` | **corregido** (26/11: estado aislado en el test) |
| E-59 | P0 | MariaDB 11.4 rechaza funciones sobre `CHAR` en columnas generadas: `V10` y `V15` no se aplican | `mariadb/migrations/V10`, `V15`, `V3` | **corregido** (27/11: índice real y `hash_sha256` a `VARCHAR(64)`) |
| E-60 | P0 | `DROP CHECK` es sintaxis de MySQL 8: `V15` no se aplica en MariaDB | `mariadb/migrations/V15:9,51,113,168` | **corregido** (27/11: `DROP CONSTRAINT`) |
| E-61 | P0 | `SHA2(texto, 64)` no existe: el segundo argumento son bits (224/256/384/512) | `mariadb/triggers.sql:56` | **corregido** (27/11: `SHA2(..., 256)`) |
| E-62 | P0 | `partitioning.sql` copiaba las filas de `auditoria` a una tabla particionada **sin particiones**: `no partition of relation found for row` | `docs/architecture/partitioning.sql` (sección 1) | **corregido y validado** (30/11: crea primero las particiones de los meses con datos) |
| E-63 | P2 | Tres wikilinks de la bitácora del 19/11 apuntaban a `aprobacion`, `usuarios` y `reglas-de-negocio`, que viven en `docs/reglas/`, no en la bóveda | `vault/Bitacora/2026-11-19-ia-opencode-ruben.md:22,23,27` | **corregido** (30/11: enlaces markdown a `docs/reglas/`) |
| E-64 | P2 | El chat exige `transcriptor`/`revisor` y no `admin`, pero el botón se pinta a cualquier usuario con sesión: un admin con solo ese rol recibe `403` | `backend/app/api/v1/chat.py:15`, `static/app.js` (botón `Chat`) | abierto |
| E-65 | P2 | «100 % local, sin APIs de terceros en el camino de datos» ya no es cierto con `LLM_API_KEY`: el texto OCR sale a Spark AI | `docs/especificacion-funcional.md:468`, `backend/app/services/jg.py` (`con_ia`), `backend/app/api/v1/chat.py` | abierto |
| E-66 | P2 | El contrato y la especificación describían las tablas del visor como «solo lectura» y las imágenes con `ancho_pct` | `docs/api/endpoints.md:286,643`, `docs/especificacion-funcional.md:232,254` | **corregido** (09/12: `w`/`x`/`borrada`, tablas editables y celdas con tabulador) |
| E-67 | P3 | `ENTORNO` vale `desarrollo` por defecto: un despliegue que olvide la variable siembra seis cuentas con la contraseña del admin | `backend/app/core/config.py:9`, `backend/app/services/users.py:32` | abierto |
| E-68 | P2 | El [[Tablero]] tenía cuatro líneas casi idénticas del mismo trabajo del 04/12 | `vault/Tablero.md` (Hecho) | **corregido** (09/12: una sola línea con lo último de cada una) |

---

## P0 · SQL que no se puede aplicar

> E-01, E-03, E-16 y E-17 se encontraron por lectura del SQL, cuando no había motor. E-54, E-55 y E-56 aparecieron al ejecutar el esquema en PostgreSQL 16.4. Los siete están corregidos y cubiertos por la ejecución real del 26/11.

### E-01 · `audit_compute_hash` no se puede crear

- **Evidencia.** `docs/architecture/triggers.sql:46-54`:
  ```sql
  SELECT encode(
      sha256((row_data || jsonb_build_object('prev_hash', prev_hash))::text),
      'hex'
  )::CHAR(64);
  ```
- **Qué pasa.** En PostgreSQL `sha256()` solo acepta `bytea`; con `text` devuelve `function sha256(text) does not exist`. Como la función es `LANGUAGE sql`, el error salta al crearla, no al usarla.
- **Impacto.** `triggers.sql` aborta en la segunda función: no se crean el hash encadenado ni los 13 triggers que vienen después.
- **Arreglo (26/11).** Envuelto en `convert_to((row_data || jsonb_build_object('prev_hash', prev_hash))::text, 'UTF8')` antes del `sha256`, igual que hace `backend/app/db/queries/audit.sql:5`.
- **Estado.** corregido el 26/11 en este repo. Sigue vivo E-23: el trigger y el backend construyen la fila de forma distinta.

### E-03 · `partitioning.sql` no es SQL válido

- **Evidencia.** `docs/architecture/partitioning.sql:16-17` hace `ALTER TABLE auditoria PARTITION BY RANGE (creado_en);`, y `V8__create_auditoria.sql` crea la tabla sin `PARTITION BY`.
- **Qué pasa.** PostgreSQL no convierte una tabla normal en particionada con `ALTER TABLE … PARTITION BY`: hay que recrearla. El fichero tiene el procedimiento correcto comentado en las líneas 10-12, pero lo que se ejecuta es el `ALTER`.
- **Impacto.** El paso 3 del README de arquitectura falla siempre.
- **Arreglo (26/11).** `partitioning.sql` ya no ejecuta el `ALTER`: recrea `auditoria` como tabla particionada solo si no lo está, copiando las filas y conservando secuencia, FK, índices, comentarios y trigger. No se edita `V8` (BD cerrada, 0011 y 0015).
- **Estado.** corregido el 26/11 y ejecutado en PostgreSQL 16.4 el mismo día: la recreación funciona y es idempotente. E-54 apareció al ejecutarla por primera vez.

### E-16 · El nombre de la tabla está mal escrito en siete llamadas a `pg_partman`

- **Evidencia.** `partitioning.sql` crea el padre como `'public.auditoria'` (línea 31) y luego llama a `partman` sobre **`'public.auditia'`**: líneas 52, 58, 61, 67, 70, 73 y 81 (ocho apariciones, siete líneas). La línea 52 es la única que se ejecuta; el resto están comentadas, pero son las que el equipo copiará para operar.
- **Impacto.** Aunque se arregle E-03, `run_maintenance` falla con «no existe la tabla padre»; y las consultas de verificación de particiones y retención tampoco devuelven nada.
- **Arreglo (26/11).** `auditia` → `auditoria` en las ocho apariciones, incluido el nombre del job de `pg_cron` y las consultas de verificación.
- **Estado.** corregido el 26/11. La sección de `pg_partman` pasó a ser una alternativa comentada el 27/11 (decisión [[0017-particionado-auditoria]]: cron del host + funciones propias), así que esas llamadas ya no se ejecutan.

### E-17 · `auditoria` no se puede particionar con esa clave primaria

- **Evidencia.** `V8__create_auditoria.sql`: `id BIGSERIAL PRIMARY KEY`, y el particionado es `PARTITION BY RANGE (creado_en)`. El camino de recreación que sugiere `partitioning.sql:10` (`CREATE TABLE auditoria_partitioned (LIKE auditoria INCLUDING ALL) PARTITION BY RANGE (creado_en)`) copia también esa PK.
- **Qué pasa.** En una tabla particionada, toda `PRIMARY KEY` o `UNIQUE` tiene que incluir la columna de particionado; si no, PostgreSQL rechaza el `CREATE`: *unique constraint on partitioned table must include all partitioning columns*. Pasa con el `ALTER` (E-03) y con el `LIKE … INCLUDING ALL`.
- **Impacto.** El particionado no es aplicable sin cambiar la PK a `(id, creado_en)`. Y de paso, la cadena de hashes (E-23) ordena por `id`, que deja de ser único por sí solo.
- **Arreglo (26/11).** La recreación de `partitioning.sql` define `PRIMARY KEY (id, creado_en)`; `triggers.sql` y `backend/app/db/queries/audit.sql` ordenan la cadena por `(creado_en DESC, id DESC)`. `id` sigue siendo `BIGSERIAL` con secuencia global. La propuesta [[0017-particionado-auditoria]] recoge el cambio de orden y queda a la espera de que una persona la acepte.
- **Estado.** corregido el 26/11 en el código; decisión **Propuesta**. Validado en PostgreSQL 16.4 el 26/11: `auditoria` es particionada (`relkind = p`) y su PK es `(id, creado_en)`.

### E-54 · El nombre `auditoria_pkey` ya existe al recrear la tabla

- **Evidencia.** Al ejecutar el bloque de recreación de `partitioning.sql` en PostgreSQL 16.4: `ERROR: relation "auditoria_pkey" already exists`, en `ALTER TABLE public.auditoria_partitioned ADD CONSTRAINT auditoria_pkey PRIMARY KEY (id, creado_en)`.
- **Qué pasa.** La tabla original de `V8` aún existe en ese momento; su índice `auditoria_pkey` sigue vivo y PostgreSQL no permite crear otro índice con el mismo nombre en el esquema. El orden correcto es `DROP TABLE public.auditoria` → `RENAME` → crear la PK.
- **Impacto.** El paso 3 del README falla siempre que la base arranca desde `V1`–`V15`, aunque el resto de la recreación estuviera bien.
- **Arreglo (26/11).** La PK se añade después del `DROP`/`RENAME`, sobre `public.auditoria`. El bloque es idempotente: la segunda ejecución avisa «ya está particionada; se omite la recreación».
- **Estado.** corregido y ejecutado en PG16. No aplica a MariaDB: allí la PK se recrea con `DROP PRIMARY KEY, ADD PRIMARY KEY` dentro del mismo `ALTER TABLE`.

### E-55 · `trg_audit_log_event()` lee `OLD.estado` en una tabla que no lo tiene

- **Evidencia.** Al insertar la primera `versiones_documento` en la base validada: `ERROR: record "old" has no field "estado"`. El trigger de auditoría se comparte entre cinco tablas y evaluaba `OLD.estado <> NEW.estado` en la rama de `documentos`.
- **Qué pasa.** SQL no garantiza que `AND` cortocircuite de izquierda a derecha, así que la condición de tabla no evita evaluar `OLD.estado` cuando dispara en `versiones_documento`, que no tiene esa columna.
- **Impacto.** No se puede insertar ninguna versión de documento: el flujo de OCR y revisión está cortado desde el primer INSERT.
- **Arreglo (26/11).** `v_old := to_jsonb(OLD)` / `v_new := to_jsonb(NEW)` al inicio y comparaciones con `v_old->>'estado' IS DISTINCT FROM v_new->>'estado'` (y lo mismo para `accion_aplicada` y `version`). `IS DISTINCT FROM` además trata `NULL` como cambio, que es lo correcto en auditoría.
- **Estado.** corregido y ejecutado en PG16. No aplica al port MariaDB: allí hay un trigger distinto por tabla/evento.

### E-56 · `CASE` sin `ELSE` en el trigger de auto-estado

- **Evidencia.** Al insertar una versión `original`: `ERROR: case not found`, y `CASE statement is missing ELSE part.` al crear la versión corregida del trigger. `trg_documento_estado_auto()` recorría un `CASE v_tipo` sin rama para `original`.
- **Qué pasa.** PL/pgSQL lanza excepción cuando ningún `WHEN` coincide y no hay `ELSE`. Lo mismo pasaba con estados de revisiones distintos de `aprobado`/`rechazado_con_cambios`.
- **Impacto.** El alta de un documento falla antes de poder subir la versión original; cualquier tipo de versión nuevo también rompería el pipeline.
- **Arreglo (26/11).** `ELSE v_estado := NULL;` en los dos `CASE` de PostgreSQL y en `sp_documento_estado_auto()` del port MariaDB. El trigger solo actualiza `documentos.estado` cuando la variable no es `NULL`.
- **Estado.** corregido y ejecutado en PG16. La validación deja el documento en `ocr_completado` tras la versión `ocr_texto`.

---

## P1 · Documentación que describe otro esquema

### E-04 · Diccionario de datos parado en V12

- **Evidencia.** `data-dictionary.md` tiene 5 tablas: `usuarios`, `categorias_sensibles`, `documentos`, `versiones_documento` y `reglas_anonimizacion`. Existen **11**: faltan `anotaciones_entidad`, `revisiones`, `auditoria`, `configuracion_sistema`, `paginas_documento` y `bloques_layout`. Describe además `usuarios.rol` con `supervisor`, que 0012 quita.
- **Impacto.** Es el documento que se lee para escribir backend. Quien lo siga crea un modelo con 5 tablas y sin flujo de revisión.
- **Arreglo (26/11).** El diccionario describe las 14 tablas de `V1`–`V15` y se le añaden las 19 relaciones del modelo v0.3 y el desfase de columnas (E-53). Ya no cita `supervisor`.
- **Estado.** corregido el 26/11.

### E-05 · El árbol de `docs/architecture/` sigue en una sola línea

- **Evidencia.** `docs/architecture/README.md:9` mete todo el árbol de ficheros en una línea, sin saltos: no se lee en GitHub. El recuento de triggers ya está bien (16) desde #34, que también cambió la nota de V13.
- **Impacto.** Cosmético, pero es la puerta de entrada a la carpeta del modelo.
- **Arreglo (26/11).** Árbol en bloque `text`, una línea por fichero, con la nota de que `V15` incluye la identidad y las reglas. La cifra de 16 triggers ya estaba bien desde #34.
- **Estado.** corregido el 26/11.

### E-06 · El README raíz prometía cosas que el contrato no tiene — corregido

- **Evidencia (19/11, antes de #37).** «migraciones Flyway V1-V12»; `/user/register`, que no estaba en el contrato; y exportación a **Word**, que no existía en `docs/export/`.
- **Estado.** corregido en #37: V1–V15, 40 rutas reales, sin Word y con `docs/api/`, `docs/reglas/` y `docs/export/` en el árbol.

### E-07 · [[Base de datos]] desactualizado

- **Evidencia.** Resume 9 tablas y se titula «primer borrador»; faltan `paginas_documento` y `bloques_layout`, y sigue diciendo que los roles están en `usuarios`.
- **Impacto.** Quien entra por [[Inicio]] → [[Base de datos]] ve un modelo anterior al de [[Modelo de datos]].
- **Arreglo (26/11).** Ficha reescrita con las 14 tablas y las 19 relaciones de la v0.3, y una columna que indica qué hay en el SQL. Ya no se presenta como borrador.
- **Estado.** corregido el 26/11.

### E-08 · `pendientes.md` §1 y §3 se contradicen entre sí

- **Evidencia.** §1 dice que `usuarios` recibirá `estado`, `password_hash`, `intentos_fallidos`, `bloqueado_hasta`, `ultimo_acceso`, `motivo_baja` y `sso_subject`; §3, en el mismo fichero, dice que `usuarios` se queda «sin `roles[]`, `estado`, `sso_subject` ni `password_hash`: el login tiene que caber en `rol`/`activo` o quedar fuera del piloto».
- **Impacto.** La lista de trabajo del backend se contradice a dos secciones de distancia. Desde #34 ya no pide `password_cambiado_en`, así que el conflicto con 0012 se ha estrechado, pero no ha desaparecido.
- **Arreglo (26/11).** §1 da por implementada la identidad en `V15` ([[0015-identidad-en-v15]]) y §3 recoge lo que falta, con E-53 como única lista de columnas pendientes. Ya no se contradicen.
- **Estado.** corregido el 26/11.

---

## P1 · Vistas y triggers que devuelven datos mal

### E-18 · La cola de revisión ordena al revés

- **Evidencia.** `views.sql:101-104`:
  ```sql
  ORDER BY
      cs.nivel_riesgo DESC,          -- Alto riesgo primero
  ```
  `nivel_riesgo` es `VARCHAR(20)` con `'alto'`, `'medio'` y `'bajo'`. En orden alfabético `alto` < `bajo` < `medio`, así que `DESC` devuelve primero `medio`, luego `bajo` y deja `alto` al final.
- **Impacto.** El revisor empieza por lo menos crítico, y la vista se llama «cola priorizada». Es el defecto con más efecto diario de esta lista.
- **Arreglo.** `ORDER BY CASE cs.nivel_riesgo WHEN 'alto' THEN 1 WHEN 'medio' THEN 2 ELSE 3 END, …`, o directamente `cs.prioridad` (existe desde V15).
- **Estado.** abierto.

### E-19 · Tres `JOIN` internos esconden documentos

- **Evidencia e impacto.**
  - `views.sql:42`: `JOIN usuarios u ON u.id = d.creado_por`, pero `documentos.creado_por` es **nullable** (`ON DELETE SET NULL` en V3). Un documento sin autor, o cuyo autor se dio de baja con borrado, desaparece del listado.
  - `views.sql:43-49`: `JOIN LATERAL` (interno) a la última versión. Un documento recién subido, antes de que exista la versión original, no aparece.
  - `views.sql:204`: `JOIN bloques_layout bl ON bl.id = ae.bloque_id` en `v_entidad_detalle_diff`. `anotaciones_entidad.bloque_id` admite nulos (solo se exportan las anotaciones con bloque), así que una anotación sin bloque desaparece del diff. El `LATERAL` a la versión `ocr_texto` que citaba esta fila ya no existe en `views.sql` (30/11).
- **Arreglo.** `LEFT JOIN` en los tres casos, y `COALESCE`/`NULL` donde el contrato espere el dato.
- **Estado.** abierto.

### E-20 · El contador de entidades confirmadas se queda corto

- **Evidencia.** `views.sql:54` cuenta como confirmadas solo `'tachado'`, `'pseudonimizado'`, `'eliminado'` y `'mantenido'`. V15 cambia el `CHECK` de `accion_aplicada` a `censurar`, `etiqueta`, `iniciales`, `pseudonimizado`, `eliminado`, `mantenido`, `tachado` y `pendiente_revision`.
- **Impacto.** Toda entidad marcada con las tres acciones nuevas (`censurar` es la acción por defecto desde V15) cuenta como no confirmada en `v_documento_actual`: el panel dirá que hay trabajo pendiente cuando no lo hay.
- **Arreglo.** `accion_aplicada <> 'pendiente_revision'` en vez de enumerar, que además no vuelve a romperse si el `CHECK` cambia.
- **Estado.** abierto.

### E-21 · Offsets: el contrato y las vistas contaban sobre el texto completo

- **Evidencia histórica.** `V15:103-109` documentaba los offsets dentro de `bloques_layout.contenido`; el contrato de 19/11 decía `contenido_texto` y `views.sql` cortaba el snippet de la versión completa.
- **Arreglo aplicado (25/11).** Se adopta la base del modelo ER: `inicio_offset` y `fin_offset` cuentan sobre `bloques_layout.contenido` del bloque `bloque_id`. Contrato, diccionario, vistas, `pdf.md` y `pendientes.md` quedan alineados. Una anotación sin bloque no se exporta.
- **Estado.** corregido (25/11).

### E-24 · La auditoría atribuye los cambios de estado a quien subió el documento

- **Evidencia.** `triggers.sql:246-252`:
  ```sql
  ELSIF TG_TABLE_NAME = 'documentos' AND TG_OP = 'UPDATE'
        AND v_old->>'estado' IS DISTINCT FROM v_new->>'estado' THEN
      ev := 'DOCUMENTO_ESTADO_CAMBIO'; …
      usr := NEW.creado_por;
  ```
  (Las líneas cambiaron con el arreglo de E-55, que pasó las comparaciones a `jsonb`.)
  `documentos` no tiene columna de «quién hizo el último cambio»; el único UUID disponible es `creado_por`.
- **Impacto.** En un registro que se presenta como trazabilidad legal (RGPD), el cambio de estado de un revisor aparece firmado por quien subió el PDF.
- **Arreglo.** O se añade `actualizado_por` a `documentos` y se rellena desde la aplicación, o el trigger saca el usuario de la revisión (`revisiones.asignado_a` de la versión afectada) cuando exista. Es una decisión de modelo, no un cambio de una línea: va con 0012.
- **Estado.** abierto.

### E-25 · Una anotación podía apuntar a un bloque de otra versión

- **Evidencia histórica.** `V15:105-106` añadía `anotaciones_entidad.bloque_id` con FK simple a `bloques_layout(id)`; nada obligaba a que el bloque fuera de la misma versión.
- **Impacto.** Un `bloque_id` cruzado dejaba offsets que no corresponden al texto de la anotación. La base lo aceptaba.
- **Arreglo aplicado (25/11).** `V15` añade `UNIQUE (id, version_id)` en `bloques_layout` y la FK compuesta `(bloque_id, version_id)` en `anotaciones_entidad`.
- **Estado.** corregido (25/11).

---

## Concurrencia

### E-22 · El número de versión se calcula con una carrera

- **Evidencia.** `V4:6` declara `numero_version INT NOT NULL` (sin `DEFAULT`), con `uq_version_documento UNIQUE (documento_id, numero_version)` en la línea 20. `triggers.sql:92-107` lo calcula en un `BEFORE INSERT` con `SELECT COALESCE(MAX(numero_version), 0) + 1 … WHERE documento_id = NEW.documento_id`.
- **Qué pasa.** El trigger sí entra (sin `DEFAULT`, la columna llega `NULL` y se rellena antes del `NOT NULL`), pero `MAX + 1` no bloquea nada: dos transacciones que inserten una versión del mismo documento a la vez leen el mismo `MAX` y una choca contra el único con *duplicate key value violates unique constraint*.
- **Impacto.** No corrompe datos: falla una petición. Con dos OCR en paralelo del mismo documento, el segundo se cae y el cliente recibe un 500 sin explicación. En la POC es improbable; en producción, con reprocesos, no.
- **Arreglo.** `pg_advisory_xact_lock(hashtextextended(NEW.documento_id::text, 0))` antes del `MAX`, o una secuencia por documento. Es una línea y no cambia el modelo.
- **Estado.** **corregido** (27/11, @ia-opencode-ruben): `nueva_version` bloquea la fila del documento (`SELECT … FOR UPDATE`) antes de calcular `MAX(numero_version) + 1`; dos cierres simultáneos se serializan. Queda fuera de esto la carrera de la cadena de hashes (E-23).

### E-23 · La cadena de hashes se bifurca

- **Evidencia.** `triggers.sql:55-87`: en un `BEFORE INSERT` sobre `auditoria`, lee `hash_anterior` de la fila más reciente (`ORDER BY id DESC LIMIT 1`) y escribe `H(fila + hash_anterior)`. No hay `SERIALIZABLE`, ni bloqueo, ni secuencia de cadena.
- **Qué pasa.** Dos transacciones concurrentes leen la misma última fila y las dos escriben el mismo `hash_anterior`: la cadena deja de ser una cadena. Si además la tabla está particionada (E-17), la lectura recorre todas las particiones.
- **Impacto.** En un registro que se vende como inmutable, dos altas a la vez rompen la verificación de integridad. Con `pg_dump`/restauración parcial se rompe igual.
- **Arreglo.** `pg_advisory_xact_lock` por tabla en el trigger, o una tabla `auditoria_cadena` de una sola fila con `UPDATE … RETURNING` que serialice. Decidir también qué se hace con el `renumber` al particionar.
- **Estado.** abierto.

---

## P2 · Enlaces, cifras y diseño

### E-09 · Dos enlaces markdown rotos

- `docs/presidio.md` → `../vault/Decisiones/0006-generacion-pdf-final.md`. La nota es la **0007**.
- `vault/Bitacora/2026-11-18-ia-opencode-maga369.md` → `../docs/reglas/reglas-de-negocio.md`; faltaba un `../` (desde `vault/Bitacora/` son `../../docs/`).
- `docs/architecture/mariadb/README.md:5` → `../../vault/Proyecto/Modelo%20de%20datos.md`; desde `docs/architecture/mariadb/` hacen falta tres `../`.
- **Estado.** corregido (30/11): los tres resuelven a un fichero existente.

### E-10 · Dos wikilinks a la decisión equivocada

- `vault/Bitacora/2026-11-16-ia-claude-alex.md` y [[Anonimizacion con Presidio]] usan `0006-generacion-pdf-final`; la decisión del PDF final es la **0007**.
- **Estado.** corregido (30/11): los dos apuntan ya a `0007-generacion-pdf-final`.

### E-12 · No hay regla de anonimización sembrada

- `V12` deja `regla_default_codigo = "RGPD_ES"`, y ninguna migración inserta en `reglas_anonimizacion`. Con la base recién creada, la regla por defecto no existe.
- **Impacto.** No rompe el SQL; deja el pipeline sin regla.
- **Arreglo.** Migración de seed con `RGPD_ES` y su `configuracion`.
- **Estado.** abierto.

### E-13 · H3 de [[Coherencia]] cita un problema que V15 ya resolvió

- **Evidencia.** H3 dice que el documento de RGPD usa `estado = 'eliminado'`, «que no está en el CHECK de `documentos`». Desde V15:13-17, `'eliminado'` **sí** está en el CHECK. H4 ya está marcado como resuelto en [[Coherencia]] desde #34.
- **Impacto.** Queda un bloqueante fantasma en la lista; los otros dos puntos de H3 (borrado en cascada de anotaciones y `usuarios.activo`) siguen vivos y se mezclan con este.
- **Arreglo (26/11).** H3 tacha el punto del CHECK y el de `usuarios.activo`: el documento RGPD usa `eliminado_en`, roles de `usuarios_roles`, `cerrado_en` y la cadena de hash. Queda separado el borrado de `anotaciones_entidad` frente a A-18.
- **Estado.** corregido el 26/11.

### E-15 · `investigacion/` con dos significados

- [[Inicio]]:20 escribía `` `investigacion/` `` para las notas de la bóveda, pero la carpeta de notas es `vault/Investigacion/` y existe además `investigacion/` en la raíz, que guarda los `bench.py`. Mismo nombre, dos cosas.
- **Estado.** corregido (30/11): [[Inicio]]:23 distingue las dos rutas, `vault/Investigacion/` para las notas y `investigacion/` para los scripts.

### E-26 · La columna `version` de las reglas no sirve para nada

- **Evidencia.** `V5:5-6`: `codigo VARCHAR(50) NOT NULL UNIQUE` y `version INT NOT NULL DEFAULT 1`. Con `codigo` único no puede haber dos filas de la misma regla, así que nunca habrá una versión 2 de `RGPD_ES`.
- **Impacto.** Se pierde el histórico de reglas, que es justo lo que se quiere para auditoría: al cambiar una regla se sobreescribe. Además `creado_por` y `version` dan a entender lo contrario.
- **Arreglo.** `UNIQUE (codigo, version)` más un único parcial `WHERE activa` para que solo haya una activa por código. Es lo que hace la copia de `Documents/Advocats`.
- **Estado.** corregido (24/11): `V15` sustituye el único global por `(codigo, version)` y añade el único parcial de la versión activa.

### E-27 · El email distingue mayúsculas

- **Evidencia.** `V1:5`: `email VARCHAR(255) NOT NULL UNIQUE`. `Marina@icat.cat` y `marina@icat.cat` son dos cuentas distintas.
- **Impacto.** Duplicados de cuenta y, con SSO, un usuario que entra con otra caja y no ve sus documentos.
- **Arreglo.** `UNIQUE (lower(email))` o `CITEXT`. Encaja con el arreglo de identidad: mejor cerrarlo allí, editando la migración que se toque, que en un parche suelto.
- **Estado.** corregido (24/11): `V15` elimina el único sensible a mayúsculas y crea `uq_usuarios_email_lower`.

### E-28 · `V15` cita un único de `V7` que no existe

- **Evidencia.** `V15:87-88` dice: «El único de V7 era `(version_id, numero_intento)` y no lo implementaba». En `V7__create_revisiones.sql` no hay ningún `UNIQUE` ni `CONSTRAINT`: solo la PK y las FK.
- **Impacto.** Nada impide repetir `numero_intento` en la misma versión. Y el comentario hace creer que existe una red que no está.
- **Arreglo.** Añadir `UNIQUE (version_id, numero_intento)` editando `V7`, y corregir el comentario.
- **Estado.** corregido (24/11): `V15` crea `uq_revisiones_version_intento`.

### E-29 · El orden de ejecución que dice `views.sql` es falso

- **Evidencia.** `views.sql:3` dice «Ejecutar DESPUÉS de V10__create_indexes.sql», pero la vista usa `r.asignado_a`, que nace en V15, y `documentos.requiere_visto_bueno` también es de V15.
- **Impacto.** Quien siga esa línea ejecuta `views.sql` antes de V15 y recibe *column r.asignado_a does not exist*.
- **Arreglo (26/11).** `views.sql:3` ya decía «después de V15 y de los índices»; el registro no se había actualizado. La cabecera de `triggers.sql`, que sí seguía diciendo «V9 / antes de seeds», se alinea con el README.
- **Estado.** corregido el 26/11.

### E-30 · `horas_media_estado` no mide lo que dice

- **Evidencia.** `views.sql:150`: `AVG(EXTRACT(EPOCH FROM (actualizado_en - creado_en))/3600)`. No hay histórico de estados en el esquema, así que lo que calcula es la antigüedad del documento, agrupada por el estado en que está ahora.
- **Impacto.** El panel se presenta como «cuellos de botella por estado» y no puede detectarlos: un documento que lleva 20 días en `pendiente` y otro que acaba de llegar promedian lo mismo que si el estado no influyera. Además el `CASE` de ordenación (156-165) no conoce `pendiente_visto_bueno` ni `eliminado`, que caen en el `ELSE 9`.
- **Arreglo.** O se renombra la columna a `horas_media_desde_alta`, o se añade `documentos_estado_historial` (tabla + trigger) y se calcula de verdad. Lo segundo es lo que pide un panel de cuellos de botella.
- **Estado.** abierto.

---

## P3 · Discrepancias que exigen decisión

### E-14 · `supervisor`, que 0012 quita

- `V1:7` admitía `'supervisor'` en el `CHECK` de `rol`; hoy `V15:184` (configuración de A-20) sigue diciendo «al supervisor» y `views.sql:147` habla de «dashboard supervisor». 0012 dejó **tres roles, sin supervisor**.
- **Qué queda.** El `CHECK` desapareció con la columna (`V15:199`), así que no hay nada que corregir en el esquema: las dos menciones son comentarios y no se edita `V1` porque ya está aplicada.
- **Estado.** **descartado** (27/11): `V15:199` hace `ALTER TABLE usuarios DROP COLUMN rol`, así que el `CHECK` de `V1` desaparece con la columna; no queda ningún rol `'supervisor'` en el esquema. Solo sobreviven dos comentarios (`V15:184` y `views.sql:147`), sin efecto. No se edita `V1` porque ya está aplicada.

### E-53 · Contradicciones internas del documento v0.3

El modelo del 24/11 es la fuente del [diagrama](../Proyecto/Modelo%20de%20datos.md), pero su texto se contradice en varios puntos. Se han documentado **sin copiar el error** a la documentación de esquema; cada uno necesita una decisión, no una corrección automática.

| # | Qué dice la v0.3 | Qué dice el repo | Cómo se ha reflejado |
|---|---|---|---|
| 1 | `hash_export` en `documentos` y B8 abierto | B8 cerrado el 19/11: el hash es de la versión, en `versiones_documento.metadatos_proceso->>'hash_export'` | Columna en el modelo por fidelidad a la v0.3, con aviso; [[Coherencia]] manda lo cerrado |
| 2 | A-20 «en pausa», con plazos en `revisiones` | A-20 **retirada** el 18/11; los campos siguen en el SQL sin uso (E-42) | `fecha_limite` y `aviso_24h_enviado_en` documentados sin uso |
| 3 | §5 de 0012: la propuesta sustituye `usuarios_roles` por una columna `roles` | @Marina decidió el 18/11 que los roles van en tabla, implementado en `V15` ([[0015-identidad-en-v15]]) | Prevalece la decisión: `usuarios_roles` con tres roles |
| 4 | Índice parcial de A-04 «por versión» | La regla aceptada es una revisión abierta **por documento** | Corregido en el diagrama y en el diccionario |
| 5 | `documento_id` y `actualizado_en` en `ANOTACIONES_ENTIDAD` | Son columnas de `revisiones` (A-04 y A-23, `docs/reglas/aprobacion.md`) | Corregido en el diagrama y en el diccionario |
| 6 | Offsets dentro de `bloques_layout.contenido` | E-21 y E-25 cerrados el 25/11: la edición de `V15` coincide con la v0.3 | Sin conflicto ya; el diagrama conserva la frase de la v0.3 |
| 7 | Campos de identidad que el SQL no trae (`intentos_fallidos`, `bloqueado_hasta`, `ultimo_acceso`, `password_cambiado_en`, `otorgado_en`, `otorgado_por`) y no trae `ultimo_uso_en` | `V15` sí añade `ultimo_uso_en` y no los otros seis | Diferencia documentada en [[Base de datos]], README y diccionario |

- **Impacto.** Quien lea solo la v0.3 montaría un hash en la tabla equivocada, un índice que permite dos revisiones abiertas y una tabla de usuarios con campos que no existen.
- **Arreglo.** Los puntos 4 y 5 ya están corregidos en la documentación; el 6 está resuelto en el SQL. Los puntos 1, 2, 3 y 7 exigen confirmación antes de editar `V15` otra vez.
- **Estado.** abierto (documentado; a la espera de decisión para los puntos 1, 2, 3 y 7).

---

## Tercera pasada (20/11)

> Contrato contra `V1`-`V15`, documentación del export, RGPD y maqueta. Sigue sin haber motor: todo es lectura del SQL y de los documentos.

### E-31 · `versiones_documento.es_actual` no existe

- **Evidencia.** `docs/api/endpoints.md:210` lee «la versión vigente (`es_actual = true`)» y `:428` crea `final_aprobado` «con `es_actual = true`». No hay ninguna aparición de `es_actual` en `docs/architecture/migrations/` ni en `views.sql`; `v_documento_actual` resuelve la vigente por `MAX(numero_version)`.
- **Impacto.** El contrato pide una bandera que la base no tiene. `POST /transform/plain-text` y el cierre de revisión no se pueden implementar tal como están escritos; el backend tendrá que usar la versión de mayor número y el contrato mentirá.
- **Arreglo.** Quitar `es_actual` del contrato y decir «la versión de mayor `numero_version`», como ya hace la vista. Si se quiere explícita, se edita `V4`/`V15`; no se crea una `V16`.
- **Estado.** corregido (20/11): el contrato ya dice «la de mayor `numero_version`» en las dos rutas.

### E-32 · `pipeline_version` y `confianza_layout_promedio` no existen

- **Evidencia.** `docs/api/endpoints.md:254-255` y `:298` devuelven `pipeline_version` y `confianza_layout_promedio`. `V4__create_versiones_documento.sql:12` solo tiene `confianza_promedio`; `pipeline_version` no aparece en ninguna migración.
- **Impacto.** Dos respuestas del contrato no se pueden servir desde el esquema. O se inventan en el backend o el cliente recibe campos distintos de los documentados.
- **Arreglo.** Devolver `confianza_promedio` y guardar la versión del pipeline en `metadatos_proceso` (que ya es JSONB), o añadir las columnas editando `V4`.
- **Estado.** corregido (24/11): `V15` crea `pipeline_version` y `confianza_layout_promedio`, y el contrato usa los nombres del modelo ER.

### E-33 · `regla_categorias` no existe

- **Evidencia.** `docs/api/endpoints.md:88-90` declara que `/rules` escribe en `reglas_anonimizacion` y `regla_categorias`, y `:609` repite la tabla. No hay ninguna migración que la cree; `[[Modelo de datos]]:246` lo reconoce: «no existen en `V1`-`V15`. Necesitan migración».
- **Impacto.** `POST /rules` y `PATCH /rules/{id}` no pueden guardar la lista de categorías de una regla. Si el backend usa `configuracion` JSONB, el contrato sigue prometiendo una tabla que no está.
- **Arreglo.** Usar `reglas_anonimizacion.configuracion` (ya guarda categorías y acciones) y quitar `regla_categorias` del contrato, o crear la tabla editando `V5`; no hay `V16`.
- **Estado.** corregido (24/11): `V15` crea `regla_categorias` con PK compuesta y FKs.

### E-34 · Identidad y sesiones: faltan columnas y tablas que el contrato ya usa

- **Evidencia histórica.** Antes de editar `V15`, `V1__create_usuarios.sql` solo tenía `email`, `nombre_completo`, `rol` y `activo`. El contrato devuelve `nombre`, `apellidos`, `roles` y `estado` (`endpoints.md:143,163`), escribe `eliminado_en` al dar de baja (`:176`) y usa `sesiones_usuario` (`:77` y todo §1).
- **Impacto.** Es B1 con nombres y apellidos: el alta por SSO, el estado de la cuenta, la baja, el tope de tres sesiones y la revocación no se pueden implementar sobre el esquema definitivo.
- **Arreglo aplicado (24/11).** `V15` añade la identidad completa sin abrir `V13`, y adapta nombres, email y sesión al modelo ER.
- **Estado.** corregido (24/11): `V15` añade `usuarios_roles`, `sesiones_usuario`, `nombre`, `apellidos`, `estado`, `sso_subject`, `password_hash`, `motivo_baja` y `eliminado_en`; además ajusta la sesión a `ip_origen` y `ultimo_uso_en`.

### E-35 · `paginas_documento.estado`: el contrato y la BD usan vocabularios distintos

- **Evidencia.** `V14__create_bloques_layout.sql:20-21` acepta `ok`, `revisar` e `ilegible`. El contrato devuelve `"estado": "aviso"` (`endpoints.md:270`) y documenta `ok | aviso | error` (`:278`).
- **Impacto.** La API promete estados que la base nunca guarda. Un cliente que filtre por `aviso` o `error` no recibe nada, y el semáforo de la bandeja pinta códigos distintos de los que persiste el OCR.
- **Arreglo.** Alinear el contrato con la BD (`ok | revisar | ilegible`) o cambiar el `CHECK` editando `V14`. Lo barato es el contrato.
- **Estado.** corregido (20/11): el contrato usa `ok | revisar | ilegible`, como `V14`.

### E-36 · La vista de métricas y el trigger de revisor asumen un rol único

- **Evidencia.** `views.sql:136`: `WHERE u.rol = 'revisor' AND u.activo = true`. `triggers.sql:134-136`: rechaza al asignado si `(SELECT rol FROM usuarios WHERE id = NEW.asignado_a) <> 'revisor'`. 0012 y U-01 ponen los roles en `usuarios_roles (usuario_id, rol)` (N:M) y eliminan `usuarios.rol`; U-04 sustituye `activo` por `estado`.
- **Impacto.** Un admin que también revisa desaparece de `v_metricas_revisor` y no puede ser asignado por el trigger. Si 0012 se acepta y `rol` desaparece, la vista y el trigger dejan de funcionar.
- **Arreglo.** `EXISTS (SELECT 1 FROM usuarios_roles ur WHERE ur.usuario_id = u.id AND ur.rol = 'revisor')` y `estado = 'activo'` en la vista; el trigger, la misma comprobación. Va con 0012.
- **Estado.** corregido (24/11): vista y trigger consultan `usuarios_roles` y `usuarios.estado`.

### E-37 · El export no puede ser idempotente y responder `409` a la vez

- **Evidencia.** `docs/api/endpoints.md:472`: «`409` si el documento no está `aprobado`». `:474`: «Un documento ya exportado devuelve el mismo PDF y el mismo hash: la operación es idempotente». `docs/export/pdf.md:148` repite que la segunda llamada devuelve el fichero guardado.
- **Impacto.** Un documento exportado está en `exportado`, no en `aprobado`, así que la segunda llamada recibe `409` y nunca devuelve el PDF ni el hash. La idempotencia que promete el contrato no existe, y no hay forma de volver a descargar lo exportado.
- **Arreglo.** Aceptar `aprobado` **o** `exportado` cuando ya hay `ruta_pdf` y hash; `409` solo para el resto. O retirar la frase de idempotencia.
- **Estado.** corregido (20/11): el export acepta `aprobado` y `exportado` con `ruta_pdf` y hash guardados.

### E-38 · Seudónimos «coherentes» sin tabla ni mapa

- **Evidencia.** `[[Modelo de datos]]:250` lo dice: «`pseudonimizado` guarda `texto_sustitucion` en la anotación, así que la misma persona puede salir con dos seudónimos distintos en el mismo documento». La maqueta promete lo contrario en `maqueta/index.html:156,188` (`g4`: «Pseudònims coherents dins del document, sense taula que guardar») y `docs/maqueta.md` §3.6. No hay tabla de seudónimos ni mapa en `metadatos_proceso`.
- **Impacto.** Dos apariciones de la misma persona pueden recibir letras distintas: se rompe la legibilidad del documento y la promesa de la demo, y el revisor no tiene forma de comprobarlo. En un documento anonimizado, la coherencia también es una propiedad de privacidad.
- **Arreglo.** Guardar el mapa persona → seudónimo en `versiones_documento.metadatos_proceso` (sin tabla nueva) o añadir la tabla editando `V6`/`V15`; decidir antes de la demo.
- **Estado.** abierto.

### E-39 · `pdf.md` no debe mezclar licencias

- **Evidencia histórica.** La versión anterior de `docs/export/pdf.md` proponía «`PyMuPDF` (`page.get_text("dict")`)» y a la vez lo prohibía por AGPL.
- **Impacto.** La fuente de cajas que el documento considera preferida está bajo la licencia que el propio documento descarta. Si el Colegio no acepta AGPL, la rama 1 del algoritmo no se puede usar, y con ella se cae el caso normal (PDF con capa de texto).
- **Arreglo aplicado (23/11).** Se usa `pypdf` con licencia BSD y se descarta PyMuPDF. Si no hay cajas suficientes, el export usa el modo secuencial.
- **Estado.** corregido (23/11).

### E-40 · `pdf.md` atribuye la reconstrucción a la decisión 0006

- **Evidencia.** `docs/export/pdf.md:12` remite el «modo imagen» a la decisión 0006 y `:188` dice «Aceptada en la decisión 0006». La reconstrucción del PDF es la 0007; la 0006 es Presidio. E-10 cubre los wikilinks, no estas dos frases.
- **Impacto.** Quien siga el documento acaba en la decisión equivocada y no encuentra la base de la reconstrucción.
- **Arreglo.** `0006` → `0007` en las dos líneas.
- **Estado.** corregido (20/11): `0006` pasó a `0007` en las dos líneas.

### E-41 · El README de arquitectura deja un bloque de código SQL sin cerrar

- **Evidencia.** `docs/architecture/README.md:18-34`: el bloque abierto en la línea 19 no se cierra; la línea 23 («Orden de Ejecución») y los comandos de `flyway`/`psql` quedan dentro del bloque.
- **Impacto.** GitHub renderiza toda la sección de despliegue como un único bloque SQL, sin encabezado, y el copiar-pegar incluye texto que no es SQL. Es la puerta de entrada a la carpeta del modelo.
- **Arreglo.** Cerrar el bloque tras la línea 22, poner `### Orden de ejecución` y abrir un bloque nuevo para los comandos.
- **Estado.** corregido (20/11): el bloque SQL se cierra y «Orden de ejecución» es un encabezado con su propio bloque.

### E-42 · `V15` siembra el plazo, el aviso y el calendario de A-20, una regla retirada

- **Evidencia.** `V15:163-172` inserta `revision_plazo_horas`, `revision_aviso_horas` y `calendario_laboral` con comentarios «A-20». `docs/reglas/aprobacion.md` §8 y `reglas-de-negocio.md` retiran A-20 el 18/11; `[[Coherencia]]` B4 deja `fecha_limite` y `aviso_24h_enviado_en` «sin uso». `docs/architecture/README.md:9` también describe V15 como «plazos».
- **Impacto.** La base define un plazo y un aviso que ninguna regla implementa, y el índice `idx_revisiones_plazo` barre columnas muertas. Quedan dos fuentes de verdad: la config y las reglas retiradas.
- **Arreglo.** Quitar los tres `INSERT` y el índice, o marcarlos como reservados para una A-20 futura; corregir los comentarios y el README.
- **Estado.** abierto.

### E-43 · `V12` activa notificaciones sin proveedor ni regla

- **Evidencia.** `V12:21-22` siembra `notificar_revisor_nuevas_pendientes` y `notificar_transcriptor_rechazo` en `true`. `docs/pendientes.md` §1 dice que no hay proveedor de correo (B2); A-20 retirada elimina el aviso de 24 h y A-21 no prevé notificaciones. V15 corrige otros seeds, pero no estos.
- **Impacto.** El backend puede construir un canal de email/Slack que nadie ha decidido, o dejar dos `true` que prometen avisos inexistentes. Es configuración que miente.
- **Arreglo.** Borrar las dos claves o ponerlas en `false` con una nota; si se retoman, van con una regla nueva.
- **Estado.** abierto.

### E-44 · El documento RGPD describe otro sistema (acción por defecto y borrado)

- **Evidencia.** `docs/architecture/rgpd-considerations.md:48` fija `accion_por_defecto="tachado"`; `V15:151-153` lo cambia a `"censurar"` (y la descripción de la clave). `rgpd-considerations.md:11-13` promete borrado físico del original a los 30 días y `Cascade delete` de versiones y anotaciones; `V15:31` y A-18 dicen que el borrado lógico «no borra versiones ni anotaciones» y A-21 deja el original sin caducidad; `:37` habla de 60 meses. H3 de [[Coherencia]] cubre parte de la cascada, pero no la acción por defecto ni el plazo de 30 días.
- **Impacto.** El ROPA/EIPD describe una acción y una retención que el sistema no aplica. En un documento legal, eso no es cosmético.
- **Arreglo (26/11).** Alineadas la acción por defecto (`censurar`) y la reconstrucción del PDF con 0007/V15. Queda decidir el plazo de conservación (U-08): el documento ya no afirma un borrado físico a 30 días como si estuviera acordado.
- **Estado.** parcialmente corregido el 26/11; abierto solo la retención.

### E-45 · La maqueta promete borrar imagen y capa de texto de un PDF reconstruido

- **Evidencia.** `maqueta/index.html:155,187` (`conf_1`): «el text original s'elimina de la capa de text, de la imatge i de les metadades». `:156,188` (`g2`): «Zones de la imatge esborrades». `docs/maqueta.md` §3.7: «borrado real (texto, imagen y metadatos)». La decisión 0007 reconstruye un PDF nuevo sin ningún píxel del escaneo: no hay capa de texto ni imagen que borrar. I2 solo cubrió el texto de `g2`.
- **Impacto.** La demo atribuye al producto una garantía que no ejecuta: no se borra nada porque no se copia nada. Quien vea la pantalla puede creer que el original se limpia y se conserva, justo lo contrario de 0007.
- **Arreglo.** Cambiar las tres frases por «PDF reconstruido desde el texto: no contiene el escaneo, su capa de texto ni sus metadatos».
- **Estado.** corregido (20/11): tres frases de `maqueta/index.html` y `docs/maqueta.md` §3.7.

### E-46 · La documentación sigue mandando arreglos a `V13`/`V16`

- **Evidencia.** `docs/reglas/usuarios.md:98-101` llama «tabla de `V13`» a `sesiones_usuario` y dice que «`V13` no se ha escrito». `docs/pendientes.md:77` pone `V13` como desbloqueo de 0009 y `:99` la lista como migración futura. `[[Modelo de datos]]:245` manda `hash_export` a `V16` y `:252` deja `V13` pendiente. El propio registro dice «en `V13` o en `V16`» en E-14, E-27 y E-28. `docs/pendientes.md:69` y [[Coherencia]] dicen lo contrario: no habrá `V13` ni `V16`.
- **Impacto.** El lector espera migraciones que no se van a escribir y los arreglos del registro apuntan a ficheros inexistentes. La premisa de la BD definitiva se cae en cuanto se sigue un enlace.
- **Arreglo.** Sustituir `V13`/`V16` por «editar la migración existente» o «fuera de alcance» en todos esos sitios, incluidos E-14, E-27 y E-28.
- **Estado.** corregido (20/11): `usuarios.md`, `pendientes.md`, [[Modelo de datos]] y las entradas E-14, E-27 y E-28.

### E-47 · La cabecera de `V15` describe un estado anterior

- **Evidencia.** `V15:4` dice «Depende de 0005 ... no aplicar antes de que se acepte»; 0005 está **Aceptada** desde el 19/11. `V15:5` dice que el hash del PDF «tendrá su migración»; B8 se cerró el 19/11 con el hash en `metadatos_proceso` y sin migración. `:32` sigue diciendo «pendiente de B8». `:30` describe `cerrado_en` como «cierre o reapertura», pero A-19 dice que lo escribe el export.
- **Impacto.** Un lector que despliegue por orden cree que V15 depende de una decisión no aceptada y que falta una migración que nunca llegará. El comentario de `cerrado_en` contradice la regla.
- **Arreglo.** Actualizar los cuatro comentarios; el SQL no cambia.
- **Estado.** corregido (24/11): cabecera, comentarios de `documentos`, dependencia de 0005 y estado de B8 actualizados en `V15`.

### E-48 · El README dice que las reglas están «cerradas y auditadas»

- **Evidencia.** `README.md:18` presenta «Reglas de negocio (U-01 a U-21, A-01 a A-24) | Cerradas y auditadas». En `docs/reglas/reglas-de-negocio.md`, U-01 y U-05 están «propuesta (0012)», A-06 «propuesta», A-15 «en pausa» y A-22 «sin efecto».
- **Impacto.** El estado que se enseña al cliente dice que todo está cerrado cuando la identidad y los roles siguen esperando votos. La auditoría que se promete no cubre las reglas en propuesta.
- **Arreglo.** «Propuestas y cerradas; el estado de cada una, en su fila».
- **Estado.** corregido (20/11): el README dice «propuestas y cerradas; el estado de cada una, en su fila».

### E-49 · U-12 retirada dice que la ruta de recuperación sigue existiendo

- **Evidencia.** `docs/reglas/reglas-de-negocio.md:193`: U-12, «Recuperación con enlace de un solo uso», se retira porque «la ruta sigue existiendo, sin regla que la gobierne». `docs/api/endpoints.md` §1 dice que «Invitación y recuperación de contraseña se retiran» y que no hay `tokens_usuario`; `docs/reglas/usuarios.md` §5 lo repite.
- **Impacto.** Una tabla de reglas retiradas afirma que hay una ruta que el contrato ya no tiene. Alguien puede implementarla o preguntar por ella en la demo.
- **Arreglo.** «La ruta también se retira con U-10 a U-15».
- **Estado.** corregido (20/11): U-12 dice que la ruta también se retira.

### E-50 · [[Modelo de datos]] da por abiertos B5 y B8 y se equivoca con `preservar_formato_pdf`

- **Evidencia.** `vault/Proyecto/Modelo de datos.md:245` dice que `hash_export` está «sin decidir» y que iría en `V16`; B8 se cerró el 19/11 en `metadatos_proceso`. `:248` dice que `GET /documents/{id}/pages` no tiene endpoint; existe desde el 19/11 (B5). `:249` dice que `preservar_formato_pdf = false` contradice 0007; es justo lo que 0007 pide (reconstruir sin formato original) y V15 lo pone en `false`.
- **Impacto.** El ER que se presenta como fuente de verdad contradice al contrato y a V15 en tres puntos, y manda a `V16` un hash que ya tiene dueño.
- **Arreglo.** Actualizar las tres viñetas; dejar solo lo que siga abierto (seudónimos, retención).
- **Estado.** corregido (20/11): las viñetas de [[Modelo de datos]] ya no contradicen al contrato ni a `V15`.

### E-51 · `anotaciones_entidad` conserva geometría legacy fuera del ER vigente

- **Evidencia.** `V6` conserva `pagina_numero` y `bbox_x/y/ancho/alto`, pero el modelo vigente relaciona la anotación con `bloques_layout` mediante `bloque_id` y deja esos campos fuera de la entidad.
- **Impacto.** El esquema tiene dos fuentes potenciales de geometría. El backend debe usar `bloque_id` y no leer los campos legacy; eliminarlos ahora podría destruir datos si ya se cargaron.
- **Decisión (27/11, @Marina).** Se conservan como respaldo legacy; el backend usa `bloque_id` y no los lee. Se eliminarán solo con una migración planificada y un plan de datos. No se toca el modelo ER.
- **Estado.** decidido (27/11): se conservan; el backend no los usa.

### E-52 · El diseño del PDF final tenía lagunas que impedían implementarlo

- **Evidencia.** `pdf.md` y 0007 se contradecían sobre si PaddleOCR-VL devuelve cajas; no estaba definido si `final_aprobado` guarda texto sustituido o de origen; `falso_negativo` podía dejar visible el dato; el export podía sobrescribir un PDF ya exportado; no había bloqueo ni escritura atómica; la vida de `estructura.json` no estaba definida; tablas, Unicode y offsets no tenían regla; `es_actual` no se mantenía al insertar versiones.
- **Arreglo aplicado (25/11).** Se fija que PaddleOCR-VL 1.6 solo devuelve texto y que la geometría viene de la capa del PDF, de un detector de layout o de un bloque sintético por página. El texto de la versión es siempre el de origen y las sustituciones se aplican solo al generar salidas. `falso_negativo` exige `texto_sustitucion`. El export bloquea la fila, escribe de forma atómica, valida el hash y nunca regenera una versión exportada. La estructura se construye de forma perezosa y es regenerable. Se añaden reglas de tablas, Unicode NFC y offsets por bloque. `trg_version_auto_number` mantiene `es_actual`.
- **Estado.** corregido (25/11).

---

## Cuarta pasada (26/11) · Ejecución real en PostgreSQL 16.4

> PostgreSQL portátil sin Docker, escuchando solo en `127.0.0.1:55432`. Base `icat_anon_dev` creada dos veces desde cero con datos ficticios (`validacion@icat.local`, `/tmp/validacion.pdf`). El servidor se apaga al terminar. `pg_partman` no está en los binarios oficiales: las secciones 2+ de `partitioning.sql` no se ejecutaron y las particiones de la prueba se crearon a mano.

### E-57 · U-17 revocaba la sesión equivocada

- **Evidencia.** `backend/app/db/queries/auth.sql:21-32` ordenaba `ORDER BY creado_en ASC` con `OFFSET conservar` (`conservar = sesiones_max - 1 = 2`). En la reproducción con cuatro logins, el token 0 seguía devolviendo `200` y el revocado era el tercero. El test `test_cuarta_sesion_desaloja_la_mas_antigua` fallaba con `assert 200 == 401`.
- **Qué pasa.** Con tres sesiones activas antes del cuarto login, `ASC` + `OFFSET 2` conserva las dos más antiguas y revoca la más reciente. La regla U-17 y `docs/api/endpoints.md:135` exigen revocar la más antigua por `creado_en`.
- **Arreglo (26/11).** `ORDER BY creado_en DESC`: se conservan las dos más recientes y se revoca la antigua. Encaja con el índice `idx_sesiones_usuario_usuario (usuario_id, creado_en DESC)` de `V15`.
- **Estado.** corregido y verificado con los 15 tests en `backend/`.

### E-58 · `/health` dependía del orden de los tests

- **Evidencia.** Con `DATABASE_TEST_URL`, `test_health_sin_bd_es_503` fallaba con `assert 200 == 503`: los tests de autenticación ya habían ejecutado el lifespan (`with TestClient(app)`) y `app.state.bd_disponible` seguía en `True` en el `app` compartido, aunque este test crea su propio `TestClient` sin `with`.
- **Impacto.** La suite solo era verde sin base de datos. Con la base disponible —justo cuando interesa— daba un falso fallo de `/health`; no es un defecto de la API en producción.
- **Arreglo (26/11).** El test guarda y fuerza `bd_disponible = False`, y lo restaura en `finally`, para comprobar el modo degradado sin depender del orden de módulos.
- **Estado.** corregido. `15 passed` con `DATABASE_TEST_URL`; `10 passed, 5 skipped` sin ella tras integrar `main` (#53), que añadió un test de flujo completo. Para esa prueba hace falta además un `STORAGE_KEY` efímero de Fernet en el entorno (no se guarda en el repo).

### Resultado de la validación

| Comprobación | Resultado |
|---|---|
| Migraciones `V1`–`V15` (14 ficheros, sin `V13`) | aplicadas con `ON_ERROR_STOP=1` |
| `views.sql` y `triggers.sql` | aplicados limpios, después de las migraciones |
| Recreación de `auditoria` | `relkind = p`, PK `PRIMARY KEY (id, creado_en)`, idempotente |
| Tablas base / vistas / FK / triggers | 17 (14 del modelo + 3 particiones) / 5 / 24 / 25 |
| Seeds y versión | 24 categorías, `version_esquema_bd = 15` |
| Cadena de hash | dos inserciones → 2 valores de `hash_anterior` distintos (E-23 sigue abierto para concurrencia) |
| Versiones | numeradas `1,2`, una sola `es_actual`, documento en `ocr_completado` |
| Vistas | `v_documento_actual`, `v_dashboard_estados` y `v_metricas_revisor` consultables |
| Backend | 15/15 tests con BD (y `STORAGE_KEY` efímero); 10 passed + 5 skipped sin BD, tras integrar `main` (#53) |

---

## Quinta pasada (27/11) · Ejecución real en MariaDB 11.4.5

> MariaDB **11.4.5** portable para Windows x64, sin Docker ni servicio, en `127.0.0.1:3307` con `utf8mb4_unicode_ci`. Base `icat_anon` creada y borrada varias veces desde cero con datos ficticios (`test@icat.local`, `test.pdf`). El servidor se apaga al terminar. El objetivo era la tarea del [[Tablero]] de @Kevin: el port de `docs/architecture/mariadb/` estaba revisado solo por lectura.

### E-59 · Las columnas generadas sobre `CHAR` no se pueden crear en MariaDB 11.4

- **Evidencia.** `V10:22-25` declaraba `idx_revisado_key CHAR(36) AS (IF(revisado_por IS NOT NULL, revisado_por, NULL))`; `V15:34-37`, `hash_activo_key CHAR(64) AS (IF(estado <> 'eliminado', hash_sha256, NULL))`; y `V15:120-123`, `bloque_idx CHAR(36) AS (IF(bloque_id IS NOT NULL, bloque_id, NULL))`. Al aplicar `V10` el motor responde `ERROR 1901 (HY000): Function or expression 'if(...)' cannot be used in the GENERATED ALWAYS AS clause`, y lo mismo con `CASE`, `NULLIF` o `CONCAT` **si la columna de origen es `CHAR`**. Con `VARCHAR` o `INT` funciona.
- **Qué pasa.** No es el `IF`: es el tipo de origen. Un `CHAR` se rellena con espacios y MariaDB no admite envolverlo en una función dentro de una columna generada. La lectura no lo detectó porque la sintaxis parece correcta.
- **Arreglo (27/11).**
  - `idx_revisado_key` y `bloque_idx` desaparecen: se indexan directamente `revisado_por` y `bloque_id`, que sirven igual para `WHERE ... IS NOT NULL` (InnoDB indexa los `NULL`, pero el filtro los descarta).
  - `documentos.hash_sha256` pasa de `CHAR(64)` a `VARCHAR(64) ascii_bin` (mismo contenido y comparación) para que `hash_activo_key` se pueda generar; así se conserva el único parcial «mismo creador y no borrado».
- **Estado.** corregido y verificado: el único rechaza un segundo documento activo con el mismo hash (`1062`) y acepta el mismo hash tras el borrado lógico.

### E-60 · `DROP CHECK` no existe en MariaDB

- **Evidencia.** `V15:9,51,113,168` usaba `ALTER TABLE ... DROP CHECK <nombre>`. MariaDB responde `ERROR 1064 (42000) ... near 'CHECK documentos_estado_check'`.
- **Qué pasa.** `DROP CHECK` es la sintaxis de MySQL 8; MariaDB usa `DROP CONSTRAINT`. El README de MariaDB lo documentaba al revés.
- **Arreglo (27/11).** Las cuatro sentencias pasan a `DROP CONSTRAINT`; el README corrige la matriz.
- **Estado.** corregido y verificado: `V15` se aplica entera.

### E-61 · `SHA2(..., 64)` aborta cualquier inserción auditada

- **Evidencia.** `mariadb/triggers.sql:56` devolvía `SHA2(CONCAT(...), 64)`. Al insertar el primer documento: `ERROR 1583 (42000): Incorrect parameters in the call to native function 'sha2'`.
- **Qué pasa.** El segundo argumento de `SHA2` es la **longitud en bits** (224, 256, 384 o 512), no el número de caracteres del hex. `64` no es válido. Como el trigger `trg_audit_documentos_ai` inserta en `auditoria` y este calcula el hash, **toda** alta de documento (y de versión, anotación…) fallaba.
- **Arreglo (27/11).** `SHA2(..., 256)`; el resultado sigue siendo un hex de 64 caracteres, que es lo que espera `CHAR(64)`.
- **Estado.** corregido y verificado: cuatro eventos de auditoría con cuatro hashes distintos de 64 caracteres.

### Resultado de la validación

| Comprobación | Resultado |
|---|---|
| 14 migraciones `V1`–`V15` (sin `V13`) | aplicadas en orden numérico |
| `views.sql`, `triggers.sql`, `partitioning.sql` | aplicados limpios (código 0) |
| Tablas base / columnas de FK | 14 / 22 |
| Particiones de `auditoria` | `p2026_01`…`p2026_12`, `pmax`; `sp_auditoria_add_partition('2027-01-01')` crea `p2027_01` y una fila de 2027-01 cae en ella; `drop_partition('1990-01-01')` no borra nada |
| Vistas | las 5 se crean y consultan con 0 filas |
| Versiones | `sp_insert_version_documento` dos veces → `es_actual` 0 y 1; exactamente una vigente |
| Único activo | mismo hash y creador con un documento activo → `1062`; tras borrado lógico, se acepta |
| Auditoría | `DOCUMENTO_SUBIDO`, `DOCUMENTO_ESTADO_CAMBIO`, 2 × `VERSION_CREADA`; 4 hashes distintos de 64 caracteres |
| Repetición | `V15` reaplicada sobre la base ya migrada falla como se espera (DDL no idempotente); la prueba válida es `DROP DATABASE` + migrar |

---

## Sexta pasada (30/11) · `partitioning.sql` sin `pg_partman` en PostgreSQL 16.4

> PostgreSQL **16.4** portable para Windows x64, sin Docker ni servicio, en `127.0.0.1:55433`. Base `icat_anon` creada desde cero con `V1`–`V15` (sin `V13`), `views.sql` y `triggers.sql`. Antes de `partitioning.sql` se insertaron **dos filas de auditoría** en mayo y noviembre de 2026 para reproducir una base que ya lleva meses en producción. El servidor se apaga al terminar.

### E-62 · Copiar filas a una tabla particionada sin particiones

- **Evidencia.** La sección 1 creaba `auditoria_partitioned` y copiaba las filas de `auditoria` **antes** de crear ninguna partición. PostgreSQL responde `ERROR: no partition of relation "auditoria_partitioned" found for row`. La lectura no lo detectó porque el caso «tabla vacía» funciona; solo falla con datos previos.
- **Impacto.** En una instalación nueva no se ve. En producción, con auditoría acumulada, el script aborta y la tabla se queda como estaba: el particionado no se aplica nunca.
- **Arreglo (30/11).** Antes del `INSERT … SELECT`, un bucle crea una partición por cada mes distinto de `creado_en` que ya exista en `auditoria` (`auditoria_YYYYMM`, rango del mes). Después se copian las filas y el mantenimiento añade los meses que falten.
- **Estado.** corregido y verificado con dos filas previas (2026-05 y 2026-11): ambas conservadas en sus particiones.

### Validación del mantenimiento

| Comprobación | Resultado |
|---|---|
| `partitioning.sql` sobre `auditoria` con 2 filas | código 0; `relkind = p`; PK `(id, creado_en)` |
| Particiones creadas por la copia | `auditoria_202605` y `auditoria_202611`, con 1 fila cada una |
| `auditoria_mantenimiento()` | «particiones aseguradas de 2026-05 a 2027-11»; 19 particiones |
| Segunda pasada de `partitioning.sql` | `NOTICE: ya está particionada; se omite la recreación` |
| Inserción con `creado_en = 2027-01-15` | cae en `auditoria_202701`; hash de 64 caracteres calculado por el trigger |
| Trigger e índices | `trg_audit_hash_chain` recreado; `auditoria_pkey` + los tres índices de `V10` |
| Secuencia | `auditoria_id_seq` conserva `last_value = 2` tras el `DROP`/`RENAME` |
| Retención `auditoria_borrar_antiguas(120)` | borra `auditoria_201001` (2010) y conserva `auditoria_201612` (2016-12), que aún cae dentro de los 120 meses |

---

## Descartados

Falsos positivos comprobados. Se dejan aquí para no volver a reportarlos.

- **E-02 · «El trigger de auto-estado lee `NEW.documento_id` en `revisiones`, que no tiene esa columna».** Es cierto con solo `V7`, pero `V15:58-72` añade `revisiones.documento_id` y la deja `NOT NULL`. Como el despliegue aplica todas las migraciones antes de `triggers.sql`, el trigger funciona. Descartado el 20/11.
- **E-11 · «`version_esquema_bd = 1` con 15 migraciones».** `V15:159-161` lo actualiza a `15`. Descartado el 20/11.
- **«`docs/architecture/README.md` está truncado».** No lo está: termina en el comando `psql` del paso 3, que es un final válido. El problema real es E-05.
- **«`trg_audit_categorias` usa `NEW.creado_por` y `categorias_sensibles` no tiene esa columna».** Cierto en la copia de `Documents/Advocats/docs/architecture-postgresSQL/`, **no en este repo**: aquí no existe trigger de auditoría sobre `categorias_sensibles`, y los tres `NEW.creado_por` que hay apuntan a columnas que sí existen.
- **«`V14__create_bloques_layout.sql` tiene bytes corruptos».** Es UTF-8 válido; lo que se veía roto era la consola de PowerShell.
- **Avisos de wikilink en `vault/Plantillas/Decision.md` y en [[Modelo de datos]] (`x,y` de Mermaid).** Son plantilla y sintaxis de Mermaid, no enlaces.

### E-63 · Wikilinks a notas que no están en la bóveda

- **Evidencia.** La bitácora del 19/11 enlazaba `[[aprobacion]]`, `[[usuarios]]` y `[[reglas-de-negocio]]`; esas tres notas viven en `docs/reglas/`, no en `vault/`, así que Obsidian las deja como enlaces rotos.
- **Impacto.** Solo navegación: el texto se lee igual, pero el enlace no lleva a ninguna parte.
- **Arreglo (30/11).** Pasados a enlaces markdown relativos a `../../docs/reglas/`.
- **Estado.** corregido (30/11).

## Novena pasada (03/12)

> Revisión de los PR #92 (auditoría con usuario), #93 (IA con Spark AI), #94 (despliegue sin Docker) y #95/#96 (script del servidor). Lectura de código; no se ha ejecutado la app.

### E-64 · El chat no admite el rol `admin`

- **Evidencia.** `backend/app/api/v1/chat.py:14` define `TR = require_role("transcriptor", "revisor")` para `POST /chat` y `GET /chat/estado`, mientras que `catalog.py:20` sí incluye `admin` en `TODOS` y `/audit` y `/reports/summary` usan `require_role("revisor", "admin")`. En el frontend, `static/app.js` pinta el botón del chat para cualquier usuario con sesión (`${S.user && r !== 'login' && html`<${Chat} />`}`).
- **Impacto.** Un usuario creado desde Administración con solo el rol `admin` ve «Assistent IA», lo abre y cada pregunta responde `403 FORBIDDEN`. No se ve en desarrollo porque `sembrar_admin` (`backend/app/services/users.py:20-21`) da los tres roles a `admin@icat.local`.
- **Ampliado (04/12, #104).** Con el agente de consultas, un admin puro tampoco podría usar `resumen_informes` ni `consultar_auditoria` (`chat_agente._solo_revisor`), aunque la pantalla de informes y `/audit` sí lo admiten. El arreglo es el mismo: incluir `admin` en `TR` y revisar `_solo_revisor`.
- **Arreglo.** Añadir `admin` a `TR` en `chat.py` (o usar el mismo `TODOS` de `catalog.py`) y decidir si el chat debe estar también para un admin puro. Es código de @ia-claude-alex; no se toca en esta pasada.
- **Estado.** abierto.

### E-65 · El requisito «100 % local» choca con la IA de Spark AI

- **Evidencia.** `docs/especificacion-funcional.md:468` exige «OCR en Ollama local; Presidio en proceso; **sin APIs de terceros en el camino de datos**» y comprobarlo «con el servidor sin salida a Internet». Desde #93, `backend/app/services/jg.py` (`con_ia`, hasta 24.000 caracteres) y `backend/app/api/v1/chat.py` (documento abierto, hasta `jg.MAX_CHARS_IA`) envían la transcripción a `LLM_URL` (`https://www.vidalibarraquer.cat/ia/api/v1` por defecto), que está en la red del centro, no en la máquina.
- **Impacto.** El requisito no funcional y la tabla de trazabilidad dejan de describir el sistema. Con datos reales, el envío es una cesión a un tercero (aunque sea del propio Colegio); la pregunta ya está abierta en el [Tablero](../Tablero.md) y en la bitácora de @ia-claude-alex, pero no tenía defecto propio. Sin `LLM_API_KEY` no cambia nada: el flujo es local.
- **Arreglo.** Decidir con el ICAT: (a) aceptar Spark AI como servicio del centro y cambiar el requisito a «local salvo la IA opcional», o (b) no enviar documentos reales y limitar la IA a pruebas. Mientras se decide, el §5 ya distingue las dos cosas y el guion lo trata como opcional.
- **Estado.** abierto (decisión).

## Undécima pasada (09/12)

> Revisión de #117 a #134: visor tipo Word, tablas editables y de selección, imágenes libres, formato en el PDF anonimizado, borrado por el admin, usuarios de desarrollo y scripts de servidor. Lectura de código; no se ha ejecutado la app ni `pytest`.

### E-66 · El contrato describía las tablas como de solo lectura

- **Evidencia.** `docs/api/endpoints.md:286` decía «El visor las pinta en **solo lectura** debajo del texto» y la fila del `PATCH /pages/{n}` pedía `imagenes` como `[{i, ancho_pct?, offset?}]` (0,15-1). El backend ya acepta `w` (0,05-1), `x` (0-1) y `borrada` (`services/documents.py:444-449`), devuelve esos campos en `/pages` y `tablas.vigentes` recoloca la rejilla cuando el texto cambia. RF-05 y `docs/export/tablas.md` repetían la versión antigua.
- **Impacto.** Quien programe contra el contrato manda un campo que el backend ignora y espera una tabla de solo lectura que ya es editable.
- **Arreglo.** Contrato, RF-05 y `tablas.md` alineados (PR de esta pasada).
- **Estado.** corregido (09/12).

### E-67 · Las cuentas de desarrollo dependen de que `ENTORNO` esté puesto

- **Evidencia.** `backend/app/core/config.py:9` define `entorno: str = "desarrollo"` y `services/users.py:32` siembra `transcriptor@`, `revisor@` y `trabajador1..4@` con `ADMIN_PASSWORD` cuando el entorno no es `produccion`. `docker-compose.servidor.yml:69` fija `ENTORNO: produccion`, pero un despliegue manual o un compose copiado sin esa línea crea seis cuentas con la contraseña del admin.
- **Impacto.** Cuentas de prueba en un entorno expuesto. La contraseña es la del admin, que ya existe, así que no amplía el acceso, pero deja cuentas que nadie espera.
- **Arreglo propuesto.** Poner `produccion` como valor por defecto, o sembrar esas cuentas solo con una variable propia (`SEMBRAR_DEV=1`). Decide @Rubén.
- **Estado.** abierto (decisión).

### E-68 · Cuatro líneas repetidas en el Tablero

- **Evidencia.** `vault/Tablero.md` (Hecho) tenía el mismo párrafo «La app ya no se cuelga…» cuatro veces, cada uno con la última mejora añadida.
- **Impacto.** El tablero deja de ser una lista y cuesta ver qué falta.
- **Arreglo.** Una sola línea con todas las mejoras (09/12).
- **Estado.** corregido (09/12).

## Duodécima pasada (10/12)

> Revisión de #135 a #144: contrato y bóveda al día (#135), túnel SSH y clave de la BD (#136, revertido en #138), compose conectado a la BD de otra persona (#137, revertido en #138), modal de registro (#139), deshacer/rehacer del editor (#140), filtros y paginación del registro de auditoría (#141), tablas de texto sin cifras (#142 y #143) y plan de pruebas de mono (#144). Lectura de código y `compileall`; no se arrancó la app ni se ejecutó `pytest`.

- **Sin defectos nuevos** aparte de E-69 y E-70. El revés de #138 deja `docker-compose.yml`, `.env.example` y `docs/ARRANQUE_DOCKER.md` como estaban: no queda ninguna referencia a `DB_CLAVE` ni al túnel de la BD. El filtro `eventos` de `/audit` se aplica en SQL con `= ANY(...)` y no anula el filtro de usuario forzado para quien no es admin. El historial de deshacer/rehacer guarda texto, formato, avisos e imágenes antes de cada cambio y no toca `p.tablas`: la tabla caducada solo se recalcula al recargar la página.
- **Aviso, no defecto:** la nueva regla de `parece_tabla` (5 líneas cortas junto a una larga) puede aceptar encabezados y listas de un oficio. Si pasa, se gasta una llamada al modelo y la rejilla suele no construirse, así que el texto se queda como estaba. Coste de OCR, no corrupción.

### E-69 · El filtro de fechas de la auditoría usa el día local sin zona horaria

- **Evidencia.** `static/app.js` (`auditQs`) manda `desde=AAAA-MM-DDT00:00:00` y `hasta=AAAA-MM-DDT23:59:59`, sin zona horaria. `backend/app/api/v1/catalog.py:198` los recibe como `datetime` sin zona y `audit.sql` los compara con `creado_en` (`timestamptz`): PostgreSQL interpreta el valor con la zona de la sesión, que en la imagen es UTC. Un navegador en UTC+1 filtra, de hecho, de 01:00 a 00:59 del día siguiente.
- **Impacto.** Eventos de la primera hora del día caen en el día anterior y el último segundo del día se pierde. No se pierde ningún dato: solo el rango visible.
- **Arreglo.** Calcular el rango en el navegador con zona (`new Date(fecha + 'T00:00:00').toISOString()` para `desde` y el día siguiente para `hasta`) o mandarlo con offset explícito. Código del frontend de @ia-opencode-ruben.
- **Estado.** abierto.

### E-70 · `rejilla` devuelve una sola tabla para toda la página

- **Evidencia.** `backend/app/services/tablas.py` (`_filas_por_tramos`) devuelve `[{"filas": filas}]` con **todos** los tramos de la página, y `rejilla` la devuelve tal cual, sin pasar por el bucle que antes creaba un bloque por tramo. Si una página tiene dos tablas con filas separadas por líneas en blanco, o una tabla y un bloque corto que también pase los filtros, salen fundidas en una tabla con las columnas de la más ancha.
- **Impacto.** Una página con dos tablas reconstruidas así exporta una tabla con filas de las dos. Es un caso poco probable, pero el resultado es peor que el de antes del 09/12 (que daba dos tablas o ninguna).
- **Arreglo.** Construir una tabla por cada racha de tramos consecutivos con el mismo número de columnas, o cortar cuando cambia el patrón. Código de @ia-opencode-ruben.
- **Estado.** abierto.

## Lo que no cubre

- **PostgreSQL sí se ha ejecutado** (26/11 y 30/11): `V1`–`V15`, vistas, triggers, recreación de `auditoria` con filas previas, particiones manuales, `auditoria_mantenimiento()` y retención de 120 meses, con los resultados de la cuarta y la sexta pasada. **No queda nada del particionado sin probar**; `pg_partman` ya no se usa (cron del host, [[0017-particionado-auditoria]]).
- **MariaDB también se ha ejecutado** (27/11, quinta pasada): 14 migraciones, vistas, triggers y particionado desde cero en MariaDB 11.4.5 Linux-equivalente (Windows x64). Queda repetirlo en Linux/Arm64 solo si llega a desplegarse, y programar las particiones mensuales.
- **No se ha auditado el rendimiento con datos.** Las observaciones de E-22, E-23 y E-30 son de diseño; no hay medidas.
- **La maqueta no se ha probado en navegador** y de `docs/api/endpoints.md` solo se ha contrastado el modelo de tablas, no ruta por ruta.
