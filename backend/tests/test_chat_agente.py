from types import SimpleNamespace

import pytest

from app.core.errors import AppError
from app.services import chat_agente


def test_catalogo_solo_consultas_de_lectura():
    nombres = [c["nombre"] for c in chat_agente.CATALOGO]
    assert len(nombres) == len(set(nombres))
    assert set(nombres) == set(chat_agente.MANEJADORES)
    assert all(c["descripcion"] for c in chat_agente.CATALOGO)
    assert "DROP" not in chat_agente.catalogo_para_prompt().upper()


def test_consulta_fuera_del_catalogo_se_rechaza():
    peticion = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(bd_disponible=True)))
    with pytest.raises(AppError) as fallo:
        chat_agente.ejecutar("borrar_todo", {}, {"usuario_id": None}, peticion)
    assert fallo.value.code == "IA_CONSULTA_DESCONOCIDA"


def test_parametros_que_no_son_objeto_se_rechazan():
    peticion = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(bd_disponible=True)))
    with pytest.raises(AppError) as fallo:
        chat_agente.ejecutar("buscar_documentos", ["x"], {"usuario_id": None}, peticion)
    assert fallo.value.code == "IA_PARAMETROS"
