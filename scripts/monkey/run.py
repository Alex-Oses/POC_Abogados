"""Ejecuta el monkey test automático contra la app del compose de mono.

Se lanza solo dentro del contenedor `monkey` (ver docker-compose.monkey.yml):

- espera a `/health`;
- entra como transcriptor y sube el corpus de ficheros rotos a `POST /transform/document`;
- fuzzea la API con schemathesis;
- deja informe Markdown + JSON en `/salida`.

Criterio de gravedad del plan: cualquier respuesta 5xx. Devuelve 1 si aparece alguna.
"""

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
from generar import corpus

BASE = os.environ.get("MONKEY_BASE", "http://app:8000")
SALIDA = Path(os.environ.get("MONKEY_SALIDA", "/salida"))
EMAIL = os.environ.get("MONKEY_EMAIL", "transcriptor@monkey.local")
CLAVE = os.environ.get("ADMIN_PASSWORD", "monkey-ficticio")
EJEMPLOS = os.environ.get("MONKEY_EXAMPLES", "5")
CHECKS = os.environ.get("MONKEY_CHECKS", "not_a_server_error")
CORPUS = Path("/tmp/corpus")


def esperar(cliente: httpx.Client, segundos: int = 180) -> None:
    fin = time.time() + segundos
    while time.time() < fin:
        try:
            if cliente.get(f"{BASE}/health").status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(2)
    raise SystemExit(f"La app no responde en {BASE}/health tras {segundos} s")


def entrar(cliente: httpx.Client) -> dict:
    for _ in range(30):  # la app siembra las cuentas al arrancar; puede tardar
        r = cliente.post(f"{BASE}/api/v1/user/login", json={"email": EMAIL, "password": CLAVE})
        if r.status_code == 200:
            return {"Authorization": f"Bearer {r.json()['access_token']}"}
        time.sleep(2)
    raise SystemExit(f"No se pudo entrar como {EMAIL}: {r.status_code} {r.text[:200]}")


def subir_corpus(cliente: httpx.Client, cabeceras: dict) -> list[dict]:
    CORPUS.mkdir(parents=True, exist_ok=True)
    filas = []
    for nombre, datos in corpus().items():
        (CORPUS / nombre).write_bytes(datos)
        try:
            r = cliente.post(f"{BASE}/api/v1/transform/document", headers=cabeceras,
                             files={"file": (nombre, datos, "application/octet-stream")},
                             data={"modo": "simple"}, timeout=120)
            codigo, nota = r.status_code, r.text[:120]
        except httpx.HTTPError as e:  # red o timeout: también es hallazgo
            codigo, nota = 0, f"{type(e).__name__}: {e}"
        filas.append({"fichero": nombre, "bytes": len(datos), "http": codigo,
                      "grave": codigo == 0 or codigo >= 500, "nota": nota})
        print(f"  {nombre:<26} {codigo or 'ERROR'}")
    return filas


def schemathesis(cabeceras: dict) -> tuple[int, str]:
    cmd = ["schemathesis", "run", f"{BASE}/openapi.json",
           "--header", cabeceras["Authorization"],
           "--checks", CHECKS, "--max-examples", EJEMPLOS]
    print("schemathesis:", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600, check=False)
    salida = (r.stdout or "") + (r.stderr or "")
    (SALIDA / "schemathesis.log").write_text(salida, encoding="utf-8")
    return r.returncode, salida


def main() -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)
    inicio = datetime.now()
    with httpx.Client(timeout=30) as cliente:
        esperar(cliente)
        cabeceras = entrar(cliente)
        print("Corpus:")
        subidas = subir_corpus(cliente, cabeceras)
    codigo_schemathesis, log = schemathesis(cabeceras)

    cinco = [f for f in subidas if f["grave"]]
    graves = len(cinco)
    fallo_fuzz = codigo_schemathesis != 0
    informe = (SALIDA / f"monkey-{inicio:%Y-%m-%d-%H%M}.md")
    lineas = [
        f"# Monkey test automático — {inicio:%Y-%m-%d %H:%M}", "",
        f"- **Commit**: `{os.environ.get('MONKEY_COMMIT', 'desconocido')}`",
        f"- **App**: {BASE} (PostgreSQL temporal en RAM, sin datos reales)",
        (f"- **Schemathesis**: código {codigo_schemathesis}, chequeos `{CHECKS}`, "
         f"{EJEMPLOS} ejemplos por operación"), "",
        "## Subida de ficheros rotos", "",
        "| Fichero | Bytes | HTTP | Grave |",
        "|---|---|---|---|",
    ]
    lineas += [f"| {f['fichero']} | {f['bytes']} | {f['http'] or 'error'} | "
               f"{'sí' if f['grave'] else 'no'} |" for f in subidas]
    lineas += ["", "## Fuzzing de la API", "",
               (f"Código de salida de schemathesis: **{codigo_schemathesis}**. "
                "Log completo en `schemathesis.log`."), "",
               "```", "\n".join(log.strip().splitlines()[-20:]), "```", "",
               "## Resumen", "",
               f"- Casos: {len(subidas)} subidas + fuzzing de la API",
               f"- Graves (5xx o caída al subir): {graves}",
               f"- Fuzzing con fallos: {'sí' if fallo_fuzz else 'no'}", "",
               "Los graves se convierten en tarea del Tablero; medios y leves, en lista aparte."]
    informe.write_text("\n".join(lineas), encoding="utf-8")
    (SALIDA / f"monkey-{inicio:%Y-%m-%d-%H%M}.json").write_text(json.dumps(
        {"inicio": inicio.isoformat(), "base": BASE, "subidas": subidas,
         "schemathesis": {"codigo": codigo_schemathesis}}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(f"\nInforme: {informe}")
    print(f"Graves: {graves} · fuzzing: {'con fallos' if fallo_fuzz else 'ok'}")
    return 1 if graves or fallo_fuzz else 0


if __name__ == "__main__":
    sys.exit(main())
