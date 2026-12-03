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


def test_con_ia_sin_clave_no_toca_nada():
    base = {"dni": None}
    assert jg.con_ia({1: "x"}, base) == (None, base, None)
