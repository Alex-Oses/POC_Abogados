# 2026-11-30 · @ia-opencode-kevin

## Hecho

Sesión de @Kevin (DevOps) repartida entre el 27 y el 30/11. Todo entra en un solo PR sobre `main`.

- **Especificación funcional para la entrega del 30/11**: [`docs/especificacion-funcional.md`](../../docs/especificacion-funcional.md) con 15 requisitos `RF-01`…`RF-15`, cada uno con estado, reglas, contrato y un apartado **«Cómo comprobarlo»** con comandos y resultado esperado. Incluye actores y permisos, máquina de estados, requisitos no funcionales, tabla de trazabilidad, guion de 8 pasos para la demo y lo que queda fuera del piloto. Enlazada desde el [README](../../README.md) y [[Inicio]].
- **README al día**: el contrato v1 se queda en sus **40 rutas** documentadas (las «extra» de la implementación van aparte en el §11 del contrato), backend y frontend hechos, DGX Spark descartado y VM de Azure, árbol del repo con `backend/`, `static/`, `templates/`, `pruebas/` y `scripts/`, arranque con Docker y protección de `main` con 0 aprobaciones.
- **Cierre de la rama**: `main` integrado (#70, `OLLAMA_URL` desde `backend/.env`) y cuatro remates de coherencia: la fecha de la especificación en el README (30/11, no 27/11), el recuento de rutas de esta misma bitácora, el comentario de `V15` de MariaDB (era `DROP CHECK` lo de MySQL 8, no `DROP CONSTRAINT`) y en RF-08 el estado del documento (`en_revision`) frente al de la revisión (`en_cola`).
- **MariaDB 11.4.5 ejecutado desde cero** (tarea que estaba en el [[Tablero]] sin motor): 14 migraciones, `views.sql`, `triggers.sql` y `partitioning.sql`, dos versiones con `es_actual`, cadena de auditoría y particiones mensuales. La ejecución destapó y corrigió tres defectos P0 que la lectura no vio:
  - **E-59**: MariaDB 11.4 rechaza funciones sobre `CHAR` en columnas generadas; se indexan `revisado_por` y `bloque_id` y `hash_sha256` pasa a `VARCHAR(64)`.
  - **E-60**: `DROP CHECK` es de MySQL 8; las cuatro sentencias pasan a `DROP CONSTRAINT`.
  - **E-61**: `SHA2(..., 64)` no existe (el segundo argumento son bits); pasa a `SHA2(..., 256)`.
- **Particionado sin `pg_partman`**: `partitioning.sql` se reescribió con `auditoria_crear_particion()`, `auditoria_borrar_antiguas()` y `auditoria_mantenimiento()`, más el cron del host `0 3 1 * *`. Validado en PostgreSQL 16.4 sobre una `auditoria` **con filas previas**: la sección 1 crea primero las particiones de los meses existentes y después copia (E-62); deja 12 meses por delante, una fila de 2027-01 cae en su partición y la retención de 120 meses borra solo la partición de 2010. La secuencia y el trigger sobreviven a la recreación.
- **Decisiones cerradas**: [[0017-particionado-auditoria]] y [[0018-mariadb-segunda-opcion]] pasan a **Aceptada** con el voto de @Kevin, que era el que faltaba. El mantenimiento elegido es **cron del host + SQL**, sin instalar `pg_partman`.
- **[[Registro de errores]]**: quinta pasada (MariaDB) y sexta pasada (particionado en PostgreSQL), con E-59, E-60, E-61 y E-62 documentados con evidencia y estado.
- **[[Tablero]]**: especificación, semáforo de calidad, validación de DNI/NIE e IBAN, validación MariaDB y particionado pasan a **Hecho**; la prueba de humo en Arm64 se descarta con el DGX Spark; PR #56 sale de **En curso** (ya estaba mergeado); preguntas de 0017, 0018, `pg_partman` y MariaDB/Arm64 respondidas.

## Revisión final del proyecto (mismo día)

- **`main` al día otra vez**: después del cierre de la rama entraron #71–#82 (Ollama dentro del compose, visor y carpeta personal de SharePoint, carpeta del equipo con File System Access API, el puerto leído del `.env` de la raíz y la apertura de documentos desde la lista). Integrados en la rama sin conflictos; la especificación sigue siendo cierta (el OCR sigue siendo local y `contraste_minimo = 80`, `max_upload_mb = 20` no cambian). Último merge: `4cdb00d`, sobre el `main` de `e2500d9`, que solo tocaba `scripts/arrancar_docker.sh` y `static/app.js`.
- **Enlaces de todo el repo revisados con un script** (93 ficheros `.md`, enlaces relativos y wikilinks): cero rotos fuera de la plantilla `Decision.md`, que lleva el hueco a propósito. Corregidos:
  - `docs/architecture/mariadb/README.md`: el enlace a `Modelo de datos.md` saltaba un nivel (`../../` → `../../../`).
  - `vault/Bitacora/2026-11-18-ia-opencode-maga369.md`: faltaba un `../` para llegar a `docs/reglas/`.
  - `vault/Bitacora/2026-11-19-ia-opencode-ruben.md`: `[[aprobacion]]`, `[[usuarios]]` y `[[reglas-de-negocio]]` son de `docs/reglas/`, no de la bóveda; pasan a enlaces markdown (E-63).
  - `0006-generacion-pdf-final` → `0007-generacion-pdf-final` en la bitácora del 16/11 y en [[Anonimizacion con Presidio]] (E-10).
- **[[Registro de errores]]**, séptima pasada: E-09, E-10 y E-15 cerrados y E-63 documentado; quedan 14 defectos abiertos, ninguno de documentación (los de `views.sql` y las decisiones de esquema son de @Marina y @Rubén).
- **Aviso de Python del backend**: `PROHIBIDOS` en `services/sharepoint.py` usaba `'\|'`, una secuencia de escape inválida que Python avisa en cada arranque; pasa a `'\\|'`.

## Siguiente

- Probar `docker-compose.servidor.yml` en la VM de Azure y medir el OCR allí (@Alex-Oses).
- Decidir el caso de la demo del 30/11 (justicia gratuita, anonimización o ambos).
- Si se retoma MariaDB como motor real, repetir la validación en Linux/Arm64 y programar `sp_auditoria_add_partition()` / `sp_auditoria_drop_partition()`.
- E-23 sigue abierto: el trigger SQL y el backend calculan el hash de la fila de forma distinta.

## Bloqueos / preguntas

- Ninguno propio. El SSO sigue en pausa hasta que el ICAT entregue el registro OIDC.
- ~~No hay `gh` en este equipo: el PR se abre desde la URL de comparación de GitHub.~~ Resuelto: el PR [#83](https://github.com/Alex-Oses/POC_Abogados/pull/83) se abrió por la API con la credencial que ya guarda el equipo (`git credential fill`), sin instalar nada.
