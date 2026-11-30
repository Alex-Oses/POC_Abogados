-- partitioning.sql
-- Particionado mensual de auditoria + retención automática
-- Sin extensiones: PostgreSQL 14+ estándar (pg_partman queda como alternativa al final).
-- Ejecutar UNA VEZ en producción (no en migraciones Flyway normales).
--
-- V8 crea auditoria sin PARTITION BY. PostgreSQL no permite convertirla con
-- ALTER TABLE ... PARTITION BY, así que aquí se recrea. No se edita V8: la BD
-- V1-V15 está cerrada (0011, 0015). La PK de la tabla particionada pasa a
-- (id, creado_en) porque toda PK debe incluir la clave de partición (E-17,
-- decisión 0017). El id sigue siendo BIGSERIAL: la secuencia es global.
-- El mantenimiento (alta mensual y retención de 120 meses) es un cron del host
-- que llama a auditoria_mantenimiento() (decisión 0017, 27/11/2026, @Kevin).

-- ============================================================
-- 1. Recrear auditoria como tabla particionada (E-03 y E-17)
-- ============================================================
DO $$
DECLARE
    seq_name text;
    v_mes date;
BEGIN
    IF to_regclass('public.auditoria') IS NULL THEN
        RAISE EXCEPTION 'No existe public.auditoria: ejecuta primero las migraciones Flyway';
    END IF;

    seq_name := pg_get_serial_sequence('public.auditoria', 'id');

    IF EXISTS (
        SELECT 1
        FROM pg_class
        WHERE oid = 'public.auditoria'::regclass
          AND relkind = 'p'
    ) THEN
        RAISE NOTICE 'public.auditoria ya está particionada; se omite la recreación';
        RETURN;
    END IF;

    -- La secuencia sobrevive al DROP si deja de estar ligada a la columna vieja.
    IF seq_name IS NOT NULL THEN
        EXECUTE format('ALTER SEQUENCE %s OWNED BY NONE', seq_name);
    END IF;

    -- Sin INCLUDING CONSTRAINTS: la PK antigua (solo id) no es válida al particionar.
    CREATE TABLE public.auditoria_partitioned (
        LIKE public.auditoria
            INCLUDING DEFAULTS INCLUDING IDENTITY INCLUDING COMMENTS INCLUDING STORAGE
    ) PARTITION BY RANGE (creado_en);

    ALTER TABLE public.auditoria_partitioned
        ADD CONSTRAINT auditoria_usuario_id_fkey
        FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

    -- E-62: una tabla particionada sin particiones rechaza cualquier INSERT.
    -- Si auditoria ya tenía filas, hay que crear sus meses antes de copiarlas.
    FOR v_mes IN
        SELECT DISTINCT date_trunc('month', creado_en)::date FROM public.auditoria
    LOOP
        EXECUTE format(
            'CREATE TABLE public.%I PARTITION OF public.auditoria_partitioned
               FOR VALUES FROM (%L) TO (%L)',
            'auditoria_' || to_char(v_mes, 'YYYYMM'), v_mes, v_mes + interval '1 month');
    END LOOP;

    INSERT INTO public.auditoria_partitioned (
        id, evento, entidad_tipo, entidad_id, usuario_id,
        ip_origen, user_agent, detalle, hash_anterior, creado_en
    )
    SELECT id, evento, entidad_tipo, entidad_id, usuario_id,
           ip_origen, user_agent, detalle, hash_anterior, creado_en
      FROM public.auditoria;

    COMMENT ON TABLE public.auditoria_partitioned IS
        'Registro inmutable de todas las acciones (legal compliance)';

    DROP TABLE public.auditoria;
    ALTER TABLE public.auditoria_partitioned RENAME TO auditoria;

    -- E-54: la PK se añade DESPUÉS del DROP/RENAME. Si se añade antes, el índice
    -- auditoria_pkey de la tabla original sigue vivo y PostgreSQL rechaza crear
    -- otro índice con el mismo nombre en el esquema.
    ALTER TABLE public.auditoria
        ADD CONSTRAINT auditoria_pkey PRIMARY KEY (id, creado_en);

    IF seq_name IS NOT NULL THEN
        EXECUTE format('ALTER SEQUENCE %s OWNED BY public.auditoria.id', seq_name);
        EXECUTE format(
            'SELECT setval(%L, COALESCE((SELECT MAX(id) FROM public.auditoria), 1), (SELECT count(*) > 0 FROM public.auditoria))',
            seq_name
        );
    END IF;

    -- V10 creó estos índices sobre la tabla antigua; el DROP los eliminó.
    CREATE INDEX idx_auditoria_entidad ON public.auditoria (entidad_tipo, entidad_id);
    CREATE INDEX idx_auditoria_usuario_fecha ON public.auditoria (usuario_id, creado_en DESC);
    CREATE INDEX idx_auditoria_evento_fecha ON public.auditoria (evento, creado_en DESC);

    -- triggers.sql ya creó la función; el DROP se llevó por delante el trigger.
    IF to_regprocedure('public.trg_audit_hash_chain()') IS NOT NULL THEN
        CREATE TRIGGER trg_audit_hash_chain
            BEFORE INSERT ON public.auditoria
            FOR EACH ROW EXECUTE FUNCTION trg_audit_hash_chain();
    END IF;
END $$;

-- ============================================================
-- 2. Particiones sin pg_partman (decisión 0017, 27/11/2026)
-- ============================================================
-- El mantenimiento es un cron del host que llama a auditoria_mantenimiento().
-- Las funciones son idempotentes: se pueden ejecutar cada día o cada mes.

CREATE OR REPLACE FUNCTION public.auditoria_crear_particion(p_mes date)
RETURNS text
LANGUAGE plpgsql
AS $$
DECLARE
    v_inicio date := date_trunc('month', p_mes)::date;
    v_fin    date := (date_trunc('month', p_mes) + interval '1 month')::date;
    v_nombre text := 'auditoria_' || to_char(v_inicio, 'YYYYMM');
BEGIN
    IF to_regclass('public.auditoria') IS NULL THEN
        RAISE EXCEPTION 'No existe public.auditoria';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_class
         WHERE oid = 'public.auditoria'::regclass AND relkind = 'p'
    ) THEN
        RAISE EXCEPTION 'public.auditoria no está particionada: ejecuta la sección 1';
    END IF;

    EXECUTE format(
        'CREATE TABLE IF NOT EXISTS public.%I PARTITION OF public.auditoria
           FOR VALUES FROM (%L) TO (%L)',
        v_nombre, v_inicio, v_fin);
    RETURN v_nombre;
END;
$$;

CREATE OR REPLACE FUNCTION public.auditoria_borrar_antiguas(p_meses int DEFAULT 120)
RETURNS int
LANGUAGE plpgsql
AS $$
DECLARE
    v_limite date;
    v_particion record;
    v_total int := 0;
BEGIN
    IF p_meses < 1 THEN
        RAISE EXCEPTION 'p_meses debe ser >= 1';
    END IF;

    v_limite := (date_trunc('month', now()) - make_interval(months => p_meses))::date;

    FOR v_particion IN
        SELECT c.relname
          FROM pg_inherits i
          JOIN pg_class c ON c.oid = i.inhrelid
         WHERE i.inhparent = 'public.auditoria'::regclass
           AND c.relname ~ '^auditoria_[0-9]{6}$'
           AND to_date(substr(c.relname, 11, 6) || '01', 'YYYYMMDD')
               + interval '1 month' <= v_limite
    LOOP
        EXECUTE format('DROP TABLE public.%I', v_particion.relname);
        v_total := v_total + 1;
    END LOOP;
    RETURN v_total;
END;
$$;

CREATE OR REPLACE FUNCTION public.auditoria_mantenimiento(
    p_meses int DEFAULT 120,
    p_premes int DEFAULT 12
)
RETURNS text
LANGUAGE plpgsql
AS $$
DECLARE
    v_desde date;
    v_mes   date;
    v_hasta date := (date_trunc('month', now()) + make_interval(months => p_premes))::date;
    v_borradas int;
BEGIN
    IF p_premes < 1 THEN
        RAISE EXCEPTION 'p_premes debe ser >= 1';
    END IF;

    -- Desde el mes más antiguo con datos (si auditoria venía de V8) hasta 12 meses adelante.
    SELECT COALESCE(date_trunc('month', min(creado_en))::date,
                    date_trunc('month', now())::date)
      INTO v_desde
      FROM public.auditoria;

    v_mes := v_desde;
    WHILE v_mes <= v_hasta LOOP
        PERFORM public.auditoria_crear_particion(v_mes);
        v_mes := (v_mes + interval '1 month')::date;
    END LOOP;

    v_borradas := public.auditoria_borrar_antiguas(p_meses);
    RETURN format('particiones aseguradas de %s a %s; %s antiguas borradas',
                  to_char(v_desde, 'YYYY-MM'), to_char(v_hasta, 'YYYY-MM'), v_borradas);
END;
$$;

-- Primera ejecución: del mes más antiguo con datos al mes actual + 12.
SELECT public.auditoria_mantenimiento();

-- ============================================================
-- 3. Cron del host (mantenimiento mensual)
-- ============================================================
-- El día 1 de cada mes a las 03:00. Siempre hay 12 meses por delante, así que
-- un mes que no se ejecute no deja la tabla sin partición.
--   0 3 1 * *  postgres psql -d icat_anon -c "SELECT public.auditoria_mantenimiento();"
-- Con systemd, un timer con el mismo comando. No hace falta superusuario.

-- ============================================================
-- 4. Verificación y monitoreo
-- ============================================================
-- Particiones y rangos:
--   SELECT c.relname, pg_get_expr(c.relpartbound, c.oid)
--     FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid
--    WHERE i.inhparent = 'public.auditoria'::regclass
--    ORDER BY c.relname;
-- Retención: no debe quedar ninguna partición anterior a 120 meses.
--   SELECT c.relname FROM pg_inherits i JOIN pg_class c ON c.oid = i.inhrelid
--    WHERE i.inhparent = 'public.auditoria'::regclass
--      AND c.relname < 'auditoria_'
--          || to_char(date_trunc('month', now()) - interval '120 months', 'YYYYMM');

-- ============================================================
-- 5. pg_partman (alternativa, solo si se instala la extensión)
-- ============================================================
-- No viene en los binarios oficiales; la opción elegida es la de la sección 2.
-- CREATE EXTENSION pg_partman;
-- SELECT partman.create_parent(
--     p_parent_table := 'public.auditoria',
--     p_control := 'creado_en', p_type := 'range', p_interval := '1 month',
--     p_premake := 12, p_default_table := true, p_automatic_maintenance := 'on',
--     p_retention := '120 months', p_retention_keep_table := false,
--     p_inherit_indexes := true);
-- SELECT partman.run_maintenance(p_parent_table := 'public.auditoria');
-- Archivado antes del DROP: p_retention_schema = 'partman_archive'.
