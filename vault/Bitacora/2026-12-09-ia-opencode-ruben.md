# 2026-12-09 · @ia-opencode-ruben

## Hecho

- BD de desarrollo compartida sin abrirla a internet: documentado el túnel SSH para que otra persona use el PostgreSQL del servidor (`ssh -L 5433:127.0.0.1:5433 ...` + `DATABASE_URL=postgresql://postgres:LA_DB_CLAVE@127.0.0.1:5433/icat`). Alex usa la misma base `icat`, así que comparte documentos y usuarios.
- Contraseña de la BD configurable: `docker-compose.yml` usa `${DB_CLAVE:-postgres}` tanto en `POSTGRES_PASSWORD` como en `DATABASE_URL`; `.env.example` y la guía explican cómo generarla y el `ALTER USER` necesario si el volumen ya existía. Sin `DB_CLAVE` todo sigue igual (`postgres`).
- El puerto de la BD sigue publicado solo en `127.0.0.1` (`DB_PUERTO`, 5433 en la VM compartida): no se abre en el firewall/NSG.
- Docs: `docs/ARRANQUE_DOCKER.md` §«Entrar desde otro ordenador», `docs/GUIA_SERVIDOR.md` y `backend/README.md`. Sin cambios de esquema ni de código.

## Siguiente

- Probar el túnel desde otro equipo: abrir `ssh -L ...`, arrancar el backend local contra `127.0.0.1:5433` y comprobar que lista los documentos y que puede subir uno.
- Definir con Alex si tendrá usuario SSH propio en la VM; sin SSH no hay túnel.

## Bloqueos / preguntas

- No se ha podido probar aquí: no hay Docker ni acceso a la VM.
