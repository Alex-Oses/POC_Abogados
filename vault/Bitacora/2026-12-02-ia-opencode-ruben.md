# 2026-12-02 · @ia-opencode-ruben

## Hecho

- Anonimización: el revisor puede marcar manualmente un dato **de carácter a carácter** y decir qué es (DNI, nombre, dirección…). El backend ya tenía `POST /documents/{id}/annotations` (`crear_manual`, falso negativo); faltaba la interfaz.
- `GET /documents/{id}/pages` devuelve ahora `bloque_id` (`documents.sql`, `paginas_listar`), necesario para anclar los offsets de la selección al bloque del OCR.
- Frontend (`static/app.js`): la página se pinta en tramos con `data-o` para traducir la selección del navegador a offsets reales; al soltar el ratón aparece en el panel derecho el texto seleccionado, un selector de categoría y el botón «Añadir». Se rechazan tramos que pisan una entidad ya marcada y el tramo se limpia al cambiar de página o de vista.
- Textos catalán/castellano en `static/i18n.js` y estilos en `templates/index.html`.
- Comprobado: `ruff` limpio; `pytest` 33 pasan, 12 de BD saltadas; `node --check` correcto en `app.js` e `i18n.js`.
- **(2ª tanda)** `GET /documents/{id}/pages` devuelve `bloques` (todos los `bloques_layout` de la página, en orden de lectura) en vez de solo `bloque_id`. El visor de anonimización pinta cada bloque con sus propias anotaciones, y la selección se rechaza si cruza dos bloques. Con el OCR actual (un bloque por página) se ve igual que antes; el cambio evita perder texto si una página se parte.
- Al añadir un tramo manual ya se puede elegir **cómo** se anonimiza ese tramo (independiente del modo global) y un **texto de sustitución** propio. *(Quitado en la 4ª tanda.)*
- Nueva **observación por entidad**: se elige en la lista «Ver qué se anonimiza» y se guarda con `PATCH /annotations/{id}` (`observaciones_revisor`). Solo con la entidad ya decidida, porque el PATCH exige `decision_revisor`.
- **(3ª tanda)** Corregir el motivo y borrar entidades: `PATCH /annotations/{id}` acepta `categoria_id` (recalcula la sustitución con el nuevo código) y `DELETE /annotations/{id}` descarta la anotación (`ENTIDAD_ELIMINADA`, solo con la revisión abierta). Al pulsar una entidad de «Ver qué se anonimiza» se carga en el formulario (categoría, modo y sustitución) con botones Guardar/Eliminar.
- El campo «Sustituir por (opcional)» no dejaba escribir: era un input controlado sin re-render. Ahora cada cambio hace `up()`, como el resto de campos. *(Campo quitado en la 4ª tanda.)*
- Safata: tarjeta **Cua d'OCR** bajo la zona de arrastre con los documentos en espera o transcribiéndose, su posición en la cola y la barra de progreso (reutiliza `QueueInfo`; el sondeo de 3–5 s ya la refresca).
- Pruebas nuevas sin BD en `backend/tests/test_anonymize_sin_bd.py`: cambio de categoría, borrado (y su 409 sin revisión abierta) y sustitución manual propia.
- **(4ª tanda)** Por petición de @Rubén: fuera el selector de modo por tramo y el campo «Sustituir por» (no aportaban); el alta manual y la edición usan **el modo de arriba**, y la sustitución la genera el backend según la categoría. El panel derecho va en desplegables (`details`: modo, alta/edición, categorías, lista y observación) para que quepa sin scroll. Al pasar el ratón por la lista ya **no** se hace `scrollIntoView`: solo cambia de página si el dato está en otra y lo resalta; la página deja de saltar.
- **(5ª tanda)** Panel en el orden pedido: **Com s'anonimitza** → **Què s'anonimitza** → **Anonimització personalitzada** → **Veure què s'anonimitza**. Fuera la sección de observación (no funcionaba y no aportaba). En `#jg`, elegir «Triar l'expedient a comprovar» vuelve a la pantalla de selección. La cola de OCR se ve también en `#processant` y las filas de la cola (y las de la safata en espera/transcribiendo) abren el progreso en `#processant`.
- **(6ª tanda)** Cola de OCR con más información y barra más larga: páginas hechas/total, porcentaje, tiempo en proceso y tiempo restante estimado. `GET /documents/{id}/progress` añade `elapsed_seconds` (desde que la cola lo toma; `documentos.actualizado_en` sirve de inicio porque no cambia página a página). En `#processant` la cola se refresca cada 5 s.

## Siguiente

- Probar el flujo completo en la demo con PostgreSQL (seleccionar, añadir, decidir, observar y exportar) y revisar que el PDF final aplica la sustitución del tramo manual.
- El editor de transcripción (`PATCH /documents/{id}/pages/{n}`) sigue leyendo y guardando **solo el primer bloque** de cada página (`bloque_de_pagina`); si el OCR empieza a partir páginas, hay que extenderlo igual.

## Bloqueos / preguntas

- En local no hay PostgreSQL ni navegador con la app arrancada: la selección de texto solo se ha validado de forma estática.
