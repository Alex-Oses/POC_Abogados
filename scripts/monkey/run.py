"""Ejecuta el monkey test automático contra la app del compose de mono.

Se lanza solo dentro del contenedor `monkey` (ver docker-compose.monkey.yml):

- espera a `/health`;
- entra como transcriptor y sube el corpus base y el de tortura a `POST /transform/document`,
  comparando cada respuesta con lo esperado y esperando a que el OCR termine;
- sube un PDF válido con nombres de fichero hostiles, con bytes distintos en cada uno;
- comprueba los permisos de cada rol (sin sesión, transcriptor, revisor, admin);
- pone dos revisores a la vez sobre el mismo documento: abrir la revisión, tomarla y editar
  la misma página;
- recorre la interfaz con Chromium sin pantalla (ui.py): subida, revisión, anonimización con
  una línea de 4.000 caracteres y dos pestañas pulsando la misma entidad;
- fuzzea la API con schemathesis;
- deja informe Markdown + JSON en `/salida`.

Gravedad: 5xx, caída de conexión o error de JavaScript son graves; un resultado distinto del
esperado (acepta/rechaza/permiso) es medio. Devuelve 1 si hay algún grave o el fuzz no arranca.

Ajustes por entorno: MONKEY_EXAMPLES (ejemplos de schemathesis), MONKEY_CHECKS,
MONKEY_ESPERA_OCR (segundos de espera por documento, 600), MONKEY_UI=0 (sin navegador),
MONKEY_ENORME=1 (añade el PDF de 500 MB; el perfil de mono sube MAX_UPLOAD_MB).
"""

import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import httpx
import tortura
import ui
from generar import ESPERADO as ESPERADO_BASE
from generar import corpus, enorme, pdf, pdf_linea_larga

BASE = os.environ.get("MONKEY_BASE", "http://app:8000")
SALIDA = Path(os.environ.get("MONKEY_SALIDA", "/salida"))
EMAIL = os.environ.get("MONKEY_EMAIL", "transcriptor@monkey.local")
DOMINIO = EMAIL.rsplit("@", 1)[-1]
CLAVE = os.environ.get("ADMIN_PASSWORD", "monkey-ficticio")
EJEMPLOS = os.environ.get("MONKEY_EXAMPLES", "5")
CHECKS = os.environ.get("MONKEY_CHECKS", "not_a_server_error")
ESPERA_OCR = int(os.environ.get("MONKEY_ESPERA_OCR", "600"))
CORPUS = Path("/tmp/corpus")
NOMBRES = ["../../etc/passwd.pdf", "../storage/fuera.pdf", "a.pdf\x00.jpg",
           "x" * 250 + ".pdf", "solicitud-ñ-漢字.pdf", "doble.pdf.exe",
           "con espacio y (parentesis).pdf"]

FILAS: list[dict] = []


def clasificar(esperado: str, codigo: int | None) -> str:
    """5xx o sin respuesta es grave; no cumplir lo esperado es medio."""
    if codigo is None or codigo >= 500:
        return "grave"
    if esperado == "cualquiera":
        return "ok"
    if esperado == "acepta" and 200 <= codigo < 300:
        return "ok"
    if esperado == "rechaza" and 400 <= codigo < 500:
        return "ok"
    return "medio"


def anotar(seccion: str, nombre: str, esperado: str, codigo: int | None,
           nota: str = "", extra: dict | None = None) -> dict:
    fila = {"seccion": seccion, "ruta": nombre, "fichero": Path(nombre).name,
            "esperado": esperado, "http": codigo, "gravedad": clasificar(esperado, codigo),
            "nota": nota[:300], **(extra or {})}
    FILAS.append(fila)
    print(f"  {seccion:<9} {Path(nombre).name[:52]:<52} {codigo or 'ERROR':>5} {fila['gravedad']}")
    return fila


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


def entrar_como(cliente: httpx.Client, email: str) -> dict:
    for _ in range(40):  # la app siembra las cuentas al arrancar; puede tardar
        r = cliente.post(f"{BASE}/api/v1/user/login", json={"email": email, "password": CLAVE})
        if r.status_code == 200:
            return {"Authorization": f"Bearer {r.json()['access_token']}"}
        time.sleep(2)
    raise SystemExit(f"No se pudo entrar como {email}: {r.status_code} {r.text[:200]}")


def esperar_ocr(cliente: httpx.Client, cabeceras: dict, doc_id: str) -> str:
    """Un 202 solo dice que el documento se encoló: se espera al estado final."""
    fin = time.time() + ESPERA_OCR
    estado = "desconocido"
    while time.time() < fin:
        try:
            r = cliente.get(f"{BASE}/api/v1/documents/{doc_id}", headers=cabeceras, timeout=30)
            if r.status_code == 200:
                estado = r.json().get("estado", estado)
                if estado not in ("pendiente", "ocr_procesando"):
                    return estado
        except httpx.HTTPError:
            pass
        time.sleep(2)
    return f"sin terminar ({estado})"


def subir(cliente: httpx.Client, cabeceras: dict, nombre: str, datos: bytes,
          esperado: str = "cualquiera") -> tuple[dict, str | None]:
    """Sube un fichero con OCR en doble lectura (el modo por defecto de la app)."""
    nota, doc_id = "", None
    try:
        r = cliente.post(f"{BASE}/api/v1/transform/document", headers=cabeceras,
                         files={"file": (nombre, datos, "application/octet-stream")},
                         data={"modo": "doble"}, timeout=180)
        codigo, nota = r.status_code, r.text[:160]
        if codigo == 202:
            doc_id = r.json().get("id")
    except httpx.HTTPError as e:  # red, timeout o conexión cortada: también es hallazgo
        codigo, nota = None, f"{type(e).__name__}: {e}"
    fila = anotar("subidas", nombre, esperado, codigo, nota,
                  {"bytes": len(datos), "doc_id": doc_id})
    return fila, doc_id


def subir_corpus(cliente: httpx.Client, cabeceras: dict, partes: dict[str, bytes],
                 esperado: dict[str, str], seccion: str) -> None:
    """`esperado` va por ruta completa (el manifiesto de tortura usa `familia/fichero`)."""
    for ruta, datos in partes.items():
        fila, doc_id = subir(cliente, cabeceras, Path(ruta).name, datos,
                             esperado.get(ruta, esperado.get(Path(ruta).name, "cualquiera")))
        fila["seccion"], fila["ruta"] = seccion, ruta
        if doc_id:
            estado = esperar_ocr(cliente, cabeceras, doc_id)
            fila["ocr"] = estado
            if estado.startswith("sin terminar"):
                anotar(seccion, ruta, "acepta", None, estado).update(
                    {"gravedad": "medio", "http": "-", "ocr": estado})


def preparar_documento_interfaz(cliente: httpx.Client, cabeceras: dict, nombre: str,
                                datos: bytes) -> str | None:
    """Sube, espera al OCR y anonimiza el documento que luego se recorre en el navegador."""
    fila, doc_id = subir(cliente, cabeceras, nombre, datos, "acepta")
    fila["seccion"], fila["ruta"] = "ui", f"interfaz/{nombre}"
    if not doc_id:
        return None
    if not esperar_ocr(cliente, cabeceras, doc_id).startswith("ocr_completado"):
        anotar("ui", f"interfaz/{nombre}", "acepta", None,
               "no llegó a OCR completado").update({"gravedad": "medio", "http": "-"})
        return None
    r = cliente.post(f"{BASE}/api/v1/documents/{doc_id}/anonymize", headers=cabeceras,
                     json={"modo": "censurar"}, timeout=180)
    if r.status_code >= 300:
        anotar("ui", f"interfaz/{nombre} (anonimizar)", "acepta", r.status_code, r.text[:160])
        return None
    return doc_id


def preparar_anotacion_larga(cliente: httpx.Client, doc_id: str) -> None:
    """Marca a mano toda la línea sin espacios: la interfaz debe poder pintarla y pulsarla."""
    try:
        cabeceras = entrar_como(cliente, f"trabajador1@{DOMINIO}")
        paginas = cliente.get(f"{BASE}/api/v1/documents/{doc_id}/pages", headers=cabeceras).json()
        bloque = (paginas["items"][0].get("bloques") or [{}])[0]
        cats = cliente.get(f"{BASE}/api/v1/categories?activa=true", headers=cabeceras).json()
        largo = len(bloque.get("texto") or "")
        if not bloque.get("id") or not cats.get("items") or not largo:
            anotar("ui", "anotación manual de la línea larga", "cualquiera", None,
                   "sin bloque o sin categorías").update({"gravedad": "medio", "http": "-"})
            return
        r = cliente.post(f"{BASE}/api/v1/documents/{doc_id}/annotations", headers=cabeceras,
                         json={"bloque_id": bloque["id"], "categoria_id": cats["items"][0]["id"],
                               "inicio_offset": 0, "fin_offset": min(4000, largo),
                               "accion_aplicada": "censurar"})
        anotar("ui", "anotación manual de 4.000 caracteres", "acepta", r.status_code, r.text[:160])
    except (httpx.HTTPError, KeyError, IndexError, TypeError) as e:
        anotar("ui", "anotación manual de la línea larga", "cualquiera", None, str(e)).update(
            {"gravedad": "medio", "http": "-"})


def comprobar_roles(doc_id: str | None) -> None:
    """Cada rol solo puede lo suyo: 403 con mensaje, nunca 500 ni acceso de más."""
    if not doc_id:
        return
    casos = [
        ("sin_sesion", None, "GET", "/reviews", None, "rechaza"),
        ("transcriptor", "transcriptor", "GET", "/reviews", None, "rechaza"),
        ("transcriptor", "transcriptor", "POST", f"/documents/{doc_id}/reviews", None, "rechaza"),
        ("transcriptor", "transcriptor", "GET", f"/documents/{doc_id}/annotations", None, "rechaza"),
        ("revisor", "revisor", "GET", "/reviews", None, "acepta"),
        ("revisor", "revisor", "GET", "/admin/users", None, "rechaza"),
        ("admin", "admin", "GET", "/admin/users", None, "acepta"),
        ("admin", "admin", "GET", "/reviews", None, "acepta"),
    ]
    with httpx.Client(timeout=60) as cliente:
        for usuario, cuenta, metodo, ruta, cuerpo, esperado in casos:
            cabeceras = {} if cuenta is None else entrar_como(cliente, f"{cuenta}@{DOMINIO}")
            try:
                codigo = cliente.request(metodo, BASE + "/api/v1" + ruta, headers=cabeceras,
                                         json=cuerpo, timeout=60).status_code
            except httpx.HTTPError:
                codigo = None
            anotar("roles", f"{usuario} {metodo} {ruta}", esperado, codigo)


def a_la_vez(llamadas: list):
    """Lanza las llamadas en hilos distintos para que choquen de verdad."""
    salida: list = [None] * len(llamadas)

    def corre(i, f):
        try:
            salida[i] = f()
        except httpx.HTTPError as e:
            salida[i] = e

    hilos = [threading.Thread(target=corre, args=(i, f)) for i, f in enumerate(llamadas)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    return salida


def _codigos(respuestas) -> list[int | None]:
    return [None if isinstance(r, Exception) else r.status_code for r in respuestas]


def comprobar_carreras(cliente: httpx.Client, cabeceras: dict) -> None:
    """Dos revisores a la vez sobre el mismo documento.

    Un 5xx es grave. Que los dos ganen (dos revisiones abiertas, dos asignatarios) también:
    la base de datos quedaría en un estado que la app no sabe pintar.
    """
    fila, doc_id = subir(cliente, cabeceras, "dos_revisores.pdf", pdf(3), "acepta")
    fila["seccion"], fila["ruta"] = "carreras", "carreras/dos_revisores.pdf"
    if not doc_id or not esperar_ocr(cliente, cabeceras, doc_id).startswith("ocr_completado"):
        anotar("carreras", "preparar el documento", "acepta", None,
               "no llegó a OCR completado").update({"gravedad": "medio", "http": "-"})
        return
    with httpx.Client(timeout=60) as revisores:
        cab1 = entrar_como(revisores, f"trabajador1@{DOMINIO}")
        cab2 = entrar_como(revisores, f"trabajador2@{DOMINIO}")
        # 1) Las dos editan y validan la misma página mientras el documento se puede editar.
        pagina = f"{BASE}/api/v1/documents/{doc_id}/pages/1"
        p1, p2 = a_la_vez([
            lambda: revisores.patch(pagina, headers=cab1,
                                    json={"texto": "edición de la persona 1", "validada": True}),
            lambda: revisores.patch(pagina, headers=cab2,
                                    json={"texto": "edición de la persona 2", "validada": True})])
        codigos = _codigos([p1, p2])
        anotar("carreras", "dos editan y validan la misma página", "acepta",
               codigos[0] or codigos[1], f"códigos {codigos}")
        FILAS[-1]["gravedad"] = "grave" if None in codigos or any(
            c and c >= 500 for c in codigos) else "ok"

        # 2) Anonimizado: a partir de aquí la revisión se abre, se toma y se decide.
        r = cliente.post(f"{BASE}/api/v1/documents/{doc_id}/anonymize", headers=cabeceras,
                         json={"modo": "censurar"}, timeout=180)
        if r.status_code >= 300:
            anotar("carreras", "anonimizar para las carreras", "acepta", r.status_code,
                   r.text[:160])
            return

        abrir = f"{BASE}/api/v1/documents/{doc_id}/reviews"
        r1, r2 = a_la_vez([lambda: revisores.post(abrir, headers=cab1),
                           lambda: revisores.post(abrir, headers=cab2)])
        codigos = _codigos([r1, r2])
        dobles = codigos.count(201)
        anotar("carreras", "dos abren la revisión a la vez", "acepta", 201 if dobles == 1 else None,
               f"códigos {codigos}" + (" · dos revisiones abiertas para el mismo documento"
                                       if dobles > 1 else ""))
        FILAS[-1]["gravedad"] = "grave" if dobles > 1 or None in codigos else (
            "ok" if dobles == 1 else "medio")

        rev = next((r.json().get("id") for r in (r1, r2)
                    if not isinstance(r, Exception) and r.status_code == 201), None)
        if not rev:
            anotar("carreras", "dos toman la revisión a la vez", "acepta", None,
                   "no se pudo abrir la revisión").update({"gravedad": "medio", "http": "-"})
            return
        tomar = f"{BASE}/api/v1/reviews/{rev}/claim"
        t1, t2 = a_la_vez([lambda: revisores.post(tomar, headers=cab1),
                           lambda: revisores.post(tomar, headers=cab2)])
        codigos = _codigos([t1, t2])
        ganan = codigos.count(200)
        anotar("carreras", "dos toman la revisión a la vez", "acepta", 200 if ganan == 1 else None,
               f"códigos {codigos}" + (" · los dos se quedan la revisión" if ganan > 1 else ""))
        FILAS[-1]["gravedad"] = "grave" if ganan > 1 or None in codigos else (
            "ok" if ganan == 1 else "medio")


def fuzz(token: str) -> tuple[int, str]:
    """schemathesis 3.x: `--header` espera «Nombre: valor» y el tope es `--hypothesis-max-examples`."""
    cmd = ["schemathesis", "run", f"{BASE}/openapi.json",
           "--header", f"Authorization: Bearer {token}",
           "--checks", CHECKS, "--hypothesis-max-examples", EJEMPLOS]
    print("schemathesis:", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=7200, check=False)
    salida = (r.stdout or "") + (r.stderr or "")
    (SALIDA / "schemathesis.log").write_text(salida, encoding="utf-8")
    return r.returncode, salida


def _tabla(filas: list[dict], columnas: tuple[str, ...]) -> list[str]:
    lineas = ["| " + " | ".join(columnas) + " |", "|" + "---|" * len(columnas)]
    for f in filas:
        celdas = [f"[ver]({f['captura']})" if c == "captura" and f.get("captura")
                  else str(f.get(c, "")).replace("|", "\\|") for c in columnas]
        lineas.append("| " + " | ".join(celdas) + " |")
    return lineas


def main() -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)
    inicio = datetime.now()
    fichero_ui = Path("/tmp/monkey-ui.pdf")
    fichero_ui.write_bytes(pdf(1))
    nombre_largo = "linea_de_4000_caracteres.pdf"

    with httpx.Client(timeout=60) as cliente:
        esperar(cliente)
        cabeceras = entrar_como(cliente, EMAIL)
        token = cabeceras["Authorization"].removeprefix("Bearer ")

        print("Corpus base:")
        subir_corpus(cliente, cabeceras, corpus(), ESPERADO_BASE, "base")

        print("Tortura por familia:")
        tortura_dir = CORPUS / "tortura"
        manifiesto = json.loads(tortura.generar(tortura_dir).read_text(encoding="utf-8"))
        piezas = {ruta: (tortura_dir / ruta).read_bytes() for ruta in manifiesto}
        esperado = {ruta: manifiesto[ruta]["esperado"] for ruta in manifiesto}
        subir_corpus(cliente, cabeceras, piezas, esperado, "tortura")

        if os.environ.get("MONKEY_ENORME") == "1":
            print("PDF de 500 MB:")
            subir_corpus(cliente, cabeceras, {"enorme/pdf_500_mb.pdf": enorme()},
                         {"pdf_500_mb.pdf": "cualquiera"}, "enorme")

        print("Nombres de fichero hostiles:")
        # Bytes distintos por fichero: con los mismos, la app responde 409 duplicado y el
        # nombre nunca se evalúa.
        for i, nombre in enumerate(NOMBRES):
            fila, _ = subir(cliente, cabeceras, nombre, pdf(1 + i))
            fila["seccion"] = "nombres"

        print("Preparando el documento de la interfaz:")
        doc_largo = preparar_documento_interfaz(cliente, cabeceras, nombre_largo,
                                                pdf_linea_larga())
        if doc_largo:
            preparar_anotacion_larga(cliente, doc_largo)
        print("Permisos por rol:")
        comprobar_roles(doc_largo)
        print("Dos revisores a la vez:")
        comprobar_carreras(cliente, cabeceras)

    print("Interfaz (Chromium sin pantalla):")
    FILAS.extend(ui.corre(fichero_ui, nombre_largo))
    codigo_fuzz, log = fuzz(token)

    graves = [f for f in FILAS if f["gravedad"] == "grave"]
    medios = [f for f in FILAS if f["gravedad"] == "medio"]
    ok = [f for f in FILAS if f["gravedad"] == "ok"]
    fuzz_roto = codigo_fuzz == 2
    informe = SALIDA / f"monkey-{inicio:%Y-%m-%d-%H%M}.md"
    lineas = [
        f"# Monkey test automático — {inicio:%Y-%m-%d %H:%M}", "",
        f"- **Commit**: `{os.environ.get('MONKEY_COMMIT', 'desconocido')}`",
        f"- **App**: {BASE} (PostgreSQL temporal en RAM, red sin salida, datos ficticios)",
        f"- **Subidas**: {len([f for f in FILAS if f['seccion'] in ('base', 'tortura', 'enorme', 'nombres')])}"
        f" · graves {len(graves)} · medios {len(medios)} · correctos {len(ok)}",
        f"- **Sin esperar al OCR**: {ESPERA_OCR} s por documento · "
        f"**Interfaz**: {'sí' if os.environ.get('MONKEY_UI') != '0' else 'no'} (Chromium sin pantalla)",
        (f"- **Schemathesis**: código {codigo_fuzz} · chequeos `{CHECKS}` · "
         f"{EJEMPLOS} ejemplos por operación"), "",
    ]
    if graves:
        lineas += ["## Graves", ""]
        lineas += _tabla(graves, ("seccion", "ruta", "esperado", "http", "nota", "captura"))
        lineas += [""]
    if medios:
        lineas += ["## Medios (no cumplen lo esperado)", ""]
        lineas += _tabla(medios, ("seccion", "ruta", "esperado", "http", "nota", "captura"))
        lineas += ["", "Las capturas y las trazas viven junto a este informe y se borran con él.", ""]
    for seccion, titulo, columnas in (
            ("tortura", "Tortura: resultado por fichero", ("ruta", "esperado", "http", "gravedad", "ocr")),
            ("base", "Corpus base", ("ruta", "esperado", "http", "gravedad", "ocr")),
            ("nombres", "Nombres de fichero hostiles", ("fichero", "http", "gravedad")),
            ("roles", "Permisos por rol", ("ruta", "esperado", "http", "gravedad", "nota")),
            ("carreras", "Dos usuarios a la vez", ("ruta", "http", "gravedad", "nota")),
            ("ui", "Interfaz (Chromium sin pantalla)", ("ruta", "gravedad", "nota", "captura"))):
        grupo = [f for f in FILAS if f["seccion"] == seccion]
        if grupo:
            lineas += [f"## {titulo}", ""]
            lineas += _tabla(grupo, columnas)
            lineas += [""]
    lineas += ["## Fuzzing de la API", "",
               f"Código de salida: **{codigo_fuzz}**"
               + (" (error de uso o de arranque: no llegó a fuzzear)" if fuzz_roto else "")
               + ". Log completo en `schemathesis.log`.", "",
               "```", "\n".join(log.strip().splitlines()[-25:]), "```", "",
               "## Resumen", "",
               f"- Graves (5xx, caída o JavaScript roto): {len(graves)}",
               f"- Medios: {len(medios)}",
               f"- Correctos: {len(ok)}",
               "",
               "Los graves van al Tablero como tarea; medios y leves, a lista aparte."]
    informe.write_text("\n".join(lineas), encoding="utf-8")
    (SALIDA / f"monkey-{inicio:%Y-%m-%d-%H%M}.json").write_text(json.dumps(
        {"inicio": inicio.isoformat(), "base": BASE, "commit":
         os.environ.get("MONKEY_COMMIT"), "filas": FILAS,
         "schemathesis": {"codigo": codigo_fuzz}}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    print(f"\nInforme: {informe}")
    print(f"Graves {len(graves)} · medios {len(medios)} · correctos {len(ok)}")
    return 1 if graves or fuzz_roto else 0


def _check() -> None:
    """Autocomprobación sin app: la clasificación de gravedad es lo único que decide el informe."""
    assert clasificar("rechaza", 415) == "ok"
    assert clasificar("rechaza", 202) == "medio"
    assert clasificar("acepta", 202) == "ok"
    assert clasificar("acepta", 201) == "ok"
    assert clasificar("cualquiera", 415) == "ok"
    assert clasificar("cualquiera", 500) == "grave"
    assert clasificar("acepta", None) == "grave"
    print("ok: clasificación y helpers del runner")


if __name__ == "__main__":
    if "--check" in sys.argv:
        _check()
    else:
        sys.exit(main())
