"""Extracción de datos de justicia gratuita en castellano y catalán (datos ficticios)."""

from app.services import jg
from app.services.jg import extraer


def test_nombre_e_ingresos_en_catalan_sin_irpf():
    datos = extraer({1: "Nom: Joan Prova Ficticia\nDNI 12345678Z", 2: "Ingressos: 9000 EUR"}, {})
    assert datos["solicitante"] == "Joan Prova Ficticia"
    assert datos["ingresos_anuales"] == 9000.0


def test_irpf_manda_sobre_la_linea_de_ingresos():
    textos = {1: "Ingresos: 1.000,00", 2: "Modelo 100\nBase imponible general 15.300,50"}
    assert extraer(textos, {2: "irpf"})["ingresos_anuales"] == 15300.5


def test_con_ia_mezcla_y_valida_dni(monkeypatch):
    from app.services import llm
    monkeypatch.setattr(llm, "activo", lambda: True)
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
    monkeypatch.setattr(llm, "activo", lambda: True)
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


def test_llm_modelo_arrancando_da_mensaje_claro(monkeypatch):
    import httpx
    import pytest

    from app.core.errors import AppError
    from app.services import llm
    monkeypatch.setattr(llm.settings, "llm_api_key", "x")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(504, text="Gateway Time-out"))
    with pytest.raises(AppError) as e:
        llm.chat([{"role": "user", "content": "hola"}])
    assert e.value.code == "IA_ARRANCANDO" and e.value.status == 503
