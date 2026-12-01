"""Entrada por SharePoint: cada PDF que se deja en `<SHAREPOINT_CARPETA>/<Nombre Persona>/` se sube
solo a la app y entra en la cola de OCR, con «subido por» = nombre de la carpeta.

Sondea Microsoft Graph cada `SHAREPOINT_SONDEO_SEG` con una app de Entra ID (client credentials,
permiso de aplicación `Sites.Selected` o `Files.ReadWrite.All`). Tras subirlo mueve el fichero a
`<persona>/en_cola` (o `Rechazados` si la app no lo acepta), así nunca se sube dos veces. Cuando
el OCR acaba, deja el PDF transcrito en `<persona>/documentos_transcritos` y mueve el original de
`en_cola` a `<persona>/finalizados`. La carpeta personal se crea desde la safata.

Sin SharePoint, `CARPETA_ENTRADA` hace lo mismo sobre una carpeta del disco (`Local`), que se
puede compartir por SMB: el sondeo es idéntico, solo cambia la fuente.
Si la carpeta coincide con el nombre de un usuario activo, el documento es suyo; si no, no se
sube nada y se avisa en el log (`sharepoint_sin_usuario`): nunca se adjudica al admin.
"""

import json
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from app.core.config import settings
from app.core.errors import AppError
from app.core.logging import log
from app.db.pool import tx
from app.db.queries import SQL
from app.services import cola, documents, export

GRAPH = "https://graph.microsoft.com/v1.0"
EN_COLA, FINALIZADOS, TRANSCRITOS, RECHAZADOS = "en_cola", "finalizados", "documentos_transcritos", "Rechazados"
EXTENSIONES = (".pdf", ".png", ".jpg", ".jpeg")
PROHIBIDOS = set('"*:<>?/\\|#%')
_parar = threading.Event()


class Graph:
    """Lo mínimo de Graph que hace falta. Se sustituye por un falso en las pruebas."""

    def __init__(self):
        self._token, self._caduca = "", 0.0

    def _cabecera(self) -> dict:
        if time.time() > self._caduca - 60:
            datos = urllib.parse.urlencode({
                "client_id": settings.sharepoint_client_id,
                "client_secret": settings.sharepoint_client_secret,
                "grant_type": "client_credentials",
                "scope": "https://graph.microsoft.com/.default"}).encode()
            url = f"https://login.microsoftonline.com/{settings.sharepoint_tenant_id}/oauth2/v2.0/token"
            with urllib.request.urlopen(url, datos, timeout=30) as r:
                token = json.load(r)
            self._token, self._caduca = token["access_token"], time.time() + token["expires_in"]
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    def _pedir(self, metodo: str, ruta: str, cuerpo: dict | None = None) -> dict:
        peticion = urllib.request.Request(
            f"{GRAPH}/drives/{settings.sharepoint_drive_id}{ruta}", method=metodo,
            headers=self._cabecera(), data=json.dumps(cuerpo).encode() if cuerpo else None)
        with urllib.request.urlopen(peticion, timeout=60) as r:
            return json.load(r) if r.status != 204 else {}

    def hijos(self, item_id: str | None) -> list[dict]:
        ruta = (f"/items/{item_id}/children" if item_id else
                f"/root:/{urllib.parse.quote(settings.sharepoint_carpeta)}:/children")
        salida, url = [], ruta + "?$top=200"
        while url:
            pagina = self._pedir("GET", url)
            salida += pagina.get("value", [])
            siguiente = pagina.get("@odata.nextLink")
            url = siguiente.split(f"/drives/{settings.sharepoint_drive_id}", 1)[1] if siguiente else None
        return salida

    def descargar(self, item: dict) -> bytes:
        with urllib.request.urlopen(item["@microsoft.graph.downloadUrl"], timeout=120) as r:
            return r.read()

    def subcarpeta(self, padre_id: str, nombre: str) -> str:
        for h in self.hijos(padre_id):
            if h["name"] == nombre and "folder" in h:
                return h["id"]
        return self._pedir("POST", f"/items/{padre_id}/children", {
            "name": nombre, "folder": {}, "@microsoft.graph.conflictBehavior": "fail"})["id"]

    def raiz(self) -> str:
        return self._pedir("GET", f"/root:/{urllib.parse.quote(settings.sharepoint_carpeta)}")["id"]

    def subir(self, padre_id: str, nombre: str, datos: bytes) -> None:
        # shortcut: subida simple de Graph (hasta 250 MB); si hiciera falta más, upload session.
        cabecera = {**self._cabecera(), "Content-Type": "application/pdf"}
        peticion = urllib.request.Request(
            f"{GRAPH}/drives/{settings.sharepoint_drive_id}/items/{padre_id}:/"
            f"{urllib.parse.quote(nombre)}:/content?@microsoft.graph.conflictBehavior=rename",
            method="PUT", headers=cabecera, data=datos)
        with urllib.request.urlopen(peticion, timeout=120):
            pass

    def mover(self, item_id: str, carpeta_id: str) -> None:
        self._pedir("PATCH", f"/items/{item_id}?@microsoft.graph.conflictBehavior=rename",
                    {"parentReference": {"id": carpeta_id}})


class Local:
    """Misma interfaz que `Graph` sobre el disco: los id son rutas absolutas."""

    RECIENTE = 5  # segundos: un fichero que aún se está copiando no se toca

    def __init__(self, base: str | None = None):
        self.base = Path(base or settings.carpeta_entrada).resolve()

    def raiz(self) -> str:
        self.base.mkdir(parents=True, exist_ok=True)
        return str(self.base)

    def _dentro(self, ruta: str) -> Path:
        destino = Path(ruta).resolve()
        if destino != self.base and self.base not in destino.parents:
            raise AppError("RUTA_INVALIDA", "Ruta fuera de la carpeta de entrada", 400)
        return destino

    def hijos(self, item_id: str | None) -> list[dict]:
        carpeta = self._dentro(item_id) if item_id else Path(self.raiz())
        if not carpeta.is_dir():
            return []
        ahora, salida = time.time(), []
        for h in sorted(carpeta.iterdir()):
            if h.name.startswith((".", "~$")) or h.suffix == ".tmp":
                continue
            if h.is_dir():
                salida.append({"id": str(h), "name": h.name, "folder": {}})
            elif h.is_file() and ahora - h.stat().st_mtime > self.RECIENTE:
                salida.append({"id": str(h), "name": h.name, "file": {}})
        return salida

    def descargar(self, item: dict) -> bytes:
        return self._dentro(item["id"]).read_bytes()

    def subcarpeta(self, padre_id: str, nombre: str) -> str:
        carpeta = self._dentro(padre_id) / nombre
        carpeta.mkdir(exist_ok=True)
        return str(carpeta)

    @staticmethod
    def _libre(destino: Path) -> Path:
        n = 1
        while destino.exists():  # como conflictBehavior=rename de Graph
            destino = destino.with_name(f"{destino.stem.split(' (')[0]} ({n}){destino.suffix}")
            n += 1
        return destino

    def mover(self, item_id: str, carpeta_id: str) -> None:
        origen = self._dentro(item_id)
        origen.replace(self._libre(self._dentro(carpeta_id) / origen.name))

    def subir(self, padre_id: str, nombre: str, datos: bytes) -> None:
        destino = self._libre(self._dentro(padre_id) / nombre)
        temporal = destino.with_suffix(destino.suffix + ".tmp")
        temporal.write_bytes(datos)
        temporal.replace(destino)


def _usuario_de(nombre: str) -> dict | None:
    """El nombre de la carpeta no es una identidad fiable: con dos coincidencias se avisa y no
    se sube nada (nunca se adivina). Sin coincidencia tampoco: un documento no se adjudica al
    admin por el nombre de una carpeta."""
    with tx() as conexion:
        filas = conexion.execute(SQL["usuarios_por_nombre"], {"nombre": nombre}).fetchall()
        if len(filas) > 1:
            log.error("sharepoint_nombre_ambiguo", extra={"detalle": nombre})
            return None
        return filas[0] if filas else None


def _enlazar(doc_id, item_id: str) -> None:
    with tx() as conexion:
        conexion.execute(SQL["doc_meta_set"], {"id": doc_id, "ruta": ["sharepoint", "item"],
                                               "valor": json.dumps(item_id)})


def _transcrito(item_id: str) -> tuple[bytes, str] | None | bool:
    """PDF transcrito del documento enlazado; None si aún está en cola o falló (se espera);
    False si el documento ya no existe."""
    with tx() as conexion:
        fila = conexion.execute(SQL["doc_por_sharepoint_item"], {"item": item_id}).fetchone()
        if not fila:
            return False
        if fila["estado"] in ("pendiente", "ocr_procesando") or fila["ocr_error"]:
            return None
        doc = conexion.execute(SQL["doc_por_id"], {"id": fila["id"]}).fetchone()
        return export.transcrito(conexion, doc, {"usuario_id": fila["creado_por"]}, None)


def crear_carpeta(nombre: str, graph=None, usuario: dict | None = None) -> str:
    """Carpeta personal `<SHAREPOINT_CARPETA>/<nombre>` con sus subcarpetas. Idempotente.
    Con `usuario`, el nombre tiene que ser el suyo: si no, sus documentos no podrían serlo."""
    nombre = (nombre or "").strip()
    if not graph and not (configurado() or settings.carpeta_entrada):
        raise AppError("ENTRADA_NO_CONFIGURADA",
                       "Ni SharePoint ni CARPETA_ENTRADA están configurados en el servidor", 503)
    if not nombre or len(nombre) > 100 or set(nombre) & PROHIBIDOS or nombre.startswith("."):
        raise AppError("NOMBRE_INVALIDO", "Nombre de carpeta no válido", 422)
    if usuario:
        nombre_usuario = documents.nombre_de(usuario)
        suyos = {nombre_usuario.lower(), (usuario.get("nombre") or "").strip().lower()} - {""}
        if nombre.lower() not in suyos:
            raise AppError("NOMBRE_NO_COINCIDE", f"La carpeta debe llamarse «{nombre_usuario}»: "
                           "si no, los documentos no serían tuyos", 422)
    graph = graph or fuente()
    try:
        carpeta = graph.subcarpeta(graph.raiz(), nombre)
        for sub in (EN_COLA, TRANSCRITOS, FINALIZADOS):
            graph.subcarpeta(carpeta, sub)
    except PermissionError as error:
        log.error("carpeta_entrada_sin_permiso", extra={"detalle": str(error)})
        raise AppError("CARPETA_SIN_PERMISO", "El servidor no puede escribir en la carpeta de "
                       "entrada (CARPETA_ENTRADA): revisa sus permisos", 500) from error
    return nombre


def mi_carpeta(usuario: dict, graph=None) -> dict | None:
    """Carpeta personal del usuario y su contenido, o None. Es suya la carpeta con su nombre
    completo o su nombre: la misma regla que decide de quién son los documentos al subirlos."""
    if not graph and not (configurado() or settings.carpeta_entrada):
        return None
    graph = graph or fuente()
    nombres = {documents.nombre_de(usuario).lower(), (usuario.get("nombre") or "").lower()} - {""}
    for carpeta in graph.hijos(None):
        if "folder" not in carpeta or carpeta["name"].strip().lower() not in nombres:
            continue
        hijos = graph.hijos(carpeta["id"])
        subs = {h["name"]: h["id"] for h in hijos if "folder" in h}
        ficheros = lambda i: [h["name"] for h in graph.hijos(i) if "file" in h] if i else []
        return {"nombre": carpeta["name"], "ruta": ruta_visible(carpeta["name"]),
                "url": carpeta.get("webUrl"),  # solo SharePoint: se abre en el navegador
                "nuevos": [h["name"] for h in hijos if "file" in h],
                **{k: ficheros(subs.get(k)) for k in (EN_COLA, TRANSCRITOS, FINALIZADOS)}}
    return None


def sondear(graph, usuario_de=_usuario_de, subir=documents.registrar_subida,
            enlazar=_enlazar, transcrito=_transcrito) -> int:
    """Una pasada por carpeta de persona: sube los ficheros nuevos a la cola y entrega los ya
    transcritos. Devuelve cuántos subió."""
    subidos = 0
    for carpeta in graph.hijos(None):
        if "folder" not in carpeta:
            continue
        persona = carpeta["name"].strip()
        hijos = graph.hijos(carpeta["id"])
        nuevos = [h for h in hijos if "file" in h and h["name"].lower().endswith(EXTENSIONES)]
        if nuevos:
            usuario = usuario_de(persona)
            if not usuario:
                log.error("sharepoint_sin_usuario", extra={"detalle": persona})
                nuevos = []
        for item in nuevos:
            destino = EN_COLA
            try:
                doc = subir(item["name"], graph.descargar(item), True, usuario, None,
                            subido_por=persona, origen="sharepoint")
                enlazar(doc["id"], item["id"])
                subidos += 1
            except AppError as error:
                # Duplicado: ya está en la app, se archiva. Formato o tamaño: a Rechazados.
                destino = FINALIZADOS if error.code == "DOCUMENTO_DUPLICADO" else RECHAZADOS
                log.info("sharepoint_rechazado", extra={"detalle": f"{item['name']}: {error.code}"})
            graph.mover(item["id"], graph.subcarpeta(carpeta["id"], destino))
        cola_id = next((h["id"] for h in hijos if "folder" in h and h["name"] == EN_COLA), None)
        for item in graph.hijos(cola_id) if cola_id else []:
            if "file" not in item:
                continue
            try:
                hecho = transcrito(item["id"])
                if hecho is None:
                    continue  # sigue en cola o falló: se reintenta desde la app
                if hecho:
                    pdf, nombre = hecho
                    graph.subir(graph.subcarpeta(carpeta["id"], TRANSCRITOS), nombre, pdf)
                graph.mover(item["id"], graph.subcarpeta(carpeta["id"], FINALIZADOS))
            except Exception:  # noqa: BLE001 - uno roto no frena al resto; se reintenta
                log.exception("sharepoint_entrega_fallida")
    if subidos:
        cola.despertar.set()
    return subidos


def fuente():
    """SharePoint si está configurado; si no, la carpeta local."""
    return Graph() if configurado() else Local()


def _bucle(parar: threading.Event) -> None:
    graph = fuente()
    espera = settings.sharepoint_sondeo_seg if configurado() else settings.carpeta_sondeo_seg
    while not parar.is_set():
        try:
            sondear(graph)
        except Exception:  # noqa: BLE001 - red, Graph o disco caídos: el fichero sigue allí
            log.exception("entrada_sondeo_fallido")
        parar.wait(espera)


def configurado() -> bool:
    return all((settings.sharepoint_tenant_id, settings.sharepoint_client_id,
                settings.sharepoint_client_secret, settings.sharepoint_drive_id))


def ruta_visible(nombre: str) -> str:
    base = settings.sharepoint_carpeta if configurado() else settings.carpeta_entrada
    return f"{base}/{nombre}"


def arrancar() -> None:
    global _parar
    if configurado() or settings.carpeta_entrada:
        _parar = threading.Event()  # nuevo en cada arranque: uno parado antes no lo frena
        threading.Thread(target=_bucle, args=(_parar,), name="entrada", daemon=True).start()
        log.info("entrada_activa", extra={"detalle": "sharepoint" if configurado()
                                          else settings.carpeta_entrada})


def detener() -> None:
    _parar.set()
