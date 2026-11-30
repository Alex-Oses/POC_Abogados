# Parches propuestos para los defectos SQL abiertos

- **Fecha:** 30/11/2026
- **Autor:** @ia-codebuff-kevin
- **Estado:** propuesta, **sin aplicar**. `views.sql`, `triggers.sql` y las migraciones no se tocan aquí: el cambio exacto queda escrito para pegarlo tal cual.
- **Origen:** defectos abiertos del [Registro de errores](../../vault/Errores/Registro%20de%20errores.md). Cada parche lleva la comprobación que lo demuestra.
- **Alcance:** PostgreSQL (`docs/architecture/`) y su copia MariaDB (`docs/architecture/mariadb/`), que tiene las mismas consultas con otra sintaxis.

## E-18 · La cola ordena al revés (`views.sql:100-105`)

`nivel_riesgo` es texto: con `DESC` salen `medio`, `bajo` y `alto` al final.

```sql
-- antes
ORDER BY
    cs.nivel_riesgo DESC,          -- Alto riesgo primero
    ae.confianza_deteccion ASC,
    d.creado_en ASC;

-- después
ORDER BY
    CASE cs.nivel_riesgo
        WHEN 'alto'  THEN 1
        WHEN 'medio' THEN 2
        WHEN 'bajo'  THEN 3
        ELSE 4
    END,
    ae.confianza_deteccion ASC,
    d.creado_en ASC;
```

`categorias_sensibles.prioridad` (V15) **no** sirve aquí: ordena el solapamiento de categorías, no la gravedad.

Comprobación: con una anotación de cada nivel, la primera fila de la vista debe ser la de `alto`.

## E-19 · Tres `JOIN` internos esconden filas (`views.sql:42`, `:43`, `:204`)

```sql
-- v_documento_actual: creado_por es nullable (ON DELETE SET NULL)
JOIN usuarios u ON u.id = d.creado_por
    →  LEFT JOIN usuarios u ON u.id = d.creado_por

-- v_documento_actual: un documento recién subido aún no tiene versión
JOIN LATERAL ( …
    →  LEFT JOIN LATERAL ( …

-- v_entidad_detalle_diff: anotaciones_entidad.bloque_id admite nulos
JOIN bloques_layout bl ON bl.id = ae.bloque_id;
    →  LEFT JOIN bloques_layout bl ON bl.id = ae.bloque_id;
```

Efecto aceptado en el contrato: `creado_por_email` y las columnas de versión pasan a poder ser `NULL`. Hoy el backend no usa estas vistas; quien las use debe tolerarlo.

MariaDB (`mariadb/views.sql`): las mismas tres, en `:41`, en el `JOIN` a la tabla derivada de `ROW_NUMBER()` (no hay `LATERAL`) y en `:203`.

Comprobación: un documento con `creado_por = NULL` y otro sin ninguna versión deben aparecer en `v_documento_actual`.

## E-20 · El contador de confirmadas se queda corto (`views.sql:54`)

```sql
-- antes
COUNT(*) FILTER (WHERE accion_aplicada IN ('tachado','pseudonimizado','eliminado','mantenido')) AS confirmadas,

-- después
COUNT(*) FILTER (WHERE accion_aplicada <> 'pendiente_revision') AS confirmadas,
```

`V15` añadió `censurar` (la acción por defecto), `etiqueta` e `iniciales`; enumerar obliga a tocar la vista cada vez que cambie el `CHECK`, y negar la única acción «no confirmada» no.

MariaDB (`mariadb/views.sql:55`): `SUM(CASE WHEN accion_aplicada <> 'pendiente_revision' THEN 1 ELSE 0 END)`.

Comprobación: un documento con todas las entidades en `censurar` debe dar `entidades_pendientes_revision = 0`.

## E-30 · `horas_media_estado` mide antigüedad (`views.sql:156-172`)

No hay histórico de estados en el esquema, así que lo que se calcula es la antigüedad del documento agrupada por el estado en el que está ahora. Para el piloto, el parche honesto es renombrar y completar el orden:

```sql
AVG(EXTRACT(EPOCH FROM (actualizado_en - creado_en))/3600) AS horas_media_desde_alta,
…
ORDER BY
    CASE estado
        WHEN 'pendiente' THEN 1
        WHEN 'ocr_procesando' THEN 2
        WHEN 'ocr_completado' THEN 3
        WHEN 'anonimizando' THEN 4
        WHEN 'en_revision' THEN 5
        WHEN 'aprobado' THEN 6
        WHEN 'rechazado' THEN 7
        WHEN 'exportado' THEN 8
        WHEN 'pendiente_visto_bueno' THEN 9
        WHEN 'eliminado' THEN 10
        ELSE 11 END;

COMMENT ON VIEW v_dashboard_estados IS 'Antigüedad media de los documentos de cada estado; no es tiempo en el estado (no hay histórico)';
```

Un panel de cuellos de botella de verdad exige `documentos_estado_historial` (tabla y trigger), es decir, esquema nuevo y una decisión que abra migración: no cabe en «la BD es definitiva».

Comprobación: dos documentos del mismo estado, uno de 20 días y otro de hoy, dan la media de ambos; el nombre ya no promete lo que no mide.

## E-23 · La cadena de hashes se bifurca (`triggers.sql`, `trg_audit_hash_chain()`)

```sql
BEGIN
    -- E-23: sin esto, dos altas simultáneas leen el mismo hash_anterior
    -- y la cadena deja de ser una cadena. El lock es por transacción y por
    -- clave, no por tabla, así que sigue valiendo con `auditoria` particionada.
    PERFORM pg_advisory_xact_lock(hashtextextended('auditoria', 0));

    SELECT hash_anterior INTO last_hash
    FROM auditoria
    ORDER BY creado_en DESC, id DESC
    LIMIT 1;
    …
```

Notas:

- La misma clave tiene que tomarla el mantenimiento de `partitioning.sql` (`auditoria_mantenimiento`, recreación) para que no entren altas mientras reescribe la tabla.
- Queda fuera de este parche el reencadenado tras restaurar un `pg_dump` parcial: no hay herramienta de verificación y sería trabajo aparte.

Comprobación: dos `INSERT` en paralelo (dos sesiones sin `COMMIT`) deben quedar en serie; el segundo `hash_anterior` es el `hash` del primero.

## E-24 · La auditoría firma con quien subió el PDF (`triggers.sql:246-252`)

Hoy `usr := NEW.creado_por;` en la rama `UPDATE` de `documentos`: un cierre de revisor aparece a nombre de quien subió el fichero. Son tres piezas, y sin la tercera el parche no arregla nada:

```sql
-- 1) V15 (edición, sin V16), con el resto de columnas de `documentos`:
ALTER TABLE documentos
    ADD COLUMN actualizado_por UUID REFERENCES usuarios(id) ON DELETE SET NULL;
COMMENT ON COLUMN documentos.actualizado_por IS 'E-24: quién hizo el último cambio de estado; lo escribe el backend';

-- 2) triggers.sql, rama UPDATE de `documentos` en trg_audit_log_event():
usr := COALESCE(NEW.actualizado_por, NEW.creado_por);

-- 3) backend: rellenar `actualizado_por` en cada transición de estado (hoy no existe).
```

Sin el paso 3 el resultado es el mismo que ahora; con él, la trazabilidad legal deja de señalar al autor del PDF.

Comprobación: aprobar un documento desde la cuenta del revisor y leer la fila `DOCUMENTO_ESTADO_CAMBIO` de `auditoria`: `usuario_id` debe ser el del revisor.

## Cómo aplicarlo sin pisarse

| Parche | Fichero | Quién |
|---|---|---|
| E-18, E-19, E-20, E-30 | `views.sql` + `mariadb/views.sql` | @Marina |
| E-24, paso 1 | `V15` + `mariadb/migrations/V15` | @Marina |
| E-23, E-24 paso 2 | `triggers.sql` + `mariadb/triggers.sql` | @Rubén |
| E-24, paso 3 | `backend/app` | @Rubén |

Nada de esto se ha ejecutado contra una base: aquí no hay PostgreSQL. Las comprobaciones son consultas para correrlas al aplicarlo.
