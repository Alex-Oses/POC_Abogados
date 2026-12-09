# Arrancar los Docker del proyecto

Hay **dos** ficheros de Compose y no son intercambiables: uno es el de desarrollo (el mío) y otro el del servidor (el de Alex). Esta página dice cuál es cuál, cómo arrancar cada uno sin pisar al otro y qué mirar cuando algo no va.

## Cuál es cuál

| | **Desarrollo** · `docker-compose.yml` | **Servidor** · `docker-compose.servidor.yml` |
|---|---|---|
| Para qué | programar y probar en tu equipo o en la VM | la máquina que se enseña desde fuera |
| Proyecto Compose | `poc_abogados` (sale del nombre de la carpeta) | `icat` (lo fija el fichero con `name:`) |
| Contenedores | `poc_abogados-db-1`, `poc_abogados-app-1` | `icat-secretos-1`, `icat-db-1`, `icat-app-1`, `icat-caddy-1`, `icat-aviso-1` |
| Qué levanta | PostgreSQL 16 y la app (API + frontend en un proceso) | secretos, PostgreSQL 16, la app, **Caddy con HTTPS** y un aviso con la URL |
| Qué publica | `127.0.0.1:5433` y `127.0.0.1:8010` (solo desde la propia máquina) | `0.0.0.0:${PUERTO:-8443}`, lo único accesible desde fuera |
| Datos | volúmenes `poc_abogados_icat_pg` y `poc_abogados_icat_storage` | `icat_pg`, `icat_storage`, `icat_secretos`, `icat_caddy` |
| Configuración | `.env` de la raíz (puertos y `OLLAMA_URL_DOCKER`) y `backend/.env` (opcional) | variables de entorno y el volumen `icat_secretos` |
| Admin | `ADMIN_EMAIL` / `ADMIN_PASSWORD` de `backend/.env` | se genera solo; lo imprime el servicio `aviso` |
| Usuarios de prueba | en `desarrollo`: `transcriptor@icat.local`, `revisor@icat.local` y `trabajador1..4@icat.local`, con la misma contraseña del admin | no se crean (`ENTORNO=produccion`) |

Los dos se llaman distinto **a propósito**: `docker compose down` solo apaga contenedores del proyecto de la carpeta donde estás. Por eso un `down` en `~/POC_Abogados` deja vivos los `icat-*` del servidor.

## El de desarrollo

```bash
cd ~/POC_Abogados
printf 'DB_PUERTO=5433\nAPP_PUERTO=8010\n' > .env     # en la VM compartida, ver más abajo
bash scripts/arrancar_docker.sh                       # crea backend/.env si falta y espera a /health
curl -s http://127.0.0.1:8010/health                  # {"estado":"ok",...}
```

- El script construye la imagen, arranca BD y app, y al final imprime la URL y el `ADMIN_EMAIL`/`ADMIN_PASSWORD`. La siguiente vez, `bash scripts/arrancar_docker.sh --sin-build`.
- Con `ENTORNO=desarrollo` (lo normal aquí) también se crean **transcriptor@icat.local**, **revisor@icat.local** y **trabajador1..4@icat.local** (transcriptor + revisor, sin admin) con la misma contraseña del admin, para probar cada rol sin cambiar de cuenta. El admin conserva los tres roles. En el servidor (`ENTORNO=produccion`) solo existe el admin.
- Para ver esas cuentas y la contraseña: `bash scripts/usuarios_dev.sh` (lee `backend/.env`; también vale pasando otra ruta: `bash scripts/usuarios_dev.sh /ruta/.env`).
- A mano es lo mismo: `docker compose up -d --build`.
- **Sin `--build` no se reconstruye la imagen.** Después de un `git pull`, `docker compose up -d` reutiliza la imagen vieja y el navegador sigue sirviendo el código anterior: hay que pasar `--build --force-recreate`.
- Logs: `docker compose logs -f app`. Parar: `docker compose down` (los datos se quedan en los volúmenes). `down -v` borra también la base de datos y los originales.
- Abrir la web desde la propia máquina: `http://127.0.0.1:8010`. Desde un portátil, túnel SSH (más abajo).

### Ollama: se usa el de la máquina

El OCR necesita un Ollama con el modelo `PaddleOCR-VL`, y en la VM ya está. Dentro del contenedor `127.0.0.1` **es el contenedor**, así que la app tiene que apuntar a la IP privada de la máquina. Es lo que hace el compose con `OLLAMA_URL_DOCKER`:

```bash
echo "OLLAMA_URL_DOCKER=http://$(hostname -I | awk '{print $1}'):11434" >> .env
docker compose up -d --force-recreate app
```

`bash scripts/arrancar_docker.sh` lo añade solo la primera vez si falta. Para comprobar que el Ollama de la máquina responde ahí antes de nada:

```bash
curl -s "http://$(hostname -I | awk '{print $1}'):11434/api/tags" | head -c 120
```

Si no contesta, el culpable es el bind de Ollama (`127.0.0.1` = solo la propia máquina; `0.0.0.0` o la IP privada = vale para Docker), no el compose. Y si lo que falta es el modelo: `ollama list` lo dice.

## El del servidor

```bash
cd ~/POC_Abogados
bash scripts/arrancar_servidor.sh   # crea .env la primera vez (pide la clave de Spark AI) y arranca
docker compose -f docker-compose.servidor.yml logs aviso   # imprime la URL y la contraseña del admin
```

- IA (chat y resumen de justicia gratuita): `LLM_API_KEY` en el `.env` de la raíz. Sin ella la app funciona igual, sin IA. Tras cambiarla: `docker compose -f docker-compose.servidor.yml up -d app`.
- Publica **un solo puerto**, `${PUERTO:-8443}`. Para usar otro, un `.env` junto al compose con `PUERTO=9443` (el 8443 tiene que estar abierto en el NSG de Azure o en el firewall de la red).
- La primera vez, el servicio `secretos` genera las contraseñas, la `storage_key` y un certificado propio. Después ese volumen manda: cambiar el `.env` no rota nada.
- Certificado propio → el navegador avisa la primera vez: *Avanzado → Continuar*.
- Actualizar: `git pull` y el mismo `up -d --build`. Los datos viven en los volúmenes.
- Parar: `... down`. Borrar **todo, datos incluidos**: `... down -v`.
- Si el recuadro `LISTO` ya pasó, la contraseña se lee del volumen:
  `docker run --rm -v icat_icat_secretos:/s:ro alpine:3.20 cat /s/admin_password`
- Logs de un servicio concreto: `docker compose -f docker-compose.servidor.yml logs -f app` (`db`, `caddy`…).

## Los dos a la vez en la misma VM

Son proyectos distintos, así que conviven sin problema: cada uno tiene su red, sus volúmenes y sus contenedores. Tres reglas:

1. Desde la carpeta de un compose, **solo** se para ese proyecto: `down` sin `-f` apaga el de desarrollo; `docker compose -f docker-compose.servidor.yml down` apaga el del servidor. Nunca el `down` del otro.
2. Nada de `docker system prune`, `docker rm -f` ni `docker kill` sobre contenedores que no sean tuyos: la VM es compartida y Alex puede estar transcribiendo.
3. Antes de levantar algo, mira quién ocupa el puerto:

```bash
ss -ltnp | grep -E ':(5432|5433|8000|8010|8443|9443|11434)\b'
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

### La trampa: los dos se llaman `icat`

`docker-compose.servidor.yml` declara `name: icat`. Si lo lanzas tal cual en tu usuario, Compose cree que los `icat-app-1` / `icat-db-1` que ya están corriendo son **suyos** y los recrea, con lo que tumbas la app de Alex. Para probarlo sin tocar nada, dale otro nombre de proyecto y otro puerto:

```bash
PUERTO=9443 docker compose -f docker-compose.servidor.yml -p icat-ruben up -d --build
docker compose -f docker-compose.servidor.yml -p icat-ruben logs aviso
```

Eso crea `icat-ruben-*` con volúmenes propios (`icat-ruben_icat_pg`, `icat-ruben_icat_secretos`…), es decir, **base de datos y contraseña nuevas**, separadas de las de Alex. Para pararlo: el mismo comando con `-p icat-ruben down`.

### ¿De quién es un contenedor?

```bash
docker inspect -f '{{.Name}} · {{index .Config.Labels "com.docker.compose.project"}} · {{index .Config.Labels "com.docker.compose.project.working_dir"}}' $(docker ps -q)
```

`working_dir` dice la carpeta desde la que se lanzó: si es la tuya, es tuyo; si es la de Alex, no se toca.

## Puertos de la VM compartida `genai-openllm-vm`

| Puerto | Quién lo tiene | Qué hacer |
|---|---|---|
| 5432 | otro PostgreSQL de la máquina | la BD de desarrollo se publica en **5433** (`DB_PUERTO=5433`) |
| 5433 | nuestro PostgreSQL en Docker | — |
| 8000 | servicio `icat-app` de systemd (instalación antigua) | la app de desarrollo se publica en **8010** (`APP_PUERTO=8010`) |
| 8001 | otro servicio de la VM | no se usa |
| 8010 | nuestra app de desarrollo | — |
| 8443 | Caddy del compose del servidor (Alex) | para probarlo uno mismo, **9443** |
| 11434 | Ollama de la máquina | no se publica nunca; la app llega por la IP privada (`OLLAMA_URL_DOCKER`) |

Dentro de la red de Docker esos números no cambian: la app siempre habla con `db:5432` y escucha en su `8000`.

## Portátil sin Docker

Para un Windows sin Docker ni permisos de administrador: doble clic en `scripts\arrancar_sin_docker.bat` (o `arrancar_sin_docker.bat mock` para forzar el OCR simulado).

- Solo pide Python 3.12 (`winget install Python.Python.3.12 --scope user` si falta).
- La primera vez descarga PostgreSQL 16 portátil (zip oficial de EDB, ~370 MB) a `tools\`, crea la base en `pgdata\` (solo escucha en 127.0.0.1) y aplica las migraciones igual que `backend/db/init.sh`. Las dos carpetas están en `.gitignore`.
- Crea el venv, instala el backend y el modelo de spaCy, y crea `backend\.env` con claves aleatorias si no existe.
- Sin Ollama (o sin el modelo) arranca con `OCR_MOCK=1` y lo avisa. Si falta `LLM_API_KEY`, avisa pero arranca.
- Puertos: `set PUERTO=8001` / `set PG_PUERTO=5434` antes del doble clic. Si el 5432 está ocupado usa el 5433 solo para ese proceso, sin tocar `backend\.env`.
- Imprime URL, usuario y contraseña y abre el navegador. Ctrl+C para la app y PostgreSQL.
- Empezar de cero: borra `pgdata\` (los datos) o `tools\` (los binarios).

## Probarlo sin SharePoint (carpeta de entrada local)

SharePoint no hace falta para probar la entrada automática: si `SHAREPOINT_*` está vacío, la app usa `CARPETA_ENTRADA` con el mismo código (`Local` en `services/sharepoint.py`) y el mismo resultado.

- Con Docker ya viene montada: `./entrada` del repo en `/data/entrada`. Crea `entrada/<Tu Nombre>/` y deja ahí PDF/JPG/PNG: en `CARPETA_SONDEO_SEG` segundos entra en la cola.
- Al terminar el OCR, el `_trans.pdf` aparece en `<Tu Nombre>/documentos_transcritos`, el original en `finalizados` y lo no admitido en `Rechazados`.
- El nombre de la carpeta tiene que ser el de un usuario activo (nombre y apellidos, o solo el nombre). Sin coincidencia no se sube nada y el log dice `sharepoint_sin_usuario`.
- Sin Docker: `CARPETA_ENTRADA=C:/.../entrada` en `backend/.env` y arranca el backend. Si hay `SHAREPOINT_*` configurado, SharePoint manda.
- Las pruebas usan un Graph falso (`backend/tests/test_sharepoint.py`): ni cuenta ni red.

## Entrar desde otro ordenador

- **Desarrollo** (escucha solo en `127.0.0.1`, así que no acepta conexiones de fuera): túnel SSH desde tu portátil.

  ```bash
  ssh -L 8010:127.0.0.1:8010 b_ruben_munoz_blanco@IP_DE_LA_VM
  # y en el navegador: http://127.0.0.1:8010
  ```

- **Servidor**: `https://IP_DE_LA_VM:8443`. Si desde dentro de la VM funciona y desde fuera se queda cargando, el que corta es el firewall/NSG, no Docker.
- **Base de datos de desarrollo**: otra persona puede usar tu PostgreSQL con su propia app, también por túnel. El puerto de la BD no se abre nunca al exterior. (Si está en la misma VM con su propio Docker, no uses túnel: ver **«Dos frontends en la misma VM»** más abajo.)

  ```bash
  # en el portátil de la otra persona; el 5433 de la izquierda es el puerto local (puede ser otro)
  ssh -L 5433:127.0.0.1:5433 TU_USUARIO@IP_DE_LA_VM
  ```

  Y en su `backend/.env` (la clave es la `DB_CLAVE` del `.env` del servidor):

  ```bash
  DATABASE_URL=postgresql://postgres:LA_DB_CLAVE@127.0.0.1:5433/icat
  ```

  El puerto de la derecha es el `DB_PUERTO` del `.env` del servidor (`5433` en la VM compartida; `5432` por defecto) y el de la izquierda es el que quede libre en su portátil. Con el túnel abierto, su app habla con `127.0.0.1:5433` como si la BD estuviera en su máquina. Sin túnel no hay acceso: por eso el puerto se publica solo en `127.0.0.1` y no hace falta abrir el 5432/5433 en el firewall/NSG. Alex usa la misma base `icat`: comparte tus documentos y usuarios.

- **Cambiar la `DB_CLAVE`** (el usuario `postgres` es superusuario; una clave débil solo se compensa con el túnel):

  ```bash
  cd ~/POC_Abogados
  docker compose exec db psql -U postgres -c "ALTER USER postgres PASSWORD 'NUEVA_CLAVE'"
  # añade DB_CLAVE=NUEVA_CLAVE al .env de la raíz (o edítalo) y recrea la app
  docker compose up -d
  ```

  En una base recién creada basta con poner `DB_CLAVE` en el `.env` antes del primer `up`; el `ALTER USER` solo hace falta si el volumen ya existía con la clave vieja. Usa solo letras y números para que la URL no se rompa.

- Nunca se abren el 5432 (o `DB_PUERTO`), el 8000 ni el 11434: son internos.

## Dos frontends en la misma VM: una sola base de datos

Cada usuario tiene su propio daemon de Docker, así que los contenedores **no comparten red**: el `db:5432` de un compose no existe en el otro. Para que dos personas tengan su propio front pero los mismos usuarios, documentos y ficheros, se comparte el PostgreSQL por la **IP privada de la VM** y la carpeta de ficheros por el disco. No se comparte el daemon de Docker; cada uno clona el repo en su usuario y entra por **VS Code Remote-SSH**.

La carpeta compartida puede ser una de Rubén (`~/icat-storage`). No hace falta `sudo` ni `/srv`: basta con dejar que cualquiera **atraviese** su `home` y dar `777` a esa carpeta. Un ACL `u:alex` **no** sirve: el contenedor de Alex no corre como el uid de `alex`, sino con un *subuid* que le asigna su Docker rootless.

### Quien tiene la base (Rubén)

En el `.env` de la raíz:

```bash
DB_HOST=<IP_PRIVADA_DE_LA_VM>     # hostname -I; no se abre en el firewall/NSG
DB_PUERTO=5433
DB_CLAVE=<clave_de_la_bd>
STORAGE_VOLUME=/home/ruben/icat-storage
```

```bash
mkdir -p ~/icat-storage
chmod o+x ~                 # atravesar el home (sin poder listarlo); no hace falta sudo
chmod 777 ~/icat-storage    # lo leen/escriben los dos contenedores (uids mapeados distintos)

# Solo si ya había ficheros en el volumen antiguo: copiarlos antes de arrancar
docker volume ls | grep '_icat_storage$'     # nombre real del volumen
docker run --rm -v NOMBRE_DEL_VOLUMEN:/from -v ~/icat-storage:/to alpine sh -c 'cp -a /from/. /to/'

bash scripts/arrancar_docker.sh
```

Y le pasa a Alex, por un canal privado (no por el repo ni por el chat del proyecto):

- La `DB_CLAVE` (o directamente `DATABASE_URL=postgresql://postgres:CLAVE@<IP_PRIVADA>:5433/icat`).
- La `STORAGE_KEY` de su `backend/.env`; sin ella Alex no puede descifrar los ficheros.
- La ruta real, p. ej. `/home/ruben/icat-storage`.
- Su IP privada de la VM.

### Quien consume la base (Alex)

Alex solo entra por VS Code Remote-SSH con **su** usuario: no puede listar el `home` de Rubén, pero sí atravesarlo y montar la carpeta compartida. En el `.env` de la raíz de su clon:

```bash
DATABASE_URL=postgresql://postgres:CLAVE@<IP_PRIVADA>:5433/icat
STORAGE_KEY=<la misma que backend/.env de Rubén>
STORAGE_VOLUME=/home/ruben/icat-storage
OLLAMA_URL=http://<IP_DEL_OLLAMA>:11434
APP_PUERTO=8010
```

```bash
docker compose -f docker-compose.connect-db.yml up -d --build
# y en VS Code: puerto 8010 reenviado -> http://127.0.0.1:8010
```

Ese compose arranca **solo la app** (sin PostgreSQL, sin caddy): no siembra el admin (`ADMIN_EMAIL`/`ADMIN_PASSWORD` vacíos) para no cambiar la contraseña de la base compartida.

- Los dos ven los mismos usuarios y documentos; lo que sube uno lo ve el otro. Alex entra con un usuario que ya exista en la BD (los que ve Rubén); no se crea uno nuevo.
- `STORAGE_KEY` tiene que ser **idéntica**: si no, los ficheros cifrados dan `FICHERO_ILEGIBLE`.
- La carpeta `/home/ruben/icat-storage` debe ser escribible por los dos contenedores (uid 10001 con subuids distintos; por eso `777` en desarrollo). Los ficheros que crea uno quedan legibles para el otro. `chmod o+x` en el home solo permite atravesarlo, no listar su contenido.
- El 8010 de cada uno es local a su usuario; no chocan aunque los dos usen el mismo número.
- Si el Docker rootless no deja publicar la BD en la IP privada, revisa `ss -ltn`; como último recurso `DB_HOST=0.0.0.0` con el puerto **cerrado** en el NSG.
- Nunca se comparte el socket/daemon de Docker: se pisarían volúmenes y proyectos.
- Si la app de Alex arranca antes de que la BD sea alcanzable, `/health` da 503 y no reintenta sola: `docker compose -f docker-compose.connect-db.yml restart app` cuando Rubén ya esté levantado.

## Cuando algo no va

| Síntoma | Qué es | Qué hacer |
|---|---|---|
| Un documento queda en «✕ Error d’OCR» | la app no llega a Ollama | `curl -s http://$(hostname -I \| awk '{print $1}'):11434/api/tags` (si no contesta, Ollama escucha solo en `127.0.0.1`), `echo $OLLAMA_URL_DOCKER` en la raíz y `docker compose logs app \| grep ocr_` |
| En el log, `404` del modelo | falta el modelo o no se llama igual | `ollama list` en la máquina y `OCR_MODEL` en `backend/.env`, con el nombre exacto |
| `Connection refused` en todas las bases | `OLLAMA_URL` apunta a `localhost` dentro del contenedor | pon `OLLAMA_URL_DOCKER` en el `.env` de la raíz con la IP privada (`hostname -I`) |
| La web sigue con textos viejos | imagen sin reconstruir o caché | `up -d --build --force-recreate` y `Ctrl+Shift+R` en el navegador |
| `address already in use` | otro servicio tiene el puerto | cambiar `DB_PUERTO` / `APP_PUERTO` en el `.env` de la raíz |
| `dependency failed to start: container … is unhealthy` | un servicio no arrancó | el error real está justo encima en la salida |
| `exec: "/usr/local/bin/docker-entrypoint.sh": permission denied` | imagen a medias (suele quedar así tras un `no space left on device`) | `df -h ~`, `docker compose down`, `docker rmi postgres:16`, `docker compose up -d db` para volver a bajarla |
| `no space left on device` | disco lleno en `~/.local/share/docker` | `docker builder prune -f`; sin tocar contenedores ni volúmenes de otros |
| Un documento en «error» con ↻ Reintentar | quedó a medias | el botón lo devuelve a la cola sin perder las páginas ya leídas |

## Parar y limpiar

```bash
docker compose ps                     # qué está arriba en este proyecto
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
docker compose down --remove-orphans  # este proyecto; los datos se quedan
systemctl --user restart docker       # rootless: suelta puertos huérfanos, sin sudo
```

`down -v` borra los volúmenes: la base de datos, los originales cifrados y —en el servidor— las contraseñas y el certificado. Ahí empieza todo de cero, con admin y `storage_key` nuevos (los PDF antiguos dejan de poder abrirse). En la VM compartida, **nunca** `docker system prune`.
