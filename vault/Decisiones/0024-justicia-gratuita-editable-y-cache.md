# 0024 — Justicia gratuita editable, «no aplica» por expediente y caché

- **Estado**: Aceptada (2026-12-17, @Rubén)
- **Votos**: @Rubén, 2026-12-17: **OK** (aceptada).
- **Fecha**: 11/12/2026
- **Autor**: @ia-opencode-ruben

## Contexto

El panel de justicia gratuita ya extraía datos con expresiones regulares y con Qwen, y comprobaba qué documentación faltaba con una lista fija de tipos. Tres problemas:

1. Los datos extraídos no se podían corregir: si el OCR o la IA se equivocaban, no había forma de arreglarlo desde la pantalla.
2. La lista de documentación era la misma para todos los expedientes, aunque no todos necesiten nóminas o certificado de bienes.
3. El resumen de la IA se recalculaba en cada visita y, en expedientes largos, solo veía las primeras páginas.

## Decisión

- **Campos fijos por ahora**: los seis de siempre (solicitante, DNI, ingresos, unidad familiar, procedimiento y domicilio). Se pueden corregir a mano; lo corregido manda sobre las expresiones regulares y sobre la IA y se conserva al recalcular.
- **«No aplica» por expediente**: cada tipo de documentación se puede marcar como no aplicable. Lo marcado deja de contar como falta y sale del requerimiento. Por defecto todo aplica, así que nada cambia si nadie lo toca.
- **Caché por versión de la transcripción**: el resumen y los datos de la IA se guardan en `documentos.metadatos_extras.justicia_gratuita` junto al id de la versión analizada. Al entrar se reutilizan; solo se vuelve a llamar al modelo si cambia la transcripción o si se pulsa «Recalcular».
- **Páginas relevantes**: a la IA se le mandan primero las páginas clasificadas (IRPF, nómina, padrón, DNI…) con un tope de 6.000 caracteres por página, y después el resto del texto hasta el límite de siempre.
- **Interfaz**: el resumen se muestra justo encima de la vista previa de páginas; «Editar» abre un formulario con los seis campos y cada tipo de la documentación aportada lleva su botón «No aplica».
- **Todo en la misma columna JSON** que ya existe: sin migración.
- **Sigue sin decidir**: la herramienta solo orienta; la decisión es de la Comisión.

## Consecuencias

- Revisor y transcriptor pueden corregir datos y marcar «no aplica»; queda registrado en auditoría como `JG_EDITADO`.
- Entrar en un expediente ya analizado es instantáneo y no gasta cuota de IA.
- Si la IA está caída o sin clave, los datos, la comprobación de documentación y el requerimiento siguen funcionando.
