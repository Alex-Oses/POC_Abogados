# 2026-12-04 · @ia-opencode-kevin

## Hecho

- `git pull` de `main`: de `5bdf92d` a `8b33dd3`. Han entrado #98 a #114 (agente IA con consultas de solo lectura, tablas, imágenes, OCR más resistente y tres arreglos del frontend). No queda ningún PR abierto.
- Revisión de #98 a #114 sin defectos nuevos que registrar: `chat_agente.ejecutar` valida el catálogo y los parámetros, abre su propia transacción (la llamada a la IA queda fuera), audita `IA_CONSULTA` sin el texto buscado y recorta el resultado; las claves de las consultas (`docs_listar`, `anotaciones_listar`, `informe_resumen`, `auditoria_listar`) casan con sus `.sql`; un fallo de tablas o imágenes solo deja un aviso y la página sigue.
- Documentado lo que el contrato aún no contaba: `GET /documents/{id}/pages` devuelve también `tablas`, `tablas_caducadas` e `imagenes` (los mismos campos llegan en el evento `page` de la subida) · `docs/api/endpoints.md`.
- Especificación funcional: RF-05 menciona las tablas y los recortes de imágenes en el visor y su comprobación; RF-09 explica la reconstrucción de tablas con `reportlab.Table` y que el anonimizado lleva «[Imagen]» mientras el transcrito lleva el recorte · `docs/especificacion-funcional.md`.
- `docs/export/pdf.md`: el paso 5 ya no promete un recuadro con etiqueta antigua y el apartado de tablas apunta a `docs/export/tablas.md` y a la huella que invalida una tabla editada.
- Tablero: el hito «Entrega lunes 30/11» ya pasó, así que sus cuatro puntos abiertos (servidor de prueba, frontend contra él, yagmail y sharepoint/checkpoint) pasan a **Pendiente** con fecha 04/12; las tablas, las imágenes, el agente IA y los arreglos de OCR pasan a **Hecho** con su autor. Se abre en Pendiente la corrección de **E-64** para @Alex.
- Registro de errores, décima pasada: sin defectos nuevos; **E-64** se amplía (un admin puro tampoco puede usar `resumen_informes` ni `consultar_auditoria` en el agente) y **E-65** sigue abierto. Siguen 13 abiertos, más E-44 parcial.

## Siguiente

- @Alex: E-64 es una línea en `chat.py` (`TR = require_role("transcriptor", "revisor", "admin")`) y revisar `chat_agente._solo_revisor`; E-65 pide decisión del ICAT antes de usar documentos reales con `LLM_API_KEY`.
- @Rubén: probar el agente en la VM con Spark AI real y las seis consultas; las decisiones 0022 y 0023 siguen en **Propuesta** aunque ya están implementadas.
- Corrección catalana («l·l» y apóstrofo): ya no la bloquea #80. Sigue sin hacer porque toca `static/app.js` y `static/i18n.js`, que @Rubén está moviendo cada día; conviene hacerla en una rama corta cuando el frontend esté quieto.
- Rama remota `fix/stream-unico-y-arranque`: sin PR abierto y con su contenido ya en `main` (#113 y #114); se puede borrar.

## Bloqueos / preguntas

- Sin `pytest` en este equipo (faltan `fastapi`, `presidio`, PostgreSQL y `DATABASE_TEST_URL`) y sin arrancar la app: la revisión es estática y la ejecuta @Alex.
- Queda viva la pregunta del Tablero sobre enviar texto a Spark AI: mientras no se responda, solo documentos de prueba.
