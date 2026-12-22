"""OCR: la llamada a Ollama prueba las bases del host cuando la configurada no tiene red.

En Docker rootless `host.docker.internal` no resuelve; el OCR debe caer a 10.0.2.2 y recordar
la base que responde. Se prueba sin modelo: `urlopen` es falso.
"""

import io
import json
import sys
import types
import urllib.error
import urllib.request

import pytest

from app.core.config import settings
from app.services import ocr


def _responde(texto: str) -> io.BytesIO:
    return io.BytesIO(json.dumps({"response": texto}).encode())


@pytest.fixture(autouse=True)
def _limpio(monkeypatch):
    monkeypatch.setattr(settings, "ocr_mock", False)
    monkeypatch.setattr(ocr, "_ACTIVA", None)


def test_cae_a_la_base_del_host_si_la_configurada_no_resuelve(monkeypatch):
    monkeypatch.setattr(settings, "ollama_url", "http://no-resuelve:11434")
    vistas = []

    def urlopen(peticion, timeout=None):
        vistas.append(peticion.full_url)
        if "no-resuelve" in peticion.full_url:
            raise urllib.error.URLError("Name or service not known")
        return _responde("hola")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    _, texto = ocr.leer(b"png")

    assert texto == "hola"
    assert vistas[0].startswith("http://no-resuelve:11434")
    assert vistas[1] == "http://host.docker.internal:11434/api/generate"
    assert ocr._ACTIVA == "http://host.docker.internal:11434"


def test_recuerda_la_base_que_respondio(monkeypatch):
    monkeypatch.setattr(settings, "ollama_url", "http://no-resuelve:11434")
    vistas = []

    def urlopen(peticion, timeout=None):
        vistas.append(peticion.full_url)
        if "no-resuelve" in peticion.full_url:
            raise urllib.error.URLError("Connection refused")
        return _responde("hola")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    ocr.leer(b"png")
    vistas.clear()
    ocr.leer(b"png")

    assert len(vistas) == 1  # la primera base probada ya es la buena: no vuelve a fallar
    assert vistas[0].startswith("http://host.docker.internal")


def test_un_404_no_prueba_otras_bases(monkeypatch):
    monkeypatch.setattr(settings, "ollama_url", "http://ollama:11434")
    vistas = []

    def urlopen(peticion, timeout=None):
        vistas.append(peticion.full_url)
        raise urllib.error.HTTPError(peticion.full_url, 404, "Not Found", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    with pytest.raises(urllib.error.HTTPError):
        ocr.leer(b"png")

    assert vistas == ["http://ollama:11434/api/generate"]  # el modelo falta: no es la red


def test_pasarela_es_el_host_visto_desde_el_contenedor(monkeypatch):
    # Red de Compose 172.19.0.0/16: la pasarela no es 172.17.0.1 (Docker por defecto).
    tabla = io.StringIO("Iface\tDestination\tGateway\tFlags\n"
                        "eth0\t00000000\t010013AC\t0003\n")
    monkeypatch.setattr("builtins.open", lambda *a, **k: tabla)

    assert ocr._pasarela() == "http://172.19.0.1:11434"


def test_sin_proc_net_route_no_hay_pasarela(monkeypatch):
    def falla(*a, **k):
        raise OSError("no existe")

    monkeypatch.setattr("builtins.open", falla)
    assert ocr._pasarela() is None


PUNTOS = [[0, 0], [100, 0], [100, 10], [0, 10]]


def test_localizar_aviso_con_lectura_parecida(monkeypatch):
    # El aviso rara vez coincide letra a letra: se acepta el tramo de línea más parecido.
    monkeypatch.setattr(ocr, "_lineas", lambda png: [(PUNTOS, "Peres", 0.9)])
    assert ocr.localizar(b"png", None, 1, "Perez") == {"x": 0.0, "y": 0, "ancho": 100.0, "alto": 10.0}


def test_localizar_sin_parecido_suficiente(monkeypatch):
    monkeypatch.setattr(ocr, "_lineas", lambda png: [(PUNTOS, "Otra cosa", 0.9)])
    assert ocr.localizar(b"png", None, 1, "Pérez") is None


def test_localizar_texto_muy_corto_no_busca(monkeypatch):
    monkeypatch.setattr(ocr, "_lineas", lambda png: [(PUNTOS, "zz", 0.9)])
    assert ocr.localizar(b"png", None, 1, "ab") is None


def _png_tam(ancho: int, alto: int) -> bytes:
    return (b"\x89PNG\r\n\x1a\n" + b"\x00" * 8 + ancho.to_bytes(4, "big")
            + alto.to_bytes(4, "big") + b"\x00" * 8)


def _linea(y: int, texto: str = "Tarragona"):
    return ([[0, y], [100, y], [100, y + 10], [0, y + 10]], texto, 0.9)


def test_lineas_pasa_unclip_ratio_a_rapidocr(monkeypatch):
    llamadas = []

    class FalsoRapid:
        def __call__(self, png, **kwargs):
            llamadas.append(kwargs)
            return [[[[0, 0], [10, 0], [10, 10], [0, 10]], "x", 0.9]], None

    monkeypatch.setitem(sys.modules, "rapidocr_onnxruntime",
                        types.SimpleNamespace(RapidOCR=FalsoRapid))
    monkeypatch.setattr(ocr, "_LINEAS", {})

    assert ocr._lineas(b"png", 2.2)[0][1] == "x"
    assert llamadas == [{"unclip_ratio": 2.2}]


def test_localizar_varios_reintenta_con_otra_expansion_si_falta_la_linea(monkeypatch):
    # Con la expansión por defecto (rapidocr 1.4.4) falta la línea de «asociaciones.».
    llamadas = []

    def lineas(png, ratio=1.6):
        llamadas.append(ratio)
        if ratio == 1.6:
            return [
                _linea(730, "Dicha asociaciontienepresidente,secretario,vocales,etc."),
                _linea(815, "comodirigirsealregistrodeasociacionesodirectamenteexaminar"),
            ]
        return [_linea(716, "Alega que es una asociacion, debidamente inscrita en el registro de asociaciones.")]

    monkeypatch.setattr(ocr, "_lineas", lineas)
    pista = {"pos": 0.7199, "antes": "debidamente inscrita en el registro de",
             "despues": "Dicha asociación tiene presidente, secretario, vocales,"}

    caja = ocr.localizar(_png_tam(100, 1000), None, 1, "asociaciones.", pista)

    assert caja["y"] == 716
    assert llamadas == [1.6, 2.2]


def test_localizar_repetida_usa_la_posicion_de_la_pista(monkeypatch):
    monkeypatch.setattr(ocr, "_lineas", lambda png: [_linea(100), _linea(900)])
    png = _png_tam(100, 1000)
    assert ocr.localizar(png, None, 1, "Tarragona", {"pos": 0.12})["y"] == 100
    assert ocr.localizar(png, None, 1, "Tarragona", {"pos": 0.92})["y"] == 900


def test_localizar_numero_repetido_usa_la_pista(monkeypatch):
    monkeypatch.setattr(ocr, "_lineas",
                        lambda png: [_linea(100, "Importe 25"), _linea(900, "Importe 25")])
    png = _png_tam(100, 1000)
    assert ocr.localizar(png, None, 1, "25", {"pos": 0.92})["y"] == 900


def test_localizar_evalua_aproximadas_cerca_de_la_posicion_aunque_haya_exacta_lejana(monkeypatch):
    monkeypatch.setattr(ocr, "_lineas",
                        lambda png: [_linea(100, "asociaciones"), _linea(700, "asocaciones")])
    png = _png_tam(100, 1000)

    assert ocr.localizar(png, None, 1, "asociaciones", {"pos": 0.72})["y"] == 700
    assert ocr.localizar(png, None, 1, "asociaciones")["y"] == 100


def test_localizar_prefiere_palabra_exacta_si_esta_muy_cerca_de_la_posicion(monkeypatch):
    monkeypatch.setattr(ocr, "_lineas", lambda png: [
        _linea(700, "debidamente inscrita en el registro de asociaciones"),
        _linea(720, "Dicha asociación tiene presidente"),
    ])

    caja = ocr.localizar(_png_tam(100, 1000), None, 1, "asociaciones", {"pos": 0.72})

    assert caja["y"] == 700


def test_localizar_contexto_cruza_linea_y_descarta_singular_parecido(monkeypatch):
    lineas = [
        _linea(690, "debidamente inscrita en el registro de asociaciones."),
        _linea(720, "Dicha asociación tiene presidente, secretario, vocales"),
    ]
    monkeypatch.setattr(ocr, "_lineas", lambda png: lineas)
    pista = {"pos": 0.72, "antes": "debidamente inscrita en el registro de",
             "despues": "Dicha asociación tiene presidente"}

    assert ocr.localizar(_png_tam(100, 1000), None, 1, "asociaciones.", pista)["y"] == 690


def test_localizar_capa_desambigua_repetida_con_contexto_entre_lineas():
    texto = "\n".join(["cabecera"] * 68 + [
        "debidamente inscrita en el registro de asociaciones",
        "Dicha asociación tiene presidente secretario vocales",
        "registro de asociaciones tiene otra mención",
    ])
    alto = 1000

    class TextPage:
        def count_chars(self):
            return len(texto)

        def get_charbox(self, i):
            linea = texto.count("\n", 0, i)
            inicio = texto.rfind("\n", 0, i) + 1
            x, arriba = (i - inicio) * 5, alto - linea * 10
            return x, arriba - 8, x + 4, arriba

    normalizado, mapa = ocr._norm_mapa(texto)
    datos = (TextPage(), normalizado, mapa, alto, 1.0,
             ocr._tokens_mapa(texto, normalizado, mapa))
    pista = {"pos": 0.70, "antes": "debidamente inscrita en el registro de",
             "despues": "Dicha asociación tiene presidente"}

    assert ocr._localizar_capa(datos, "asociaciones", pista)["y"] == 680


def test_localizar_sin_linea_correcta_no_marca_otra_palabra(monkeypatch):
    # Salida de rapidocr 1.4.4: sin espacios y sin la línea que contiene «asociaciones.».
    monkeypatch.setattr(ocr, "_lineas", lambda png: [
        _linea(160, "asociaciones,pueslademandadaeraunaasociaciondebidamenteinscrita.Destacoque"),
        _linea(730, "Dicha asociaciontienepresidente,secretario,vocales,etc.La demandante"),
        _linea(745, "nombre,apellidos,DNlydomicilioatodoslosmiembrosdelaasociacionatravesdel"),
    ])
    pista = {"pos": 0.7199, "antes": "debidamente inscrita en el registro de",
             "despues": "Dicha asociación tiene presidente, secretario, vocales,"}

    assert ocr.localizar(_png_tam(100, 1000), None, 1, "asociaciones.", pista) is None


def test_localizar_contexto_funde_palabras_y_mantiene_literal_cerca(monkeypatch):
    monkeypatch.setattr(ocr, "_lineas", lambda png: [
        _linea(815, "comodirigirsealregistrodeasociacionesodirectamenteexaminarlosautosdel"),
    ])
    pista = {"pos": 0.8477, "antes": "sencillo como dirigirse al registro de",
             "despues": "o directamente examinar los autos del"}

    assert ocr.localizar(_png_tam(100, 1000), None, 1, "asociaciones", pista)["y"] == 815


def test_localizar_contexto_funciona_si_rapidocr_funde_las_palabras(monkeypatch):
    monkeypatch.setattr(ocr, "_lineas", lambda png: [
        _linea(690, "debidamenteinscritaenelregistrodeasocaciones"),
        _linea(700, "Dichaasociaciontienepresidentesecretariovocales"),
    ])
    pista = {"pos": 0.70, "antes": "debidamente inscrita en el registro de",
             "despues": "Dicha asociación tiene presidente"}

    caja = ocr.localizar(_png_tam(100, 1000), None, 1, "asociaciones", pista)

    assert caja["y"] == 690


def test_localizar_varios_prefiere_imagen_con_contexto_a_capa_pdf(monkeypatch):
    monkeypatch.setattr(ocr, "_lineas", lambda png: [
        _linea(700, "Alega que es una asociación debidamente inscrita en el registro de asociaciones."),
        _linea(720, "Dicha asociación tiene presidente, secretario, vocales"),
    ])
    monkeypatch.setattr(ocr, "_localizar_capa",
                        lambda *a: {"x": 1, "y": 20, "ancho": 10, "alto": 10})
    pista = {"pos": 0.7199, "antes": "debidamente inscrita en el registro de",
             "despues": "Dicha asociación tiene presidente"}

    caja = ocr.localizar_varios(_png_tam(100, 1000), b"pdf", 1, ["asociaciones."], [pista])[0]

    assert caja["y"] == 700


def test_localizar_repetida_en_la_misma_linea_usa_las_vecinas(monkeypatch):
    puntos = [[0, 0], [400, 0], [400, 10], [0, 10]]
    monkeypatch.setattr(ocr, "_lineas",
                        lambda png: [(puntos, "contrato Tarragona y domicilio Tarragona centro", 0.9)])
    caja = ocr.localizar(b"png", None, 1, "Tarragona", {"antes": "domicilio", "despues": "centro"})
    assert caja["x"] > 0  # la segunda aparición, no la primera


def test_url_configurada_con_barra_final(monkeypatch):
    monkeypatch.setattr(settings, "ollama_url", "http://ollama:11434/")
    vistas = []

    def urlopen(peticion, timeout=None):
        vistas.append(peticion.full_url)
        return _responde("ok")

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    assert ocr.leer(b"png")[1] == "ok"
    assert vistas == ["http://ollama:11434/api/generate"]


def test_generar_reintenta_si_ollama_da_500(monkeypatch):
    import urllib.error

    from app.services import ocr
    llamadas = []

    def una(cuerpo, timeout):
        llamadas.append(1)
        if len(llamadas) < 3:
            raise urllib.error.HTTPError("http://x", 500, "Internal Server Error", {}, None)
        return {"response": "ok"}
    monkeypatch.setattr(ocr, "_generar_una", una)
    monkeypatch.setattr(ocr.time, "sleep", lambda s: None)
    assert ocr._generar({}) == {"response": "ok"} and len(llamadas) == 3


def test_generar_no_reintenta_404(monkeypatch):
    import urllib.error

    import pytest

    from app.services import ocr

    def una(cuerpo, timeout):
        raise urllib.error.HTTPError("http://x", 404, "modelo no encontrado", {}, None)
    monkeypatch.setattr(ocr, "_generar_una", una)
    with pytest.raises(urllib.error.HTTPError):
        ocr._generar({})


def _error_bucle():
    import io
    import urllib.error
    cuerpo = b'{"error":"prediction aborted, token repeat limit reached"}'
    return urllib.error.HTTPError("http://x", 500, "Internal Server Error", {}, io.BytesIO(cuerpo))


def test_bucle_no_gasta_reintentos_y_leer_sube_la_penalizacion(monkeypatch):
    from app.services import ocr
    vistos = []

    def una(cuerpo, timeout):
        vistos.append(cuerpo["options"]["repeat_penalty"])
        if cuerpo["options"]["repeat_penalty"] < 1.3:
            raise _error_bucle()
        return {"response": "texto"}
    monkeypatch.setattr(ocr.settings, "ocr_mock", False)
    monkeypatch.setattr(ocr, "_generar_una", una)
    assert ocr.leer(b"png")[1] == "texto"
    assert vistos == [1.05, 1.3]  # un intento normal y uno con más penalización, sin reintentos genéricos


def test_pagina_en_bucle_queda_para_revisar_y_no_tumba_el_documento(monkeypatch):
    from app.services import ocr

    def una(cuerpo, timeout):
        raise _error_bucle()
    monkeypatch.setattr(ocr.settings, "ocr_mock", False)
    monkeypatch.setattr(ocr, "_generar_una", una)
    monkeypatch.setattr(ocr, "contraste", lambda png: 200)
    monkeypatch.setattr(ocr, "calentar", lambda png: None)
    r = ocr.procesar_pagina({"png": b"x", "capa": "", "ancho": 10, "alto": 10}, 3, True, None)
    assert r["estado"] == "revisar" and r["texto"] == "" and r["avisos"][0]["tipo"] == "ocr_bucle"
