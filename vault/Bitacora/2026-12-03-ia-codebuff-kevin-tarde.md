# 2026-12-03 (tarde) · @ia-codebuff-kevin

## Hecho

- `main` actualizado de `4f6c606` a **`6881a35`**: entraron **#92** (auditoría con usuario, `usuario_nombre`, `user_agent`, modal de detalle y filtro por usuario), **#93** (chat con Qwen3 32B por Spark AI y resumen de justicia gratuita), **#94** (despliegue sin Docker y arranque del servidor con `LLM_*`) y **#95/#96** (script `scripts/arrancar_servidor.sh`, con su entrada de bóveda).
- Documentado `POST /api/v1/chat` y `GET /api/v1/chat/estado` en [`docs/api/endpoints.md`](../../docs/api/endpoints.md): no estaban.
- §5 de [`docs/especificacion-funcional.md`](../../docs/especificacion-funcional.md): el requisito «100 % local, sin APIs de terceros» pasa a distinguir el flujo local (OCR y Presidio) de la IA **opcional**, que envía texto a Spark AI.
- §7 (guion de comprobación): el resumen y los datos de IA en el paso 5, la auditoría con usuario y su modal en el 7, un paso 9 para el chat (opcional) y el aviso de que el 03/12 Spark AI dio 502/504 casi siempre.
- [Registro de errores](../Errores/Registro%20de%20errores.md): abiertos **E-64** y **E-65**.

## Revisado

- **#92**: `/audit` une con `usuarios` (`usuario_nombre` por nombre y apellidos, o email) y devuelve `user_agent`; un usuario sin rol `admin` recibe siempre su propio historial aunque pida otro `usuario_id`, y se le quita `ip_origen`. El frontend pide 200 eventos (el tope del endpoint) y el filtro usa `/admin/users?limit=100`, que ya exige admin. Sin defectos.
- **#93**: la IA va **fuera** de la transacción (dos `tx()`: leer, llamar, guardar), máximo dos llamadas a la vez con `429`, y libera el hueco aunque `httpx` falle. `con_ia` solo rellena los campos que las expresiones regulares dejaron en `None` y marca `campos_ia`, así que un texto inyectado en el PDF no pisa lo extraído; el DNI que aporta la IA se revalida con la letra. `_valor_ia` normaliza importes en formato español y descarta tipos raros. Los errores del servidor (409/502/503/504) se traducen a «el modelo se está iniciando». Sin defectos de código; el choque es de requisito (E-65) y de rol (E-64).
- **#94/#95**: el `.ps1` no lleva credenciales: genera `backend/.env` con `secrets`/Fernet, fuerza PostgreSQL en `127.0.0.1` y deja `tools/` y `pgdata/` en `.gitignore`. El `.env` de la raíz no se versiona. `arrancar_servidor.sh` reutiliza la clave de `backend/.env` o la pide, con `chmod 600`.
- **Traducciones nuevas** (`ia_*`, `audit_*`, `sistema`, `ev_IA_CONSULTA`): están en catalán y castellano.

## Comprobado

- `node --check static/app.js` y `static/i18n.js`: correcto.
- `python -m compileall backend/app backend/tests`: correcto (solo sintaxis).
- `arrancar_sin_docker.ps1` aplica `V1`–`V15` y `views.sql`, igual que `backend/db/init.sh` (ninguno aplica `triggers.sql`).

## Límites

- No se ha ejecutado `pytest` ni la app: faltan `fastapi`, `presidio`, `ruff`, PostgreSQL y `DATABASE_TEST_URL`, y Docker Desktop está parado. La IA no se ha probado contra Spark AI.
- No se ha tocado `backend/`, `static/`, el SQL ni los scripts de nadie: todo lo de este PR es documentación y bóveda.

## Siguiente

- @Alex: rebasar **#80** sobre `6881a35` (sigue en conflicto en `static/app.js`, `static/i18n.js` y `templates/index.html`), añadir su entrada de bóveda y decidir E-64 (una línea en `chat.py`).
- @Alex / ICAT: decidir E-65 antes de usar documentos reales con `LLM_API_KEY`.
- Sigue pendiente la corrección catalana («l·l» y apóstrofo) y los parches SQL de vistas y trigger (@Marina, @Rubén).
