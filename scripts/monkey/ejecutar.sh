#!/usr/bin/env bash
# Arranca la app con una base de datos temporal (RAM), ejecuta el monkey test y lo borra.
# La app real y su PostgreSQL no se tocan: otro proyecto de Compose (icat-monkey), otros
# volúmenes y otra imagen.
#
#   bash scripts/monkey/ejecutar.sh          # mocks: OCR simulado y stub de IA (por defecto)
#   bash scripts/monkey/ejecutar.sh real     # Ollama compartido + Spark AI con tus claves
#   bash scripts/monkey/ejecutar.sh mock     # vuelve a mocks sin tocar ficheros
#
# Para no escribir nada: pon MONKEY_REAL=1 en el `.env` de la raíz (o en backend/.env) y el
# comando es siempre el mismo. Los valores de los .env se leen aquí; el de la raíz gana.
#
# Ajustes: MONKEY_EXAMPLES=20, MONKEY_CHECKS=all, MONKEY_ENORME=1 (PDF de 500 MB),
# MONKEY_EXCLUIR=pdf_100_paginas.pdf (no sube ese fichero; varios separados por comas) y
# MONKEY_MANTENER=1 (deja la app encendida en 8012 al terminar el test, para mirarla).
#
# Resultados: salida-monkey/ (informe Markdown, JSON y log de schemathesis).
set -uo pipefail
cd "$(dirname "$0")/../.."
mkdir -p salida-monkey
export MONKEY_COMMIT="$(git rev-parse --short HEAD 2>/dev/null || echo desconocido)"

# Lee una clave de los .env del proyecto sin ejecutarlos; el de la raíz gana sobre backend.
leer_env() { [ -f "$2" ] && awk -v k="$1" 'index($0, k "=") == 1 { print substr($0, length(k) + 2); exit }' "$2" | tr -d '\r'; }
valor() {
  local v; v="$(leer_env "$1" backend/.env)"
  local r; r="$(leer_env "$1" .env)"
  printf '%s' "${r:-$v}"
}

REAL="${REAL:-}"
case "${1:-}" in
  real) REAL=1 ;;
  mock) REAL=0 ;;
esac
[ -z "$REAL" ] && REAL="$(valor MONKEY_REAL)"

if [ "${MONKEY_IA:-0}" = "1" ] && [ "${REAL:-0}" != "1" ]; then
  echo "MONKEY_IA=1 exige la pista real: MONKEY_IA=1 bash scripts/monkey/ejecutar.sh real" >&2
  exit 1
fi

FICHEROS=(-f docker-compose.monkey.yml)
if [ "${REAL:-0}" = "1" ]; then
  FICHEROS+=(-f docker-compose.monkey.real.yml)
  # Claves y URLs de los .env del proyecto; lo que ya esté en el entorno manda.
  export OLLAMA_URL_MONKEY="${OLLAMA_URL_MONKEY:-$(valor OLLAMA_URL_DOCKER)}"
  export LLM_URL_MONKEY="${LLM_URL_MONKEY:-$(valor LLM_URL)}"
  export LLM_API_KEY_MONKEY="${LLM_API_KEY_MONKEY:-$(valor LLM_API_KEY)}"
  export LLM_API_KEY_JG_MONKEY="${LLM_API_KEY_JG_MONKEY:-$(valor LLM_API_KEY_JG)}"
  echo "Pista real: Ollama en ${OLLAMA_URL_MONKEY:-el host} y Spark AI en ${LLM_URL_MONKEY:-el del compose}."
  echo "Ojo: es el Ollama compartido con la app real y las claves gastan cuota. Ventana ociosa."
  if [ -z "${LLM_API_KEY_MONKEY:-}" ]; then
    echo "Sin LLM_API_KEY en los .env: la IA de JG y del chat quedará desactivada."
  fi
else
  echo "Mocks: OCR por capa de texto y stub de IA local (sin Ollama ni cuota)."
fi

dc() { docker compose "${FICHEROS[@]}" "$@"; }

if ! docker info >/dev/null 2>&1; then
  echo "El motor de Docker no responde. Arrancalo y vuelve a intentarlo." >&2
  exit 1
fi

if [ "${MONKEY_MANTENER:-0}" = "1" ]; then
  # La web se levanta aparte y el test corre en un contenedor de un solo uso: al terminar,
  # la app, la base temporal y el 8012 siguen encendidos para mirarlos.
  dc build app monkey
  dc up -d db app stub preview
  dc run --rm --no-deps monkey
  codigo=$?
  echo "Monkey terminado (código $codigo). La web sigue en http://127.0.0.1:${MONKEY_PUERTO:-8012}/"
  echo "Entra como transcriptor@monkey.local / monkey-ficticio."
  echo "Para parar y borrar: docker compose ${FICHEROS[*]} down -v"
  exit "$codigo"
fi

trap 'dc down -v >/dev/null 2>&1 || true' EXIT
dc up --build --abort-on-container-exit --exit-code-from monkey
