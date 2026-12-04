#!/usr/bin/env bash
# Imprime las cuentas de desarrollo que siembra la app (backend/app/services/users.py):
# el admin, un usuario por rol y cuatro trabajadores con la misma contraseña.
# Uso: bash scripts/usuarios_dev.sh [ruta/al/.env]
set -euo pipefail

BASE="$(cd "$(dirname "$0")/.." && pwd)"
ENV_FILE="${1:-$BASE/backend/.env}"

if [[ ! -f "$ENV_FILE" ]]; then
    echo "No existe $ENV_FILE: copia backend/.env.example a backend/.env y arranca la app." >&2
    exit 1
fi

grep -E '^(ADMIN_EMAIL|ADMIN_PASSWORD)=' "$ENV_FILE" || {
    echo "Sin ADMIN_EMAIL/ADMIN_PASSWORD en $ENV_FILE: no se siembra ningún usuario." >&2
    exit 0
}

leer() { awk -v k="$1" 'index($0, k "=") == 1 { print substr($0, length(k) + 2); exit }' "$ENV_FILE" | tr -d '\r'; }

email="$(leer ADMIN_EMAIL)"
clave="$(leer ADMIN_PASSWORD)"
if [[ -z "$email" || -z "$clave" ]]; then
    exit 0
fi

entorno="$(leer ENTORNO)"
entorno="${entorno:-desarrollo}"
dominio="${email#*@}"
if [[ "$dominio" == "$email" ]]; then
    dominio="icat.local"
fi

echo "ENTORNO=$entorno"
if [[ "$entorno" != "desarrollo" ]]; then
    echo "# ENTORNO=$entorno: la app solo siembra el admin."
    exit 0
fi

echo "TRANSCRIPTOR_EMAIL=transcriptor@$dominio"
echo "TRANSCRIPTOR_PASSWORD=$clave"
echo "REVISOR_EMAIL=revisor@$dominio"
echo "REVISOR_PASSWORD=$clave"
for n in 1 2 3 4; do
    echo "TRABAJADOR${n}_EMAIL=trabajador$n@$dominio"
    echo "TRABAJADOR${n}_PASSWORD=$clave"
done
