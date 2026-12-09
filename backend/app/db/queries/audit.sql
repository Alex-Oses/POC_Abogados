-- name: insertar
-- Cadena de custodia: hash_anterior = SHA-256 de la fila anterior completa (V8).
-- El advisory lock se toma en una sentencia aparte (audit.py).
WITH previa AS (
    SELECT encode(sha256(convert_to(row_to_json(a)::text, 'UTF8')), 'hex') AS hash
      FROM auditoria a
     ORDER BY a.creado_en DESC, a.id DESC  -- coherente con triggers.sql (E-17, decisión 0017)
     LIMIT 1
)
INSERT INTO auditoria (
    evento, entidad_tipo, entidad_id, usuario_id, ip_origen, user_agent, detalle, hash_anterior
)
SELECT %(evento)s, %(entidad_tipo)s, %(entidad_id)s, %(usuario_id)s,
       %(ip)s::inet, %(user_agent)s, %(detalle)s::jsonb,
       (SELECT hash FROM previa)
RETURNING id;

-- name: auditoria_listar
SELECT a.id, a.evento, a.entidad_tipo, a.entidad_id, a.usuario_id,
       COALESCE(NULLIF(TRIM(concat_ws(' ', u.nombre, u.apellidos)), ''), u.email) AS usuario_nombre,
       host(a.ip_origen) AS ip_origen, a.user_agent, a.creado_en, a.detalle,
       COUNT(*) OVER () AS total
  FROM auditoria a
  LEFT JOIN usuarios u ON u.id = a.usuario_id
 WHERE (%(entidad_tipo)s::text IS NULL OR a.entidad_tipo = %(entidad_tipo)s)
   AND (%(entidad_id)s::uuid IS NULL OR a.entidad_id = %(entidad_id)s)
   AND (%(usuario_id)s::uuid IS NULL OR a.usuario_id = %(usuario_id)s)
   AND (%(eventos)s::text[] IS NULL OR a.evento = ANY(%(eventos)s))
   AND (%(desde)s::timestamptz IS NULL OR a.creado_en >= %(desde)s)
   AND (%(hasta)s::timestamptz IS NULL OR a.creado_en < %(hasta)s)
 ORDER BY a.id DESC
 LIMIT %(limit)s OFFSET %(offset)s;
