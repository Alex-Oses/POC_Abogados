#!/usr/bin/env bash
# Servidor completo (BD, OCR, app y HTTPS) con docker-compose.servidor.yml.
# La primera vez crea el .env de la raíz desde .env.example y pide la clave de Spark AI
# (o la reutiliza de backend/.env). Las siguientes veces solo arranca.
#
#   bash scripts/arrancar_servidor.sh              # construye y arranca
#   LLM_API_KEY=xxxx bash scripts/arrancar_servidor.sh   # sin preguntar (p. ej. desde otro script)
set -euo pipefail
cd "$(dirname "$0")/.."

command -v docker >/dev/null 2>&1 || { echo "Falta Docker: https://docs.docker.com/engine/install/"; exit 1; }
docker info >/dev/null 2>&1 || { echo "El motor de Docker no responde. Arráncalo y vuelve a intentarlo."; exit 1; }

if [ ! -f .env ]; then
  echo "Creando .env desde .env.example..."
  cp .env.example .env
  chmod 600 .env
fi

# Clave de Spark AI: variable de entorno > backend/.env > preguntar. Vacía = la app va sin IA.
if ! grep -q '^LLM_API_KEY=.\+' .env; then
  CLAVE="${LLM_API_KEY:-}"
  [ -z "$CLAVE" ] && [ -f backend/.env ] && CLAVE="$(sed -n 's/^LLM_API_KEY=//p' backend/.env | tail -n 1 | tr -d '\r ')"
  if [ -z "$CLAVE" ] && [ -t 0 ]; then
    read -rsp "Clave de Spark AI (Enter para arrancar sin IA): " CLAVE; echo
  fi
  if [ -n "$CLAVE" ]; then
    sed -i "s|^LLM_API_KEY=.*|LLM_API_KEY=${CLAVE}|" .env
    echo "LLM_API_KEY guardada en .env"
  else
    echo "Sin LLM_API_KEY: la app arranca sin chat ni resumen de IA. Ponla en .env y vuelve a ejecutar."
  fi
fi

docker compose -f docker-compose.servidor.yml up -d --build
echo "Esperando a que la app responda (la primera vez tarda unos minutos)..."
docker compose -f docker-compose.servidor.yml logs -f aviso 2>/dev/null | sed '/https:\/\//q' || true
echo "Logs: docker compose -f docker-compose.servidor.yml logs -f app"
