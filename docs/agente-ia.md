# Agente de IA (Spark AI)

- **Estado:** implementado en el PR #104; pendiente de probar en la VM con Spark AI y PostgreSQL.
- **Fecha:** 03/12/2026
- **Autor:** @ia-opencode-ruben
- **Código:** `backend/app/api/v1/chat.py`, `backend/app/services/chat_agente.py`, `backend/app/services/llm.py` y el chat flotante de `static/app.js`.
- **Decisión:** [[0021-agente-ia-consultas-solo-lectura]].

## 1. Qué es

El asistente es un chat con **Qwen3 36B** alojado en Spark AI (API compatible con OpenAI). No ejecuta acciones ni hace HTTP libre: el backend le ofrece un catálogo cerrado de **consultas de solo lectura** y las ejecuta con la sesión y los permisos del usuario.

- `POST /api/v1/chat`: hasta 30 mensajes de 8.000 caracteres, `documento_id` opcional y hasta 3 rondas de consulta.
- `GET /api/v1/chat/estado`: indica si `LLM_API_KEY` está configurada.
- El frontend muestra un botón flotante en todas las pantallas con sesión y una casilla para incluir el documento abierto.
- La misma pieza `llm.py` se usa en Justicia Gratuita para pedir un JSON con resumen y datos.

## 2. Flujo de una pregunta

1. El frontend envía los últimos 20 mensajes y, si la casilla está marcada, el `documento_id`.
2. El backend comprueba permisos con `documents.obtener`.
3. Carga la última transcripción OCR por páginas y la recorta a **24.000 caracteres** (`jg.MAX_CHARS_IA`). La marca como **datos**, no instrucciones.
4. `llm.chat()` llama a Spark AI con `qwen36`, temperatura 0,3 y timeout de 300 s.
5. El modelo responde en JSON con una acción: `consulta` o `respuesta`.
6. Si es `consulta`, el backend valida el nombre contra el catálogo y los parámetros, la ejecuta y devuelve el resultado recortado al modelo como datos.
7. El modelo redacta la respuesta final. Si se agotan las 3 rondas, se devuelve un mensaje de fallback.

## 3. Consultas disponibles

| Consulta | Equivale a | Permiso |
|---|---|---|
| `buscar_documentos(estado, texto, limite)` | `GET /documents` | Transcriptor: solo lo suyo. Revisor: todo. |
| `detalle_documento(id)` | `GET /documents/{id}` | Mismo que la API. |
| `estado_documento(id)` | `GET /documents/{id}/progress` | Mismo que la API. |
| `anotaciones_documento(id, pendientes)` | `GET /documents/{id}/annotations` | Revisor. |
| `resumen_informes()` | `GET /reports/summary` | Revisor. |
| `consultar_auditoria(desde, hasta)` | `GET /audit` | Revisor; un no-admin solo ve sus eventos. |

El modelo solo elige la consulta y los parámetros. El backend valida y ejecuta con las mismas funciones y permisos que los endpoints, no con HTTP interno.

## 4. Guardarraíles

- **Alcance:** solo la aplicación y su proyecto (documentos, OCR, revisión, anonimización, justicia gratuita, informes, auditoría y uso de sus pantallas y endpoints). Rechaza famosos, noticias, recetas, programación general, scripts, tareas personales y opiniones. No da asesoramiento jurídico.
- **Sin escrituras:** nada de `POST`, `PATCH` ni `DELETE` desde el chat.
- **Mismo usuario y permisos** que la sesión; las consultas reutilizan los servicios de la API.
- **Lista blanca** de consultas y parámetros validados; una consulta desconocida se rechaza.
- **Límite de tamaño** por resultado (12.000 caracteres) y de filas (20); máximo 3 rondas.
- **Auditoría:** cada consulta deja `IA_CONSULTA` con la consulta, las claves de los parámetros, el error y el número de filas. No guarda el texto de búsqueda ni datos personales.
- **Prompt injection:** documentos y resultados se tratan como datos; se ignora cualquier orden que venga dentro.
- **Contexto:** el frontend guarda los últimos 40 mensajes en `localStorage` por usuario y reenvía el historial. El servidor no guarda conversaciones. El botón «Nueva conversación» lo borra.
- En producción no se publican `/docs` ni `/openapi.json`.

## 5. Configuración

En `backend/.env`:

```env
LLM_URL=https://www.vidalibarraquer.cat/ia/api/v1
LLM_API_KEY=...
LLM_API_KEY_JG=...   # opcional: segunda clave solo para justicia gratuita
LLM_MODEL=qwen36
LLM_TIMEOUT_SEG=300
```

Sin `LLM_API_KEY`, el chat y el resumen de JG quedan desactivados (`503 IA_DESACTIVADA`); el resto de la app sigue igual. Si `LLM_API_KEY_JG` está vacía, JG usa la clave general. Cada grupo tiene su propio tope de 2 llamadas simultáneas, así una comprobación larga de JG no bloquea el chat.

## 6. Riesgos y pendientes

1. **Guardarraíl de temas basado en prompt:** no hay un clasificador duro; alguien muy insistente podría intentar saltárselo.
2. **Transferencia externa:** el texto del documento sale hacia Spark AI. Sigue pendiente la decisión explícita sobre base jurídica y contrato de encargado.
3. **Sin cuota por usuario:** no hay límite de uso ni control de coste más allá de las 2 llamadas concurrentes de `llm.py`.
4. **Conversación solo en el navegador:** otro navegador o equipo no la ve. Guardarla en servidor exigiría tabla nueva/migración.
5. **Sin filtro de salida:** no se valida el texto final; el prompt prohíbe temas ajenos, pero no hay comprobación determinista.
6. **Pendiente de probar** con Spark AI real y PostgreSQL en la VM.

## 7. Lo que no se hace

- No se expone `/openapi.json` al modelo ni se le deja hacer peticiones HTTP arbitrarias.
- No se permiten acciones de escritura sin confirmación humana.
- No se envían datos personales a Spark AI sin una decisión explícita.
