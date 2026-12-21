# Arquitectura de Base de Datos — Anonimización iCAT

> Modelo objetivo: **`Modelo-ER-POC-ICAT-v0.3`** (24/11/2026), 14 tablas y 19 relaciones. `V15` ya crea las 14 tablas del modelo y `V16` añade `version_bloques` (mapa versión→bloques del versionado «solo cambios»; ver [versionado-bloques-inmutables.md](versionado-bloques-inmutables.md)); quedan algunas columnas del modelo que el SQL no trae (ver E-53 en el [diccionario](data-dictionary.md)).
>
> **Motor principal: PostgreSQL 14+** ([[0002-postgresql]], Aceptada). Existe además un [esquema equivalente para MariaDB](mariadb/README.md) como **segunda opción documentada**, no como despliegue alternativo: [[0018-mariadb-segunda-opcion]] (Aceptada 27/11). El backend Python no cambia.

---

## Modelo y esquema

| | Modelo v0.3 | SQL en `migrations/` |
|---|---|---|
| Tablas | 14 | 14 del modelo + `version_bloques` (`V16`) |
| Relaciones con nombre | 19 | las de las 14 tablas, con FK compuesta para `anotaciones_entidad.bloque_id` a través de `version_bloques` |
| FK internas | 23 + 1 referencia externa a la tabla de claves | las de V1–V16 |
| Vistas | — | 5 |
| Triggers | — | 16 |

La fuente del modelo es [`vault/Proyecto/Modelo de datos.md`](../../vault/Proyecto/Modelo%20de%20datos.md) y, en detalle, el [diccionario de datos](data-dictionary.md). Consideraciones RGPD: [rgpd-considerations.md](rgpd-considerations.md).

| Tabla del modelo | ¿En `migrations/`? |
|---|---|
| `usuarios` | Sí (`V1` + `V15`); sin los cuatro campos de bloqueo/intentos de la v0.3 |
| `usuarios_roles` | Sí (`V15`); sin `otorgado_en` ni `otorgado_por` |
| `sesiones_usuario` | Sí (`V15`); con `ultimo_uso_en`, ausente en la v0.3 |
| `documentos` | Sí (`V3` + `V15`); el hash del PDF vive en la versión (B8) |
| `paginas_documento` | Sí (`V14`) |
| `versiones_documento` | Sí (`V4` + `V15`), con `es_actual`, `pipeline_version`, `confianza_layout_promedio` y `regla_id`; `V16` quita el texto derivado (`contenido_texto`/`contenido_html`) |
| `bloques_layout` | Sí (`V14` + `V16`), inmutable y compartido por documento; la página y el orden viven en `version_bloques` |
| `version_bloques` | Sí (`V16`): mapa versión→bloques (página y orden de lectura); sostiene el versionado «solo cambios» y las anotaciones |
| `revisiones` | Sí (`V7` + `V15`) |
| `anotaciones_entidad` | Sí (`V6` + `V15`), con `regla_id` y offsets por bloque (E-21, E-25); `V16` referencia `version_bloques` con `ON UPDATE CASCADE` |
| `categorias_sensibles` | Sí (`V2` + `V15`), con timestamps |
| `reglas_anonimizacion` | Sí (`V5` + `V15`), con `UNIQUE (codigo, version)` |
| `regla_categorias` | Sí (`V15`) |
| `auditoria` | Sí (`V8`) |
| `configuracion_sistema` | Sí (`V9`) |

**Validado en PostgreSQL 16.4 (26/11)**: base `icat_anon_dev` creada desde cero sin Docker con `V1`–`V15`, `views.sql`, `triggers.sql` y la recreación de `auditoria` (17 tablas base, 5 vistas, 24 FK, 25 triggers, 24 categorías seed, `version_esquema_bd = 15`). Los 15 tests del backend pasan con base. Ver [[Registro de errores]], cuarta pasada.

**Validado en PostgreSQL (21/12/2026, `V16`)**: `V16` aplicada sobre una base V15 con datos heredados (versiones con `contenido_texto` sin bloques, bloques con UUID conservados, un `final_aprobado` con `version_revisada_id` y anotaciones) y `views.sql` detrás; `version_esquema_bd = 16`. Suite de backend con BD: todo en verde salvo `test_flujo_completo` (página 6 con capa de texto tenue), fallo preexistente en `main`; nuevo test de integración de versionado en verde. MariaDB queda pendiente de ejecutar en este entorno (ver [mariadb/README.md](mariadb/README.md)).

**Mantenimiento de particiones validado en PostgreSQL 16.4 (30/11)**: `partitioning.sql` se ejecutó sobre una `auditoria` **con filas previas** (mayo y noviembre de 2026). La sección 1 crea primero las particiones de esos meses y después copia las filas (E-62); `auditoria_mantenimiento()` deja 12 meses por delante, una fila de 2027-01 cae en su partición y `auditoria_borrar_antiguas(120)` borra solo las particiones anteriores al límite. Sin `pg_partman`: las tres funciones y el cron del host son la opción elegida en [[0017-particionado-auditoria]]. Ver [[Registro de errores]], sexta pasada.

---

## 📁 Estructura

```text
docs/architecture/
├── README.md                       # Este archivo
├── data-dictionary.md              # Diccionario del modelo v0.3 (14 tablas + version_bloques)
├── rgpd-considerations.md          # Análisis legal RGPD/LOPD + checklist
├── versionado-bloques-inmutables.md # V16: bloques compartidos y mapa por versión (0026 opción 6)
├── migrations/                     # Migraciones Flyway (V1..V16, sin V13)
│   ├── V1__create_usuarios.sql
│   ├── V2__create_categorias_sensibles.sql
│   ├── V3__create_documentos.sql
│   ├── V4__create_versiones_documento.sql
│   ├── V5__create_reglas_anonimizacion.sql
│   ├── V6__create_anotaciones_entidad.sql
│   ├── V7__create_revisiones.sql
│   ├── V8__create_auditoria.sql
│   ├── V9__create_configuracion_sistema.sql
│   ├── V10__create_indexes.sql
│   ├── V11__seed_categorias_sensibles.sql
│   ├── V12__seed_configuracion_inicial.sql
│   ├── V14__create_bloques_layout.sql     # bloques y páginas (B3, B5)
│   ├── V15__flujo_revision_y_export.sql   # cola, visto bueno, identidad y reglas (B1, B4, A-04, A-15, A-20)
│   └── V16__versionado_bloques_inmutables.sql # bloques compartidos + version_bloques (0026)
├── views.sql                       # Vistas API-ready (5 vistas)
├── triggers.sql                    # Triggers automáticos (16 triggers)
├── partitioning.sql                # Particionado mensual de auditoría y retención (sin extensiones)
└── mariadb/                        # Segunda opción documentada · [[0018-mariadb-segunda-opcion]]
    ├── README.md                   # Matriz de tipos/funciones y límites
    ├── migrations/                 # V1–V16 adaptadas (sin V13)
    ├── views.sql
    ├── triggers.sql
    └── partitioning.sql
```

---

## 🚀 Despliegue rápido

### Requisitos

- PostgreSQL **14+**
- Extensiones (ejecutar como superuser):

  ```sql
  CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
  CREATE EXTENSION IF NOT EXISTS pgcrypto;
  -- partitioning.sql no necesita extensiones: pg_partman queda como alternativa comentada.
  ```

### Orden de ejecución

```bash
# 1. Migraciones base (Flyway recomendado)
flyway -url=jdbc:postgresql://host:5432/icat_anon \
       -locations=filesystem:docs/architecture/migrations \
       migrate

# 2. Vistas y triggers (psql directo)
psql -d icat_anon -f docs/architecture/views.sql
psql -d icat_anon -f docs/architecture/triggers.sql

# 3. Particionado de auditoría (una sola vez en producción).
#    Recrea auditoria si aún no está particionada; la PK pasa a (id, creado_en)
#    según la decisión 0017 (Aceptada). Crea las particiones de los meses con
#    datos, 12 meses por delante y deja las funciones de mantenimiento.
#    El cron del host (día 1 de cada mes) ejecuta:
#      SELECT public.auditoria_mantenimiento();
psql -d icat_anon -f docs/architecture/partitioning.sql
```

---

## Segunda opción: MariaDB

[`docs/architecture/mariadb/`](mariadb/README.md) contiene el mismo modelo (14 tablas del modelo + `version_bloques`, 19 relaciones) adaptado a MariaDB 11.4 LTS: migraciones `V1`–`V16`, vistas, triggers, particionado y una matriz de tipos/funciones. **PostgreSQL sigue siendo el motor principal** ([[0002-postgresql]]): MariaDB está en [[0018-mariadb-segunda-opcion]] como segunda opción documentada y ya ejecutada, no como despliegue, y el backend `psycopg` no cambia. El README de MariaDB documenta los límites que condicionan la portabilidad (índices parciales, `es_actual`, FK con particiones y cadena de hash).
