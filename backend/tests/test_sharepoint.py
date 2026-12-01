"""Ruteo de la entrada por SharePoint con un Graph falso: sin red ni BD."""

from pathlib import Path

from app.core.errors import AppError
from app.services import sharepoint


class GraphFalso:
    def __init__(self, arbol):
        self.arbol = arbol  # {id_carpeta: [items]}; None = carpeta raíz
        self.movidos = []
        self.subidos = []

    def hijos(self, item_id):
        return self.arbol.get(item_id, [])

    def descargar(self, item):
        return item["datos"]

    def subcarpeta(self, padre_id, nombre):
        return f"{padre_id}/{nombre}"

    def mover(self, item_id, carpeta_id):
        self.movidos.append((item_id, carpeta_id))

    def subir(self, padre_id, nombre, datos):
        self.subidos.append((padre_id, nombre, datos))

    def raiz(self):
        return "R"


def test_sube_con_nombre_de_carpeta_y_archiva():
    graph = GraphFalso({
        None: [{"id": "c1", "name": "Ana López ", "folder": {}}, {"id": "x", "name": "suelto.pdf", "file": {}}],
        "c1": [{"id": "f1", "name": "a.pdf", "file": {}, "datos": b"ok"},
               {"id": "f2", "name": "dup.PDF", "file": {}, "datos": b"dup"},
               {"id": "f3", "name": "roto.pdf", "file": {}, "datos": b"mal"},
               {"id": "f4", "name": "nota.txt", "file": {}, "datos": b"-"},
               {"id": "q", "name": "en_cola", "folder": {}}],
        "q": [{"id": "e1", "name": "listo.pdf", "file": {}}, {"id": "e2", "name": "espera.pdf", "file": {}},
              {"id": "e3", "name": "borrado.pdf", "file": {}}],
    })
    llamadas = []

    def subir(nombre, datos, doble, usuario, request, subido_por, origen):
        llamadas.append((nombre, usuario["usuario_id"], subido_por, origen))
        if datos == b"dup":
            raise AppError("DOCUMENTO_DUPLICADO", "", 409)
        if datos == b"mal":
            raise AppError("FORMATO_NO_SOPORTADO", "", 415)
        return {"id": "d"}

    enlaces = []
    estados = {"e1": (b"%PDF", "listo_trans.pdf"), "e2": None, "e3": False}
    n = sharepoint.sondear(graph, usuario_de=lambda nombre: {"usuario_id": "u-" + nombre}, subir=subir,
                           enlazar=lambda d, i: enlaces.append((d, i)), transcrito=estados.get)

    assert n == 1
    assert [c[0] for c in llamadas] == ["a.pdf", "dup.PDF", "roto.pdf"]  # .txt y la raíz no
    assert all(c[1:] == ("u-Ana López", "Ana López", "sharepoint") for c in llamadas)
    assert enlaces == [("d", "f1")]
    assert graph.movidos == [("f1", "c1/en_cola"), ("f2", "c1/finalizados"), ("f3", "c1/Rechazados"),
                             ("e1", "c1/finalizados"), ("e3", "c1/finalizados")]
    assert graph.subidos == [("c1/documentos_transcritos", "listo_trans.pdf", b"%PDF")]


def test_crear_carpeta(monkeypatch):
    monkeypatch.setattr(sharepoint, "configurado", lambda: True)
    graph = GraphFalso({})
    creadas = []
    graph.subcarpeta = lambda padre, nombre: creadas.append((padre, nombre)) or f"{padre}/{nombre}"
    assert sharepoint.crear_carpeta(" Ana López ", graph) == "Ana López"
    assert creadas == [("R", "Ana López"), ("R/Ana López", "en_cola"),
                       ("R/Ana López", "documentos_transcritos"), ("R/Ana López", "finalizados")]
    for malo in ("", "a/b", "..x", "x" * 101):
        try:
            sharepoint.crear_carpeta(malo, graph)
            raise AssertionError(malo)
        except AppError as error:
            assert error.code == "NOMBRE_INVALIDO"


def test_crear_carpeta_exige_el_nombre_del_usuario(monkeypatch):
    monkeypatch.setattr(sharepoint, "configurado", lambda: True)
    graph = GraphFalso({})
    yo = {"nombre": "Ana", "apellidos": "López"}
    assert sharepoint.crear_carpeta("ana lópez", graph, usuario=yo) == "ana lópez"
    try:
        sharepoint.crear_carpeta("Otra", graph, usuario=yo)
        raise AssertionError("Otra")
    except AppError as error:
        assert error.code == "NOMBRE_NO_COINCIDE"


def test_sin_usuario_no_toca_los_ficheros():
    graph = GraphFalso({None: [{"id": "c1", "name": "Nadie", "folder": {}}],
                        "c1": [{"id": "f1", "name": "a.pdf", "file": {}, "datos": b"ok"}]})
    assert sharepoint.sondear(graph, usuario_de=lambda n: None, subir=None) == 0
    assert graph.movidos == []


def test_carpeta_local_flujo_completo(tmp_path, monkeypatch):
    """Misma pasada sobre el disco: entra, va a en_cola y al terminar se entrega."""
    local = sharepoint.Local(str(tmp_path))
    monkeypatch.setattr(sharepoint.Local, "RECIENTE", -1)  # sin esperar a que «acabe la copia»
    assert sharepoint.crear_carpeta("Ana López", local) == "Ana López"
    persona = tmp_path / "Ana López"
    (persona / "a.pdf").write_bytes(b"ok")
    (persona / "~$bloqueo.pdf").write_bytes(b"-")  # temporales de Office: se ignoran
    enlaces, listo = [], {}

    def pasar():
        return sharepoint.sondear(local, usuario_de=lambda n: {"usuario_id": "u"},
                                  subir=lambda *a, **k: {"id": "d1"},
                                  enlazar=lambda d, i: enlaces.append((d, Path(i).name)),
                                  transcrito=lambda i: listo.get(Path(i).name))

    assert pasar() == 1
    assert enlaces == [("d1", "a.pdf")] and (persona / "en_cola" / "a.pdf").exists()
    assert pasar() == 0 and (persona / "en_cola" / "a.pdf").exists()  # OCR aún sin acabar
    listo["a.pdf"] = (b"%PDF", "a_trans.pdf")
    pasar()
    assert (persona / "documentos_transcritos" / "a_trans.pdf").read_bytes() == b"%PDF"
    assert (persona / "finalizados" / "a.pdf").exists()
    assert not (persona / "en_cola" / "a.pdf").exists()


def test_local_no_sale_de_la_base(tmp_path):
    local = sharepoint.Local(str(tmp_path / "base"))
    local.raiz()
    try:
        local.hijos(str(tmp_path))
        raise AssertionError("debía rechazar")
    except AppError as error:
        assert error.code == "RUTA_INVALIDA"


def test_mi_carpeta_por_nombre(tmp_path, monkeypatch):
    monkeypatch.setattr(sharepoint.Local, "RECIENTE", -1)
    local = sharepoint.Local(str(tmp_path))
    yo = {"nombre": "Ana", "apellidos": "López"}
    assert sharepoint.mi_carpeta(yo, local) is None
    sharepoint.crear_carpeta("ana lópez", local)
    (tmp_path / "ana lópez" / "finalizados" / "a.pdf").write_bytes(b"x")
    (tmp_path / "ana lópez" / "b.pdf").write_bytes(b"x")
    c = sharepoint.mi_carpeta(yo, local)
    assert c["nombre"] == "ana lópez" and c["finalizados"] == ["a.pdf"] and c["nuevos"] == ["b.pdf"]
    assert c["en_cola"] == [] and c["url"] is None
    assert sharepoint.mi_carpeta({"nombre": "Otro"}, local) is None


def test_crear_carpeta_sin_permiso_da_error_claro():
    class SinPermiso(GraphFalso):
        def subcarpeta(self, padre, nombre):
            raise PermissionError(13, "Permission denied")
    try:
        sharepoint.crear_carpeta("Ana", SinPermiso({}))
        raise AssertionError("debía fallar")
    except AppError as error:
        assert error.code == "CARPETA_SIN_PERMISO"
