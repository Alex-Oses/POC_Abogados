from fastapi.testclient import TestClient

from app.db.queries import SQL
from app.main import app

# Sin `with` no se ejecuta el lifespan: sirve para comprobar lo que no toca la BD.
cliente = TestClient(app)


def test_sin_token_es_401_antes_de_la_bd():
    respuesta = cliente.get("/api/v1/user/me")
    assert respuesta.status_code == 401
    assert respuesta.json() == {
        "error": {
            "code": "SESSION_NOT_FOUND",
            "message": "La sesión no existe o ha caducado",
        }
    }


def test_health_sin_bd_es_503():
    # E-58: con DATABASE_TEST_URL, los tests de auth ya ejecutaron el lifespan y
    # `app.state.bd_disponible` queda en True. Aislamos el estado para que este
    # test compruebe el modo degradado sin depender del orden de ejecución.
    estado_anterior = getattr(cliente.app.state, "bd_disponible", False)
    cliente.app.state.bd_disponible = False
    try:
        respuesta = cliente.get("/health")
        assert respuesta.status_code == 503
        assert respuesta.json()["bd"] is False
    finally:
        cliente.app.state.bd_disponible = estado_anterior


def test_todas_las_consultas_estan_cargadas():
    esperadas = {
        "usuario_por_email",
        "sesion_por_token",
        "crear_sesion",
        "desalojar_sesiones",
        "tocar_sesion",
        "revocar_sesion",
        "revocar_sesiones_usuario",
        "actualizar_password",
        "password_hash_por_id",
        "listar_usuarios",
        "usuario_por_id",
        "actualizar_usuario",
        "borrar_roles",
        "agregar_rol",
        "sembrar_admin",
        "insertar",
    }
    assert esperadas <= set(SQL)


def test_tiempos_ocr_ordenados_por_pagina():
    from app.services.documents import _tiempos_ocr

    class Conexion:
        def execute(self, *_args, **_kwargs):
            return self

        def fetchone(self):
            return {"paginas": {"2": {"tiempo": 7.5}, "1": {"tiempo": 3}, "3": {"x": 1}}}

    assert _tiempos_ocr(Conexion(), None) == [3, 7.5]


def test_semilla_un_usuario_por_rol_solo_en_desarrollo(monkeypatch):
    from app.services import users

    class Conexion:
        def __init__(self):
            self.llamadas = []

        def execute(self, sql, params):
            self.llamadas.append((sql, params))
            return self

        def fetchone(self):
            return {"id": 1}

    monkeypatch.setattr(users.settings, "admin_email", "admin@icat.local")
    monkeypatch.setattr(users.settings, "admin_password", "clave")

    monkeypatch.setattr(users.settings, "entorno", "desarrollo")
    conexion = Conexion()
    users.sembrar_admin(conexion)
    emails = [p["email"] for _, p in conexion.llamadas if "email" in p]
    roles = [p["rol"] for _, p in conexion.llamadas if "rol" in p]
    trabajadores = [f"trabajador{n}@icat.local" for n in range(1, 5)]
    assert emails == ["admin@icat.local", "transcriptor@icat.local", "revisor@icat.local"] + trabajadores
    assert roles == (["transcriptor", "revisor", "admin", "transcriptor", "revisor"]
                     + ["transcriptor", "revisor"] * 4)

    monkeypatch.setattr(users.settings, "entorno", "produccion")
    conexion = Conexion()
    users.sembrar_admin(conexion)
    assert [p["email"] for _, p in conexion.llamadas if "email" in p] == ["admin@icat.local"]
def test_transparencia_del_reverso_no_se_lee():
    import io

    from PIL import Image, ImageDraw

    from app.services import ocr

    def png(con_texto: bool) -> bytes:
        im = Image.new("L", (800, 1000), 245)  # papel
        d = ImageDraw.Draw(im)
        d.rectangle((100, 600, 700, 900), fill=200)  # texto del reverso transparentado
        if con_texto:
            d.rectangle((100, 100, 500, 130), fill=30)  # tinta de esta cara
        b = io.BytesIO()
        im.save(b, "PNG")
        return b.getvalue()

    limpio, blanca = ocr.sin_transparencia(png(True))
    im = Image.open(io.BytesIO(limpio))
    assert not blanca
    assert im.getpixel((300, 750)) == 255  # el reverso desaparece
    assert im.getpixel((300, 115)) == 30  # la tinta real se queda
    assert ocr.sin_transparencia(png(False))[1]  # solo transparencia: página en blanco


def test_tabla_alineada_en_columnas_sin_modelo():
    from app.services import tablas

    texto = ("Se deberá garantizar una atención mínima:\n\n"
             "Día                      Ventana de servicio normal\n"
             "Lunes                   8:00 – 15:00, 16:00 – 20:00\n"
             "Martes                   8:00 – 15:30\n\n"
             "3.3. Constitución inicial del equipo")
    t = tablas.detectar(b"", texto, lambda *_: (_ for _ in ()).throw(AssertionError("sin modelo")))
    assert len(t) == 1 and t[0]["origen"] == "columnas"
    assert (t[0]["filas"], t[0]["columnas"]) == (3, 2)
    celdas = {(c["f"], c["c"]): texto[c["inicio"]:c["fin"]] for c in t[0]["celdas"]}
    assert celdas[(1, 1)] == "8:00 – 15:00, 16:00 – 20:00"


def test_puntos_de_relleno_no_son_duda():
    from app.services import ocr

    d = ocr.diferencias("Objeto del contrato .....25\nAlcance", "Objeto del contrato ... 25\nAlcance")
    assert not any(s["diff"] for s in d)
    assert any(s["diff"] for s in ocr.diferencias("Plazo 25 días", "Plazo 26 días"))

def test_pdf_con_texto_seleccionable_no_pasa_por_el_modelo(monkeypatch):
    from app.services import ocr

    monkeypatch.setattr(ocr, "leer", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sin modelo")))
    monkeypatch.setattr(ocr, "contraste", lambda png: 200)
    capa = "Pliego de prescripciones técnicas\r\nObjeto del contrato y alcance del servicio"
    r = ocr.procesar_pagina({"png": b"x", "capa": capa, "ancho": 10, "alto": 10}, 1, True, None)
    assert r["texto"] == capa.replace("\r\n", "\n") and r["diferencias"] is None