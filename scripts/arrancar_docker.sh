#!/usr/bin/env bash
# Arranca la app entera (PostgreSQL + backend/frontend) en Docker. Sin sudo. El OCR usa el
# Ollama que ya está instalado en la máquina.
#
#   bash scripts/arrancar_docker.sh              # construye la imagen si hace falta
#   bash scripts/arrancar_docker.sh --sin-build  # arranca con la imagen que ya hay
#
# Solo necesita el motor de Docker en marcha y que tu usuario pueda usarlo.
# No instala nada en el sistema, no toca systemd y no pide contraseña.
set -euo pipefail
cd "$(dirname "$0")/.."

# docker compose lee el .env de la raíz; este script es otro proceso y no, así que sus
# valores (APP_PUERTO, CARPETA_ENTRADA_HOST) solo llegaban si los exportaba el shell.
del_env() { [ -f .env ] && sed -n "s/^$1=//p" .env | tail -n 1; return 0; }
PUERTO="${APP_PUERTO:-$(del_env APP_PUERTO)}"
CARPETA_ENTRADA_HOST="${CARPETA_ENTRADA_HOST:-$(del_env CARPETA_ENTRADA_HOST)}"

if ! command -v docker >/dev/null 2>&1; then
  echo "Falta Docker: https://docs.docker.com/engine/install/ (o Docker Desktop)."
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "El motor de Docker no responde. Arráncalo y vuelve a intentarlo:"
  echo "  - Docker Desktop: abre la aplicación y espera a que la ballena esté verde."
  echo "  - Docker rootless en Linux: systemctl --user start docker"
  exit 1
fi

# backend/.env con secretos nuevos si no existe (no se sube: está en .gitignore).
if [ ! -f backend/.env ]; then
  echo "Creando backend/.env con claves nuevas..."
  cp backend/.env.example backend/.env
  sed -i '/^\[TEMPLATE\]/d' backend/.env   # marcador del ejemplo: no es una variable
  CLAVE="$(head -c 32 /dev/urandom | base64 | tr '+/' '-_' | tr -d '\n')"
  PASS="$(head -c 64 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | cut -c1-20)"
  sed -i.bak "s|^STORAGE_KEY=.*|STORAGE_KEY=${CLAVE}|; s|^ADMIN_PASSWORD=.*|ADMIN_PASSWORD=${PASS}|" backend/.env
  rm -f backend/.env.bak
fi

# Carpeta personal: la app corre como uid 10001 y tiene que poder mover y escribir ahí.
mkdir -p "${CARPETA_ENTRADA_HOST:-./entrada}" && chmod 777 "${CARPETA_ENTRADA_HOST:-./entrada}"

# Ficheros compartidos: si STORAGE_VOLUME es una ruta (no un volumen de Docker), la app
# (uid 10001) tiene que poder escribir. Con el Docker de otra persona se monta la misma ruta.
STORAGE="${STORAGE_VOLUME:-$(del_env STORAGE_VOLUME)}"
case "$STORAGE" in
  /*) mkdir -p "$STORAGE" 2>/dev/null; chmod 777 "$STORAGE" 2>/dev/null || true ;;
esac

# OCR: dentro del contenedor 127.0.0.1 es el propio contenedor, no la máquina, así que
# hay que darle la IP privada donde escucha el Ollama ya instalado. Se anota en el .env
# de la raíz (OLLAMA_URL_DOCKER) para no tocarlo nunca más.
if ! grep -q '^OLLAMA_URL_DOCKER=' .env 2>/dev/null; then
  IP_HOST="$(hostname -I 2>/dev/null | awk '{print $1}')"
  if [ -n "$IP_HOST" ]; then
    printf 'OLLAMA_URL_DOCKER=http://%s:11434\n' "$IP_HOST" >> .env
    echo "OCR: OLLAMA_URL_DOCKER=http://${IP_HOST}:11434 (añadido al .env)"
  fi
fi

echo "Arrancando Docker..."
if [ "${1:-}" = "--sin-build" ]; then
  docker compose up -d
else
  docker compose up -d --build
fi

PUERTO="${PUERTO:-8000}"
echo "Esperando a que la app responda en http://127.0.0.1:${PUERTO}/ (la primera vez tarda: V1..V15 y semilla del admin)..."
listo=0
if command -v curl >/dev/null 2>&1; then
  for _ in $(seq 1 90); do
    if curl -fsS "http://127.0.0.1:${PUERTO}/health" >/dev/null 2>&1; then listo=1; break; fi
    sleep 2
  done
fi

echo
if [ "$listo" = 1 ]; then
  echo "App:   http://127.0.0.1:${PUERTO}/"
else
  echo "La app aún no responde; mira los logs con:  docker compose logs -f app"
fi
grep -E '^(ADMIN_EMAIL|ADMIN_PASSWORD)=' backend/.env || true
echo
echo "Parar:  docker compose down        (-v borra también la base de datos)"
