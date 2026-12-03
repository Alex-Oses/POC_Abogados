# Agente de IA (Spark AI)

- **Estado:** documentado. La propuesta de consultas **no está implementada**.
- **Fecha:** 03/12/2026
- **Autor:** @ia-opencode-ruben
- **Código actual:** `backend/app/api/v1/chat.py`, `backend/app/services/llm.py`, chat flotante en `static/app.js` (PR #93).

## 1. Qué hay hoy

El «agente» es un chat con **Qwen3 32B** alojado en Spark AI (API compatible con OpenAI). No tiene herramientas ni memoria: es una conversación con contexto.

- `POST /api/v1/chat` (`transcriptor`, `revisor`): hasta 30 mensajes de 8.000 caracteres y un `documento_id` opcional.
- `GET /api/v1/chat/estado`: indica si `LLM_API_KEY` está configurada.
- El frontend muestra un botón flotante en todas las pantallas con sesión y una casilla para incluir el documento abierto.
- La misma pieza `llm.py` se usa en Justicia Gratuita para pedir un JSON con resumen y datos.

### Flujo de una pregunta

1. El frontend envía los últimos 20 mensajes y, si la casilla está marcada, el `documento_id`.
2. El backend comprueba permisos con `documents.obtener`.
3. Carga la última transcripción OCR por páginas y la recorta a **24.000 caracteres** (`jg.MAX_CHARS_IA`).
4. Pega ese texto en el `system prompt` y añade la instrucción de que es OCR y de que no decide jurídicamente.
5. `llm.chat()` llama a Spark AI con `qwen32`, temperatura 0,3 y timeout de 300 s.
6. Devuelve texto. No se guarda la conversación ni se consulta nada más.

### Configuración

En `backend/.env`:

```env
LLM_URL=https://www.vidalibarraquer.cat/ia/api/v1
LLM_API_KEY=...
LLM_MODEL=qwen32
LLM_TIMEOUT_SEG=300
```

Sin `LLM_API_KEY`, el chat y el resumen de JG quedan desactivados (`503 IA_DESACTIVADA`).

## 2. Guardarraíles que ya tiene

- Solo entran `transcriptor` y `revisor`.
- Límite de mensajes, longitud y recorte del documento.
- Permisos del documento reutilizando el servicio real de la API.
- El chat **no escribe** en la base de datos.
- Instrucción explícita de no tomar decisiones jurídicas.
- En producción no se publican `/docs` ni `/openapi.json`.
- El middleware de peticiones no registra cuerpos, query ni datos personales.

## 3. Huecos y riesgos

1. **Sin herramientas:** no puede consultar documentos, estados, anotaciones ni auditoría. Solo responde con lo que se le pega.
2. **Sin auditoría del chat:** no queda registro de qué documento se envió ni de qué se preguntó.
3. **Sin límite de uso por usuario:** no hay cuota ni control de coste.
4. **Prompt injection:** el texto del documento se inserta en el prompt. Un documento puede intentar dar instrucciones al modelo.
5. **Transferencia externa:** el texto completo del documento sale a Spark AI. Si no está aprobado para datos personales, es el primer punto a resolver.
6. **Sin filtro de salida:** no hay validación de lo que responde ni confirmación para acciones.

## 4. Propuesta: consultas de solo lectura

No se deja que el modelo llame a URLs libremente: eso permitiría SSRF, saltarse permisos y ejecutar escrituras. En su lugar, el backend ofrece un **catálogo cerrado** de consultas y las ejecuta él mismo con la sesión real.

| Consulta | Equivale a |
|---|---|
| `buscar_documentos(estado, texto)` | `GET /documents` |
| `detalle_documento(id)` | `GET /documents/{id}` |
| `estado_documento(id)` | `GET /documents/{id}/progress` |
| `anotaciones_documento(id)` | `GET /documents/{id}/annotations` |
| `mi_auditoria(desde, hasta)` | `GET /audit` con el usuario de la sesión |
| `resumen_informes()` | `GET /reports/summary` |

El modelo solo elige la consulta y los parámetros. El backend valida y ejecuta. Las consultas usan las mismas funciones y permisos que los endpoints, no HTTP interno.

### Bucle mínimo

1. El modelo responde en JSON: `{"consulta": "buscar_documentos", "parametros": {...}}` o `{"respuesta": "..."}`.
2. El backend valida el nombre contra la lista blanca y los parámetros con Pydantic.
3. Ejecuta la consulta y recorta el resultado (filas y bytes).
4. Devuelve el resultado al modelo para que conteste en lenguaje natural.
5. Máximo 3 rondas; después, error.

### Guardarraíles de la propuesta

- **Solo lectura.** Nada de `POST`, `PATCH` ni `DELETE` desde el chat.
- **Mismo usuario y conexión** que la sesión; los permisos se comprueban como en la API.
- **Lista blanca** de consultas y parámetros validados.
- **Límite de tamaño** por resultado y por ronda.
- **Auditoría** de cada consulta: evento `IA_CONSULTA` con consulta, parámetros y número de resultados, sin contenido sensible.
- **Prompt injection:** el resultado de la API se trata como datos, nunca como instrucciones.
- **Cuota por usuario** y límite de rondas.
- Si algún día hay escrituras: confirmación explícita en la interfaz y auditoría.

## 5. Lo que no se hará

- No se expondrá `/openapi.json` al modelo ni se le dejará hacer peticiones HTTP arbitrarias.
- No se permitirán acciones de escritura sin confirmación humana.
- No se enviarán datos personales a Spark AI sin una decisión explícita sobre la base jurídica y el contrato de encargado del tratamiento.

## 6. Decisiones pendientes

- ¿Se aprueba el envío de texto de documentos a Spark AI?
- ¿Qué consultas entran en la primera versión?
- ¿El chat debe quedar registrado en `auditoria` desde el primer día?
- ¿Se limita por usuario o por rol?

Ver [[0021-agente-ia-consultas-solo-lectura]].
