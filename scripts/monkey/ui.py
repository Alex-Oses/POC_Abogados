"""Capa 8 del plan: la interfaz en Chromium sin pantalla.

La API sola no ve si un error de JavaScript deja la pantalla en blanco, si un texto enorme
desborda la página o si dos revisores a la vez rompen la vista. Esto abre un navegador real
contra la app del compose de mono (red interna, datos ficticios) y lo comprueba.

Cada hallazgo medio o grave deja una captura en `SALIDA` (la misma carpeta del informe) y, en
la prueba de los dos revisores, una traza de Playwright para poder reproducirlo. Son artefactos
de la sesión, como el informe: se borran con ella (decisión 0025).

Se lanza desde run.py; devuelve filas con la misma forma que las subidas:

    {"seccion": "ui", "ruta": ..., "esperado": "cualquiera", "http": "-",
     "gravedad": "ok|medio|grave", "nota": ..., "captura": "ui-....png"}

Si el navegador no está instalado, devuelve una fila de aviso y el resto del monkey sigue.
"""

import os
import socket
import socketserver
import threading
from pathlib import Path
from urllib.parse import urlsplit

BASE = os.environ.get("MONKEY_BASE", "http://app:8000")
# URL que abre el navegador. Puede ser la de un puente local (ver `_puente`).
NAV = BASE
SALIDA = Path(os.environ.get("MONKEY_SALIDA", "/salida"))
CLAVE = os.environ.get("ADMIN_PASSWORD", "monkey-ficticio")
DOMINIO = os.environ.get("MONKEY_EMAIL", "transcriptor@monkey.local").rsplit("@", 1)[-1]
# En contenedor sin privilegios: sin sandbox (ya está aislado por red y capabilities) y sin /dev/shm.
ARGS = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]


def fila(nombre: str, gravedad: str, nota: str = "", captura: str | None = None) -> dict:
    return {"seccion": "ui", "ruta": f"ui/{nombre}", "fichero": nombre, "esperado": "cualquiera",
            "http": "-", "gravedad": gravedad, "nota": nota,
            **({"captura": captura} if captura else {})}


def _captura(pag, nombre: str) -> str | None:
    """PNG de la pantalla entera junto al informe: la evidencia del hallazgo."""
    destino = SALIDA / f"ui-{nombre.replace('/', '-')}.png"
    try:
        SALIDA.mkdir(parents=True, exist_ok=True)
        pag.screenshot(path=str(destino), full_page=True)
        return destino.name
    except Exception:
        return None


def _hallazgo(pag, nombre: str, gravedad: str, nota: str) -> dict:
    """Igual que `fila`, pero deja captura cuando hay algo que enseñar."""
    return fila(nombre, gravedad, nota, _captura(pag, nombre) if gravedad != "ok" else None)


def _entrar(nav, email: str):
    """Abre un contexto nuevo, inicia sesión por el formulario y devuelve (contexto, página, errores)."""
    ctx = nav.new_context(viewport={"width": 1280, "height": 800})
    pag = ctx.new_page()
    errores: list[str] = []
    pag.on("pageerror", lambda e: errores.append(str(e)))
    pag.goto(NAV + "/", wait_until="domcontentloaded")
    pag.fill("input[type=email]", email)
    pag.fill("input[type=password]", CLAVE)
    pag.click("button[type=submit]")
    pag.wait_for_selector("header nav", timeout=20000)
    return ctx, pag, errores


def _ancho_de_mas(pag) -> int:
    """Píxeles que la página se sale del ancho de la ventana."""
    return pag.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")


def _detalle(errores: list[str]) -> str:
    return "; ".join(errores[:3])


def _subida_y_revision(nav, fichero) -> list[dict]:
    """Un transcriptor sube por la interfaz, espera al OCR y abre la revisión."""
    filas: list[dict] = []
    ctx, pag, errores = _entrar(nav, f"transcriptor@{DOMINIO}")
    try:
        # Con OCR real una página puede tardar varios minutos; el tope es el mismo del runner.
        espera_ms = max(180, int(os.environ.get("MONKEY_ESPERA_OCR", "600"))) * 1000
        pag.set_input_files("#pdfFile", str(fichero))
        pag.wait_for_selector('a[href="#revisio"]', timeout=espera_ms)
        pag.click('a[href="#revisio"]')
        pag.wait_for_selector(".rtxt", timeout=20000)
        filas.append(_hallazgo(pag, "subida_y_revision", "grave" if errores else "ok",
                               _detalle(errores) or "subida, OCR y revisión sin errores de JavaScript"))
        # El borrado de documentos es solo de admin: el transcriptor no debe verlo.
        vistos = pag.locator('button:has-text("\U0001f5d1")').count()
        filas.append(_hallazgo(pag, "rol_sin_borrar", "medio" if vistos else "ok",
                               f"{vistos} botones de borrado visibles para un transcriptor"))
    except Exception as e:  # timeout, selector que no aparece, cierre raro
        filas.append(_hallazgo(pag, "subida_y_revision", "grave",
                               f"{type(e).__name__}: {e}"[:300]))
    finally:
        ctx.close()
    return filas


def _portada(nav) -> list[dict]:
    """La lista principal no debe desbordarse con un nombre de fichero de 250 caracteres."""
    ctx, pag, errores = _entrar(nav, f"transcriptor@{DOMINIO}")
    try:
        pag.wait_for_function(
            "() => [...document.querySelectorAll('.doc-t')].some(e => (e.textContent || '').length > 200)",
            timeout=20000)
        ancho = _ancho_de_mas(pag)
        filas = [_hallazgo(pag, "portada_nombre_largo", "medio" if ancho > 2 else "ok",
                           f"la portada se sale {ancho} px a la derecha con un nombre de 254 caracteres")]
        if errores:
            filas.append(_hallazgo(pag, "portada_js", "grave", _detalle(errores)))
        return filas
    except Exception as e:
        return [_hallazgo(pag, "portada_nombre_largo", "grave",
                          f"{type(e).__name__}: {e}"[:300])]
    finally:
        ctx.close()


def _abrir_anonimitzar(pag, nombre: str) -> None:
    """Abre el documento y entra en la vista de anonimización (si abre en revisión, cambia)."""
    pag.locator(".doc-t", has_text=nombre).first.click()
    pag.wait_for_function(
        "() => ['#revisio', '#anonimitzar'].includes(location.hash)", timeout=60000)
    if pag.evaluate("() => location.hash") != "#anonimitzar":
        pag.evaluate("() => { location.hash = '#anonimitzar'; }")
    pag.wait_for_selector(".anon .doc", timeout=60000)


def _anonimizacion(nav, nombre: str) -> list[dict]:
    """Una línea de 4.000 caracteres sin espacios no puede sacar la pantalla de su ancho."""
    ctx, pag, errores = _entrar(nav, f"trabajador1@{DOMINIO}")
    try:
        _abrir_anonimitzar(pag, nombre)
        ancho = _ancho_de_mas(pag)
        filas = [_hallazgo(pag, "anonimizacion_texto_largo", "medio" if ancho > 2 else "ok",
                           f"la pantalla se sale {ancho} px a la derecha con una línea sin espacios")]
        if errores:
            filas.append(_hallazgo(pag, "anonimizacion_js", "grave", _detalle(errores)))
        return filas
    except Exception as e:
        return [_hallazgo(pag, "anonimizacion_texto_largo", "grave",
                          f"{type(e).__name__}: {e}"[:300])]
    finally:
        ctx.close()


def _dos_a_la_vez(nav, nombre: str) -> list[dict]:
    """Dos revisores abren y pulsan la misma entidad: la vista de ninguno debe romperse.

    La carrera de verdad (quién gana la revisión, quién escribe la anotación) se comprueba en
    run.py contra la API; aquí solo se mira que el navegador no se quede en blanco. Es la prueba
    que peor se reproduce a mano, así que si falla deja traza de Playwright.
    """
    filas: list[dict] = []
    ctx1 = ctx2 = None
    p1: object | None = None
    e1: list[str] = []
    e2: list[str] = []
    try:
        ctx1, p1, e1 = _entrar(nav, f"trabajador1@{DOMINIO}")
        ctx2, p2, e2 = _entrar(nav, f"trabajador2@{DOMINIO}")
        for ctx in (ctx1, ctx2):
            ctx.tracing.start(screenshots=True, snapshots=True)
        for pag in (p1, p2):
            _abrir_anonimitzar(pag, nombre)
        if p1.locator(".ent").count() == 0:
            return [fila("dos_a_la_vez", "ok", "sin entidades detectadas: no hay nada que pulsar")]
        p1.locator(".ent").first.click()
        p2.locator(".ent").first.click()
        p1.wait_for_timeout(1500)
        for etiqueta, pag, errores in (("trabajador1", p1, e1), ("trabajador2", p2, e2)):
            roto = errores or pag.locator(".banner.bad").count()
            filas.append(_hallazgo(pag, f"dos_a_la_vez_{etiqueta}",
                                   "grave" if errores else "medio" if roto else "ok",
                                   _detalle(errores) or ("error en pantalla" if roto else "sin errores")))
    except Exception as e:
        filas.append(_hallazgo(p1, "dos_a_la_vez", "grave", f"{type(e).__name__}: {e}"[:300]))
    finally:
        falla = any(f["gravedad"] != "ok" for f in filas)
        for i, ctx in enumerate((ctx1, ctx2)):
            if not ctx:
                continue
            try:
                # La traza solo se guarda si algo falló: en verde no aporta y pesa.
                ctx.tracing.stop(path=str(SALIDA / f"ui-traza-dos-a-la-vez-{i + 1}.zip")
                                 if falla else None)
            except Exception:
                pass
            ctx.close()
        if falla:
            filas.append(fila("dos_a_la_vez_traza", "ok",
                              "para reproducirlo: playwright show-trace ui-traza-dos-a-la-vez-1.zip"))
    return filas


def _bomba(origen: socket.socket, destino: socket.socket) -> None:
    """Pasa bytes de un lado al otro hasta que se cierra, y cierra la escritura al acabar."""
    try:
        while datos := origen.recv(65536):
            destino.sendall(datos)
    except OSError:
        pass
    finally:
        try:
            destino.shutdown(socket.SHUT_WR)
        except OSError:
            pass


class _Reenvio(socketserver.BaseRequestHandler):
    """Una conexión que entra por el puente local: se abre la misma contra la app y se unen."""

    def handle(self) -> None:
        destino = urlsplit(BASE)
        try:
            with socket.create_connection((destino.hostname, destino.port or 80), timeout=30) as fuera:
                vuelta = threading.Thread(target=_bomba, args=(fuera, self.request), daemon=True)
                vuelta.start()
                _bomba(self.request, fuera)
                vuelta.join()
        except OSError:
            pass


def _puente() -> tuple[str, socketserver.ThreadingTCPServer | None]:
    """URL para el navegador y el puente que la sirve.

    Chromium intenta `https://` antes de probar `http://` (HttpsUpgrades) y la app del compose no
    tiene TLS: ese primer intento da ERR_SSL_PROTOCOL_ERROR. Apagarle la función no sirve, porque
    Playwright ya pasa su propio `--disable-features` y gana el suyo. La salida es que el navegador
    entre por 127.0.0.1 (no se sube a https) y este puente lleve el tráfico a la app.
    """
    if BASE.startswith("https"):
        return BASE, None
    try:
        srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Reenvio)
    except OSError as error:
        print(f"  aviso: sin puente local ({error}); el navegador va directo a {BASE}")
        return BASE, None
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    host, puerto = srv.server_address[:2]
    return f"http://{host}:{puerto}", srv


def corre(fichero, nombre_largo: str) -> list[dict]:
    """Ejecuta las comprobaciones de interfaz. `fichero` es un PDF de una página del corpus."""
    global NAV
    if os.environ.get("MONKEY_UI") == "0":
        return []
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [fila("sin_navegador", "medio", "playwright no está instalado: capa 8 sin ejecutar")]
    NAV, puente = _puente()
    with sync_playwright() as p:
        try:
            nav = p.chromium.launch(headless=True, args=ARGS)
        except Exception as e:
            if puente:
                puente.shutdown()
                puente.server_close()
            return [fila("sin_navegador", "medio", f"Chromium no arranca: {e}"[:300])]
        try:
            return (_portada(nav)
                    + _subida_y_revision(nav, fichero)
                    + _anonimizacion(nav, nombre_largo)
                    + _dos_a_la_vez(nav, nombre_largo))
        finally:
            nav.close()
            if puente:
                puente.shutdown()
                puente.server_close()
