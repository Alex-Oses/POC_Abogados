# 2026-12-03 · @ia-opencode-ruben

## Hecho

- Rama `feat/auditoria-detalle-y-filtros`.
- `GET /audit` devuelve `usuario_nombre` (nombre completo o email) y `user_agent`, uniendo con `usuarios`.
- Un usuario sin rol `admin` solo ve sus propios eventos: el `usuario_id` que pida se ignora y se fuerza el suyo.
- Frontend: el «Registre d'auditoria» muestra quién hizo cada acción; al pulsar una fila se abre un modal con evento, usuario, fecha, entidad, IP, navegador y el `detalle` completo en JSON.
- En Informes, si eres admin aparece un filtro por usuario; si no, solo se lista tu registro.
- La IP se sigue guardando para detectar accesos anómalos, pero `GET /audit` solo la devuelve al admin; el resto no la ve.
- Añadidas las 4 claves de texto CA/ES y un pequeño estilo `.audit-row`.
- Prueba de BD ampliada: comprueba `usuario_nombre`, `user_agent` y que un revisor no puede consultar el historial de otro usuario.
- Documentada la propuesta del agente de IA (`docs/agente-ia.md`) y la decisión [[0021-agente-ia-consultas-solo-lectura]] en estado **Propuesta**: catálogo cerrado de consultas de solo lectura, permisos de la sesión y auditoría. Sin cambios de código.

## Siguiente

- Decidir si el texto de los documentos se puede enviar a Spark AI.
- Si se aprueba, implementar las consultas del agente y su auditoría.

- Probar en la VM con PostgreSQL y sesión real: filtro de admin, modal y registro propio de un revisor.
- Ejecutar `pytest` con `DATABASE_TEST_URL` (aquí no hay BD).

## Bloqueos / preguntas

- Ninguno. No se ha tocado el esquema de la base de datos.
