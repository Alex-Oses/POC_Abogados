#!/usr/bin/env bash
# Arranca la app con una base de datos temporal (RAM), ejecuta el monkey test y lo borra.
# La app real y su PostgreSQL no se tocan: otro proyecto de Compose (icat-monkey), otros
# volúmenes y ningún puerto publicado.
#
#   bash scripts/monkey/ejecutar.sh
#   MONKEY_EXAMPLES=20 bash scripts/monkey/ejecutar.sh
#   MONKEY_MANTENER=1 bash scripts/monkey/ejecutar.sh   # no borra: queda en 8012 para mirar
#
# Resultados: salida-monkey/ (informe Markdown, JSON y log de schemathesis).
set -uo pipefail
cd "$(dirname "$0")/../.."
mkdir -p salida-monkey
export MONKEY_COMMIT="$(git rev-parse --short HEAD 2>/dev/null || echo desconocido)"

dc() { docker compose -f docker-compose.monkey.yml "$@"; }

if ! docker info >/dev/null 2>&1; then
  echo "El motor de Docker no responde. Arráncalo y vuelve a intentarlo." >&2
  exit 1
fi

trap 'if [ "${MONKEY_MANTENER:-0}" != "1" ]; then dc down -v >/dev/null 2>&1 || true; fi' EXIT
dc up --build --abort-on-container-exit --exit-code-from monkey
