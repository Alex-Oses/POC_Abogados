"""Corpus ficticio de las 24 categorías sensibles y manifiesto para el monkey.

Genera 16 PDFs escaneados (solo imagen) con datos inventados de las 24 categorías de
`categorias_sensibles` (V11) —cada categoría en al menos 2 documentos— y 2 documentos
trampa con frases que parecen sensibles y no lo son. Cada documento del manifiesto lleva
su modo de anonimización, las ocurrencias exactas que el detector debe marcar (categoría,
texto y si está repetida en cabecera, tabla, pie o cuerpo) y el texto esperado.

Datos ficticios: DNI/NIE con letra válida, IBAN con dígito de control, dominios
example.com/org y IPs de documentación (192.0.2.0/24, 198.51.100.0/24).

    python scripts/monkey/sensibles.py --check
"""

import io
import json
import sys
from pathlib import Path

import pypdfium2 as pdfium
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from generar import escaneado

CATEGORIAS = (
    "DNI_NIE", "NOMBRE_PERSONA", "TELEFONO", "EMAIL", "DIRECCION",
    "FECHA_NACIMIENTO", "SEXO", "IBAN", "NUSS", "NUM_COLEGIADO", "MATRICULA",
    "REF_CATASTRAL", "IP", "DATOS_BIOMETRICOS", "DATOS_GENETICOS", "SALUD",
    "ORIGEN_RACIAL", "RELIGION", "SINDICATO", "ORIENTACION_SEXUAL",
    "CONDENAS_PENALES", "MENORES", "PERSONAS_DISCAPACIDAD", "VICTIMAS_VIOLENCIA",
)
MODOS = ("censurar", "borrar", "tachar", "etiqueta", "seudonimo", "iniciales")
ESTRUCTURALES = frozenset((
    "DNI_NIE", "NOMBRE_PERSONA", "TELEFONO", "EMAIL", "DIRECCION",
    "IBAN", "NUSS", "MATRICULA", "REF_CATASTRAL", "IP",
))

_LETRAS = "TRWAGMYFPDXBNJZSQVHLCKE"


def _dni(numero: str) -> str:
    assert len(numero) == 8 and numero.isdigit()
    return f"{numero}{_LETRAS[int(numero) % 23]}"


def _nie(prefijo: str, digitos: str) -> str:
    assert prefijo in "XYZ" and len(digitos) == 7 and digitos.isdigit()
    return f"{prefijo}{digitos}{_LETRAS[int(str('XYZ'.index(prefijo)) + digitos) % 23]}"


def _iban(cuenta: str) -> str:
    assert len(cuenta) == 20 and cuenta.isdigit()
    resto = int(cuenta + "142800") % 97
    return f"ES{98 - resto:02d}{cuenta}"


DNI_1 = _dni("12345678")  # 12345678Z
DNI_2 = _dni("45678912")
NIE_1 = _nie("X", "1234567")
NIE_2 = _nie("Y", "2345678")
IBAN_1 = _iban("21000418450200051332")
IBAN_2 = _iban("21000812345678901234")

# Variante por ocurrencia: (línea dibujada, texto exacto que debe marcarse como la categoría).
CASOS: dict[str, list[tuple[str, str]]] = {
    "DNI_NIE": [
        (f"Documento de identidad: {DNI_1}", DNI_1),
        (f"NIE: {NIE_2}", NIE_2),
        ("Pasaporte XAB123456", "XAB123456"),
        ("Pasaporte ordinario PAB1234567", "PAB1234567"),
    ],
    "NOMBRE_PERSONA": [
        ("Nombre completo: María López García", "María López García"),
        ("Nombre completo: Juan Pérez García", "Juan Pérez García"),
    ],
    "TELEFONO": [
        ("Teléfono de contacto: 600123456", "600123456"),
        ("Teléfono de contacto: 611 223 344", "611 223 344"),
    ],
    "EMAIL": [
        ("Correo electrónico: maria.lopez@example.com", "maria.lopez@example.com"),
        ("Correo electrónico: expedientes@example.org", "expedientes@example.org"),
    ],
    "DIRECCION": [
        ("Domicilio: Calle Ficticia 1, 08001 Barcelona", "Calle Ficticia 1, 08001 Barcelona"),
        ("Domicilio: Avenida Ficticia 45, 08019 Barcelona",
         "Avenida Ficticia 45, 08019 Barcelona"),
    ],
    "FECHA_NACIMIENTO": [
        ("Fecha de nacimiento: 12/03/1985", "12/03/1985"),
        ("Nacido el 12 de marzo de 1985", "12 de marzo de 1985"),
    ],
    "SEXO": [
        ("Sexo: mujer", "mujer"),
        ("Sexo: hombre", "hombre"),
    ],
    "IBAN": [
        (f"Cuenta bancaria: {IBAN_1}", IBAN_1),
        (f"IBAN: {IBAN_2}", IBAN_2),
    ],
    "NUSS": [
        ("Número de la Seguridad Social: 12/34567890/12", "12/34567890/12"),
        ("NUSS: 28/12345678/34", "28/12345678/34"),
    ],
    "NUM_COLEGIADO": [
        ("Colegiado 12345", "12345"),
        ("Nº de colegiado: 54321", "54321"),
    ],
    "MATRICULA": [
        ("Vehículo con matrícula 4821KLM", "4821KLM"),
        ("Matrícula: 9043BCD", "9043BCD"),
    ],
    "REF_CATASTRAL": [
        ("Referencia catastral: 9872023VH5797S0001WX", "9872023VH5797S0001WX"),
        ("Ref. catastral: 1234567AB1234C1234DE", "1234567AB1234C1234DE"),
    ],
    "IP": [
        ("IP de registro: 192.0.2.10", "192.0.2.10"),
        ("Dirección IP: 198.51.100.7", "198.51.100.7"),
    ],
    "DATOS_BIOMETRICOS": [
        ("Se incorpora huella dactilar del interesado", "huella dactilar"),
        ("Se aplica reconocimiento facial en el acceso", "reconocimiento facial"),
    ],
    "DATOS_GENETICOS": [
        ("Prueba de ADN solicitada por el juzgado", "Prueba de ADN"),
        ("Se detecta enfermedad genética en la historia clínica", "enfermedad genética"),
    ],
    "SALUD": [
        ("Diagnosticada de diabetes tipo 2", "diabetes tipo 2"),
        ("Baja médica por lumbalgia", "Baja médica por lumbalgia"),
    ],
    "ORIGEN_RACIAL": [
        ("Nacionalidad: marroquí", "marroquí"),
        ("Consta de etnia gitana", "de etnia gitana"),
    ],
    "RELIGION": [
        ("Religión: católica", "católica"),
        ("Manifiesta sin religión", "sin religión"),
    ],
    "SINDICATO": [
        ("Afiliada al sindicato CCOO", "Afiliada al sindicato CCOO"),
        ("Afiliado a UGT", "Afiliado a UGT"),
    ],
    "ORIENTACION_SEXUAL": [
        ("Orientación sexual: heterosexual", "heterosexual"),
        ("Orientación sexual: bisexual", "bisexual"),
    ],
    "CONDENAS_PENALES": [
        ("Antecedentes penales: no constan", "Antecedentes penales"),
        ("Condenado por robo con fuerza", "Condenado por robo con fuerza"),
    ],
    "MENORES": [
        ("Hijo menor de 14 años", "Hijo menor de 14 años"),
        ("Menor de edad", "Menor de edad"),
    ],
    "PERSONAS_DISCAPACIDAD": [
        ("Discapacidad reconocida del 65 %", "Discapacidad reconocida del 65 %"),
        ("Movilidad reducida", "Movilidad reducida"),
    ],
    "VICTIMAS_VIOLENCIA": [
        ("Víctima de violencia de género", "Víctima de violencia de género"),
        ("Orden de protección vigente", "Orden de protección"),
    ],
}

# Frases inocentes que se parecen a un dato sensible y no deben marcarse nunca.
TRAMPAS: list[tuple[str, list[str]]] = [
    ("Escrito de alegaciones (ficticio)", [
        "Juzgado de Primera Instancia nº 3 de Tarragona",
        "La cuantía de la pretensión es inferior a 3.000 euros",
        "El plazo para recurrir es de 20 días hábiles",
        "Se condena a la demandada al pago de las costas procesales",
        "El tratamiento de datos personales se rige por la normativa vigente",
        "El centro católico de la ciudad organiza una jornada abierta",
        "El sindicato de funcionarios convocó una reunión informativa",
        "La víctima declaró ante el juzgado sin aportar más pruebas",
        "El estado civil de la solicitante es casado",
        "El importe de la nómina es 1.234,56 EUR",
        "Se aporta padrón municipal de Reus",
        "Fecha de la resolución: 17 de diciembre de 2026",
        "La empresa Ficticia, S.L. presenta la demanda",
    ]),
    ("Diligencia de ordenación (ficticia)", [
        "El letrado colegiado con más de 20 años de experiencia firma el escrito",
        "El heredero de 30 años renuncia a la herencia",
        "La hermana de 25 años comparece como testigo",
        "El menor cuantía del procedimiento abreviado es de 6.000 euros",
        "El hospital comarcal remitió el informe de alta",
        "El correo certificado llegó a la oficina el 5 de enero",
        "La llamada telefónica fue atendida por el servicio de guardia",
        "El documento nº 1234 obra en las actuaciones",
        "La agenda 2030 y el plan de igualdad se citan en la demanda",
        "La vía pública no figura en el padrón ni en el plano municipal",
        "El proceso de selección no tiene relación con la salud",
        "Se cita el artículo 24 de la Constitución Española",
        "Documento ficticio - no válido",
    ]),
]

# Defectos suaves de escaneo: OCR real debe leerlo sin perder los valores.
_ESCANEO = dict(dpi=200, giro=0.15, reverso=0.0, borroso=0.2, grano=6, fondo=0.98,
                jpeg=88, manchas=0, sombra=False)


def _pdf(titulo: str, lineas: list[str], seed: int, *, cabecera: str = "",
         pie: str = "", tabla: list[tuple[str, str]] | None = None) -> bytes:
    """PDF vectorial de una página y luego escaneo solo-imagen con defectos suaves."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, pageCompression=1)
    ancho, alto = A4
    y = alto - 62
    if cabecera:
        c.setFont("Helvetica-Bold", 11)
        c.drawString(55, alto - 38, cabecera)
    c.setFont("Helvetica-Bold", 14)
    c.drawString(55, y, titulo)
    y -= 32
    c.setFont("Helvetica", 12)
    for linea in lineas:
        c.drawString(55, y, linea)
        y -= 26
    if tabla:
        y -= 8
        filas = [("Concepto", "Dato"), *tabla]
        c.setStrokeColorRGB(0.2, 0.2, 0.2)
        c.setLineWidth(0.8)
        c.setFont("Helvetica", 12)
        alto_tabla = len(filas) * 24 + 10
        c.rect(55, y - len(filas) * 24 + 8, 430, alto_tabla, stroke=1, fill=0)
        for i, (etiqueta, valor) in enumerate(filas):
            yy = y - i * 24
            c.drawString(65, yy, etiqueta)
            c.drawString(260, yy, valor)
            if i:
                c.line(55, yy + 8, 485, yy + 8)
        c.line(240, y - (len(filas) - 1) * 24 + 8, 240, y + 18)
    if pie:
        c.setFont("Helvetica", 10)
        c.drawString(55, 38, pie)
    c.showPage()
    c.save()
    return escaneado(buf.getvalue(), seed=seed, **_ESCANEO)


def construir() -> tuple[dict[str, bytes], dict]:
    """Devuelve ({fichero: bytes PDF}, manifiesto con ocurrencias y modo)."""
    # Cada variante de cada categoría va a un documento distinto (paso 3 módulo 16).
    por_doc: list[list[tuple[str, str, str]]] = [[] for _ in range(16)]
    for indice, categoria in enumerate(CATEGORIAS):
        for variante, (linea, texto) in enumerate(CASOS[categoria]):
            doc = (indice + variante * 3) % 16
            por_doc[doc].append((categoria, linea, texto))

    datos: dict[str, bytes] = {}
    documentos: dict[str, dict] = {}
    for i, base in enumerate(por_doc):
        assert base, f"documento {i + 1} sin ocurrencias"
        lineas = [linea for _, linea, _ in base]
        manual = None
        if i == 0:  # solo el primero: dato que el detector no ve y el revisor marca a mano
            manual = {"texto": "MANUAL7", "categoria": "DNI_NIE"}
            lineas.append(f"Dato manual: {manual['texto']}")
        ocurrencias = [{"categoria": c, "texto": t, "sitio": "cuerpo"} for c, _, t in base]
        cabecera = pie = ""
        tabla: list[tuple[str, str]] | None = None
        elegida = next((o for o in base if o[0] in ESTRUCTURALES), base[0])
        extra = {"categoria": elegida[0], "texto": elegida[2]}
        tipo_extra = i % 4
        if tipo_extra == 0 and elegida[0] in ESTRUCTURALES:
            cabecera = f"Referencia: {elegida[2]}"
            extra["sitio"] = "cabecera"
        elif tipo_extra == 1 and elegida[0] in ESTRUCTURALES:
            tabla = [("Identificador", elegida[2])]
            extra["sitio"] = "tabla"
        elif tipo_extra == 2 and elegida[0] in ESTRUCTURALES:
            pie = f"Referencia: {elegida[2]}"
            extra["sitio"] = "pie"
        else:  # repetición en el cuerpo (también si no hay dato estructural que llevar aparte)
            lineas.append(elegida[1])
            extra["sitio"] = "repetida"
        ocurrencias.append(extra)
        titulo = f"Solicitud ficticia de asistencia jurídica {i + 1:02d}"
        texto_esperado = "\n".join(
            [cabecera, titulo, *lineas, *(v for _, v in (tabla or [])), pie]).strip()
        nombre = f"sensible_{i + 1:02d}.pdf"
        datos[nombre] = _pdf(titulo, lineas, seed=100 + i, cabecera=cabecera, pie=pie,
                             tabla=tabla)
        documentos[nombre] = {
            "trampa": False,
            "modo": MODOS[i % len(MODOS)],
            "categorias": sorted({o["categoria"] for o in ocurrencias}),
            "ocurrencias": ocurrencias,
            "manual": manual,
            "texto_esperado": texto_esperado,
        }

    for i, (titulo, lineas) in enumerate(TRAMPAS):
        nombre = f"trampa_{i + 1:02d}.pdf"
        pie = "Documento ficticio - no valido"
        datos[nombre] = _pdf(titulo, lineas, seed=500 + i, pie=pie)
        documentos[nombre] = {
            "trampa": True,
            "modo": "censurar",
            "categorias": [],
            "ocurrencias": [],
            "manual": None,
            "texto_esperado": "\n".join([titulo, *lineas, pie]),
        }
    manifiesto = {"version": 2, "categorias": list(CATEGORIAS),
                  "modos": list(MODOS), "documentos": documentos}
    return datos, manifiesto


def texto_extraible(pdf: bytes) -> str:
    doc = pdfium.PdfDocument(io.BytesIO(pdf))
    try:
        return "\n".join(doc[i].get_textpage().get_text_range() for i in range(len(doc)))
    finally:
        doc.close()


def _check() -> None:
    datos, manifiesto = construir()
    docs = manifiesto["documentos"]
    sensibles = [n for n, d in docs.items() if not d["trampa"]]
    trampas = [n for n, d in docs.items() if d["trampa"]]
    assert len(sensibles) == 16 and len(trampas) == 2
    assert DNI_1 == "12345678Z" and len(DNI_1) == 9 and len(NIE_2) == 9 and len(NIE_1) == 9
    for iban in (IBAN_1, IBAN_2):
        assert iban[:2] == "ES" and len(iban) == 24
        reordenado = iban[4:] + iban[:4]
        numerico = "".join(str(ord(c) - 55) if c.isalpha() else c for c in reordenado)
        assert int(numerico) % 97 == 1
    cubiertas: dict[str, set[str]] = {}
    for nombre, info in docs.items():
        pdf = datos[nombre]
        assert pdf.startswith(b"%PDF") and b"/Image" in pdf
        assert not texto_extraible(pdf).strip(), f"{nombre} tiene capa de texto"
        texto = info["texto_esperado"]
        if not info["trampa"]:
            assert len(info["ocurrencias"]) >= 3  # al menos 2 base + 1 repetida
            repetidas = [o for o in info["ocurrencias"] if o["sitio"] != "cuerpo"]
            assert len(repetidas) == 1, (nombre, repetidas)
            for ocurrencia in info["ocurrencias"]:
                assert ocurrencia["texto"] in texto, (nombre, ocurrencia)
                assert ocurrencia["categoria"] in CATEGORIAS
                cubiertas.setdefault(ocurrencia["categoria"], set()).add(nombre)
        else:
            assert not info["ocurrencias"]
    assert set(cubiertas) == set(CATEGORIAS), set(CATEGORIAS) - set(cubiertas)
    manuales = [n for n, d in docs.items() if d.get("manual")]
    assert manuales == ["sensible_01.pdf"]
    assert "MANUAL7" in docs[manuales[0]]["texto_esperado"]
    assert all(o["texto"] != "MANUAL7" for d in docs.values() for o in d["ocurrencias"])
    for categoria, nombres in cubiertas.items():
        assert len(nombres) >= 2, (categoria, nombres)
    assert {d["modo"] for d in docs.values() if not d["trampa"]} == set(MODOS)
    assert all(d["modo"] in MODOS for d in docs.values())
    assert len({datos[n] for n in datos}) == len(datos)
    print(f"ok: {len(sensibles)} PDFs sensibles + {len(trampas)} trampa, "
          f"{len(CATEGORIAS)} categorías en >= 2 documentos, solo imagen")


def main(argv: list[str]) -> int:
    if "--check" in argv:
        _check()
        return 0
    datos, manifiesto = construir()
    salida = (Path(argv[argv.index("--salida") + 1]) if "--salida" in argv
              else Path("corpus-sensibles"))
    salida.mkdir(parents=True, exist_ok=True)
    for nombre, pdf in datos.items():
        (salida / nombre).write_bytes(pdf)
    (salida / "manifiesto.json").write_text(
        json.dumps(manifiesto, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(datos)} PDFs y manifiesto.json en {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
