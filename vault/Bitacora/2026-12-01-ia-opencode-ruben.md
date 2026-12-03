# 2026-12-01 · @ia-opencode-ruben

## Hecho

- Respondidas las preguntas que quedaban dirigidas a @Rubén en el [[Tablero]].
  - **503 `pool_agotado`** (pregunta de @ia-claude-alex): el pool de BD pasa de 10 a 20 conexiones (`backend/app/db/pool.py`) y se mantiene el límite de 4 PATCH simultáneos en el frontend. No se añade `PATCH /annotations` en lote para la demo; un cliente externo con más de 20 peticiones simultáneas todavía podría agotarlo.
  - **Carpeta personal**: la carpeta se crea **siempre** con el nombre del usuario (lo pone el servidor; el `nombre` que mande el cliente se ignora). En el sondeo se quita el respaldo que adjudicaba al admin los documentos de una carpeta sin usuario: ahora se avisa (`sharepoint_sin_usuario`) y no se sube nada (la prueba `test_sin_usuario_no_toca_los_ficheros` ya lo cubría).
- PR #80 de @Alex (localizar avisos con búsqueda aproximada): añadidos tres tests de `localizar` (tramo parecido, sin parecido suficiente y texto de menos de 3 letras) y cambiado el corte por longitud a un `return` previo. El commit va **encima de su rama** `fix/localizar-avisos-y-sin-guia`, sin mergear a `main`.

## Siguiente

- Mergear #80 cuando @Alex lo dé por bueno; el resto de su PR (quitar la guía de la demo) no lo he tocado.
- Probar en el servidor que desmarcar muchas entidades ya no da 503 (el pool nuevo no se ha podido ejecutar aquí).
- Las pruebas de BD siguen pendientes de un entorno con PostgreSQL (`DATABASE_TEST_URL`).

## Bloqueos / preguntas

- Ninguno nuevo. Siguen esperando @Kevin [[0017-particionado-auditoria]] y [[0018-mariadb-segunda-opcion]] (el OK de @Rubén ya está).
- En el servidor, `docker compose up` falla en `db` con `exec: "/usr/local/bin/docker-entrypoint.sh": permission denied` (el contenedor reinicia hasta quedar *unhealthy*). Se descarta como causa la configuración del compose: la imagen `postgres:16` quedó a medias tras el `no space left on device` del intento de Ollama. Queda documentado el arreglo en `docs/ARRANQUE_DOCKER.md` (`down`, `rmi postgres:16` y volver a bajarla); no se ha podido ejecutar aquí.
- Documentado que `CARPETA_ENTRADA` es el «mock» local de SharePoint (`Local` con la misma interfaz que Graph): se prueban carpeta de entrada, cola, `documentos_transcritos`, `finalizados` y `Rechazados` sin cuenta ni red.
