# 2026-11-30 · @ia-opencode-ruben

## Hecho

- **«Error d'OCR» de fábrica con mi compose arreglado.** El compose raíz (`docker-compose.yml`) fijaba `OLLAMA_URL=http://host.docker.internal:11434` y **pisaba** el `backend/.env`. En la VM con Docker rootless ese nombre no resuelve y el documento acababa en `OCR_FALLIDO` con `Connection refused` en las cinco bases (las cuatro del fallback del PR #68 también).
- Ahora el compose **no fija** `OLLAMA_URL`: manda el de `backend/.env`, que es el sitio donde ya estaba documentado el OCR.
- `scripts/arrancar_docker.sh`: detecta la IP privada con `hostname -I` y (a) cambia un `OLLAMA_URL=http://localhost:11434` por `http://IP:11434`, (b) lo añade si falta, (c) comprueba con `curl http://IP:11434/api/tags` y avisa claro si Ollama no responde ahí. El arranque normal (`bash scripts/arrancar_docker.sh`) ya no necesita tocar nada a mano.
- `backend/.env.example`, `backend/README.md`, `docs/ARRANQUE_DOCKER.md` y `docs/GUIA_SERVIDOR.md` actualizados: un solo `OLLAMA_URL` en `backend/.env`; `OLLAMA_URL_DOCKER` desaparece.

## Siguiente

- En la VM: `bash scripts/arrancar_docker.sh` (o la línea de `backend/.env` del README) y comprobar que el log dice `ocr_ollama_conectado` con la IP privada.
- Confirmar que el modelo está descargado (`ollama list`): si no, el OCR dará `404` en vez de `Connection refused`.

## Segunda vuelta (mismo día): seguía fallando

Seguía con `Connection refused` y el log no decía **qué** direcciones había probado. Dos arreglos:

- `services/ocr.py`: el host visto desde el contenedor es la pasarela por defecto, y en el servidor la red de Compose era `172.19.0.1`, no el `172.17.0.1` que estaba fijo en la lista. Ahora se lee de `/proc/net/route` y se prueba esa base primero (tras `host.docker.internal`). Si no hay ninguna, el fallo deja en el log `ocr_ollama_sin_respuesta` con la lista completa.
- Docs: la clave es **en qué dirección escucha Ollama**, no el puerto (siempre 11434). Arrancado a mano (`ollama serve`), escucha en `127.0.0.1` y ningún contenedor lo alcanza por ninguna IP; hay que lanzarlo con `OLLAMA_HOST=0.0.0.0:11434`.

## Tercera vuelta: Ollama dentro del compose

Ruben no tiene permisos en el servidor: ni `sudo systemctl edit ollama`, ni reiniciar un Ollama ajeno, ni leer `/usr/share/ollama/.ollama/models` (700 de `ollama:ollama`). Mirando el compose de Alex (`docker-compose.servidor.yml`): **no arranca Ollama**, solo apunta a `http://10.0.0.4:11434`, que es el servicio de systemd instalado por `scripts/instalar_servidor.sh` **con sudo**. O sea, su vía tampoco sirve sin permisos.

Solución en el `docker-compose.yml` de desarrollo, todo dentro de Docker:

- Servicio `ollama` (`ollama/ollama:latest`), sin puertos publicados, modelos en el volumen `icat_ollama`.
- Servicio `modelo` (`restart: "no"`): `ollama pull` del `OCR_MODEL` una vez; se salta solo si ya está.
- `app`: `OLLAMA_URL: http://ollama:11434` fijado en el compose (pisa `backend/.env`) y `depends_on` de `ollama` sano.
- Fuera `extra_hosts` y el bloque del script que reescribía `OLLAMA_URL` con la IP privada: ya no hacen falta. `backend/.env.example` y `backend/README.md` actualizados; `docs/ARRANQUE_DOCKER.md` con la sección nueva y el diagnóstico.

Pendiente de comprobar en el servidor: la primera descarga (imagen + modelo, varios GB) y que el `PaddleOCR-VL` GGUF arranque en la versión de `ollama/ollama:latest`.



## Bloqueos / preguntas

- Sin Docker ni Ollama en esta máquina: el cambio está razonado sobre el log del servidor, no ejecutado. La lógica del script solo se ha revisado a mano (no hay `bash` aquí).
- Duda aparte, no tocada: en el log del servidor, `GET /api/v1/documents?limit=100` tarda 1,5–2,6 s. No es la cola: la llamada a Ollama va fuera de la transacción. Habría que mirar la consulta y el pool.
