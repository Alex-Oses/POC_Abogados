#!/usr/bin/env bash
# Arranca la app con una base de datos temporal (RAM), red sin salida y el stub de IA,
# ejecuta el monkey test y lo borra. La app real y su PostgreSQL no se tocan: otro proyecto
# de Compose (icat-monkey), otros volúmenes y otra imagen.
#
#   bash scripts/monkey/ejecutar.sh
#   MONKEY_EXAMPLES=20 bash scripts/monkey/ejecutar.sh
#   MONKEY_ENORME=1 bash scripts/monkey/ejecutar.sh     # añade el PDF de 500 MB
#   MONKEY_MANTENER=1 bash scripts/monkey/ejecutar.sh   # no borra: queda en 8012 para mirar
#
# Pista de calidad (Ollama real): REAL=1 bash scripts/monkey/ejecutar.sh
#
# Resultados: salida-monkey/ (informe Markdown, JSON y log de schemathesis).
set -uo pipefail
cd "$(dirname "$0")/../.."
mkdir -p salida-monkey
export MONKEY_COMMIT="$(git rev-parse --short HEAD 2>/dev/null || echo desconocido)"

FICHEROS=(-f docker-compose.monkey.yml)
if [ "${REAL:-0}" = "1" ]; then
  FICHEROS+=(-f docker-compose.monkey.real.yml)
  echo "Pista de calidad: Ollama y IA reales (necesita el servidor en ventana ociosa)."
fi

dc() { docker compose "${FICHEROS[@]}" "$@"; }

if ! docker info >/dev/null 2>&1; then
  echo "El motor de Docker no responde. Arrancalo y vuelve a intentarlo." >&2
  exit 1
fi

trap 'if [ "${MONKEY_MANTENER:-0}" != "1" ]; then dc down -v >/dev/null 2>&1 || true; fi' EXIT
dc up --build --abort-on-container-exit --exit-code-from monkey
