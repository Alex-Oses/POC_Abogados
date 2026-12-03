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
- Documentada la propuesta del agente de IA (`docs/agente-ia.md`) y la decisión [[0021-agente-ia-consultas-solo-lectura]].
- Documentado el plan de **tablas en la reconstrucción del PDF** (`docs/export/tablas.md`) y la decisión [[0022-tablas-pdf]] en estado **Propuesta**: detectar en la ingesta, guardar en `metadatos_proceso->'tablas'` sin migración, offsets por celda e invalidación por hash.
- Agente IA con **seis consultas de solo lectura** (`backend/app/services/chat_agente.py`): buscar documentos, detalle, progreso OCR, anotaciones, informes y auditoría. El backend las ejecuta con la sesión y los permisos del usuario; nada de HTTP libre ni escrituras. Cada consulta deja `IA_CONSULTA` en auditoría.
- El chat encadena hasta 3 rondas (consulta → resultado → respuesta) y el prompt solo admite temas de la app: rechaza famosos, noticias, scripts y similares, y trata documentos y resultados como datos, no instrucciones.
- La conversación se guarda en `localStorage` por usuario (últimos 40 mensajes) y se reenvía como historial; botón «Nueva conversación» para borrarla. El servidor no guarda conversaciones.
- Actualizados `docs/api/endpoints.md`, el mensaje de sistema y las pruebas sin BD (`tests/test_chat_agente.py`).

## Siguiente

- Probar en la VM con PostgreSQL, Spark AI y sesión real: una consulta de documentos, una de informe como revisor y una de auditoría como transcriptor (debe quedarse en sus eventos).
- Verificar que el modelo responde en JSON al protocolo y que no se sale del alcance con preguntas ajenas.
- Decidir si el texto de los documentos se puede enviar a Spark AI.
- Decidir si la conversación debe persistir también en servidor (hoy solo en el navegador) y si se registran los mensajes en auditoría.
- Decidir las 4 preguntas abiertas del plan de tablas (vía, celdas combinadas, edición en pantalla y reproceso).
- Ejecutar `pytest` con `DATABASE_TEST_URL` (aquí no hay BD).

## Bloqueos / preguntas

- Ninguno. No se ha tocado el esquema de la base de datos.
