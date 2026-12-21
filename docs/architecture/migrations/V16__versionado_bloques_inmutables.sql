-- V16 · Versionado «solo cambios»: bloques inmutables compartidos y mapa versión→bloques
-- Base: decisión 0026 (vault/Decisiones/0026-que-guarda-cada-version.md), opción 6.
--
-- Antes cada versión duplicaba el texto (versiones_documento.contenido_texto/html) y, al
-- anonimizar o reabrir, copiaba todas las filas de bloques_layout con UUID nuevos. Aquí:
--   * bloques_layout es la tabla de bloques inmutables del documento (sin version_id);
--   * version_bloques es el mapa de qué bloque ocupa cada página y orden en cada versión;
--   * las versiones nuevas comparten los bloques (copy-on-write al editar: bloque nuevo);
--   * final_aprobado guarda solo version_revisada_id en metadatos_proceso y no texto.
--
-- Conserva los UUID de bloque existentes y rellena version_bloques desde los bloques
-- actuales. No se puede aplicar dos veces (Flyway lo evita por su tabla de historial).

-- Las vistas actuales dependen de columnas que se eliminan; views.sql las recrea.
DROP VIEW IF EXISTS v_entidad_detalle_diff;
DROP VIEW IF EXISTS v_entidades_pendientes_revision;
DROP VIEW IF EXISTS v_documento_actual;

-- ---------------------------------------------------------------------------
-- 1. bloques_layout pasa a ser por documento (inmutable y compartible)
-- ---------------------------------------------------------------------------
ALTER TABLE bloques_layout
    ADD COLUMN documento_id UUID;

UPDATE bloques_layout bl
   SET documento_id = v.documento_id
  FROM versiones_documento v
 WHERE v.id = bl.version_id;

ALTER TABLE bloques_layout
    ALTER COLUMN documento_id SET NOT NULL,
    ADD CONSTRAINT fk_bloques_layout_documento
        FOREIGN KEY (documento_id) REFERENCES documentos (id) ON DELETE CASCADE,
    ADD CONSTRAINT uq_bloques_layout_id_documento UNIQUE (id, documento_id);

CREATE INDEX idx_bloques_layout_documento ON bloques_layout (documento_id);

COMMENT ON TABLE bloques_layout IS 'Bloques de layout inmutables del documento, compartidos entre versiones: offsets, visor y reconstrucción del PDF';
COMMENT ON COLUMN bloques_layout.documento_id IS 'Documento dueño del bloque; los bloques se comparten entre sus versiones y se borran con él';
COMMENT ON COLUMN bloques_layout.contenido IS 'Markdown reconocido del bloque: es el texto sobre el que cuentan los offsets de las anotaciones';
COMMENT ON COLUMN bloques_layout.calidad_semaforo IS 'Semáforo del OCR por bloque (POC OCR §8): verde, amarillo o rojo';

-- ---------------------------------------------------------------------------
-- 2. version_bloques: mapa de la versión (página y orden de lectura)
-- ---------------------------------------------------------------------------
CREATE TABLE version_bloques (
    version_id    UUID NOT NULL,
    documento_id  UUID NOT NULL,
    bloque_id     UUID NOT NULL,
    pagina_numero INT NOT NULL CHECK (pagina_numero > 0),
    orden_lectura INT NOT NULL CHECK (orden_lectura >= 0),

    CONSTRAINT pk_version_bloques PRIMARY KEY (version_id, bloque_id),
    CONSTRAINT uq_version_bloques_orden UNIQUE (version_id, pagina_numero, orden_lectura),
    CONSTRAINT uq_version_bloques_bloque_version UNIQUE (bloque_id, version_id),
    CONSTRAINT fk_version_bloques_version_documento
        FOREIGN KEY (version_id, documento_id)
        REFERENCES versiones_documento (id, documento_id) ON DELETE CASCADE,
    CONSTRAINT fk_version_bloques_bloque_documento
        FOREIGN KEY (bloque_id, documento_id)
        REFERENCES bloques_layout (id, documento_id) ON DELETE CASCADE
);

COMMENT ON TABLE version_bloques IS 'Mapa versión→bloques: qué bloque inmutable ocupa cada página y orden de lectura en cada versión';
COMMENT ON COLUMN version_bloques.pagina_numero IS 'Página física donde aparece el bloque en esta versión';
COMMENT ON COLUMN version_bloques.orden_lectura IS 'Orden de lectura del bloque dentro de la página en esta versión';

INSERT INTO version_bloques (version_id, documento_id, bloque_id, pagina_numero, orden_lectura)
SELECT version_id, documento_id, id, pagina_numero, orden_lectura
  FROM bloques_layout;

-- ---------------------------------------------------------------------------
-- 3. bloques_layout ya no pertenece a una versión: quitar columnas y únicos viejos
-- ---------------------------------------------------------------------------
ALTER TABLE anotaciones_entidad
    DROP CONSTRAINT IF EXISTS fk_anotaciones_bloque_version;

ALTER TABLE bloques_layout
    DROP CONSTRAINT IF EXISTS uq_bloques_layout_orden,
    DROP CONSTRAINT IF EXISTS uq_bloques_layout_id_version,
    DROP COLUMN version_id,
    DROP COLUMN pagina_numero,
    DROP COLUMN orden_lectura;

-- Versiones anteriores a V14 con contenido_texto pero sin bloques: un bloque sintético
-- conserva su texto. final_aprobado con versión revisada no lo necesita (las lecturas
-- resuelven version_revisada_id).
DO $$
DECLARE
    r       RECORD;
    v_bloque UUID;
BEGIN
    FOR r IN
        SELECT v.documento_id, v.id AS version_id, v.contenido_texto
          FROM versiones_documento v
         WHERE v.contenido_texto IS NOT NULL
           AND btrim(v.contenido_texto) <> ''
           AND NOT EXISTS (SELECT 1 FROM version_bloques vb WHERE vb.version_id = v.id)
           AND NOT (v.tipo_version = 'final_aprobado'
                    AND COALESCE(v.metadatos_proceso ->> 'version_revisada_id', '') <> '')
    LOOP
        INSERT INTO bloques_layout (documento_id, etiqueta, forma, bbox_x, bbox_y,
                                    bbox_ancho, bbox_alto, pagina_ancho, pagina_alto,
                                    contenido, calidad_semaforo)
        VALUES (r.documento_id, 'text', 'rect', 0, 0, 1, 1, 1, 1, r.contenido_texto, 'verde')
        RETURNING id INTO v_bloque;

        INSERT INTO version_bloques (version_id, documento_id, bloque_id, pagina_numero, orden_lectura)
        VALUES (r.version_id, r.documento_id, v_bloque, 1, 0);
    END LOOP;
END
$$;

-- Las anotaciones siguen contando offsets dentro del bloque; la FK ahora pasa por el
-- mapa de la versión. ON UPDATE CASCADE mantiene la anotación si el mapa se reapunta.
ALTER TABLE anotaciones_entidad
    ADD CONSTRAINT fk_anotaciones_bloque_version
    FOREIGN KEY (bloque_id, version_id)
    REFERENCES version_bloques (bloque_id, version_id)
    ON UPDATE CASCADE
    ON DELETE CASCADE;

COMMENT ON COLUMN anotaciones_entidad.bloque_id IS 'Bloque sobre cuyo `contenido` cuentan inicio_offset y fin_offset; debe estar en version_bloques de la misma version_id';
COMMENT ON COLUMN anotaciones_entidad.inicio_offset IS 'Índice de carácter dentro de bloques_layout.contenido, no del texto completo';

-- ---------------------------------------------------------------------------
-- 4. versiones_documento deja de guardar texto derivado
--    final_aprobado conserva version_revisada_id en metadatos_proceso.
-- ---------------------------------------------------------------------------
ALTER TABLE versiones_documento
    DROP COLUMN contenido_texto,
    DROP COLUMN contenido_html;

-- ---------------------------------------------------------------------------
-- 5. Búsqueda de texto completo sobre los bloques (docs_listar)
-- ---------------------------------------------------------------------------
CREATE INDEX idx_bloques_layout_busqueda
    ON bloques_layout USING GIN (to_tsvector('spanish', contenido));

-- ---------------------------------------------------------------------------
-- 6. Versión del esquema
-- ---------------------------------------------------------------------------
UPDATE configuracion_sistema
   SET valor = '16'::jsonb
 WHERE clave = 'version_esquema_bd';
