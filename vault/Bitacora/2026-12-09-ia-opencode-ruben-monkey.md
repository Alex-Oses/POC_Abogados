# 2026-12-09 · @ia-opencode-ruben (monkey)

## Hecho

- Subido a la bóveda el plan de **pruebas de mono**: `vault/Proyecto/Pruebas de mono (monkey testing).md`. Incluye reglas de la partida, preparación del entorno Docker, cuentas de desarrollo, herramientas (`schemathesis`, `hypothesis`, Playwright), las 8 capas con casos concretos y qué se espera de cada una, el procedimiento de una sesión, la plantilla de reporte, criterios de salida y límites del plan.
- De paso, la tarea de tablas pasa a **Hecho** en el [[Tablero]] (el PR #143 ya está fusionado).
- Antes de escribirlo se verificó qué hay realmente en dependencias: ReportLab y pypdfium2 sí; `pypdf` no está ni declarado ni importado; spaCy no es dependencia directa, llega con Presidio y el modelo `es_core_news_md` lo instala la imagen de Docker.

## Siguiente

- Elegir la fecha de la primera sesión (capas 1 y 2) y quién la ejecuta.
- Añadir `schemathesis`/`hypothesis` a las dependencias de desarrollo si se quieren fijar versiones.

## Bloqueos / preguntas

- El plan no se ha probado: no se ha ejecutado ninguna sesión de monkey testing en este equipo.
