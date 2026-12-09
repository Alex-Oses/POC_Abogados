# 2026-12-09 · @ia-opencode-ruben

## Hecho

- BD de desarrollo compartida sin abrirla a internet: documentado el túnel SSH para que otra persona use el PostgreSQL del servidor (`ssh -L 5433:127.0.0.1:5433 ...` + `DATABASE_URL=postgresql://postgres:LA_DB_CLAVE@127.0.0.1:5433/icat`). Alex usa la misma base `icat`, así que comparte documentos y usuarios.
- Contraseña de la BD configurable: `docker-compose.yml` usa `${DB_CLAVE:-postgres}` tanto en `POSTGRES_PASSWORD` como en `DATABASE_URL`; `.env.example` y la guía explican cómo generarla y el `ALTER USER` necesario si el volumen ya existía. Sin `DB_CLAVE` todo sigue igual (`postgres`).
- El puerto de la BD sigue publicado solo en `127.0.0.1` (`DB_PUERTO`, 5433 en la VM compartida): no se abre en el firewall/NSG.
- **Segundo front en la misma VM**: `docker-compose.connect-db.yml` arranca solo la app (sin PostgreSQL ni caddy) contra la BD de Rubén por la IP privada; el compose publica la BD con `DB_HOST` (`127.0.0.1` por defecto, la IP privada para compartirla) y los ficheros se comparten con `STORAGE_VOLUME` apuntando a una carpeta del host (p. ej. `/home/ruben/icat-storage`) con `chmod o+x ~` y `chmod 777` en la carpeta. Alex entra por VS Code Remote-SSH con su usuario, así que no hace falta `sudo` ni `/srv`; un ACL a `alex` no vale porque su contenedor usa un subuid, no el uid de `alex`. Las claves (`DB_CLAVE`, `STORAGE_KEY`) se pasan por canal privado.
- Docs: `docs/ARRANQUE_DOCKER.md` §«Entrar desde otro ordenador» y §«Dos frontends en la misma VM», `docs/GUIA_SERVIDOR.md` y `backend/README.md`. Sin cambios de esquema ni de código.

## Siguiente

- Probar el túnel desde otro equipo: abrir `ssh -L ...`, arrancar el backend local contra `127.0.0.1:5433` y comprobar que lista los documentos y que puede subir uno.
- Probar el segundo front: `docker compose -f docker-compose.connect-db.yml up -d --build` contra la BD compartida y comprobar que lista y sube documentos con los ficheros de la carpeta compartida (`~/icat-storage`).
- Definir con Alex si tendrá usuario SSH propio en la VM; sin SSH no hay túnel.

## Bloqueos / preguntas

- No se ha podido probar aquí: no hay Docker ni acceso a la VM.
