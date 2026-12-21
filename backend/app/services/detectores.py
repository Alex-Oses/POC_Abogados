"""Detección por reglas de las categorías sin reconocedor en Presidio.

Capa determinista (regex + contexto) para las 14 categorías del catálogo V11 que
Presidio no cubre, más el pasaporte dentro de `DNI_NIE`. `anonymize.detectar` mezcla
estos resultados con los de Presidio y resuelve los solapes. Los tramos son la
expresión que revela el dato: el valor en campos con etiqueta y la frase contextual
en texto corrido. La revisión humana decide después.
"""

import re

# Categorías del catálogo con detector propio (más «PASAPORTE», que va a DNI_NIE).
CATEGORIAS_REGLA = (
    "FECHA_NACIMIENTO",
    "SEXO",
    "NUM_COLEGIADO",
    "DATOS_BIOMETRICOS",
    "DATOS_GENETICOS",
    "SALUD",
    "ORIGEN_RACIAL",
    "RELIGION",
    "SINDICATO",
    "ORIENTACION_SEXUAL",
    "CONDENAS_PENALES",
    "MENORES",
    "PERSONAS_DISCAPACIDAD",
    "VICTIMAS_VIOLENCIA",
)

# Categorías semánticas: su texto no debe propagarse a otras páginas por coincidencia literal.
NO_REPETIR = frozenset(CATEGORIAS_REGLA) | {"PASAPORTE"}

# Formato de pasaporte español (3 letras + 6-8 cifras): se detecta aunque el OCR pierda
# la etiqueta «Pasaporte» y Presidio lo confunda con un nombre.
PASAPORTE_RX = re.compile(r"^[A-Z]{3}\d{6,8}$")

_LINEA = r"[^.,;\n]"  # contenido de una cláusula, sin cruzar frases ni saltos

# --- Fecha de nacimiento: fecha estándar o textual anclada a nacimiento ---------------
_ANCLA_NACIMIENTO = re.compile(
    r"\b(?:fecha\s+de\s+nacimiento|data\s+de\s+naixement|nacid[oa]|naix(?:ut|uda)|"
    r"dob|born)\b",
    re.IGNORECASE,
)
_ANCLA_NACIMIENTO_POST = re.compile(
    r"^\s*[,;(\-]?\s*(?:fecha\s+de\s+nacimiento|data\s+de\s+naixement|nacid[oa]|dob)\b",
    re.IGNORECASE,
)
_FECHA = re.compile(
    r"\b\d{1,2}[/.\-]\d{1,2}[/.\-](?:19|20)\d{2}\b"
    r"|\b(?:19|20)\d{2}-\d{2}-\d{2}\b"
    r"|\b\d{1,2}\s+de\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
    r"septiembre|setiembre|octubre|noviembre|diciembre)\s+de\s+(?:19|20)\d{2}\b",
    re.IGNORECASE,
)

# --- Patrones con grupo «valor» (se anonimiza solo el valor) o frase completa ---------
_SEXO_VALOR = (
    r"(?:mujer|hombre|var[oó]n|femenino|masculino|no\s+binari[oa]|otro|ninguno|"
    r"dona|home|[MFH])"
)
_RELIGIONES = (
    r"(?:cat[oó]lic[oa]|cristian[oa]|musulm[aá]n[a]?|isl[aá]mic[oa]|jud[ií][oa]|"
    r"protestante|evang[eé]lic[oa]|ortodox[oa]|budista|hinduista|ate[oa]|"
    r"agn[oó]stic[oa]|testig[oa]s?\s+de\s+Jehov[aá]|no\s+creyente|ninguna)"
)
_SINDICATOS = (
    r"(?:Comissions\s+Obreres|Uni[oó]n\s+General\s+de\s+Trabajadores|"
    r"CCOO|UGT|USO|CSIF|CGT|CNT|ELA|LAB|"
    r"sindicato\s+(?:CCOO|UGT|USO|CSIF|CGT|CNT|(?-i:[A-ZÀ-Ú][\wÀ-ÿ.&]{1,20})))"
)

# (categoría, puntuación, expresión). Mayor puntuación gana un solape; a igualdad, la más larga.
_REGLAS: list[tuple[str, float, re.Pattern[str]]] = [
    # Identificadores anclados por contexto
    ("SEXO", 0.9, re.compile(
        rf"\b(?:sexo|g[eé]nero|sexe|g[eè]nere)\b"
        rf"(?:\s*[:\-]\s*|\s+(?:es|de)\s+|\s+)(?P<valor>{_SEXO_VALOR})\b",
        re.IGNORECASE,
    )),
    ("NUM_COLEGIADO", 0.9, re.compile(
        r"\bcolegiad[oa]s?\b(?:\s*(?:n[ºo°.]?|n[uú]mero|num\.?))?\s*[:\-#]?\s*"
        r"(?P<valor>\d{4,6})\b",
        re.IGNORECASE,
    )),
    ("NUM_COLEGIADO", 0.9, re.compile(
        r"\b(?:n[ºo°.]?|n[uú]mero)\s+(?:de\s+)?colegiad[oa]s?\s*[:\-#]?\s*"
        r"(?P<valor>\d{4,6})\b",
        re.IGNORECASE,
    )),
    ("NUM_COLEGIADO", 0.9, re.compile(
        r"\bICAT\s*(?:(?:n[ºo°.]?|n[uú]mero)\s*[:\-#]?|[:#])\s*(?P<valor>\d{4,6})\b",
        re.IGNORECASE,
    )),
    ("PASAPORTE", 0.9, re.compile(
        r"\bpasaport(?:e|s)?\b(?:\s+(?:espa[ñn]ol|ordinari[oa]|oficial))?\s*"
        r"(?:(?:n[ºo°.]?|n[uú]mero|num\.?)\s*[:\-#]?|[:#]\s*)?"
        r"(?P<valor>[A-Z]{1,3}\d{5,8}(?:[- ]?[A-Z])?|\d{6,9}(?:[- ]?[A-Z])?)\b",
        re.IGNORECASE,
    )),
    ("PASAPORTE", 0.95, re.compile(r"\b[A-Z]{3}\d{6,8}\b")),
    # Nombre completo tras etiqueta de formulario: Presidio a veces solo marca la etiqueta.
    ("NOMBRE_PERSONA", 0.9, re.compile(
        r"(?i:\b(?:nombre\s+completo|nombre\s+y\s+apellidos|apellidos?\s+y\s+nombre)"
        r"\s*[:\-]\s*)"
        r"(?P<valor>[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+"
        r"(?:[ \t]+(?:(?:de|del|la|las|los|y|i)[ \t]+)?"
        r"[A-ZÁÉÍÓÚÜÑ][a-záéíóúüñ]+){1,4})",
    )),
    # Genéticos y biométricos
    ("DATOS_GENETICOS", 0.88, re.compile(
        r"\b(?:prueba|an[aá]lisis|estudio|test|perfil|secuenciaci[oó]n|mutaci[oó]n|"
        r"predisposici[oó]n|historial)\s+(?:de\s+)?"
        r"(?:ADN|gen[eé]tic[oa]s?|hereditari[oa]s?)\b",
        re.IGNORECASE,
    )),
    ("DATOS_GENETICOS", 0.88, re.compile(
        r"\b(?:enfermedad|trastorno|alteraci[oó]n|mutaci[oó]n)\s+gen[eé]tic[oa]\b",
        re.IGNORECASE,
    )),
    ("DATOS_GENETICOS", 0.88, re.compile(
        r"\b(?:pruebas?|test)\s+de\s+paternidad\b|\bsecuenciaci[oó]n\s+(?:del\s+)?genoma\b",
        re.IGNORECASE,
    )),
    ("DATOS_GENETICOS", 0.84, re.compile(r"\bADN\b", re.IGNORECASE)),
    ("DATOS_BIOMETRICOS", 0.86, re.compile(
        r"\b(?:huella|huellas)\s+dactilar(?:es)?\b|\bfirma\s+dactilar\b|"
        r"\b(?:datos?|perfil|identificaci[oó]n|reconocimiento)\s+biom[eé]tric[oa]s?\b|"
        r"\breconocimiento\s+(?:facial|de\s+iris|de\s+voz|de\s+huella)\b|"
        r"\b(?:muestra|patr[oó]n)\s+de\s+voz\b|\bgeometr[ií]a\s+de\s+la\s+mano\b",
        re.IGNORECASE,
    )),
    # Salud: diagnóstico, tratamiento y términos clínicos explícitos
    ("SALUD", 0.82, re.compile(
        rf"\bdiagnosticad[oa]s?\s+de\s+(?P<valor>{_LINEA}{{2,50}})",
        re.IGNORECASE,
    )),
    ("SALUD", 0.82, re.compile(
        rf"\bdiagn[oó]stico\s+(?:de|:)\s+(?P<valor>{_LINEA}{{2,50}})",
        re.IGNORECASE,
    )),
    ("SALUD", 0.82, re.compile(
        rf"\bbaja\s+m[eé]dica(?:\s+(?:por|debida\s+a)\s+{_LINEA}{{2,40}})?\b",
        re.IGNORECASE,
    )),
    ("SALUD", 0.8, re.compile(
        rf"\ben\s+tratamiento\s+(?:con|para)\s+(?P<valor>{_LINEA}{{2,40}})",
        re.IGNORECASE,
    )),
    ("SALUD", 0.78, re.compile(
        r"\b(?:enfermedad(?:es)?|patolog[ií]as?|trastornos?|s[ií]ndromes?|lesiones?|"
        r"alergias?|intolerancias?|asma|diabetes|hipertensi[oó]n|c[aá]ncer|depresi[oó]n|"
        r"ansiedad|epilepsia|demencia|alzh[eé]imer|p[aá]rkinson|VIH|sida|hepatitis|"
        r"tuberculosis|fracturas?|embarazo|incapacidad\s+temporal|"
        r"historial\s+(?:m[eé]dico|cl[ií]nico)|informe\s+m[eé]dico|receta\s+m[eé]dica|"
        r"medicaci[oó]n|ingreso\s+hospitalario|intervenci[oó]n\s+quir[uú]rgica|"
        r"tratamiento\s+(?:m[eé]dico|farmacol[oó]gico))\b",
        re.IGNORECASE,
    )),
    # Discapacidad y dependencia (más específica que SALUD)
    ("PERSONAS_DISCAPACIDAD", 0.88, re.compile(
        r"\b(?:discapacidad|minusval[ií]a|diversidad\s+funcional)\b"
        r"(?:\s+(?:reconocida\s+)?(?:del?|en\s+un\s+|igual\s+o\s+superior\s+al?)\s*"
        r"\d{1,3}\s*%)?",
        re.IGNORECASE,
    )),
    ("PERSONAS_DISCAPACIDAD", 0.88, re.compile(
        r"\bgrado\s+de\s+(?:discapacidad|dependencia)\b"
        r"(?:\s+(?:reconocida\s+)?(?:del?|en\s+un\s+|igual\s+o\s+superior\s+al?)\s*"
        r"\d{1,3}\s*%)?",
        re.IGNORECASE,
    )),
    ("PERSONAS_DISCAPACIDAD", 0.86, re.compile(
        r"\b(?:gran\s+)?dependencia\b(?:\s+(?:severa|moderada|grave))?|"
        r"\bincapacidad\s+(?:permanente|intelectual|f[ií]sica|ps[ií]quica|sensorial)\b|"
        r"\bmovilidad\s+reducida\b|"
        r"\b(?:silla\s+de\s+ruedas|sordoceguera|invidente|autismo|"
        r"trastorno\s+del\s+espectro\s+autista)\b",
        re.IGNORECASE,
    )),
    # Violencia de género / doméstica
    ("VICTIMAS_VIOLENCIA", 0.9, re.compile(
        r"\bv[ií]ctima\s+de\s+(?:violencia\s+de\s+g[eé]nero|violencia\s+dom[eé]stica|"
        r"violencia\s+machista|maltrato(?:s)?|abuso(?:s)?\s+sexual(?:es)?)\b",
        re.IGNORECASE,
    )),
    ("VICTIMAS_VIOLENCIA", 0.88, re.compile(
        r"\bviolencia\s+(?:de\s+g[eé]nero|dom[eé]stica|machista)\b|"
        r"\b(?:orden|medidas?)\s+de\s+(?:protecci[oó]n|alejamiento)\b",
        re.IGNORECASE,
    )),
    # Origen racial o étnico (incluida la nacionalidad, según V11)
    ("ORIGEN_RACIAL", 0.85, re.compile(
        r"\b(?:origen|ascendencia)\s+(?:racial|racial\s+o\s+[eé]tnic[oa]|[eé]tnic[oa]s?)\b|"
        r"\b(?:de\s+)?etnia\s+[a-záéíóúüñ]{3,20}\b|"
        r"\b(?:de\s+)?(?:raza|color)\s+(?:negra?|blanca?|gitana?|mestiza?|ind[ií]gena|"
        r"asi[aá]tica?)\b|"
        r"\bgitano?s?\b|\bgitana?s?\b",
        re.IGNORECASE,
    )),
    ("ORIGEN_RACIAL", 0.84, re.compile(
        r"\bnacionalidad\s*[:\-]?\s*(?P<valor>[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]{3,20})\b",
        re.IGNORECASE,
    )),
    ("ORIGEN_RACIAL", 0.84, re.compile(
        r"\bde\s+nacionalidad\s+(?P<valor>[a-záéíóúüñ]{3,20})\b",
        re.IGNORECASE,
    )),
    # Religión y creencias
    ("RELIGION", 0.85, re.compile(
        rf"\b(?:religi[oó]n|confesi[oó]n|creencias?\s+religiosas?)\s*"
        rf"(?:[:\-]\s*|\s+(?:es\s+|de\s+)?)?(?P<valor>{_RELIGIONES})\b",
        re.IGNORECASE,
    )),
    ("RELIGION", 0.84, re.compile(
        r"\bsin\s+religi[oó]n\b|\bno\s+creyente\b|"
        r"\b(?:cat[oó]lic[oa]|musulm[aá]n[a]?|jud[ií][oa]|protestante|evang[eé]lic[oa]|"
        r"ate[oa]|agn[oó]stic[oa])\s+(?:practicante|no\s+practicante)\b",
        re.IGNORECASE,
    )),
    # Sindicato
    ("SINDICATO", 0.85, re.compile(
        rf"\b(?:afiliad[oa]s?|afiliaci[oó]n|adscrit[oa]s?|adherid[oa]s?)\s+"
        rf"(?:a|al|en|de|del)\s+(?:el\s+|la\s+|los\s+|las\s+)?(?:sindicato\s+)?"
        rf"{_SINDICATOS}\b",
        re.IGNORECASE,
    )),
    ("SINDICATO", 0.85, re.compile(
        rf"\b(?:miembro|delegad[oa]s?|representante)\s+"
        rf"(?:del?|de\s+la|al?)\s+(?:(?:sindicato\s+)?(?:de\s+)?)?"
        rf"(?:{_SINDICATOS}|sindicato)\b",
        re.IGNORECASE,
    )),
    ("SINDICATO", 0.84, re.compile(
        r"\bafiliaci[oó]n\s+sindical\b|\b(?:delegad[oa]s?|representante)\s+sindical(?:es)?\b",
        re.IGNORECASE,
    )),
    # Orientación sexual
    ("ORIENTACION_SEXUAL", 0.86, re.compile(
        r"\b(?:orientaci[oó]n|opci[oó]n|identidad)\s+sexual\s*[:\-]\s*"
        r"(?P<valor>[a-záéíóúüñ]{3,25})\b",
        re.IGNORECASE,
    )),
    ("ORIENTACION_SEXUAL", 0.84, re.compile(
        r"\b(?:orientaci[oó]n|opci[oó]n|identidad)\s+sexual\b(?!\s*[:\-])|"
        r"\bvida\s+sexual\b|\bpareja\s+del\s+mismo\s+sexo\b",
        re.IGNORECASE,
    )),
    ("ORIENTACION_SEXUAL", 0.85, re.compile(
        r"\b(?:homosexual(?:es)?|heterosexual(?:es)?|bisexual(?:es)?|gay|"
        r"lesbianas?|transg[eé]nero|transexual(?:es)?|intersexual(?:es)?|"
        r"pansexual(?:es)?|asexual(?:es)?)\b",
        re.IGNORECASE,
    )),
    # Condenas y antecedentes penales
    ("CONDENAS_PENALES", 0.84, re.compile(
        r"\bantecedentes\s+penales\b",
        re.IGNORECASE,
    )),
    ("CONDENAS_PENALES", 0.84, re.compile(
        rf"\bcondenad[oa]s?\s+(?:por|a)\s+{_LINEA}{{2,60}}",
        re.IGNORECASE,
    )),
    ("CONDENAS_PENALES", 0.84, re.compile(
        rf"\bcumple\s+condena\b(?:\s+(?:por|en)\s+{_LINEA}{{2,60}})?|"
        rf"\bcondena\s+de\s+\d+\s+a[ñn]os\b(?:\s+por\s+{_LINEA}{{2,50}})?",
        re.IGNORECASE,
    )),
    ("CONDENAS_PENALES", 0.82, re.compile(
        r"\b(?:libertad\s+condicional|trabajos?\s+en\s+beneficio\s+de\s+la\s+comunidad)\b",
        re.IGNORECASE,
    )),
    # Menores de edad
    ("MENORES", 0.84, re.compile(
        r"\bmenor(?:es)?\s+de\s+edad\b|\bmenor(?:es)?\s+de\s+(?:18|dieciocho)\s+a[ñn]os\b",
        re.IGNORECASE,
    )),
    ("MENORES", 0.84, re.compile(
        r"\b(?:hij[oa]s?|herman[oa]s?|ni[ñn][oa]s?)\s+"
        r"(?:menor(?:es)?\s+de\s+\d{1,2}|de\s+(?:[1-9]|1[0-7]))\s+a[ñn]os\b|"
        r"\b(?:hij[oa]s?|herman[oa]s?|ni[ñn][oa]s?)\s+menor(?:es)?\b",
        re.IGNORECASE,
    )),
    ("MENORES", 0.84, re.compile(
        r"\bmenor(?:es)?\s+(?:tutelad[oa]s?|acogid[oa]s?|protegid[oa]s?)\b|"
        r"\b(?:inter[eé]s\s+superior|protecci[oó]n|tutela|guarda)\s+del\s+menor\b",
        re.IGNORECASE,
    )),
]


def _tramo(match: re.Match[str]) -> tuple[int, int]:
    if "valor" in match.re.groupindex and match.group("valor") is not None:
        return match.span("valor")
    return match.span()


def _anclada_a_nacimiento(texto: str, inicio: int, fin: int) -> bool:
    previo = texto[max(0, inicio - 60):inicio]
    if _ANCLA_NACIMIENTO.search(previo):
        return True
    return bool(_ANCLA_NACIMIENTO_POST.match(texto[fin:fin + 30]))


def detectar(texto: str) -> list[dict]:
    """Entidades de las categorías con regla: [{inicio, fin, entidad, score}]."""
    if not texto:
        return []
    hallazgos: list[dict] = []
    for match in _FECHA.finditer(texto):
        if _anclada_a_nacimiento(texto, match.start(), match.end()):
            hallazgos.append({"inicio": match.start(), "fin": match.end(),
                              "entidad": "FECHA_NACIMIENTO", "score": 0.9})
    for entidad, score, patron in _REGLAS:
        for match in patron.finditer(texto):
            inicio, fin = _tramo(match)
            if fin > inicio:
                hallazgos.append({"inicio": inicio, "fin": fin, "entidad": entidad, "score": score})
    # Solapes internos: mayor puntuación y, a igualdad, el tramo más largo.
    hallazgos.sort(key=lambda h: (-h["score"], -(h["fin"] - h["inicio"]), h["inicio"]))
    elegidos: list[dict] = []
    for hallazgo in hallazgos:
        if all(hallazgo["fin"] <= otro["inicio"] or hallazgo["inicio"] >= otro["fin"]
               for otro in elegidos):
            elegidos.append(hallazgo)
    return sorted(elegidos, key=lambda h: h["inicio"])
