from app.services import anonymize, detectores
from app.services.presidio import CATEGORIAS_ANONIMIZACION, detectar_entidades_presidio


def test_categorias_del_catalogo_completo() -> None:
    assert len(CATEGORIAS_ANONIMIZACION) == 24
    assert set(CATEGORIAS_ANONIMIZACION) == set(anonymize.MAPA.values())
    assert set(detectores.CATEGORIAS_REGLA) <= set(CATEGORIAS_ANONIMIZACION)


def test_detectar_entidades_presidio_basico() -> None:
    texto = (
        "Contacto: 12345678Z, correo prueba@example.com, "
        "teléfono 612345678, IBAN ES9121000418450200051332."
    )
    entidades = detectar_entidades_presidio(texto)
    tipos = {e["tipo"] for e in entidades}
    assert {"DNI_NIE", "EMAIL", "TELEFONO", "IBAN"}.issubset(tipos)
