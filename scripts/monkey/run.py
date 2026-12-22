"""Ejecuta el monkey test automático contra la app del compose de mono.

Se lanza solo dentro del contenedor `monkey` (ver docker-compose.monkey.yml):

- espera a `/health`;
- entra como transcriptor y sube el corpus base y el de tortura a `POST /transform/document`,
  comparando cada respuesta con lo esperado y esperando a que el OCR termine;
- sube un PDF válido con nombres de fichero hostiles, con bytes distintos en cada uno;
- comprueba los permisos de cada rol (sin sesión, transcriptor, revisor, admin);
- pone a dos personas a la vez sobre lo mismo: subir el mismo fichero, cancelar y reintentar
  el OCR, editar, releer y exportar la misma página, anonimizar, abrir/tomar/asignar/cerrar y
  reabrir la misma revisión, decidir y borrar la misma anotación, cambiar la misma
  configuración, cerrar la misma sesión, dos preguntas a la IA y dos justicias gratuitas;
- recorre la interfaz con Chromium sin pantalla (ui.py): subida, revisión, anonimización con
  una línea de 4.000 caracteres y dos pestañas pulsando la misma entidad;
- fuzzea la API con schemathesis;
- deja informe Markdown + JSON en `/salida`.

Gravedad: 5xx, caída de conexión o error de JavaScript son graves; un resultado distinto del
esperado (acepta/rechaza/permiso) es medio, salvo las carreras que dejan la base en un estado
imposible (dos revisiones abiertas, dos cierres o dos versiones), que también son graves.
Devuelve 1 si hay algún grave o el fuzz no arranca.

Ajustes por entorno: MONKEY_EXAMPLES (ejemplos de schemathesis), MONKEY_CHECKS,
MONKEY_ESPERA_OCR (segundos sin avance antes de dar un documento por atascado, 600),
MONKEY_ESPERA_IA (segundos
por pregunta a la IA, 960: el servidor permite hasta 3 rondas de 300 s), MONKEY_UI=0 (sin
navegador), MONKEY_ENORME=1 (añade el PDF de 500 MB; el perfil de mono sube MAX_UPLOAD_MB),
MONKEY_EXCLUIR (nombres o trozos de ruta separados por comas que no se suben; p. ej.
`pdf_100_paginas.pdf` o `tabla_1000_filas.pdf`), MONKEY_CALIDAD_OCR=1 (mide la similitud
de la transcripción con el texto esperado: solo con OCR real), MONKEY_CALIDAD_MIN (umbral
de similitud, 0.6), MONKEY_ANONIMIZACION=1 (fase de anonimización con las 24 categorías,
los 6 modos y la vía manual; solo con OCR real), MONKEY_SOLO_ANONIMIZACION=1 (con OCR real,
solo la fase de anonimización: sin corpus base/tortura, interfaz ni fuzzing) y
MONKEY_IA=1 (solo la fase de IA con Spark AI real: sin corpus, anonimización, interfaz ni
fuzzing; ver `ia.py`).
"""

import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import httpx
import anonimizacion
import ia
import informe
import tortura
import transcripcion
import ui
from generar import ESPERADO as ESPERADO_BASE
from generar import corpus, enorme, pdf, pdf_linea_larga, pdf_marca, textos_corpus

BASE = os.environ.get("MONKEY_BASE", "http://app:8000")
SALIDA = Path(os.environ.get("MONKEY_SALIDA", "/salida"))
EMAIL = os.environ.get("MONKEY_EMAIL", "transcriptor@monkey.local")
DOMINIO = EMAIL.rsplit("@", 1)[-1]
CLAVE = os.environ.get("ADMIN_PASSWORD", "monkey-ficticio")
EJEMPLOS = os.environ.get("MONKEY_EXAMPLES", "5")
CHECKS = os.environ.get("MONKEY_CHECKS", "not_a_server_error")
ESPERA_OCR = int(os.environ.get("MONKEY_ESPERA_OCR", "600"))
EXCLUIR = [x.strip() for x in os.environ.get("MONKEY_EXCLUIR", "").split(",") if x.strip()]
CALIDAD_OCR = os.environ.get("MONKEY_CALIDAD_OCR") == "1"  # solo tiene sentido con OCR real
CALIDAD_MIN = float(os.environ.get("MONKEY_CALIDAD_MIN", "0.6"))
SOLO_ANONIMIZACION = os.environ.get("MONKEY_SOLO_ANONIMIZACION") == "1"
SOLO_IA = os.environ.get("MONKEY_IA") == "1"
# La fase de anonimización solo se ejecuta con OCR real (en mocks el texto sale de la capa).
ANONIMIZACION = (os.environ.get("MONKEY_ANONIMIZACION") == "1"
                 or SOLO_ANONIMIZACION) and CALIDAD_OCR
# El cliente no puede cortar antes que el servidor: MAX_RONDAS (3) × LLM_TIMEOUT_SEG (300 s).
ESPERA_IA = int(os.environ.get("MONKEY_ESPERA_IA", "960"))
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
           nota: str = "", extra: dict | None = None, gravedad: str | None = None) -> dict:
    fila = {"seccion": seccion, "ruta": nombre, "fichero": Path(nombre).name,
            "esperado": esperado, "http": codigo,
            "gravedad": gravedad or clasificar(esperado, codigo),
            "nota": nota[:300], **(extra or {})}
    FILAS.append(fila)
    print(f"  {seccion:<9} {Path(nombre).name[:52]:<52} {codigo or 'ERROR':>5} {fila['gravedad']}")
    return fila


URL = f"{BASE}/api/v1"
CABECERAS: dict[str, dict] = {}


def cabeceras_de(cliente: httpx.Client, cuenta: str) -> dict:
    """Un token por cuenta: cada login cuesta un bcrypt y el tope por IP es de 10."""
    if cuenta not in CABECERAS:
        CABECERAS[cuenta] = entrar_como(cliente, f"{cuenta}@{DOMINIO}")
    return CABECERAS[cuenta]


def salud(cliente: httpx.Client) -> bool:
    """Para los PDFs de riesgo: ¿sigue viva la app después del documento?"""
    try:
        return cliente.get(f"{BASE}/health", timeout=30).status_code == 200
    except httpx.HTTPError:
        return False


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


def esperar_ocrs(cliente: httpx.Client, cabeceras: dict,
                 doc_ids: list[str], segundos: int | None = None) -> dict[str, dict]:
    """Espera a que terminen todos los documentos encolados a la vez.

    `segundos` es el máximo sin que ningún documento cambie de estado (un atasco de la
    cola), no el tope de cada documento: con la cola llena, el último puede esperar horas.
    Devuelve {id: {"estado": ..., "fin": monotonic}}.
    """
    limite = segundos or ESPERA_OCR
    pendientes = {d: ("desconocido", -1) for d in doc_ids if d}
    finales: dict[str, dict] = {}
    ultimo_cambio = time.monotonic()
    intervalo = 2 if len(pendientes) <= 10 else 5
    while pendientes and time.monotonic() - ultimo_cambio < limite:
        for doc_id in list(pendientes):
            try:
                r = cliente.get(f"{BASE}/api/v1/documents/{doc_id}", headers=cabeceras, timeout=30)
                if r.status_code == 200:
                    estado = r.json().get("estado", pendientes[doc_id][0])
                    paginas = pendientes[doc_id][1]
                    if estado == "ocr_procesando":
                        # Un PDF largo sigue en `ocr_procesando` mientras avanza: cuenta como avance.
                        p = cliente.get(f"{BASE}/api/v1/documents/{doc_id}/progress",
                                        headers=cabeceras, timeout=30)
                        if p.status_code == 200:
                            paginas = p.json().get("pages_done", paginas)
                    firma = (estado, paginas)
                    if firma != pendientes[doc_id]:
                        pendientes[doc_id] = firma
                        ultimo_cambio = time.monotonic()
                    if estado not in ("pendiente", "ocr_procesando"):
                        finales[doc_id] = {"estado": estado, "fin": time.monotonic()}
                        del pendientes[doc_id]
            except httpx.HTTPError:
                pass
        if pendientes:
            time.sleep(intervalo)
    fin = time.monotonic()
    for doc_id, (estado, _) in pendientes.items():
        # `pendiente` también puede ser un OCR que falló: el error vive en el progreso.
        try:
            r = cliente.get(f"{BASE}/api/v1/documents/{doc_id}/progress",
                            headers=cabeceras, timeout=30)
            error = r.json().get("error") if r.status_code == 200 else None
        except httpx.HTTPError:
            error = None
        finales[doc_id] = {
            "estado": f"ocr fallido ({error})" if error else f"sin terminar ({estado})",
            "fin": fin,
        }
    return finales


def esperar_ocr(cliente: httpx.Client, cabeceras: dict, doc_id: str,
                segundos: int | None = None) -> str:
    """Un 202 solo dice que el documento se encoló: se espera al estado final."""
    return esperar_ocrs(cliente, cabeceras, [doc_id], segundos)[doc_id]["estado"]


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


def _excluida(ruta: str) -> bool:
    return any(x in ruta for x in EXCLUIR)


def comprobar_calidad(cliente: httpx.Client, cabeceras: dict, ruta: str, doc_id: str,
                      esperado: str = "") -> dict:
    """Lee las páginas una vez: compara con el texto esperado (si hay) y devuelve el detalle."""
    if not esperado:
        return transcripcion.detalle_documento(cliente, URL, cabeceras, doc_id)
    valor, nota, det = transcripcion.medir(cliente, URL, cabeceras, doc_id, esperado,
                                           CALIDAD_MIN)
    det = {**det, "nota_calidad": nota}
    gravedad = "ok" if valor is not None and valor >= CALIDAD_MIN else "medio"
    anotar("calidad", ruta, "acepta", 200 if valor is not None else None, nota,
           {"calidad": valor, **det}, gravedad=gravedad)
    return det


def subir_corpus(cliente: httpx.Client, cabeceras: dict, partes: dict[str, bytes],
                 esperado: dict[str, str], seccion: str,
                 textos: dict[str, str] | None = None,
                 riesgos: dict[str, str] | None = None) -> None:
    """Sube todo el corpus a la cola y después espera al OCR de todos a la vez."""
    subidos: list[tuple[str, dict, str | None, float]] = []
    for ruta, datos in partes.items():
        if _excluida(ruta):
            continue
        inicio = time.monotonic()
        fila, doc_id = subir(cliente, cabeceras, Path(ruta).name, datos,
                             esperado.get(ruta, esperado.get(Path(ruta).name, "cualquiera")))
        fila["seccion"], fila["ruta"] = seccion, ruta
        if (riesgos or {}).get(ruta):
            fila["riesgo"] = riesgos[ruta]
        subidos.append((ruta, fila, doc_id, inicio))
    finales = esperar_ocrs(cliente, cabeceras, [d for _, _, d, _ in subidos if d])
    for ruta, fila, doc_id, inicio in subidos:
        if not doc_id:
            continue
        res = finales[doc_id]
        estado = res["estado"]
        fila["ocr"] = estado
        fila["tiempo_total_s"] = round(res["fin"] - inicio, 1)
        if CALIDAD_OCR and estado.startswith("ocr_completado"):
            det = comprobar_calidad(cliente, cabeceras, ruta, doc_id,
                                    (textos or {}).get(ruta, ""))
            fila.update({k: v for k, v in det.items() if k != "error"})
            if det.get("error"):
                fila["error"] = det["error"]
        if ruta.startswith(("activo/", "polyglot/", "estructura/")):
            fila["app_viva"] = salud(cliente)
        if estado.startswith(("sin terminar", "ocr fallido")):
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


def _bloque_y_categoria(cliente: httpx.Client, cabeceras: dict,
                        doc_id: str) -> tuple[str | None, str | None, int]:
    """Id del primer bloque y de una categoría activa: lo mínimo para crear una anotación."""
    try:
        paginas = cliente.get(f"{URL}/documents/{doc_id}/pages", headers=cabeceras).json()
        cats = cliente.get(f"{URL}/categories?activa=true", headers=cabeceras).json()
    except (httpx.HTTPError, ValueError):
        return None, None, 0
    bloques = [b for p in paginas.get("items", [])
               for b in (p.get("bloques") or []) if b.get("id")]
    if not bloques or not cats.get("items"):
        return None, None, 0
    return bloques[0]["id"], cats["items"][0]["id"], len(bloques[0].get("texto") or "")


def _nueva_anotacion(cliente: httpx.Client, cabeceras: dict, doc_id: str,
                     largo: int | None = None):
    """Crea una anotación manual; `largo` recorta el tramo (4.000 para la prueba de interfaz)."""
    bloque, categoria, texto = _bloque_y_categoria(cliente, cabeceras, doc_id)
    if not bloque or not texto:
        return None
    return cliente.post(f"{URL}/documents/{doc_id}/annotations", headers=cabeceras,
                        json={"bloque_id": bloque, "categoria_id": categoria,
                              "inicio_offset": 0, "fin_offset": min(largo or texto, texto),
                              "accion_aplicada": "censurar"})


def preparar_anotacion_larga(cliente: httpx.Client, doc_id: str) -> None:
    """Marca a mano toda la línea sin espacios: la interfaz debe poder pintarla y pulsarla.

    Primero hay que abrir y tomar la revisión: una anotación manual exige revisión `en_proceso`
    (A-11)."""
    revisor = cabeceras_de(cliente, "revisor")
    abierta = cliente.post(f"{URL}/documents/{doc_id}/reviews", headers=revisor)
    if abierta.status_code < 300:
        cliente.post(f"{URL}/reviews/{abierta.json().get('id')}/claim", headers=revisor)
    try:
        r = _nueva_anotacion(cliente, revisor, doc_id, 4000)
    except httpx.HTTPError as e:
        r = None
        nota = f"{type(e).__name__}: {e}"
    else:
        nota = r.text[:160] if r else "sin bloque o sin categorías"
    anotar("ui", "anotación manual de 4.000 caracteres",
           "acepta" if r else "cualquiera", getattr(r, "status_code", None), nota,
           gravedad=None if r and r.status_code < 300 else "medio")


def comprobar_roles(cliente: httpx.Client, doc_id: str | None) -> None:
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
    for usuario, cuenta, metodo, ruta, cuerpo, esperado in casos:
        try:
            if cuenta is None:
                # Cliente limpio: en el compartido, el jar guarda la cookie `icat_token` del login.
                with httpx.Client(timeout=60) as anonimo:
                    codigo = anonimo.request(metodo, URL + ruta, json=cuerpo).status_code
            else:
                codigo = cliente.request(metodo, URL + ruta, headers=cabeceras_de(cliente, cuenta),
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
    # None cubre las dos formas de no tener respuesta: excepción y llamada que no llegó a salir.
    return [getattr(r, "status_code", None) for r in respuestas]


def _carrera(nombre: str, llamadas: list, bien=None, nota_ok: str = "", nota_mal: str = "",
             peor: str = "medio") -> list:
    """Lanza las llamadas a la vez y deja una fila.

    5xx o conexión cortada es siempre grave. Si no, manda `bien(codigos, respuestas)`; fallar
    esa comprobación deja la fila en `peor` (grave solo si la base queda en un estado imposible).
    """
    respuestas = a_la_vez(llamadas)
    codigos = _codigos(respuestas)
    detalle = f"códigos {codigos}"
    # La excepción se guarda entera: sin ella, «[None, 202]» no dice si fue un timeout o un corte.
    fallo = next((f"{type(r).__name__}: {r}"[:160] for r in respuestas
                  if isinstance(r, Exception)), "")
    if fallo or any(c and c >= 500 for c in codigos):
        gravedad, nota = "grave", f"{detalle} · 5xx o conexión cortada" + (f" · {fallo}" if fallo else "")
    elif None in codigos:
        # El helper no pudo montar la llamada (sin bloque, sin categoría, timeout interno):
        # no es un 5xx de la app, pero la carrera se quedó sin probar.
        gravedad, nota = "medio", f"{detalle} · una llamada no llegó a salir"
    elif bien and not bien(codigos, respuestas):
        gravedad, nota = peor, f"{detalle} · {nota_mal}"
    else:
        gravedad, nota = "ok", detalle + (f" · {nota_ok}" if nota_ok else "")
    anotar("carreras", nombre, "cualquiera", codigos[0], nota, gravedad=gravedad)
    return respuestas


def _detalle_doc(cliente: httpx.Client, cabeceras: dict, doc_id: str) -> dict:
    r = cliente.get(f"{URL}/documents/{doc_id}", headers=cabeceras)
    return r.json() if r.status_code == 200 else {}


def _revisiones(cliente: httpx.Client, cabeceras: dict) -> list[dict]:
    r = cliente.get(f"{URL}/reviews?limit=100", headers=cabeceras)
    return r.json().get("items", []) if r.status_code == 200 else []


def _revision_de(cliente: httpx.Client, cabeceras: dict, doc_id: str) -> dict:
    """La revisión más reciente de ese documento (la lista viene de la más antigua)."""
    return next((r for r in reversed(_revisiones(cliente, cabeceras))
                 if str(r.get("documento_id")) == doc_id), {})


def _versiones(cliente: httpx.Client, cabeceras: dict, doc_id: str) -> int:
    r = cliente.get(f"{URL}/documents/{doc_id}/versions", headers=cabeceras)
    return len(r.json().get("items", [])) if r.status_code == 200 else -1


def _anotaciones(cliente: httpx.Client, cabeceras: dict, doc_id: str) -> list[dict]:
    r = cliente.get(f"{URL}/documents/{doc_id}/annotations", headers=cabeceras)
    return r.json().get("items", []) if r.status_code == 200 else []


def _id_usuario(cliente: httpx.Client, cabeceras: dict) -> str | None:
    r = cliente.get(f"{URL}/user/me", headers=cabeceras)
    return r.json().get("id") if r.status_code == 200 else None


def _mismos_pdf(respuestas) -> bool:
    """Las dos exportaciones devuelven un PDF entero y byte a byte igual."""
    cuerpos = [r.content for r in respuestas
               if not isinstance(r, Exception) and r.status_code == 200]
    return (len(cuerpos) == 2 and all(c.startswith(b"%PDF") for c in cuerpos)
            and hashlib.sha256(cuerpos[0]).digest() == hashlib.sha256(cuerpos[1]).digest())


def _documento(cliente: httpx.Client, cabeceras: dict, nombre: str, datos: bytes) -> str | None:
    """Sube un documento del test de carreras y espera al OCR; deja la fila de la subida."""
    fila, doc = subir(cliente, cabeceras, nombre, datos, "acepta")
    fila["seccion"], fila["ruta"] = "carreras", f"carreras/{nombre}"
    if not doc:
        return None
    estado = esperar_ocr(cliente, cabeceras, doc)
    fila["ocr"] = estado
    if estado.startswith("ocr_completado"):
        return doc
    anotar("carreras", f"carreras/{nombre}", "acepta", None,
           f"no llegó a OCR completado: {estado}", gravedad="medio").update({"http": "-"})
    return None


def carreras_subidas(cliente: httpx.Client, cabeceras: dict) -> None:
    """El mismo fichero dos veces y el mismo nombre con otro contenido, a la vez."""
    def sube(nombre: str, datos: bytes):
        return cliente.post(f"{URL}/transform/document", headers=cabeceras,
                            data={"modo": "doble"}, timeout=180,
                            files={"file": (nombre, datos, "application/pdf")})

    igual = pdf_marca("duplicado a la vez")
    respuestas = _carrera("dos suben el mismo fichero a la vez",
                          [lambda: sube("duplicado.pdf", igual),
                           lambda: sube("duplicado.pdf", igual)],
                          bien=lambda c, r: sorted(c) == [202, 409],
                          nota_ok="uno entra y el otro se marca duplicado",
                          nota_mal="dos documentos para el mismo fichero, o ninguno entra")
    respuestas += _carrera("dos suben el mismo nombre a la vez",
                           [lambda: sube("mismo_nombre.pdf", pdf_marca("contenido A")),
                            lambda: sube("mismo_nombre.pdf", pdf_marca("contenido B"))],
                           bien=lambda c, r: c == [202, 202],
                           nota_mal="contenido distinto y aun así se descarta como duplicado")
    # Los aceptados quedan encolados: se esperan para no dejar atasco a las fases siguientes.
    ids = [r.json().get("id") for r in respuestas
           if not isinstance(r, Exception) and r.status_code == 202]
    esperar_ocrs(cliente, cabeceras, ids)


def carreras_ocr(cliente: httpx.Client, cabeceras: dict) -> None:
    """Cancelar, reintentar y borrar mientras el OCR de la app va por detrás."""
    doc = _documento(cliente, cabeceras, "ocr_en_carrera.pdf", pdf_marca("ocr en carrera"))
    if doc:
        cancelar = f"{URL}/documents/{doc}/cancel"
        _carrera("dos cancelan el OCR a la vez",
                 [lambda: cliente.post(cancelar, headers=cabeceras)] * 2,
                 bien=lambda c, r: all(x in (200, 409) for x in c) and c.count(200) <= 1,
                 nota_ok="como mucho una cancelación gana",
                 nota_mal="las dos cancelaciones dan por cancelado el OCR")
        reintentar = f"{URL}/documents/{doc}/retry"
        _carrera("dos reintentan el OCR a la vez",
                 [lambda: cliente.post(reintentar, headers=cabeceras)] * 2,
                 bien=lambda c, r: all(x in (200, 202, 409) for x in c) and 409 in c,
                 nota_ok="solo uno vuelve a la cola",
                 nota_mal="los dos reintentos encolan el mismo documento")
        _carrera("dos borran el mismo documento a la vez",
                 [lambda: cliente.delete(f"{URL}/documents/{doc}", headers=cabeceras)] * 2,
                 bien=lambda c, r: all(x in (204, 404) for x in c) and 204 in c,
                 nota_mal="no lo borra ninguno")
        resto = cliente.get(f"{URL}/documents/{doc}", headers=cabeceras)
        anotar("carreras", "el documento sigue vivo tras dos borrados", "rechaza",
               resto.status_code, "después de borrar, el detalle debe dar 404")

    otro = _documento(cliente, cabeceras, "borrar_mientras_editan.pdf",
                      pdf_marca("borrado y edición"))
    if otro:
        _carrera("borran mientras otro edita la misma página",
                 [lambda: cliente.delete(f"{URL}/documents/{otro}", headers=cabeceras),
                  lambda: cliente.patch(f"{URL}/documents/{otro}/pages/1", headers=cabeceras,
                                        json={"texto": "edición mientras borran", "validada": True})],
                 bien=lambda c, r: all(x in (204, 404, 409) for x in c) and 204 in c,
                 nota_ok="el que llega segundo se lleva 404 o 409",
                 nota_mal="el borrado o la edición se quedan sin respuesta válida")


def carreras_edicion(cliente: httpx.Client, cabeceras: dict) -> None:
    """Editar, releer y exportar la misma transcripción a la vez."""
    doc = _documento(cliente, cabeceras, "edicion_a_la_vez.pdf", pdf_marca("edición a la vez"))
    if not doc:
        return
    revisor = cabeceras_de(cliente, "revisor")
    pagina = f"{URL}/documents/{doc}/pages/1"

    _carrera("dos editan y validan la misma página",
             [lambda: cliente.patch(pagina, headers=cabeceras,
                                    json={"texto": "edición de la persona 1", "validada": True}),
              lambda: cliente.patch(pagina, headers=cabeceras,
                                    json={"texto": "edición de la persona 2", "validada": True})],
             bien=lambda c, r: c == [204, 204],
             nota_mal="alguna de las dos ediciones se pierde")
    paginas = cliente.get(f"{URL}/documents/{doc}/pages", headers=cabeceras)
    items = paginas.json().get("items", []) if paginas.status_code == 200 else []
    texto = next((p.get("texto") for p in items if p.get("numero") == 1), None)
    if texto not in ("edición de la persona 1", "edición de la persona 2"):
        anotar("carreras", "la página queda a medias de las dos ediciones", "acepta", 200,
               f"texto final: {str(texto)[:80]}", gravedad="medio")

    antes = _versiones(cliente, revisor, doc)
    _carrera("dos releen la misma página a la vez",
             [lambda: cliente.post(f"{pagina}/ocr", headers=cabeceras, data={"modo": "doble"},
                                   timeout=180)] * 2,
             bien=lambda c, r: all(x in (200, 202) for x in c),
             nota_mal="la relectura falla o se queda colgada")
    nuevas = _versiones(cliente, revisor, doc) - antes
    if antes >= 0 and nuevas > 1:
        anotar("carreras", "dos relecturas de la misma página", "acepta", 202,
               f"{nuevas} versiones nuevas para una sola página", gravedad="medio")

    export = f"{URL}/documents/{doc}/export/transcrito"
    _carrera("dos exportan el mismo documento a la vez",
             [lambda: cliente.post(export, headers=cabeceras, timeout=180)] * 2,
             bien=lambda c, r: c == [200, 200] and _mismos_pdf(r),
             nota_ok="los dos PDF son idénticos",
             nota_mal="uno de los PDF falla o no coinciden")
    _carrera("exportan mientras otro edita la página",
             [lambda: cliente.post(export, headers=cabeceras, timeout=180),
              lambda: cliente.patch(pagina, headers=cabeceras,
                                    json={"texto": "edición durante el export", "validada": True})],
             bien=lambda c, r: c[0] == 200 and c[1] == 204 and r[0].content.startswith(b"%PDF"),
             nota_ok="el PDF sale entero aunque el texto cambie a la vez",
             nota_mal="el PDF o la edición fallan")


def carreras_revision(cliente: httpx.Client, cabeceras: dict) -> None:
    """Dos revisores sobre la misma revisión: anonimizar, abrir, tomar, asignar, cerrar, reabrir."""
    doc = _documento(cliente, cabeceras, "dos_revisores.pdf", pdf_marca("dos revisores"))
    if not doc:
        return
    r1 = cabeceras_de(cliente, "trabajador1")
    r2 = cabeceras_de(cliente, "trabajador2")
    id1, id2 = _id_usuario(cliente, r1), _id_usuario(cliente, r2)

    antes = _versiones(cliente, r1, doc)
    _carrera("dos anonimizan el mismo documento a la vez",
             [lambda: cliente.post(f"{URL}/documents/{doc}/anonymize", headers=cabeceras,
                                   json={"modo": "censurar"}, timeout=180)] * 2,
             bien=lambda c, r: c.count(201) == 1,
             nota_ok="una sola versión anonimizada",
             nota_mal="dos versiones anonimizadas, o ninguna")
    nuevas = _versiones(cliente, r1, doc) - antes
    if nuevas > 1:
        FILAS[-1]["gravedad"] = "grave"
        FILAS[-1]["nota"] = f"{FILAS[-1]['nota']} · {nuevas} versiones nuevas"
    if nuevas < 1:
        return

    export = f"{URL}/documents/{doc}/export"
    # A-17: sin aprobación no hay PDF. Lo que se comprueba aquí es que ninguna de las dos
    # peticiones se salte el estado; el export concurrente de un aprobado ya se prueba arriba.
    _carrera("dos exportan el PDF anonimizado a la vez",
             [lambda: cliente.post(export, headers=cabeceras, timeout=180)] * 2,
             bien=lambda c, r: c == [409, 409],
             nota_ok="en revisión no se exporta (A-17)",
             nota_mal="una de las dos exporta un documento sin aprobar")

    abrir = f"{URL}/documents/{doc}/reviews"
    abiertas = _carrera("dos abren la revisión a la vez",
                        [lambda: cliente.post(abrir, headers=r1),
                         lambda: cliente.post(abrir, headers=r2)],
                        bien=lambda c, r: c.count(201) == 1,
                        nota_ok="una sola revisión abierta",
                        nota_mal="dos revisiones abiertas para el mismo documento", peor="grave")
    rev = next((r.json().get("id") for r in abiertas
                if not isinstance(r, Exception) and r.status_code == 201), None)
    if not rev:
        anotar("carreras", "sin revisión para las carreras", "acepta", None,
               "no se pudo abrir la revisión", gravedad="medio").update({"http": "-"})
        return

    tomar = f"{URL}/reviews/{rev}/claim"
    _carrera("dos toman la revisión a la vez",
             [lambda: cliente.post(tomar, headers=r1), lambda: cliente.post(tomar, headers=r2)],
             bien=lambda c, r: c.count(200) == 1,
             nota_ok="solo uno se la queda",
             nota_mal="los dos se quedan la revisión", peor="grave")

    asignar = f"{URL}/reviews/{rev}/assign"
    _carrera("dos asignan la revisión a la vez",
             [lambda: cliente.patch(asignar, headers=r1,
                                    json={"asignado_a": id1, "comentario": "carrera 1"}),
              lambda: cliente.patch(asignar, headers=r2,
                                    json={"asignado_a": id2, "comentario": "carrera 2"})],
             bien=lambda c, r: c == [200, 200],
             nota_mal="una de las dos asignaciones falla")
    actual = _revision_de(cliente, r1, doc)
    if actual.get("asignado_a") not in (id1, id2) or actual.get("estado") != "en_proceso":
        anotar("carreras", "la revisión queda sin dueño tras asignarla", "acepta", 200,
               f"estado {actual.get('estado')} · asignado {actual.get('asignado_a')}",
               gravedad="medio")

    if actual.get("estado") == "en_proceso" and actual.get("actualizado_en"):
        marca = {"If-Match": actual["actualizado_en"]}
        cuerpo = {"estado": "rechazado_con_cambios", "comentario_general": "carrera"}
        _carrera("dos cierran la revisión con la misma marca",
                 [lambda: cliente.patch(f"{URL}/reviews/{rev}", headers={**r1, **marca},
                                        json=cuerpo),
                  lambda: cliente.patch(f"{URL}/reviews/{rev}", headers={**r2, **marca},
                                        json=cuerpo)],
                 bien=lambda c, r: c.count(200) == 1,
                 nota_ok="If-Match deja pasar un solo cierre",
                 nota_mal="dos cierres con la misma marca, o ninguno", peor="grave")

    estado_doc = _detalle_doc(cliente, r1, doc).get("estado")
    if estado_doc in ("rechazado", "aprobado"):
        reabrir = f"{URL}/documents/{doc}/reopen"
        antes = _versiones(cliente, r1, doc)
        _carrera("dos reabren el mismo documento a la vez",
                 [lambda: cliente.post(reabrir, headers=r1, json={"comentario": "carrera"}),
                  lambda: cliente.post(reabrir, headers=r2, json={"comentario": "carrera"})],
                 bien=lambda c, r: c.count(201) == 1,
                 nota_ok="una sola versión y una sola revisión",
                 nota_mal="dos versiones y dos revisiones para una reapertura", peor="grave")
        if _versiones(cliente, r1, doc) - antes > 1:
            FILAS[-1]["gravedad"] = "grave"
            FILAS[-1]["nota"] = f"{FILAS[-1]['nota']} · dos versiones anonimizadas nuevas"
        nueva = _revision_de(cliente, r1, doc)
        if nueva.get("id"):
            _carrera("toman y asignan la revisión nueva a la vez",
                     [lambda: cliente.post(f"{URL}/reviews/{nueva['id']}/claim", headers=r1),
                      lambda: cliente.patch(f"{URL}/reviews/{nueva['id']}/assign", headers=r2,
                                            json={"asignado_a": id2, "comentario": "carrera"})],
                     bien=lambda c, r: all(x in (200, 409) for x in c) and 200 in c,
                     nota_ok="la revisión nueva queda con un solo dueño",
                     nota_mal="la revisión nueva queda sin dueño")
    else:
        anotar("carreras", "dos reabren el mismo documento a la vez", "cualquiera", None,
               f"no aplica: el documento quedó en {estado_doc}", gravedad="ok").update({"http": "-"})


def carreras_anotaciones(cliente: httpx.Client, cabeceras: dict) -> None:
    """Dos revisores decidiendo y borrando la misma anotación."""
    doc = _documento(cliente, cabeceras, "anotaciones_a_la_vez.pdf", pdf_marca("anotaciones"))
    if not doc:
        return
    revisor = cabeceras_de(cliente, "revisor")
    anonimizado = cliente.post(f"{URL}/documents/{doc}/anonymize", headers=cabeceras,
                               json={"modo": "censurar"}, timeout=180)
    abierta = cliente.post(f"{URL}/documents/{doc}/reviews", headers=revisor)
    if anonimizado.status_code >= 300 or abierta.status_code >= 300:
        anotar("carreras", "preparar las carreras de anotaciones", "acepta", None,
               f"anonimizar {anonimizado.status_code} · revisión {abierta.status_code}",
               gravedad="medio").update({"http": "-"})
        return
    rev = abierta.json().get("id")
    cliente.post(f"{URL}/reviews/{rev}/claim", headers=revisor)

    primera = _nueva_anotacion(cliente, revisor, doc)
    if not primera or primera.status_code >= 300:
        anotar("carreras", "crear una anotación para las carreras", "acepta",
               getattr(primera, "status_code", None), "sin anotación no hay carrera",
               gravedad="medio")
        return
    anotacion = primera.json().get("id")
    decidir = f"{URL}/annotations/{anotacion}"
    _carrera("dos deciden la misma anotación a la vez",
             [lambda: cliente.patch(decidir, headers=revisor,
                                    json={"decision_revisor": "confirmado"}),
              lambda: cliente.patch(decidir, headers=revisor,
                                    json={"decision_revisor": "falso_positivo"})],
             bien=lambda c, r: c == [200, 200],
             nota_ok="una decisión final, no una mezcla",
             nota_mal="una de las dos decisiones falla")
    final = next((a for a in _anotaciones(cliente, revisor, doc) if a.get("id") == anotacion), {})
    if final.get("decision_revisor") not in ("confirmado", "falso_positivo"):
        anotar("carreras", "la anotación queda sin una decisión clara", "acepta", 200,
               f"decisión final: {final.get('decision_revisor')}", gravedad="medio")

    segunda = _nueva_anotacion(cliente, revisor, doc)
    if segunda and segunda.status_code < 300:
        otra = segunda.json().get("id")
        _carrera("deciden y borran la misma anotación a la vez",
                 [lambda: cliente.patch(f"{URL}/annotations/{otra}", headers=revisor,
                                        json={"decision_revisor": "modificado"}),
                  lambda: cliente.delete(f"{URL}/annotations/{otra}", headers=revisor)],
                 bien=lambda c, r: all(x in (200, 204, 404, 409) for x in c),
                 nota_ok="el segundo se la encuentra cerrada o borrada",
                 nota_mal="la decisión y el borrado se pisan")

    tercera = _nueva_anotacion(cliente, revisor, doc)
    if tercera and tercera.status_code < 300:
        otra = tercera.json().get("id")
        _carrera("dos borran la misma anotación a la vez",
                 [lambda: cliente.delete(f"{URL}/annotations/{otra}", headers=revisor)] * 2,
                 bien=lambda c, r: all(x in (204, 404) for x in c) and 204 in c,
                 nota_mal="no la borra ninguno")

    # A-09: no se aprueba con anotaciones sin decidir. Si la anotación entra justo después de
    # la comprobación, el documento queda aprobado con pendientes: eso es un fallo real.
    actual = _revision_de(cliente, revisor, doc)
    bloque, categoria, texto = _bloque_y_categoria(cliente, revisor, doc)
    if actual.get("estado") == "en_proceso" and actual.get("actualizado_en") and bloque and texto:
        # El bloque y la categoría se leen antes: la carrera es aprobar contra escribir la
        # anotación, no contra los GET de preparación (si gana la aprobación, esos GET pueden
        # ya no devolver bloque y la carrera se quedaba sin segunda llamada).
        cuerpo = {"bloque_id": bloque, "categoria_id": categoria, "inicio_offset": 0,
                  "fin_offset": min(4000, texto), "accion_aplicada": "censurar"}
        _carrera("aprueban mientras se añade una anotación",
                 [lambda: cliente.patch(f"{URL}/reviews/{rev}",
                                        headers={**revisor, "If-Match": actual["actualizado_en"]},
                                        json={"estado": "aprobado"}),
                  lambda: cliente.post(f"{URL}/documents/{doc}/annotations",
                                       headers=revisor, json=cuerpo)],
                 bien=lambda c, r: all(x in (200, 201, 409, 422) for x in c),
                 nota_ok="uno de los dos gana y el otro se rechaza",
                 nota_mal="la aprobación y la anotación no se ponen de acuerdo")
        pendientes = cliente.get(f"{URL}/documents/{doc}/annotations?pendientes=true",
                                 headers=revisor)
        quedan = len(pendientes.json().get("items", [])) if pendientes.status_code == 200 else 0
        if _detalle_doc(cliente, revisor, doc).get("estado") == "aprobado" and quedan:
            anotar("carreras", "aprobado con anotaciones pendientes (A-09)", "rechaza", 200,
                   f"{quedan} anotaciones sin decidir en un documento aprobado", gravedad="grave")


def carreras_sistema(cliente: httpx.Client, cabeceras: dict, doc_id: str | None) -> None:
    """Configuración, sesión, IA y justicia gratuita: lo que no cuelga de una revisión."""
    admin = cabeceras_de(cliente, "admin")
    clave = "monkey-carrera"  # sin barra: la ruta /config/{clave} no admite tramos
    _carrera("dos cambian la misma configuración a la vez",
             [lambda: cliente.put(f"{URL}/config/{clave}", headers=admin, json={"valor": {"v": 1}}),
              lambda: cliente.put(f"{URL}/config/{clave}", headers=admin,
                                  json={"valor": {"v": 2}})],
             bien=lambda c, r: c == [200, 200],
             nota_mal="uno de los dos cambios de configuración falla")
    final = next((c for c in cliente.get(f"{URL}/config", headers=admin).json().get("items", [])
                  if c.get("clave") == clave), {})
    if str(final.get("valor")) not in ("{'v': 1}", "{'v': 2}", '{"v": 1}', '{"v": 2}'):
        anotar("carreras", "la configuración queda mezclada", "acepta", 200,
               f"valor final: {str(final.get('valor'))[:80]}", gravedad="medio")

    # Cuenta propia para no invalidar las sesiones que usan el resto de pruebas.
    salida = entrar_como(cliente, f"trabajador3@{DOMINIO}")
    _carrera("dos cierran la misma sesión a la vez",
             [lambda: cliente.post(f"{URL}/user/logout", headers=salida)] * 2,
             bien=lambda c, r: all(x in (204, 401) for x in c),
             nota_ok="el segundo ya no encuentra sesión",
             nota_mal="un cierre de sesión falla")

    cuerpo = {"mensajes": [{"role": "user", "content": "¿Qué es la justicia gratuita?"}]}
    _carrera("dos preguntan a la IA a la vez",
             [lambda: cliente.post(f"{URL}/chat", headers=cabeceras, json=cuerpo,
                                   timeout=ESPERA_IA)] * 2,
             bien=lambda c, r: c == [200, 200] and all(
                 (x.json().get("respuesta") or "").strip() for x in r
                 if not isinstance(x, Exception)),
             nota_ok="las dos respuestas llegan enteras",
             nota_mal="una respuesta vuelve vacía o falla")

    if doc_id:
        _carrera("dos comprueban la justicia gratuita a la vez",
                 [lambda: cliente.post(
                     f"{URL}/documents/{doc_id}/justicia-gratuita?recalcular=true",
                     headers=cabeceras, timeout=ESPERA_IA)] * 2,
                 bien=lambda c, r: c == [200, 200],
                 nota_mal="la comprobación de justicia gratuita falla al ir en paralelo")


def comprobar_carreras(cliente: httpx.Client, cabeceras: dict, doc_ui: str | None) -> None:
    """Todo lo que se rompe cuando dos personas o dos pestañas llegan a la vez."""
    carreras_subidas(cliente, cabeceras)
    carreras_ocr(cliente, cabeceras)
    carreras_edicion(cliente, cabeceras)
    carreras_revision(cliente, cabeceras)
    carreras_anotaciones(cliente, cabeceras)
    carreras_sistema(cliente, cabeceras, doc_ui)


def fuzz(token: str) -> tuple[int, str]:
    """schemathesis 3.x: `--header` espera «Nombre: valor» y el tope es `--hypothesis-max-examples`."""
    cmd = ["schemathesis", "run", f"{BASE}/openapi.json",
           "--header", f"Authorization: Bearer {token}",
           # El esquema de la app es OpenAPI 3.1 y schemathesis 3.x lo pide explícito.
           "--experimental=openapi-3.1",
           "--checks", CHECKS, "--hypothesis-max-examples", EJEMPLOS]
    print("schemathesis:", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=7200, check=False)
    salida = (r.stdout or "") + (r.stderr or "")
    (SALIDA / "schemathesis.log").write_text(salida, encoding="utf-8")
    return r.returncode, salida


def _celda(valor) -> str:
    # Un nombre de fichero hostil trae un byte NUL y deja el Markdown en «binario»: se limpian
    # los caracteres de control y se escapa la barra, que rompe la tabla.
    return "".join(c for c in str(valor) if c >= " ").replace("|", "\\|")


def _tabla(filas: list[dict], columnas: tuple[str, ...]) -> list[str]:
    lineas = ["| " + " | ".join(columnas) + " |", "|" + "---|" * len(columnas)]
    for f in filas:
        celdas = [f"[ver]({f['captura']})" if c == "captura" and f.get("captura")
                  else _celda(f.get(c, "")) for c in columnas]
        lineas.append("| " + " | ".join(celdas) + " |")
    return lineas


def documentos_informe(filas: list[dict]) -> list[dict]:
    """Filas de subida para el informe; las de `calidad` ya están fundidas en su documento."""
    docs = []
    for f in filas:
        if f.get("seccion") in ("base", "tortura", "enorme", "nombres") or (
                f.get("seccion") == "ui" and str(f.get("ruta", "")).startswith("interfaz/")):
            docs.append({**f, "estado_ocr": f.get("ocr") or ""})
    return docs


def main() -> int:
    if SOLO_ANONIMIZACION and not ANONIMIZACION:
        raise SystemExit("MONKEY_SOLO_ANONIMIZACION=1 exige OCR real "
                         "(pista real y MONKEY_CALIDAD_OCR=1)")
    SALIDA.mkdir(parents=True, exist_ok=True)
    inicio = datetime.now()
    fichero_ui = Path("/tmp/monkey-ui.pdf")
    fichero_ui.write_bytes(pdf(1))
    nombre_largo = "linea_de_4000_caracteres.pdf"
    resultado_anon = None
    resultado_ia = None

    with httpx.Client(timeout=60) as cliente:
        esperar(cliente)
        cabeceras = entrar_como(cliente, EMAIL)
        if SOLO_IA:
            print("IA (chat y catálogo de solo lectura con Spark AI real):")
            resultado_ia = ia.ejecutar(
                cliente, BASE, cabeceras, cabeceras_de(cliente, "revisor"),
                cabeceras_de(cliente, "admin"), SALIDA,
                esperar_ocr=esperar_ocr, espera_ia=ESPERA_IA,
                commit=os.environ.get("MONKEY_COMMIT", ""))
            FILAS.extend(resultado_ia["filas"])
            print(f"Informe de IA: {resultado_ia['md']} ({resultado_ia['defectos']} defectos)")
        if not SOLO_ANONIMIZACION and not SOLO_IA:
            print("Corpus base:")
            subir_corpus(cliente, cabeceras, corpus(), ESPERADO_BASE, "base",
                         textos_corpus() if CALIDAD_OCR else None)

            print("Tortura por familia:")
            tortura_dir = CORPUS / "tortura"
            manifiesto = json.loads(tortura.generar(tortura_dir).read_text(encoding="utf-8"))
            piezas = {ruta: (tortura_dir / ruta).read_bytes() for ruta in manifiesto}
            esperado = {ruta: manifiesto[ruta]["esperado"] for ruta in manifiesto}
            textos_tortura = {ruta: manifiesto[ruta]["texto"] for ruta in manifiesto
                              if manifiesto[ruta].get("texto")}
            riesgos = {ruta: manifiesto[ruta].get("nota", "") for ruta in manifiesto}
            subir_corpus(cliente, cabeceras, piezas, esperado, "tortura", textos_tortura,
                         riesgos)

            if os.environ.get("MONKEY_ENORME") == "1":
                print("PDF de 500 MB:")
                subir_corpus(cliente, cabeceras, {"enorme/pdf_500_mb.pdf": enorme()},
                             {"pdf_500_mb.pdf": "cualquiera"}, "enorme")

            print("Nombres de fichero hostiles:")
            # Bytes distintos por fichero: con los mismos, la app responde 409 duplicado y el
            # nombre nunca se evalúa.
            hostiles = []
            for i, nombre in enumerate(NOMBRES):
                fila, doc_id = subir(cliente, cabeceras, nombre, pdf(1 + i))
                fila["seccion"] = "nombres"
                hostiles.append((fila, doc_id))
            finales_hostiles = esperar_ocrs(cliente, cabeceras,
                                            [d for _, d in hostiles if d])
            for fila, doc_id in hostiles:
                if doc_id:
                    fila["ocr"] = finales_hostiles[doc_id]["estado"]

            print("Preparando el documento de la interfaz:")
            doc_largo = preparar_documento_interfaz(cliente, cabeceras, nombre_largo,
                                                    pdf_linea_larga())
            if doc_largo:
                preparar_anotacion_larga(cliente, doc_largo)
            print("Permisos por rol:")
            comprobar_roles(cliente, doc_largo)
            print("Carreras: subidas, OCR, edición, revisión, anotaciones y sistema")
            comprobar_carreras(cliente, cabeceras, doc_largo)

        if ANONIMIZACION and not SOLO_IA:
            print("Anonimización (24 categorías, 6 modos y vía manual):")
            resultado_anon = anonimizacion.ejecutar(
                cliente, BASE, cabeceras, cabeceras_de(cliente, "revisor"), SALIDA,
                esperar_ocrs, commit=os.environ.get("MONKEY_COMMIT", ""))
            print(f"Informe de anonimización: {resultado_anon['md']} "
                  f"({resultado_anon['defectos']} defectos)")

    if SOLO_IA:
        print("Modo solo IA: sin corpus, anonimización, interfaz ni fuzzing.")
        codigo_fuzz, log = 0, "omitido (MONKEY_IA=1)"
    elif SOLO_ANONIMIZACION:
        print("Modo solo anonimización: sin interfaz ni fuzzing.")
        codigo_fuzz, log = 0, "omitido (MONKEY_SOLO_ANONIMIZACION=1)"
    else:
        print("Interfaz (Chromium sin pantalla):")
        FILAS.extend(ui.corre(fichero_ui, nombre_largo))
        # Token nuevo: la tanda real dura horas y la sesión caduca en una.
        with httpx.Client(timeout=60) as cliente_fuzz:
            token = entrar_como(cliente_fuzz, EMAIL)["Authorization"].removeprefix("Bearer ")
        codigo_fuzz, log = fuzz(token)

    graves = [f for f in FILAS if f["gravedad"] == "grave"]
    medios = [f for f in FILAS if f["gravedad"] == "medio"]
    ok = [f for f in FILAS if f["gravedad"] == "ok"]
    fuzz_roto = codigo_fuzz == 2
    ruta_informe = SALIDA / f"monkey-{inicio:%Y-%m-%d-%H%M}.md"
    lineas = [
        f"# Monkey test automático — {inicio:%Y-%m-%d %H:%M}", "",
        f"- **Commit**: `{os.environ.get('MONKEY_COMMIT', 'desconocido')}`",
        f"- **App**: {BASE} (PostgreSQL temporal en RAM, red sin salida, datos ficticios)",
        f"- **Subidas**: {len([f for f in FILAS if f['seccion'] in ('base', 'tortura', 'enorme', 'nombres')])}"
        f" · graves {len(graves)} · medios {len(medios)} · correctos {len(ok)}",
        f"- **Sin avance del OCR**: {ESPERA_OCR} s · "
        f"**Interfaz**: {'no' if SOLO_ANONIMIZACION or SOLO_IA or os.environ.get('MONKEY_UI') == '0' else 'sí'} (Chromium sin pantalla)",
        (f"- **Calidad OCR**: sí · similitud mínima {CALIDAD_MIN:.2f}" if CALIDAD_OCR
         else "- **Calidad OCR**: no (solo con OCR real y `MONKEY_CALIDAD_OCR=1`)"),
        *([f"- **Excluidos**: {', '.join(EXCLUIR)}"] if EXCLUIR else []),
        *([f"- **Anonimización**: {resultado_anon['defectos']} defectos · "
           f"`{Path(resultado_anon['md']).name}`"] if resultado_anon else []),
        *([f"- **IA**: {resultado_ia['defectos']} defectos · "
           f"`{Path(resultado_ia['md']).name}`"] if resultado_ia else []),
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
            ("calidad", "Calidad del OCR (solo OCR real)",
             ("ruta", "calidad", "gravedad", "nota")),
            ("ia", "IA (Spark AI real)", ("ruta", "esperado", "http", "gravedad", "nota")),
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
    ruta_informe.write_text("\n".join(lineas), encoding="utf-8")
    (SALIDA / f"monkey-{inicio:%Y-%m-%d-%H%M}.json").write_text(json.dumps(
        {"inicio": inicio.isoformat(), "base": BASE, "commit":
         os.environ.get("MONKEY_COMMIT"), "filas": FILAS, "excluidos": EXCLUIR,
         "schemathesis": {"codigo": codigo_fuzz}}, ensure_ascii=False, indent=2),
        encoding="utf-8")
    if CALIDAD_OCR and not SOLO_ANONIMIZACION and not SOLO_IA:
        try:
            md, js = informe.generar(SALIDA, documentos_informe(FILAS), inicio, {
                "commit": os.environ.get("MONKEY_COMMIT", "desconocido"),
                "umbral": CALIDAD_MIN, "excluidos": EXCLUIR, "fin": datetime.now(),
                "informe_tecnico": ruta_informe.name, "espera_ocr": ESPERA_OCR})
            print(f"Informe de calidad: {md} (datos: {js.name})")
        except Exception as e:  # el informe de calidad no debe tumbar la tanda ya medida
            print(f"No se pudo generar el informe de calidad: {type(e).__name__}: {e}")
    print(f"\nInforme: {ruta_informe}")
    print(f"Graves {len(graves)} · medios {len(medios)} · correctos {len(ok)}")
    fallos_anon = bool(resultado_anon and resultado_anon["defectos"])
    fallos_ia = bool(resultado_ia and resultado_ia["defectos"])
    if fallos_anon:
        print(f"Anonimización: {resultado_anon['defectos']} defectos (ver {resultado_anon['md']})")
    if fallos_ia:
        print(f"IA: {resultado_ia['defectos']} defectos (ver {resultado_ia['md']})")
    return 1 if graves or fuzz_roto or fallos_anon or fallos_ia else 0


def _check() -> None:
    """Autocomprobación sin app: la clasificación de gravedad es lo único que decide el informe."""
    assert clasificar("rechaza", 415) == "ok"
    filas = [
        {"seccion": "tortura", "ruta": "escaneo/limpio_150.pdf", "ocr": "ocr_completado"},
        {"seccion": "calidad", "ruta": "escaneo/limpio_150.pdf", "calidad": 0.9},
        {"seccion": "ui", "ruta": "portada", "gravedad": "ok"},
        {"seccion": "ui", "ruta": "interfaz/nombre.pdf", "ocr": "ocr_completado"},
    ]
    docs = documentos_informe(filas)
    assert [d["ruta"] for d in docs] == ["escaneo/limpio_150.pdf", "interfaz/nombre.pdf"]
    assert docs[0]["estado_ocr"] == "ocr_completado"
    assert clasificar("rechaza", 202) == "medio"
    assert clasificar("acepta", 202) == "ok"
    assert clasificar("acepta", 201) == "ok"
    assert clasificar("cualquiera", 415) == "ok"
    assert clasificar("cualquiera", 500) == "grave"
    assert clasificar("acepta", None) == "grave"

    class Falsa:  # lo mínimo que mira el runner de una respuesta
        def __init__(self, codigo, contenido=b""):
            self.status_code, self.content = codigo, contenido

    assert _codigos([Falsa(204), httpx.ConnectError("sin red")]) == [204, None]
    assert _codigos([None]) == [None]
    assert _mismos_pdf([Falsa(200, b"%PDF-1.4 x"), Falsa(200, b"%PDF-1.4 x")])
    assert not _mismos_pdf([Falsa(200, b"%PDF-1.4 x"), Falsa(200, b"%PDF-1.4 y")])
    # Un 5xx es grave aunque la comprobación del caso lo diera por bueno.
    _carrera("(autocomprobación)", [lambda: Falsa(500)], bien=lambda c, r: True)
    assert FILAS.pop()["gravedad"] == "grave"
    _carrera("(autocomprobación)", [lambda: Falsa(409)], bien=lambda c, r: False)
    assert FILAS.pop()["gravedad"] == "medio"
    # Una llamada que devuelve None (helper que no pudo montarla) no tumba el runner.
    _carrera("(autocomprobación)", [lambda: None], bien=lambda c, r: True)
    assert FILAS.pop()["gravedad"] == "medio"

    def sin_red():
        raise httpx.ReadTimeout("180 s")

    # La excepción se copia al informe: «[None, 202]» sin el motivo no se puede diagnosticar.
    _carrera("(autocomprobación)", [sin_red, lambda: Falsa(202)])
    assert "ReadTimeout" in FILAS.pop()["nota"]
    # El nombre hostil con NUL deja el Markdown en binario si llega tal cual a la tabla.
    assert "\x00" not in _celda("a.pdf\x00.jpg")
    assert _celda("a|b") == "a\\|b"
    EXCLUIR.append("pdf_100_paginas.pdf")
    assert _excluida("pdf_100_paginas.pdf")
    assert not _excluida("maqueta/tabla_1000_filas.pdf")
    EXCLUIR.pop()

    # La espera en lote termina cuando acaban todos; si uno no avanza, lo da por atascado.
    class RespuestaFalsa:
        status_code = 200

        def __init__(self, cuerpo):
            self.cuerpo = cuerpo

        def json(self):
            return self.cuerpo

    class ClienteFalso:
        def __init__(self, estados):
            self.estados = estados

        def get(self, url, **_):
            doc_id = url.rstrip("/").split("/")[-1]
            if url.endswith("/progress"):
                return RespuestaFalsa({"pages_done": 2})
            return RespuestaFalsa({"estado": self.estados.get(doc_id, "pendiente")})

    dormir = time.sleep
    time.sleep = lambda _: None
    try:
        ok = esperar_ocrs(ClienteFalso({"a": "ocr_completado", "b": "ocr_procesando"}),
                          {}, ["a", "b"], segundos=0.05)
        assert ok["a"]["estado"] == "ocr_completado"
        assert ok["b"]["estado"] == "sin terminar (ocr_procesando)"
        atasco = esperar_ocrs(ClienteFalso({"a": "pendiente"}), {}, ["a"], segundos=0.01)
        assert atasco["a"]["estado"] == "sin terminar (pendiente)"
    finally:
        time.sleep = dormir
    print("ok: clasificación y helpers del runner")


if __name__ == "__main__":
    if "--check" in sys.argv:
        _check()
    else:
        sys.exit(main())
