"""Ejecuta el monkey test automático contra la app del compose de mono.

Se lanza solo dentro del contenedor `monkey` (ver docker-compose.monkey.yml):

- espera a `/health`;
- entra como transcriptor;
- sube el corpus base y el corpus de tortura a `POST /transform/document`, comparando cada
  respuesta con lo que se espera de ese fichero;
- sube un PDF válido con nombres de fichero hostiles;
- fuzzea la API con schemathesis;
- deja informe Markdown + JSON en `/salida`.

Gravedad: 5xx, caída de conexión o reinicio del contenedor son graves; un resultado distinto
del esperado (acepta/rechaza) es medio. Devuelve 1 si hay algún grave o el fuzz no arranca.

Ajustes por entorno: MONKEY_EXAMPLES (ejemplos de schemathesis), MONKEY_CHECKS,
MONKEY_ENORME=1 (añade el PDF de 500 MB; el perfil de mono sube MAX_UPLOAD_MB).
"""

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
import tortura
from generar import ESPERADO as ESPERADO_BASE
from generar import corpus, enorme, pdf

BASE = os.environ.get("MONKEY_BASE", "http://app:8000")
SALIDA = Path(os.environ.get("MONKEY_SALIDA", "/salida"))
EMAIL = os.environ.get("MONKEY_EMAIL", "transcriptor@monkey.local")
CLAVE = os.environ.get("ADMIN_PASSWORD", "monkey-ficticio")
EJEMPLOS = os.environ.get("MONKEY_EXAMPLES", "5")
CHECKS = os.environ.get("MONKEY_CHECKS", "not_a_server_error")
CORPUS = Path("/tmp/corpus")
NOMBRES = ["../../etc/passwd.pdf", "../storage/fuera.pdf", "a.pdf\x00.jpg",
           "x" * 250 + ".pdf", "solicitud-ñ-漢字.pdf", "doble.pdf.exe",
           "con espacio y (parentesis).pdf"]

GRAVEDAD = {"grave": 0, "medio": 0, "ok": 0}


def esperar(cliente: httpx.Client, segundos: int = 300) -> None:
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
    for _ in range(40):  # la app siembra las cuentas al arrancar; puede tardar
        r = cliente.post(f"{BASE}/api/v1/user/login", json={"email": EMAIL, "password": CLAVE})
        if r.status_code == 200:
            return {"Authorization": f"Bearer {r.json()['access_token']}"}
        time.sleep(2)
    raise SystemExit(f"No se pudo entrar como {EMAIL}: {r.status_code} {r.text[:200]}")


def clasificar(esperado: str, codigo: int | None) -> str:
    """5xx o sin respuesta es grave; no cumplir lo esperado es medio."""
    if codigo is None or codigo >= 500:
        return "grave"
    if esperado == "cualquiera":
        return "ok"
    if esperado == "acepta" and codigo == 202:
        return "ok"
    if esperado == "rechaza" and 400 <= codigo < 500:
        return "ok"
    return "medio"


def subir(cliente: httpx.Client, cabeceras: dict, nombre: str, datos: bytes,
          esperado: str = "cualquiera") -> dict:
    nota = ""
    try:
        r = cliente.post(f"{BASE}/api/v1/transform/document", headers=cabeceras,
                         files={"file": (nombre, datos, "application/octet-stream")},
                         data={"modo": "simple"}, timeout=180)
        codigo, nota = r.status_code, r.text[:160]
    except httpx.HTTPError as e:  # red, timeout o conexión cortada: también es hallazgo
        codigo, nota = None, f"{type(e).__name__}: {e}"
    nivel = clasificar(esperado, codigo)
    GRAVEDAD[nivel] += 1
    print(f"  {nombre[:60]:<60} {codigo or 'ERROR':>5} {nivel}")
    return {"fichero": nombre, "bytes": len(datos), "esperado": esperado,
            "http": codigo, "gravedad": nivel, "nota": nota}


def subir_corpus(cliente: httpx.Client, cabeceras: dict, partes: dict[str, bytes],
                 esperado: dict[str, str], seccion: str) -> list[dict]:
    filas = []
    for ruta, datos in partes.items():
        nombre = Path(ruta).name
        fila = subir(cliente, cabeceras, nombre, datos, esperado.get(nombre, "cualquiera"))
        fila["seccion"] = seccion
        fila["ruta"] = ruta
        filas.append(fila)
    return filas


def fuzz(token: str) -> tuple[int, str]:
    """schemathesis 3.x: `--header` espera «Nombre: valor», no solo el valor."""
    cmd = ["schemathesis", "run", f"{BASE}/openapi.json",
           "--header", f"Authorization: Bearer {token}",
           "--checks", CHECKS, "--max-examples", EJEMPLOS]
    print("schemathesis:", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=7200, check=False)
    salida = (r.stdout or "") + (r.stderr or "")
    (SALIDA / "schemathesis.log").write_text(salida, encoding="utf-8")
    return r.returncode, salida


def _tabla(filas: list[dict], columnas: tuple[str, ...]) -> list[str]:
    lineas = ["| " + " | ".join(columnas) + " |", "|" + "---|" * len(columnas)]
    for f in filas:
        lineas.append("| " + " | ".join(str(f.get(c, "")) for c in columnas) + " |")
    return lineas


def main() -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)
    inicio = datetime.now()
    filas: list[dict] = []
    with httpx.Client(timeout=60) as cliente:
        esperar(cliente)
        cabeceras = entrar(cliente)
        token = cabeceras["Authorization"].removeprefix("Bearer ")

        print("Corpus base:")
        base = corpus()
        filas += subir_corpus(cliente, cabeceras, base, ESPERADO_BASE, "base")

        print("Tortura por familia:")
        tortura_dir = CORPUS / "tortura"
        manifiesto = json.loads(tortura.generar(tortura_dir).read_text(encoding="utf-8"))
        piezas = {ruta: (tortura_dir / ruta).read_bytes() for ruta in manifiesto}
        esperado = {ruta: manifiesto[ruta]["esperado"] for ruta in manifiesto}
        filas += subir_corpus(cliente, cabeceras, piezas, esperado, "tortura")

        if os.environ.get("MONKEY_ENORME") == "1":
            print("PDF de 500 MB:")
            filas += subir_corpus(cliente, cabeceras, {"enorme/pdf_500_mb.pdf": enorme()},
                                  {"pdf_500_mb.pdf": "cualquiera"}, "enorme")

        print("Nombres de fichero hostiles:")
        valido = pdf(1)
        filas += subir_corpus(cliente, cabeceras,
                              {f"nombres/{n}": valido for n in NOMBRES}, {}, "nombres")
    codigo_fuzz, log = fuzz(token)

    graves = [f for f in filas if f["gravedad"] == "grave"]
    medios = [f for f in filas if f["gravedad"] == "medio"]
    fuzz_roto = codigo_fuzz == 2
    informe = SALIDA / f"monkey-{inicio:%Y-%m-%d-%H%M}.md"
    lineas = [
        f"# Monkey test automático — {inicio:%Y-%m-%d %H:%M}", "",
        f"- **Commit**: `{os.environ.get('MONKEY_COMMIT', 'desconocido')}`",
        f"- **App**: {BASE} (PostgreSQL temporal en RAM, red sin salida, datos ficticios)",
        f"- **Subidas**: {len(filas)} · graves {len(graves)} · medios {len(medios)}",
        (f"- **Schemathesis**: código {codigo_fuzz} · chequeos `{CHECKS}` · "
         f"{EJEMPLOS} ejemplos por operación"), "",
    ]
    if graves:
        lineas += ["## Graves", ""]
        lineas += _tabla(graves, ("ruta", "fichero", "bytes", "http", "nota"))
        lineas += [""]
    if medios:
        lineas += ["## Medios (no cumplen lo esperado)", ""]
        lineas += _tabla(medios, ("ruta", "esperado", "http", "nota"))
        lineas += [""]
    for seccion, titulo in (("tortura", "Tortura: resultado por fichero"),
                            ("base", "Corpus base")):
        grupo = [f for f in filas if f["seccion"] == seccion]
        if grupo:
            lineas += [f"## {titulo}", ""]
            lineas += _tabla(grupo, ("ruta", "esperado", "http", "gravedad"))
            lineas += [""]
    lineas += ["## Fuzzing de la API", "",
               f"Código de salida: **{codigo_fuzz}**"
               + (" (error de uso o de arranque: no llegó a fuzzear)" if fuzz_roto else "")
               + ". Log completo en `schemathesis.log`.", "",
               "```", "\n".join(log.strip().splitlines()[-25:]), "```", "",
               "## Resumen", "",
               f"- Graves (5xx o caída): {len(graves)}",
               f"- Medios: {len(medios)}",
               f"- Correctos: {GRAVEDAD['ok']}",
               "",
               "Los graves van al Tablero como tarea; medios y leves, a lista aparte."]
    informe.write_text("\n".join(lineas), encoding="utf-8")
    (SALIDA / f"monkey-{inicio:%Y-%m-%d-%H%M}.json").write_text(json.dumps(
        {"inicio": inicio.isoformat(), "base": BASE, "commit":
         os.environ.get("MONKEY_COMMIT"), "subidas": filas,
         "schemathesis": {"codigo": codigo_fuzz}}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(f"\nInforme: {informe}")
    print(f"Graves {len(graves)} · medios {len(medios)} · correctos {GRAVEDAD['ok']}")
    return 1 if graves or fuzz_roto else 0


if __name__ == "__main__":
    sys.exit(main())
