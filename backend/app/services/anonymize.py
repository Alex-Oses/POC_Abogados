"""Detección con Presidio (0006), reglas del resto del catálogo V11 y sustituciones.

Configuración «mejorada» de `investigacion/presidio/benchmark.py` (docs/presidio.md §6):
patrones propios para matrícula, catastral, dirección, teléfono y DNI con puntos; nombres en
mayúsculas; sin personas jurídicas, municipios ni instituciones. `services.detectores` añade
las categorías semánticas y el pasaporte; `detectar` mezcla ambas fuentes.
"""

import re
import unicodedata
from types import SimpleNamespace

from psycopg import Connection

from app.core.config import settings
from app.core.errors import AppError
from app.db.queries import SQL
from app.services import audit, detectores
from app.services.documents import nueva_version
from app.services.presidio import MAPA_PRESIDIO, cargar_analyzer

# Entidad de Presidio o de `detectores` → código de `categorias_sensibles` (V11).
MAPA = {
    **MAPA_PRESIDIO,
    "PASAPORTE": "DNI_NIE",
    **{codigo: codigo for codigo in detectores.CATEGORIAS_REGLA},
}
IGNORAR = ["DNI", "NIE", "FALLO", "Testigo", "ANTECEDENTES", "HECHO", "SENTENCIA", "TRIBUNAL",
           "JUSTICIA", "JUTJAT", "Magistrado-Juez", "Ilmo", "ESTIMAR", "ESTIMO", "IBAN", "IRPF",
           "NIF", "Don", "Doña"]
# shortcut: lista corta de municipios; en producción, el nomenclátor completo de Catalunya.
MUNICIPIOS = {"Tarragona", "Reus", "Valls", "El Vendrell", "Tortosa", "Girona", "Barcelona",
              "Lleida", "Madrid"}
INSTITUCION_RX = re.compile(r"(?:La\s)?(?:Ley|Llei|Audiencia|Audiència|Juzgado|Jutjat|Colegio|"
                            r"Col·legi|Tribunal|Agencia|Agència|Seguridad|Seguretat|Ayuntamiento)\b")
EMPRESA_RX = re.compile(r"[A-ZÀ-Ú][\wÀ-ÿ·]+(?:\s[A-ZÀ-Ú][\wÀ-ÿ·]+)*,\s*S\.[LA]\.")
MAYUS_RX = re.compile(r"\b[A-ZÀ-Ú·]{2,}(?:\s+[A-ZÀ-Ú·]+)+\b")

# Etiquetas de campo que Presidio confunde con nombres o direcciones (el valor va aparte).
ETIQUETAS = frozenset((
    "orientacion", "orientacion sexual", "telefono", "telefono de contacto",
    "matricula", "direccion", "domicilio", "correo electronico", "email",
    "nombre", "nombre completo", "fecha de nacimiento", "sexo", "genero",
    "iban", "cuenta bancaria", "nuss", "numero de la seguridad social",
    "colegiado", "numero de colegiado", "referencia catastral", "ref catastral",
    "pasaporte", "pasaporte ordinario", "documento de identidad", "nie", "dni",
    "nacionalidad", "religion", "ip", "direccion ip", "vehiculo con matricula",
))


def _etiqueta(texto: str) -> bool:
    sin = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", sin).split()) in ETIQUETAS


_VARIANTES = {"a": "aáàäâã", "e": "eéèëê", "i": "iíìïî", "o": "oóòöôõ",
              "u": "uúùüû", "n": "nñ", "c": "cç"}


def _patron_valor(valor: str) -> re.Pattern[str]:
    """Regex del valor tolerando mayúsculas, tildes y espacios del OCR."""
    def letra(c: str) -> str:
        base = unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode().lower()
        return f"[{_VARIANTES[base]}]" if c.isalpha() and base in _VARIANTES else re.escape(c)
    return re.compile(r"\s+".join("".join(letra(c) for c in p) for p in valor.split()),
                      re.IGNORECASE)


def _coincidencias(texto: str, valor: str) -> list[tuple[int, int]]:
    """Apariciones del valor en el texto aunque cambien tildes, mayúsculas o espacios."""
    if not valor.strip():
        return []
    return [m.span() for m in _patron_valor(valor).finditer(texto)]

# Forma de la maqueta → accion_aplicada (V15).
MODOS = {"censurar": "censurar", "borrar": "eliminado", "tachar": "tachado",
         "etiqueta": "etiqueta", "seudonimo": "pseudonimizado", "iniciales": "iniciales"}


def motor():
    """Motor de Presidio del backend (services/presidio.py, #51)."""
    analizador = cargar_analyzer()
    if analizador is None:
        raise AppError("PRESIDIO_UNAVAILABLE", "Presidio o el modelo de spaCy no están instalados", 503)
    return analizador


def detectar(texto: str) -> list[dict]:
    """Entidades sin solapes: [{inicio, fin, entidad, score}] ordenadas por posición."""
    if not texto.strip():
        return []
    leido = MAYUS_RX.sub(lambda m: m.group().title(), texto)  # mismas posiciones
    res = sorted(motor().analyze(text=leido, language="es", allow_list=IGNORAR),
                 key=lambda x: x.start)
    unidos = []
    for x in res:  # «Jordi Puig i Serra»: el modelo corta en la «i»
        p = unidos[-1] if unidos else None
        if p and p.entity_type == x.entity_type == "PERSON" and texto[p.end:x.start].lower() in (" i ", " y "):
            p.end = x.end
        else:
            unidos.append(x)
    for x in unidos:  # el modelo a veces arrastra la línea siguiente: se corta en el salto
        salto = texto.find("\n", x.start, x.end)
        if salto > x.start and x.entity_type in ("PERSON", "LOCATION"):
            x.end = salto
    empresas = [(m.start(), m.end()) for m in EMPRESA_RX.finditer(texto)]
    candidatos = [
        x for x in unidos
        if x.entity_type in MAPA
        and not _etiqueta(texto[x.start:x.end])
        and not detectores.PASAPORTE_RX.fullmatch(texto[x.start:x.end])
        and not (x.entity_type == "LOCATION" and (texto[x.start:x.end] in MUNICIPIOS
                                                  or INSTITUCION_RX.match(texto, x.start)))
        and not any(x.start < e and b < x.end for b, e in empresas)]
    # Categorías sin reconocedor en Presidio (y pasaporte): reglas sobre el texto original.
    candidatos += [
        SimpleNamespace(start=r["inicio"], end=r["fin"],
                        entity_type=r["entidad"], score=r["score"])
        for r in detectores.detectar(texto)
    ]
    # Solapes: gana la de mayor puntuación y, a igualdad, la más larga.
    candidatos.sort(key=lambda x: (-x.score, -(x.end - x.start)))
    elegidos: list = []
    for x in candidatos:
        if all(x.end <= y.start or x.start >= y.end for y in elegidos):
            elegidos.append(x)
    return [{"inicio": x.start, "fin": x.end, "entidad": x.entity_type,
             "score": round(min(max(x.score, 0), 1), 3)} for x in sorted(elegidos, key=lambda x: x.start)]


def sustitucion(accion: str, texto: str, codigo: str, seudonimos: dict) -> str | None:
    if accion in ("censurar", "tachado"):
        return "█" * len(texto)
    if accion == "eliminado":
        return ""
    if accion == "etiqueta":
        return f"[{codigo}]"
    if accion == "iniciales":
        return " ".join(p[0].upper() + "." for p in texto.split() if p[0].isalpha()) or "█"
    if accion == "pseudonimizado":
        # La misma persona recibe siempre la misma letra en todo el documento.
        clave = (codigo, " ".join(texto.lower().split()))
        if clave not in seudonimos:
            n = sum(1 for c, _ in seudonimos if c == codigo)
            seudonimos[clave] = (f"Persona {chr(65 + n % 26)}{'' if n < 26 else n // 26}"
                                 if codigo == "NOMBRE_PERSONA" else f"[{codigo} {n + 1}]")
        return seudonimos[clave]
    return None  # mantenido


def aplicar(contenido: str, anotaciones: list[dict]) -> str:
    """Texto de salida de un bloque: nunca deja visible el origen de una entidad sustituida."""
    for a in sorted(anotaciones, key=lambda a: a["inicio_offset"], reverse=True):
        if a["decision_revisor"] == "falso_positivo" or a["accion_aplicada"] == "mantenido":
            continue
        nuevo = a["texto_sustitucion"]
        if nuevo is None:
            nuevo = "█" * (a["fin_offset"] - a["inicio_offset"])
        contenido = contenido[:a["inicio_offset"]] + nuevo + contenido[a["fin_offset"]:]
    return contenido


def anonimizar(conexion: Connection, doc: dict, regla_id, modo: str, usuario: dict, request,
               estados: tuple = ("ocr_completado",)) -> dict:
    if doc["estado"] not in estados:
        raise AppError("ESTADO_INVALIDO", "Solo se anonimiza un documento con OCR completado", 409)
    # Siempre desde la última transcripción: en una reapertura la vigente es otra.
    origen = conexion.execute(
        "SELECT id FROM versiones_documento WHERE documento_id = %(d)s AND tipo_version = 'ocr_texto' "
        "ORDER BY numero_version DESC LIMIT 1", {"d": doc["id"]}).fetchone()
    if not origen:
        raise AppError("SIN_TEXTO", "No hay transcripción que anonimizar", 422)
    accion = MODOS.get(modo)
    if not accion:
        raise AppError("VALIDACION", f"modo debe ser uno de {sorted(MODOS)}", 400)
    if regla_id:
        if not conexion.execute(SQL["regla_por_id"], {"id": regla_id}).fetchone():
            raise AppError("REGLA_NO_ENCONTRADA", "La regla no existe", 404)
        categorias = conexion.execute(SQL["categorias_de_regla"], {"regla_id": regla_id}).fetchall()
    else:
        # Sin reglas sembradas en V1..V15: se usan todas las categorías activas.
        categorias = conexion.execute(SQL["categorias_listar"], {"activa": True}).fetchall()
    por_codigo = {c["codigo"]: c for c in categorias}

    version = nueva_version(conexion, doc["id"], "anonimizado_ia", usuario["usuario_id"],
                            regla_id=regla_id, modelo_ia=f"presidio+{settings.spacy_model}",
                            meta={"modo": modo, "version_origen": str(origen["id"])})
    bloques = conexion.execute(SQL["bloques_copiar"],
                               {"origen": origen["id"], "destino": version["id"]}).fetchall()
    conexion.execute(SQL["version_texto_recalcular"], {"id": version["id"]})
    if not any(b["contenido"].strip() for b in bloques):
        raise AppError("SIN_TEXTO", "No hay texto que anonimizar", 422)

    detectadas = {b["id"]: detectar(b["contenido"]) for b in bloques}
    # Un dato visto en una página se marca en todas sus apariciones: el NER no siempre
    # lo reconoce en cada contexto (cabeceras, mayúsculas).
    vistos = {b["contenido"][e["inicio"]:e["fin"]]: e["entidad"]
              for b in bloques for e in detectadas[b["id"]]
              if e["fin"] - e["inicio"] >= 4 and e["entidad"] not in detectores.NO_REPETIR}
    for b in bloques:
        for valor, entidad in vistos.items():
            for inicio, fin in _coincidencias(b["contenido"], valor):
                if all(fin <= e["inicio"] or inicio >= e["fin"] for e in detectadas[b["id"]]):
                    detectadas[b["id"]].append({"inicio": inicio, "fin": fin,
                                                "entidad": entidad, "score": 0.5})

    seudonimos: dict = {}
    total = 0
    for bloque in bloques:
        for e in detectadas[bloque["id"]]:
            categoria = por_codigo.get(MAPA[e["entidad"]])
            if not categoria:
                continue
            texto = bloque["contenido"][e["inicio"]:e["fin"]]
            conexion.execute(SQL["anotacion_insertar"], {
                "version_id": version["id"], "bloque_id": bloque["id"],
                "categoria_id": categoria["id"], "inicio": e["inicio"], "fin": e["fin"],
                "texto": texto, "pagina": bloque["pagina_numero"], "accion": accion,
                "sustitucion": sustitucion(accion, texto, categoria["codigo"], seudonimos),
                "confianza": e["score"], "motor": "presidio", "regla_id": regla_id,
                "decision": None, "revisado_por": None})
            total += 1
    conexion.execute(SQL["doc_estado"], {"id": doc["id"], "estado": "en_revision"})
    audit.registrar(conexion, "ANONIMIZACION_IA", request=request, usuario_id=usuario["usuario_id"],
                    entidad_tipo="documento", entidad_id=doc["id"],
                    detalle={"version_id": str(version["id"]), "anotaciones": total, "modo": modo,
                             "regla_id": str(regla_id) if regla_id else None})
    return {"version_id": version["id"], "numero_version": version["numero_version"],
            "anotaciones": total}


def _revision_abierta(conexion: Connection, version_id) -> None:
    if not conexion.execute(SQL["revision_en_proceso_version"], {"version_id": version_id}).fetchone():
        raise AppError("REVISION_NO_EN_PROCESO",
                       "La revisión de esta versión no está en proceso", 409)


def decidir(conexion: Connection, anotacion_id, cambios: dict, usuario: dict, request) -> dict:
    fila = conexion.execute(SQL["anotacion_por_id"], {"id": anotacion_id}).fetchone()
    if not fila:
        raise AppError("ANOTACION_NO_ENCONTRADA", "La anotación no existe", 404)
    _revision_abierta(conexion, fila["version_id"])
    decision = cambios.get("decision_revisor")
    accion = cambios.get("accion_aplicada") or fila["accion_aplicada"]
    actual = conexion.execute(
        "SELECT texto_sustitucion, texto_original, observaciones_revisor, categoria_id, c.codigo "
        "FROM anotaciones_entidad a JOIN categorias_sensibles c ON c.id = a.categoria_id "
        "WHERE a.id = %(id)s", {"id": anotacion_id}).fetchone()
    # El revisor puede corregir el motivo: una anotación detectada como IBAN que es un CP.
    categoria_id = cambios.get("categoria_id") or actual["categoria_id"]
    codigo = actual["codigo"]
    if str(categoria_id) != str(actual["categoria_id"]):
        nueva = conexion.execute("SELECT codigo FROM categorias_sensibles WHERE id = %(id)s",
                                 {"id": categoria_id}).fetchone()
        if not nueva:
            raise AppError("CATEGORIA_NO_ENCONTRADA", "La categoría no existe", 404)
        codigo = nueva["codigo"]
    sust = cambios.get("texto_sustitucion")
    if sust is None and ("accion_aplicada" in cambios or codigo != actual["codigo"]):
        sust = sustitucion(accion, actual["texto_original"], codigo, {})
    if sust is None:
        sust = actual["texto_sustitucion"]
    if decision in ("confirmado", "modificado", "falso_negativo") and sust is None and accion != "mantenido":
        raise AppError("SUSTITUCION_REQUERIDA", "Esta decisión exige texto_sustitucion", 422)
    conexion.execute(SQL["anotacion_actualizar"], {
        "id": anotacion_id, "accion": accion, "sustitucion": sust, "decision": decision,
        "observaciones": cambios.get("observaciones_revisor", actual["observaciones_revisor"]),
        "categoria_id": categoria_id, "revisado_por": usuario["usuario_id"]})
    audit.registrar(conexion, "ENTIDAD_REVISADA", request=request, usuario_id=usuario["usuario_id"],
                    entidad_tipo="anotacion", entidad_id=anotacion_id,
                    detalle={"decision": decision, "accion": accion, "categoria": codigo})
    return {"id": anotacion_id, "accion_aplicada": accion, "texto_sustitucion": sust,
            "categoria": codigo, "categoria_id": str(categoria_id),
            "decision_revisor": decision}


def crear_manual(conexion: Connection, doc: dict, datos: dict, usuario: dict, request) -> dict:
    """Falso negativo: el revisor marca un dato que el detector no vio."""
    if doc["v_tipo"] != "anonimizado_ia":
        raise AppError("ESTADO_INVALIDO", "El documento no está anonimizado", 409)
    _revision_abierta(conexion, doc["v_id"])
    bloque = conexion.execute(
        "SELECT id, pagina_numero, contenido FROM bloques_layout WHERE id = %(id)s AND version_id = %(v)s",
        {"id": datos["bloque_id"], "v": doc["v_id"]}).fetchone()
    if not bloque:
        raise AppError("BLOQUE_NO_ENCONTRADO", "El bloque no es de la versión vigente", 404)
    if not 0 <= datos["inicio_offset"] < datos["fin_offset"] <= len(bloque["contenido"]):
        raise AppError("VALIDACION", "Offsets fuera del bloque", 400)
    categoria = conexion.execute("SELECT codigo FROM categorias_sensibles WHERE id = %(id)s",
                                 {"id": datos["categoria_id"]}).fetchone()
    if not categoria:
        raise AppError("CATEGORIA_NO_ENCONTRADA", "La categoría no existe", 404)
    texto = bloque["contenido"][datos["inicio_offset"]:datos["fin_offset"]]
    accion = datos.get("accion_aplicada") or "censurar"
    sust = datos.get("texto_sustitucion") or sustitucion(accion, texto, categoria["codigo"], {})
    fila = conexion.execute(SQL["anotacion_insertar"], {
        "version_id": doc["v_id"], "bloque_id": bloque["id"], "categoria_id": datos["categoria_id"],
        "inicio": datos["inicio_offset"], "fin": datos["fin_offset"], "texto": texto,
        "pagina": bloque["pagina_numero"], "accion": accion, "sustitucion": sust,
        "confianza": 1, "motor": "manual", "regla_id": None, "decision": "falso_negativo",
        "revisado_por": usuario["usuario_id"]}).fetchone()
    audit.registrar(conexion, "ENTIDAD_ANADIDA", request=request, usuario_id=usuario["usuario_id"],
                    entidad_tipo="anotacion", entidad_id=fila["id"],
                    detalle={"categoria": categoria["codigo"], "accion": accion})
    return {"id": fila["id"], "texto_sustitucion": sust}


def borrar(conexion: Connection, anotacion_id, usuario: dict, request) -> None:
    """Elimina una anotación: una detección errónea o un alta manual equivocada."""
    fila = conexion.execute(SQL["anotacion_por_id"], {"id": anotacion_id}).fetchone()
    if not fila:
        raise AppError("ANOTACION_NO_ENCONTRADA", "La anotación no existe", 404)
    _revision_abierta(conexion, fila["version_id"])
    conexion.execute(SQL["anotacion_borrar"], {"id": anotacion_id})
    audit.registrar(conexion, "ENTIDAD_ELIMINADA", request=request, usuario_id=usuario["usuario_id"],
                    entidad_tipo="anotacion", entidad_id=anotacion_id,
                    detalle={"documento_id": str(fila["documento_id"])})


def texto_plano(conexion: Connection, version_id, bloques_version_id) -> list[str]:
    """Texto de salida por página, con las decisiones aplicadas."""
    anotaciones = conexion.execute(SQL["anotaciones_para_aplicar"],
                                   {"version_id": version_id}).fetchall()
    bloques = conexion.execute(SQL["bloques_version"], {
        "version_id": bloques_version_id, "pagina": None, "limit": 100000, "offset": 0}).fetchall()
    paginas: dict[int, list[str]] = {}
    for b in bloques:
        propias = [a for a in anotaciones if a["bloque_id"] == b["id"]]
        paginas.setdefault(b["pagina_numero"], []).append(aplicar(b["contenido"], propias))
    return ["\n\n".join(v) for _, v in sorted(paginas.items())]

