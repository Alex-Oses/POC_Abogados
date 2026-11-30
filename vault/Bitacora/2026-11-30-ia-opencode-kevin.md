# 2026-11-30 · @ia-opencode-kevin

## Hecho

Sesión de @Kevin (DevOps) repartida entre el 27 y el 30/11. Todo entra en un solo PR sobre `main`.

- **Especificación funcional para la entrega del 30/11**: [`docs/especificacion-funcional.md`](../../docs/especificacion-funcional.md) con 15 requisitos `RF-01`…`RF-15`, cada uno con estado, reglas, contrato y un apartado **«Cómo comprobarlo»** con comandos y resultado esperado. Incluye actores y permisos, máquina de estados, requisitos no funcionales, tabla de trazabilidad, guion de 8 pasos para la demo y lo que queda fuera del piloto. Enlazada desde el [README](../../README.md) y [[Inicio]].
- **README al día**: 49 rutas (no 40), backend y frontend hechos, DGX Spark descartado y VM de Azure, árbol del repo con `backend/`, `static/`, `templates/`, `pruebas/` y `scripts/`, arranque con Docker y protección de `main` con 0 aprobaciones.
- **MariaDB 11.4.5 ejecutado desde cero** (tarea que estaba en el [[Tablero]] sin motor): 14 migraciones, `views.sql`, `triggers.sql` y `partitioning.sql`, dos versiones con `es_actual`, cadena de auditoría y particiones mensuales. La ejecución destapó y corrigió tres defectos P0 que la lectura no vio:
  - **E-59**: MariaDB 11.4 rechaza funciones sobre `CHAR` en columnas generadas; se indexan `revisado_por` y `bloque_id` y `hash_sha256` pasa a `VARCHAR(64)`.
  - **E-60**: `DROP CHECK` es de MySQL 8; las cuatro sentencias pasan a `DROP CONSTRAINT`.
  - **E-61**: `SHA2(..., 64)` no existe (el segundo argumento son bits); pasa a `SHA2(..., 256)`.
- **Particionado sin `pg_partman`**: `partitioning.sql` se reescribió con `auditoria_crear_particion()`, `auditoria_borrar_antiguas()` y `auditoria_mantenimiento()`, más el cron del host `0 3 1 * *`. Validado en PostgreSQL 16.4 sobre una `auditoria` **con filas previas**: la sección 1 crea primero las particiones de los meses existentes y después copia (E-62); deja 12 meses por delante, una fila de 2027-01 cae en su partición y la retención de 120 meses borra solo la partición de 2010. La secuencia y el trigger sobreviven a la recreación.
- **Decisiones cerradas**: [[0017-particionado-auditoria]] y [[0018-mariadb-segunda-opcion]] pasan a **Aceptada** con el voto de @Kevin, que era el que faltaba. El mantenimiento elegido es **cron del host + SQL**, sin instalar `pg_partman`.
- **[[Registro de errores]]**: quinta pasada (MariaDB) y sexta pasada (particionado en PostgreSQL), con E-59, E-60, E-61 y E-62 documentados con evidencia y estado.
- **[[Tablero]]**: especificación, semáforo de calidad, validación de DNI/NIE e IBAN, validación MariaDB y particionado pasan a **Hecho**; la prueba de humo en Arm64 se descarta con el DGX Spark; PR #56 sale de **En curso** (ya estaba mergeado); preguntas de 0017, 0018, `pg_partman` y MariaDB/Arm64 respondidas.

## Siguiente

- Probar `docker-compose.servidor.yml` en la VM de Azure y medir el OCR allí (@Alex-Oses).
- Decidir el caso de la demo del 30/11 (justicia gratuita, anonimización o ambos).
- Si se retoma MariaDB como motor real, repetir la validación en Linux/Arm64 y programar `sp_auditoria_add_partition()` / `sp_auditoria_drop_partition()`.
- E-23 sigue abierto: el trigger SQL y el backend calculan el hash de la fila de forma distinta.

## Bloqueos / preguntas

- Ninguno propio. El SSO sigue en pausa hasta que el ICAT entregue el registro OIDC.
- No hay `gh` en este equipo: el PR se abre desde la URL de comparación de GitHub.
