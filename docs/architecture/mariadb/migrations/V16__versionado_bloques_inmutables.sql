-- MariaDB 11.4+ · equivalente de migrations/V16__versionado_bloques_inmutables.sql
-- Versionado «solo cambios» (0026, opción 6): bloques inmutables compartidos por documento
-- y mapa `version_bloques` por versión. Conserva los UUID de bloque existentes.
-- Las vistas dependientes se recrean en views.sql.

DROP VIEW IF EXISTS v_entidad_detalle_diff;
DROP VIEW IF EXISTS v_entidades_pendientes_revision;
DROP VIEW IF EXISTS v_documento_actual;

-- ---------------------------------------------------------------------------
-- 1. bloques_layout pasa a ser por documento (inmutable y compartible)
-- ---------------------------------------------------------------------------
ALTER TABLE bloques_layout
    ADD COLUMN documento_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin;

UPDATE bloques_layout bl
    JOIN versiones_documento v ON v.id = bl.version_id
    SET bl.documento_id = v.documento_id;

ALTER TABLE bloques_layout
    MODIFY COLUMN documento_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    ADD CONSTRAINT fk_bloques_layout_documento FOREIGN KEY (documento_id)
        REFERENCES documentos (id) ON DELETE CASCADE,
    ADD CONSTRAINT uq_bloques_layout_id_documento UNIQUE (id, documento_id),
    ADD INDEX idx_bloques_layout_documento (documento_id);

-- ---------------------------------------------------------------------------
-- 2. version_bloques: mapa de la versión (página y orden de lectura)
-- ---------------------------------------------------------------------------
CREATE TABLE version_bloques (
    version_id    CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    documento_id  CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    bloque_id     CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    pagina_numero INT NOT NULL,
    orden_lectura INT NOT NULL,

    CONSTRAINT pk_version_bloques PRIMARY KEY (version_id, bloque_id),
    CONSTRAINT uq_version_bloques_orden UNIQUE (version_id, pagina_numero, orden_lectura),
    CONSTRAINT uq_version_bloques_bloque_version UNIQUE (bloque_id, version_id),
    CONSTRAINT chk_version_bloques_pagina CHECK (pagina_numero > 0),
    CONSTRAINT chk_version_bloques_orden CHECK (orden_lectura >= 0),
    CONSTRAINT fk_version_bloques_version_documento
        FOREIGN KEY (version_id, documento_id)
        REFERENCES versiones_documento (id, documento_id) ON DELETE CASCADE,
    CONSTRAINT fk_version_bloques_bloque_documento
        FOREIGN KEY (bloque_id, documento_id)
        REFERENCES bloques_layout (id, documento_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
  COMMENT='Mapa versión→bloques: qué bloque inmutable ocupa cada página y orden de lectura en cada versión';

INSERT INTO version_bloques (version_id, documento_id, bloque_id, pagina_numero, orden_lectura)
SELECT version_id, documento_id, id, pagina_numero, orden_lectura
  FROM bloques_layout;

-- ---------------------------------------------------------------------------
-- 3. bloques_layout ya no pertenece a una versión: quitar FK, columnas y únicos
-- ---------------------------------------------------------------------------
ALTER TABLE anotaciones_entidad
    DROP FOREIGN KEY fk_anotaciones_bloque_version;

ALTER TABLE bloques_layout
    DROP FOREIGN KEY fk_bloques_version;
ALTER TABLE bloques_layout
    DROP INDEX uq_bloques_layout_orden,
    DROP INDEX uq_bloques_layout_id_version;
ALTER TABLE bloques_layout
    DROP COLUMN version_id,
    DROP COLUMN pagina_numero,
    DROP COLUMN orden_lectura;

-- Versiones anteriores a V14 con contenido_texto pero sin bloques: un bloque sintético
-- conserva su texto. final_aprobado con versión revisada no lo necesita (las lecturas
-- resuelven version_revisada_id).
CREATE TEMPORARY TABLE tmp_v16_bloques (
    version_id   CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    documento_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    bloque_id    CHAR(36) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    contenido    TEXT NOT NULL,
    PRIMARY KEY (version_id)
) ENGINE=InnoDB;

INSERT INTO tmp_v16_bloques (version_id, documento_id, bloque_id, contenido)
SELECT v.id, v.documento_id, UUID(), v.contenido_texto
  FROM versiones_documento v
 WHERE v.contenido_texto IS NOT NULL
   AND TRIM(v.contenido_texto) <> ''
   AND NOT EXISTS (SELECT 1 FROM version_bloques vb WHERE vb.version_id = v.id)
   AND NOT (v.tipo_version = 'final_aprobado'
            AND COALESCE(NULLIF(JSON_UNQUOTE(
                    JSON_EXTRACT(v.metadatos_proceso, '$.version_revisada_id')), ''), '') <> '');

INSERT INTO bloques_layout (id, documento_id, etiqueta, forma, bbox_x, bbox_y,
                            bbox_ancho, bbox_alto, pagina_ancho, pagina_alto,
                            contenido, calidad_semaforo)
SELECT bloque_id, documento_id, 'text', 'rect', 0, 0, 1, 1, 1, 1, contenido, 'verde'
  FROM tmp_v16_bloques;

INSERT INTO version_bloques (version_id, documento_id, bloque_id, pagina_numero, orden_lectura)
SELECT version_id, documento_id, bloque_id, 1, 0
  FROM tmp_v16_bloques;

DROP TEMPORARY TABLE tmp_v16_bloques;

-- Las anotaciones siguen contando offsets dentro del bloque; la FK pasa por el mapa y
-- ON UPDATE CASCADE mantiene la anotación cuando se reapunta el mapa en copy-on-write.
ALTER TABLE anotaciones_entidad
    ADD CONSTRAINT fk_anotaciones_bloque_version
        FOREIGN KEY (bloque_id, version_id)
        REFERENCES version_bloques (bloque_id, version_id)
        ON UPDATE CASCADE ON DELETE CASCADE;

-- ---------------------------------------------------------------------------
-- 4. versiones_documento deja de guardar texto derivado
-- ---------------------------------------------------------------------------
ALTER TABLE versiones_documento
    DROP COLUMN contenido_texto,
    DROP COLUMN contenido_html;

-- ---------------------------------------------------------------------------
-- 5. Búsqueda de texto completo sobre los bloques (PostgreSQL usa GIN español;
--    MariaDB usa FULLTEXT sobre la misma columna)
-- ---------------------------------------------------------------------------
CREATE FULLTEXT INDEX ft_bloques_layout_contenido ON bloques_layout (contenido);

-- ---------------------------------------------------------------------------
-- 6. Versión del esquema
-- ---------------------------------------------------------------------------
UPDATE configuracion_sistema
   SET valor = '16'
 WHERE clave = 'version_esquema_bd';
