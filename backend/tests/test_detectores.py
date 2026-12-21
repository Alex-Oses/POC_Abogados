"""Detección por reglas de las 14 categorías sin Presidio (y pasaporte)."""

import itertools

import pytest

from app.services import detectores

# (texto, categoría, tramo exacto que debe quedar marcado)
POSITIVOS = [
    ("Fecha de nacimiento: 12/03/1985", "FECHA_NACIMIENTO", "12/03/1985"),
    ("Nacido el 12 de marzo de 1985 en Reus", "FECHA_NACIMIENTO", "12 de marzo de 1985"),
    ("NIF 12345678Z; fecha de nacimiento 1985-03-12", "FECHA_NACIMIENTO", "1985-03-12"),
    ("Sexo: mujer", "SEXO", "mujer"),
    ("persona de sexo masculino", "SEXO", "masculino"),
    ("Género: no binario", "SEXO", "no binario"),
    ("Sexo: M", "SEXO", "M"),
    ("colegiado nº 12345", "NUM_COLEGIADO", "12345"),
    ("Nº colegiado: 54321", "NUM_COLEGIADO", "54321"),
    ("ICAT nº 1234", "NUM_COLEGIADO", "1234"),
    ("Pasaporte nº XAB123456", "PASAPORTE", "XAB123456"),
    ("pasaporte ordinario PAB1234567", "PASAPORTE", "PAB1234567"),
    ("XAB123456", "PASAPORTE", "XAB123456"),
    ("PAB1234567", "PASAPORTE", "PAB1234567"),
    ("Prueba de ADN", "DATOS_GENETICOS", "Prueba de ADN"),
    ("enfermedad genética", "DATOS_GENETICOS", "enfermedad genética"),
    ("Reconocimiento facial", "DATOS_BIOMETRICOS", "Reconocimiento facial"),
    ("huella dactilar", "DATOS_BIOMETRICOS", "huella dactilar"),
    ("Diagnosticada de diabetes tipo 2 desde 2020", "SALUD", "diabetes tipo 2 desde 2020"),
    ("Baja médica por lumbalgia", "SALUD", "Baja médica por lumbalgia"),
    ("asma", "SALUD", "asma"),
    ("Discapacidad reconocida del 65 %", "PERSONAS_DISCAPACIDAD",
     "Discapacidad reconocida del 65 %"),
    ("movilidad reducida", "PERSONAS_DISCAPACIDAD", "movilidad reducida"),
    ("Víctima de violencia de género", "VICTIMAS_VIOLENCIA", "Víctima de violencia de género"),
    ("Orden de protección", "VICTIMAS_VIOLENCIA", "Orden de protección"),
    ("de etnia gitana", "ORIGEN_RACIAL", "de etnia gitana"),
    ("Nacionalidad: marroquí", "ORIGEN_RACIAL", "marroquí"),
    ("de nacionalidad española", "ORIGEN_RACIAL", "española"),
    ("Religión: católica", "RELIGION", "católica"),
    ("sin religión", "RELIGION", "sin religión"),
    ("musulmana practicante", "RELIGION", "musulmana practicante"),
    ("Afiliada al sindicato CCOO", "SINDICATO", "Afiliada al sindicato CCOO"),
    ("Afiliado a UGT", "SINDICATO", "Afiliado a UGT"),
    ("Delegado sindical", "SINDICATO", "Delegado sindical"),
    ("Orientación sexual: heterosexual", "ORIENTACION_SEXUAL", "heterosexual"),
    ("lesbiana", "ORIENTACION_SEXUAL", "lesbiana"),
    ("pareja del mismo sexo", "ORIENTACION_SEXUAL", "pareja del mismo sexo"),
    ("Antecedentes penales", "CONDENAS_PENALES", "Antecedentes penales"),
    ("Condenado por robo con fuerza", "CONDENAS_PENALES", "Condenado por robo con fuerza"),
    ("condena de 2 años por lesiones", "CONDENAS_PENALES", "condena de 2 años por lesiones"),
    ("Menor de edad", "MENORES", "Menor de edad"),
    ("Hijo menor de 14 años", "MENORES", "Hijo menor de 14 años"),
    ("Niña de 8 años", "MENORES", "Niña de 8 años"),
    ("menor tutelado", "MENORES", "menor tutelado"),
]

NEGATIVOS = [
    "Tarragona, 12 de marzo de 2026",
    "El Juzgado de Primera Instancia nº 3 de Tarragona",
    "La cuantía menor de 3.000 euros",
    "Condenamos a la demandada al pago de las costas procesales",
    "sindicato de funcionarios",
    "El centro católico de Tarragona",
    "ICAT 2026",
    "importe de 1.234,56 € y procedimiento 123/2026",
    "DNI 12345678Z y correo prueba@example.com",
    "Estado civil: casado",
    "Juzgado de lo Social nº 2",
    "la víctima declaró en el juicio",
    "el tratamiento de datos personales",
    "hijo de 30 años",
    "hermana de 25 años",
    "Documento ficticio - no válido",
]


@pytest.mark.parametrize(("texto", "entidad", "tramo"), POSITIVOS)
def test_detecta_categoria_y_tramo(texto: str, entidad: str, tramo: str) -> None:
    hallazgos = detectores.detectar(texto)
    assert [(h["entidad"], texto[h["inicio"]:h["fin"]]) for h in hallazgos] == [(entidad, tramo)]


@pytest.mark.parametrize("texto", NEGATIVOS)
def test_no_marca_texto_inocente(texto: str) -> None:
    assert detectores.detectar(texto) == []


def test_cubre_las_14_categorias_y_el_pasaporte() -> None:
    detectadas = {entidad for _, entidad, _ in POSITIVOS}
    assert detectadas == set(detectores.CATEGORIAS_REGLA) | {"PASAPORTE"}


def test_nombre_completo_tras_etiqueta_de_formulario() -> None:
    texto = "Nombre completo: María López García\nDNI: 12345678Z"
    assert detectores.detectar(texto) == [
        {"inicio": texto.index("María"), "fin": texto.index("\n"),
         "entidad": "NOMBRE_PERSONA", "score": 0.9},
    ]
    assert detectores.detectar("Nombre completo: Documento de prueba") == []


def test_categoria_especifica_gana_el_solape() -> None:
    """«enfermedad genética» es DATOS_GENETICOS aunque contenga un término de SALUD."""
    texto = "diagnosticada de enfermedad genética"
    assert detectores.detectar(texto) == [
        {"inicio": texto.index("enfermedad"), "fin": len(texto),
         "entidad": "DATOS_GENETICOS", "score": 0.88},
    ]


def test_sin_solapes_y_ordenados_por_posicion() -> None:
    texto = (
        "Sexo: mujer. Fecha de nacimiento: 12/03/1985. "
        "Afiliada al sindicato CCOO. Hijo menor de 14 años."
    )
    hallazgos = detectores.detectar(texto)
    assert [h["entidad"] for h in hallazgos] == [
        "SEXO", "FECHA_NACIMIENTO", "SINDICATO", "MENORES",
    ]
    for anterior, siguiente in itertools.pairwise(hallazgos):
        assert anterior["fin"] <= siguiente["inicio"]
