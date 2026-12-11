"""Extracción de datos de justicia gratuita en castellano y catalán (datos ficticios)."""

import json
from contextlib import contextmanager

from app.services import jg
from app.services.jg import extraer


def test_clave_de_jg_es_la_suya_y_el_chat_usa_la_general(monkeypatch):
    from app.services import llm
    monkeypatch.setattr(llm.settings, "llm_api_key", "general")
    monkeypatch.setattr(llm.settings, "llm_api_key_jg", "solo-jg")
    assert llm.clave("chat") == "general" and llm.clave("jg") == "solo-jg"
    monkeypatch.setattr(llm.settings, "llm_api_key_jg", "")  # sin la segunda, JG usa la general
    assert llm.clave("jg") == "general"


def test_nombre_e_ingresos_en_catalan_sin_irpf():
    datos = extraer({1: "Nom: Joan Prova Ficticia\nDNI 12345678Z", 2: "Ingressos: 9000 EUR"}, {})
    assert datos["solicitante"] == "Joan Prova Ficticia"
    assert datos["ingresos_anuales"] == 9000.0


def test_irpf_manda_sobre_la_linea_de_ingresos():
    textos = {1: "Ingresos: 1.000,00", 2: "Modelo 100\nBase imponible general 15.300,50"}
    assert extraer(textos, {2: "irpf"})["ingresos_anuales"] == 15300.5


def test_con_ia_mezcla_y_valida_dni(monkeypatch):
    from app.services import llm
    monkeypatch.setattr(llm, "activo", lambda *_: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: '```json\n{"resumen": "Hay DNI.", "dni": "12345678Z", '
                        '"ingresos_anuales": "9000,50", "domicilio": null}\n```')
    base = {"solicitante": "Ana Ruiz", "dni": None, "dni_valido": None, "ingresos_anuales": None,
            "miembros_unidad_familiar": None, "procedimiento": None, "domicilio": "Calle Mayor 1"}
    resumen, datos, error = jg.con_ia({1: "texto"}, base)
    assert resumen == "Hay DNI." and error is None
    assert datos["dni"] == "12345678Z" and datos["dni_valido"] is True
    assert datos["ingresos_anuales"] == 9000.5 and datos["domicilio"] == "Calle Mayor 1"
    assert datos["campos_ia"] == ["dni", "ingresos_anuales"]


def test_con_ia_no_pisa_regex_ni_acepta_tipos_raros(monkeypatch):
    from app.services import llm
    monkeypatch.setattr(llm, "activo", lambda *_: True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: '{"resumen": "x", "solicitante": "Otro Nombre", '
                        '"domicilio": {"calle": "X"}, "ingresos_anuales": "12.000", "miembros_unidad_familiar": "cuatro"}')
    base = {"solicitante": "Ana Ruiz", "dni": None, "dni_valido": None, "ingresos_anuales": None,
            "miembros_unidad_familiar": None, "procedimiento": None, "domicilio": None}
    _, datos, _ = jg.con_ia({1: "t"}, base)
    assert datos["solicitante"] == "Ana Ruiz"  # la IA no pisa lo que sacaron las regex
    assert datos["domicilio"] is None and datos["miembros_unidad_familiar"] is None
    assert datos["ingresos_anuales"] == 12000.0  # miles con punto, formato español


def test_con_ia_sin_clave_no_toca_nada(monkeypatch):
    monkeypatch.setattr(jg.llm.settings, "llm_api_key", "")
    base = {"dni": None}
    assert jg.con_ia({1: "x"}, base) == (None, base, None)


def test_con_ia_sobrevive_a_un_fallo_inesperado(monkeypatch):
    monkeypatch.setattr(jg.llm, "activo", lambda *_: True)

    def revienta(*_a, **_k):
        raise RuntimeError("gateway roto")
    monkeypatch.setattr(jg.llm, "chat", revienta)
    resumen, datos, error = jg.con_ia({1: "x"}, {"dni": None})
    assert resumen is None and error == "IA_SERVIDOR" and datos == {"dni": None}


def test_comprobar_guarda_json_sin_uuid(monkeypatch):
    """El id de la versión es un UUID de psycopg: guardarlo tal cual rompía json.dumps (500)."""
    class R:
        def __init__(self, filas=(), fila=None):
            self._filas, self._fila = filas, fila

        def fetchall(self):
            return list(self._filas)

        def fetchone(self):
            return self._fila

        def __iter__(self):
            return iter(self._filas)

    class C:
        def execute(self, sql, _p=None):
            s = str(sql)
            if "FROM versiones_documento" in s:
                return R(fila={"id": "v1"})
            if "bloques_version" in s:
                return R([{"pagina_numero": 1, "contenido": "DNI 12345678Z"}])
            if "paginas_documento" in s:
                return R([{"numero": 1, "estado": "ok"}])
            return R()

    @contextmanager
    def falso_tx():
        yield C()

    monkeypatch.setattr(jg, "tx", falso_tx)
    monkeypatch.setattr(jg.service, "obtener", lambda *_: {
        "id": "doc", "mime_type": "application/pdf", "ruta_almacenamiento": "x", "metadatos_extras": {}})
    monkeypatch.setattr(jg.audit, "registrar", lambda *a, **k: None)
    monkeypatch.setattr(jg.llm, "activo", lambda *_: False)
    resultado = jg.comprobar("doc", {"usuario_id": "u"}, None)
    assert isinstance(resultado["version_id"], str)
    json.dumps(resultado)  # no debe lanzar


def test_reutiliza_el_resumen_solo_con_la_misma_transcripcion(monkeypatch):
    monkeypatch.setattr(jg.llm, "activo", lambda *_: False)
    assert jg._reutilizable({"version_id": "v1"}, "v1", False)
    assert not jg._reutilizable({"version_id": "v1"}, "v2", False)
    assert not jg._reutilizable({"version_id": "v1"}, "v1", True)
    assert not jg._reutilizable({"version_id": "v1", "ia_pendiente": True}, "v1", False)


def test_solo_regex_no_llama_a_la_ia(monkeypatch):
    """El primer paso de la interfaz: documentos y datos ya, resumen pendiente."""
    llamadas = []

    @contextmanager
    def falso_tx():
        yield type("C", (), {"execute": lambda *a, **k: None})()

    monkeypatch.setattr(jg, "tx", falso_tx)
    monkeypatch.setattr(jg.service, "obtener", lambda *_: {"id": "doc", "metadatos_extras": {}})
    monkeypatch.setattr(jg, "_analizar", lambda *_: ({"datos": {"dni": None}, "documentos": [],
                                                    "faltan": [], "completo": True}, {}, {}, "v1"))
    monkeypatch.setattr(jg, "con_ia", lambda *a: llamadas.append(a) or (None, {}, None))
    monkeypatch.setattr(jg.audit, "registrar", lambda *a, **k: None)
    resultado = jg.comprobar("doc", {"usuario_id": "u"}, None, solo_regex=True)
    assert resultado["ia_pendiente"] is True and resultado["resumen"] is None
    assert not llamadas


def test_completar_con_ia_traga_cualquier_fallo(monkeypatch):
    """Es una tarea de fondo: si revienta, solo queda el aviso de IA, nunca un 500."""
    def revienta(*_a, **_k):
        raise RuntimeError("modelo roto")
    monkeypatch.setattr(jg, "comprobar", revienta)
    jg.completar_con_ia("doc", {"usuario_id": "u"}, None)  # no debe lanzar


def test_reintenta_si_estaba_desactivada_y_ahora_hay_clave(monkeypatch):
    monkeypatch.setattr(jg.llm, "activo", lambda *_: True)
    assert not jg._reutilizable({"version_id": "v1", "ia_error": "IA_DESACTIVADA"}, "v1", False)
    assert jg._reutilizable({"version_id": "v1", "ia_error": "IA_SERVIDOR"}, "v1", False)


def test_texto_ia_prioriza_las_paginas_con_datos():
    textos = {n: "relleno " * 2000 for n in range(1, 6)}
    textos[40] = "Nomina total devengado 1.500,00"
    texto = jg._texto_ia(textos, {40: "nomina", 1: None})
    assert texto.startswith("--- Página 40 ---")  # la nómina del final llega primero
    assert "Nomina total devengado" in texto


def test_con_ia_manda_esas_paginas_al_modelo(monkeypatch):
    visto = {}

    def falso(mensajes, **_k):
        visto["texto"] = mensajes[1]["content"]
        return '{"resumen": "ok"}'
    monkeypatch.setattr(jg.llm, "activo", lambda *_: True)
    monkeypatch.setattr(jg.llm, "chat", falso)
    resumen, _, error = jg.con_ia({1: "relleno " * 2000, 40: "Nomina total devengado"},
                                  {"dni": None}, {1: None, 40: "nomina"})
    assert resumen == "ok" and error is None
    assert "--- Página 40 ---" in visto["texto"]


def test_no_aplica_quita_la_falta_y_el_requerimiento():
    resultado = {"documentos": [
        {"tipo": "dni", "nombre": "DNI / NIE", "requerido": True, "estado": "presente", "aplica": True},
        {"tipo": "nomina", "nombre": "Nóminas (12 meses)", "requerido": True, "estado": "falta",
         "aplica": False}]}
    jg._derivar(resultado)
    assert resultado["completo"] is True and resultado["requerimiento"] is None

    resultado["documentos"][1]["aplica"] = True
    jg._derivar(resultado)
    assert resultado["completo"] is False
    assert "Nóminas (12 meses)" in resultado["requerimiento"]


def test_lo_corregido_a_mano_manda_sobre_la_ia_y_valida_el_dni():
    datos = {"solicitante": "Ana Ruiz", "dni": None, "dni_valido": None, "ingresos_anuales": None,
             "miembros_unidad_familiar": None, "procedimiento": None, "domicilio": None,
             "campos_ia": ["dni", "ingresos_anuales"]}
    jg._aplicar_manual(datos, {"dni": "12345678Z", "ingresos_anuales": 9000.5})
    assert datos["dni"] == "12345678Z" and datos["dni_valido"] is True
    assert datos["ingresos_anuales"] == 9000.5
    assert datos["campos_manual"] == ["dni", "ingresos_anuales"]
    assert datos["campos_ia"] == []  # deja de atribuirse a la IA lo que se corrigió
    # Un valor vacío explícito borra el dato mal extraído.
    jg._aplicar_manual(datos, {"dni": None})
    assert datos["dni"] is None and datos["dni_valido"] is None


def test_llm_modelo_arrancando_da_mensaje_claro(monkeypatch):
    import httpx
    import pytest

    from app.core.errors import AppError
    from app.services import llm
    monkeypatch.setattr(llm.settings, "llm_api_key", "x")
    monkeypatch.setattr(httpx, "stream", lambda *a, **k: _Resp(504, ["Gateway Time-out"]))
    with pytest.raises(AppError) as e:
        llm.chat([{"role": "user", "content": "hola"}])
    assert e.value.code == "IA_SERVIDOR" and e.value.status == 503
    assert "no es un fallo de la aplicación" in e.value.message.lower()


class _Resp:
    """Respuesta de httpx.stream simulada (context manager con iter_lines)."""

    def __init__(self, status, lineas):
        self.status_code, self._lineas = status, lineas

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return "".join(self._lineas).encode()

    def iter_lines(self):
        return iter(self._lineas)


def test_llm_lee_streaming_y_quita_think(monkeypatch):
    import httpx

    from app.services import llm
    monkeypatch.setattr(llm.settings, "llm_api_key", "x")
    sse = ['data: {"choices":[{"delta":{"content":"<think>pienso</think>Ho"}}]}', "",
           'data: {"choices":[{"delta":{"content":"la"}}]}', 'data: {"choices":[{"delta":{}}]}', "data: [DONE]"]
    monkeypatch.setattr(httpx, "stream", lambda *a, **k: _Resp(200, sse))
    assert llm.chat([{"role": "user", "content": "hola"}]) == "Hola"
