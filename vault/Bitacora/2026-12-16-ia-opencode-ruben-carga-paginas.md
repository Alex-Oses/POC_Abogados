# 2026-12-16 · @ia-opencode-ruben (carga de páginas en Revisió y JG)

## Hecho

- Rama `fix/carga-paginas-jg-y-editor`, desde `main`.
- Editor (`Revisio`): al cambiar de página se quedaba a la vista la imagen anterior hasta que cargaba la nueva. Ahora hay un componente `PageImg` que muestra un spinner (`.imgload`) mientras la `src` nueva no dispara `onLoad`, y un aviso si dispara `onError`. La imagen sin cargar queda oculta y no se pinta la página precedente.
- JG (`JgPreview`): la imagen grande usa el mismo `PageImg`. Las miniaturas pasan a `LazyImg` (IntersectionObserver dentro de `.jgthumbs`), de modo que un expediente largo no lanza decenas de peticiones a `/pages/{n}/image` a la vez; cada petición abre transacción y retiene una conexión del pool. Si una imagen falla, el hueco lo dice en pantalla en lugar de quedarse vacío.
- CSS de `.jgprev`: posición explícita de `.scan` (columna 2) y `.jgthumbs` (columna 1), `.pimg` a ancho completo con tope de 900 px; en móvil se apilan en una columna.
- Textos nuevos `carregant` e `img_load_err` en `static/i18n.js` (ca/es).

## Siguiente

- Si en el servidor la vista previa de JG sigue sin cargar, mirar la red/consola de `/api/v1/documents/<id>/pages/1/image`: el hueco ahora muestra «No s'ha pogut carregar la pàgina.» si la petición falla.

## Bloqueos / preguntas

- No se ha reproducido el fallo de JG contra el backend real (sin Docker/BD local). La prueba con servidor simulado (Playwright) confirma que la imagen y las miniaturas cargan y que el spinner desaparece al llegar la imagen.
