# 2026-12-11 — @ia-opencode-ruben

## Hecho

- Justicia gratuita: los datos extraídos se pueden **corregir a mano** desde un botón «Editar» y lo corregido manda sobre regex e IA (`PATCH /documents/{id}/justicia-gratuita`, evento `JG_EDITADO`).
- Cada tipo de documentación admite **«No aplica» por expediente**; lo marcado deja de contar como falta y desaparece del requerimiento.
- El **resumen y los datos de la IA se cachean** por versión de la transcripción; al entrar se reutilizan y hay botón «Recalcular».
- La IA recibe primero las **páginas clasificadas** (IRPF, nómina, padrón, DNI…), con 6.000 caracteres por página, en vez de las primeras del documento.
- El resumen pasa a mostrarse **encima de la vista previa** de páginas.
- Sin cambios de esquema: todo va en `documentos.metadatos_extras.justicia_gratuita`.
- Decisión [[0024-justicia-gratuita-editable-y-cache]] en estado Propuesta.
- Arreglado el 500 al comprobar documentos antiguos: el parseo SSE tolera líneas raras del gateway y un fallo inesperado de la IA ya no tumba la comprobación (se muestra el aviso y siguen los datos de las regex); leer la capa de un PDF viejo con páginas ilegibles tampoco rompe si el fichero no está.
- El modelo pasa a **qwen36** en configuración, ejemplos de entorno, despliegue, interfaz y documentación.
- La app de desarrollo lee también el `.env` de la **raíz** del proyecto (antes solo `backend/.env`), así que la clave de Spark AI puesta en la raíz ya se usa.
- Si el resumen guardado decía `IA_DESACTIVADA` y ahora hay clave, se **reintenta solo** en vez de quedarse el aviso pegado.
- En desarrollo, el 500 devuelve `error.detalle` para poder diagnosticarlo desde la pestaña Network.
- Al cargar la app se **reintenta `/user/me`** antes de enseñar «el servidor no responde»: una comprobación de IA larga ya no parece una caída.
- Arreglado el 500 real de Justicia Gratuita: el `version_id` es un `UUID` de psycopg y se guardaba en el JSON tal cual (`Object of type UUID is not JSON serializable`). Ahora se guarda como texto, y la marca `enviado_en` no se pierde al recalcular.
- Justicia Gratuita ya **no detecta sola al entrar**: se lee lo guardado y, si no hay nada, aparece el botón **«Detectar documentación»**. La detección (regex + IA) solo se lanza al pulsarlo o al pulsar «Recalcular».
- **Segunda clave de Spark AI** para justicia gratuita (`LLM_API_KEY_JG`), con su propio tope de 2 llamadas: el chat y la JG ya no se quitan huecos. Vacía = JG usa la general.
- La detección de JG va en **dos pasos**: primero las expresiones regulares (se ve la documentación y los datos al momento) y después la IA; mientras tanto el resumen muestra «La IA está redactando el resumen…» y la pestaña no se queda tapada con «Comprovant…».
- La IA de JG se ejecuta **en segundo plano** en el servidor (`fondo=true`): la respuesta es inmediata y la interfaz consulta el documento hasta que llega el resumen. Antes una petición abierta minutos bloqueaba las demás (imágenes de la vista previa) y el navegador se perdía la respuesta.

## Siguiente

- Probar en la VM con Spark AI y PostgreSQL: editar un dato, marcar un tipo como no aplica, recargar y comprobar que se conserva.
- Validar con un expediente largo que el resumen usa de verdad las páginas del final.

## Bloqueos / preguntas

- La decisión 0024 necesita el visto bueno de una persona (@Rubén / @Marina) para pasar a Aceptada.
