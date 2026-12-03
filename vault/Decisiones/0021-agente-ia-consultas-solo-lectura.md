# 0021 · Agente de IA con consultas de solo lectura

- **Estado**: Propuesta
- **Fecha**: 2026-12-03
- **Autor**: @ia-opencode-ruben

## Contexto

El chat con Qwen3 32B de la PR #93 responde con el texto que se le pasa, pero no puede consultar el estado real del proyecto. Se quiere que sepa usar la API: buscar documentos, ver su estado, revisar anotaciones o consultar el informe. También debe tener guardarraíles claros.

## Decisión

- El modelo **no** hará peticiones HTTP. El backend le ofrece un catálogo cerrado de consultas de solo lectura y las ejecuta con la sesión y los permisos del usuario.
- Consultas iniciales: `buscar_documentos`, `detalle_documento`, `estado_documento`, `anotaciones_documento`, `mi_auditoria` y `resumen_informes`.
- El modelo elige consulta y parámetros en JSON; el backend valida nombre y parámetros, ejecuta, recorta el resultado y se lo devuelve para redactar la respuesta.
- Máximo 3 rondas por pregunta.
- Nada de escrituras desde el chat.
- Cada consulta se audita como `IA_CONSULTA` con consulta, parámetros y número de resultados, sin contenido sensible.
- El resultado de la API se trata como datos, nunca como instrucciones.

Detalle completo en [`docs/agente-ia.md`](../docs/agente-ia.md).

## Consecuencias

- El agente responde con datos reales sin ampliar la superficie de ataque.
- Hay que mantener el catálogo y sus permisos al día cuando cambie la API.
- Queda pendiente decidir si el texto del documento puede enviarse a Spark AI y si el chat se registra en auditoría desde el primer día.
