#!/usr/bin/env bash
# Arranca el servidor (docker-compose.servidor.yml) en segundo plano y, cuando la app está lista,
# muestra en la terminal la URL y las credenciales que imprime el servicio `aviso`.
# Uso: bash scripts/servidor.sh   (argumentos extra van a `up`)
set -euo pipefail
cd "$(dirname "$0")/.."
DC=(docker compose -f docker-compose.servidor.yml)
"${DC[@]}" rm -fs aviso >/dev/null 2>&1 || true  # sin la salida de la vez anterior
"${DC[@]}" up -d --build "$@"
# `logs -f` de un servicio que termina solo: espera a que `aviso` acabe y sale.
"${DC[@]}" logs -f --no-log-prefix aviso
