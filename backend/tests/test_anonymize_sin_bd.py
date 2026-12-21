"""Corregir el motivo, borrar anotaciones y sustitución manual, sin BD (conexión falsa)."""

from uuid import uuid4

import pytest

from app.core.errors import AppError
from app.db.queries import SQL
from app.services import anonymize, audit


class _Fila(dict):
    pass


class _Cursor:
    def __init__(self, filas):
        self.filas = filas

    def fetchone(self):
        return self.filas[0] if self.filas else None

    def fetchall(self):
        return list(self.filas)


class _Conexion:
    """Devuelve filas según la consulta y apunta lo que se ejecuta."""

    def __init__(self, respuestas):
        self.respuestas = respuestas
        self.ejecutadas = []

    def execute(self, sql, params=None):
        self.ejecutadas.append((sql, params))
        for fragmento, filas in self.respuestas.items():
            if fragmento in sql:
                return _Cursor(filas)
        return _Cursor([])


def _auditoria(monkeypatch):
    eventos = []
    monkeypatch.setattr(audit, "registrar",
                        lambda conexion, evento, **kw: eventos.append((evento, kw)))
    return eventos


def _docs(usuario=None):
    return {"usuario_id": usuario or uuid4()}


def test_patch_cambia_categoria_y_recalcula_sustitucion(monkeypatch):
    eventos = _auditoria(monkeypatch)
    aid, vid, cat_iban, cat_cp = uuid4(), uuid4(), uuid4(), uuid4()
    conexion = _Conexion({
        SQL["anotacion_por_id"]: [_Fila(version_id=vid, accion_aplicada="etiqueta",
                                         decision_revisor=None, documento_id=uuid4())],
        "FROM anotaciones_entidad a JOIN categorias_sensibles": [
            _Fila(texto_sustitucion="[IBAN]", texto_original="08001",
                  observaciones_revisor=None, categoria_id=cat_iban, codigo="IBAN")],
        SQL["revision_en_proceso_version"]: [_Fila(id=uuid4())],
        "SELECT codigo FROM categorias_sensibles": [_Fila(codigo="CP")],
    })

    salida = anonymize.decidir(conexion, aid, {"decision_revisor": "modificado",
                                               "categoria_id": cat_cp}, _docs(), None)

    actualizar = next(p for s, p in conexion.ejecutadas if s == SQL["anotacion_actualizar"])
    assert actualizar["categoria_id"] == cat_cp
    assert actualizar["sustitucion"] == "[CP]"
    assert salida["categoria"] == "CP"
    assert eventos[0][0] == "ENTIDAD_REVISADA"
    assert eventos[0][1]["detalle"]["categoria"] == "CP"


def test_borrar_elimina_y_audita(monkeypatch):
    eventos = _auditoria(monkeypatch)
    aid, vid, did = uuid4(), uuid4(), uuid4()
    conexion = _Conexion({
        SQL["anotacion_por_id"]: [_Fila(version_id=vid, documento_id=did)],
        SQL["revision_en_proceso_version"]: [_Fila(id=uuid4())],
    })

    anonymize.borrar(conexion, aid, _docs(), None)

    assert any(s == SQL["anotacion_borrar"] and p == {"id": aid} for s, p in conexion.ejecutadas)
    assert eventos[0][0] == "ENTIDAD_ELIMINADA"
    assert eventos[0][1]["detalle"]["documento_id"] == str(did)


def test_borrar_sin_revision_abierta_no_toca_nada(monkeypatch):
    _auditoria(monkeypatch)
    conexion = _Conexion({
        SQL["anotacion_por_id"]: [_Fila(version_id=uuid4(), documento_id=uuid4())],
    })
    with pytest.raises(AppError) as error:
        anonymize.borrar(conexion, uuid4(), _docs(), None)
    assert error.value.status == 409
    assert not any(s == SQL["anotacion_borrar"] for s, _ in conexion.ejecutadas)


def test_alta_manual_respeta_la_sustitucion_escrita(monkeypatch):
    _auditoria(monkeypatch)
    bloque, version, categoria = uuid4(), uuid4(), uuid4()
    conexion = _Conexion({
        "FROM version_bloques vb": [_Fila(id=bloque, pagina_numero=1, contenido="El CP 08001 consta")],
        "SELECT codigo FROM categorias_sensibles": [_Fila(codigo="CP")],
        SQL["revision_en_proceso_version"]: [_Fila(id=uuid4())],
        SQL["anotacion_insertar"]: [_Fila(id=uuid4())],
    })
    doc = {"v_tipo": "anonimizado_ia", "v_id": version}

    anonymize.crear_manual(conexion, doc, {
        "bloque_id": bloque, "categoria_id": categoria, "inicio_offset": 6, "fin_offset": 11,
        "accion_aplicada": "etiqueta", "texto_sustitucion": "Código postal"}, _docs(), None)

    insertar = next(p for s, p in conexion.ejecutadas if s == SQL["anotacion_insertar"])
    assert insertar["sustitucion"] == "Código postal"
    assert insertar["texto"] == "08001"


def test_censurar_mantiene_la_longitud_del_original():
    """«censurar» guarda un █ por carácter: una entidad de 4.000 necesita TEXT, no 500."""
    texto = "x" * 4000
    assert anonymize.sustitucion("censurar", texto, "NOMBRE_PERSONA", {}) == "█" * 4000


def test_detectar_mezcla_las_categorias_de_regla(monkeypatch):
    class _Motor:
        def analyze(self, **_):
            return []

    monkeypatch.setattr(anonymize, "motor", lambda: _Motor())
    hallazgos = anonymize.detectar("Sexo: mujer\nAfiliada al sindicato CCOO")
    assert [(h["entidad"], h["score"]) for h in hallazgos] == [
        ("SEXO", 0.9), ("SINDICATO", 0.85),
    ]


def test_coincidencias_tolera_tildes_mayusculas_y_espacios():
    texto = "Nombre: MARIA LOPEZ\nGARCÍA y María López García"
    assert [texto[a:b] for a, b in anonymize._coincidencias(texto, "María López García")] == [
        "MARIA LOPEZ\nGARCÍA", "María López García",
    ]
    assert anonymize._coincidencias("María López", "María López García") == []
    assert anonymize._coincidencias("", "María López García") == []


def test_ignora_etiquetas_de_campo_y_pasaporte_como_persona(monkeypatch):
    """Presidio confunde «Orientación», «Teléfono» o «Matrícula» con nombres/direcciones,
    y un pasaporte sin etiqueta con un nombre: no deben quedar como falsos positivos."""
    from types import SimpleNamespace

    texto = ("Orientación sexual: heterosexual\nTeléfono de contacto: 600123456\n"
             "Matrícula: 9043BCD\nXAB123456")

    class _Motor:
        def analyze(self, **_):
            return [
                SimpleNamespace(start=texto.index("Orientación"), end=texto.index("Orientación") + 11,
                                entity_type="PERSON", score=0.85),
                SimpleNamespace(start=texto.index("Teléfono"), end=texto.index("Teléfono") + 8,
                                entity_type="LOCATION", score=0.85),
                SimpleNamespace(start=texto.index("Matrícula"), end=texto.index("Matrícula") + 9,
                                entity_type="LOCATION", score=0.85),
                SimpleNamespace(start=texto.index("XAB123456"), end=texto.index("XAB123456") + 9,
                                entity_type="PERSON", score=0.9),
            ]

    monkeypatch.setattr(anonymize, "motor", lambda: _Motor())
    hallazgos = anonymize.detectar(texto)
    tramos = {(h["entidad"], texto[h["inicio"]:h["fin"]]) for h in hallazgos}
    assert ("NOMBRE_PERSONA", "Orientación") not in tramos
    assert ("DIRECCION", "Teléfono") not in tramos
    assert ("DIRECCION", "Matrícula") not in tramos
    assert ("NOMBRE_PERSONA", "XAB123456") not in tramos
    assert ("PASAPORTE", "XAB123456") in tramos
    assert ("ORIENTACION_SEXUAL", "heterosexual") in tramos
