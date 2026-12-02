# 2026-12-02 · @ia-opencode-ruben

## Hecho

- Anonimización: el revisor puede marcar manualmente un dato **de carácter a carácter** y decir qué es (DNI, nombre, dirección…). El backend ya tenía `POST /documents/{id}/annotations` (`crear_manual`, falso negativo); faltaba la interfaz.
- `GET /documents/{id}/pages` devuelve ahora `bloque_id` (`documents.sql`, `paginas_listar`), necesario para anclar los offsets de la selección al bloque del OCR.
- Frontend (`static/app.js`): la página se pinta en tramos con `data-o` para traducir la selección del navegador a offsets reales; al soltar el ratón aparece en el panel derecho el texto seleccionado, un selector de categoría y el botón «Añadir». Se rechazan tramos que pisan una entidad ya marcada y el tramo se limpia al cambiar de página o de vista.
- Textos catalán/castellano en `static/i18n.js` y estilos en `templates/index.html`.
- Comprobado: `ruff` limpio; `pytest` 33 pasan, 12 de BD saltadas; `node --check` correcto en `app.js` e `i18n.js`.

## Siguiente

- Probar el flujo completo en la demo con PostgreSQL (seleccionar, añadir, decidir y exportar) y revisar que el PDF final aplica la sustitución del tramo manual.

## Bloqueos / preguntas

- En local no hay PostgreSQL ni navegador con la app arrancada: la selección de texto solo se ha validado de forma estática.
