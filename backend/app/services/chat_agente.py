"""Consultas de solo lectura que el chat puede ejecutar con la sesión del usuario (0021).

El modelo no hace HTTP: elige una consulta del catálogo y el backend la ejecuta con los
mismos permisos que la API. Los resultados se tratan como datos, nunca como instrucciones.
"""

import json
from datetime import datetime
from uuid import UUID

from psycopg import Connection

from app.core.errors import AppError
from app.db.pool import tx
from app.db.queries import SQL
from app.services import audit
from app.services import documents as docs

MAX_FILAS = 20
MAX_CHARS_RESULTADO = 12000

CATALOGO = [
    {
        "nombre": "buscar_documentos",
        "descripcion": "Busca documentos por estado o texto y devuelve los más recientes.",
        "parametros": {"estado": "opcional: pendiente, ocr_procesando, transcrito, revisando, "
                                 "aprobado, exportado, error…", "texto": "opcional, busca en nombre y "
                                 "contenido", "limite": "opcional, 1-20"},
    },
    {
        "nombre": "detalle_documento",
        "descripcion": "Ficha de un documento: nombre, estado, páginas, versión y justicia gratuita.",
        "parametros": {"id": "UUID del documento"},
    },
    {
        "nombre": "estado_documento",
        "descripcion": "Progreso del OCR de un documento: páginas hechas, cola y error.",
        "parametros": {"id": "UUID del documento"},
    },
    {
        "nombre": "anotaciones_documento",
        "descripcion": "Entidades detectadas o revisadas de un documento. Solo revisores.",
        "parametros": {"id": "UUID del documento", "pendientes": "opcional, true/false"},
    },
    {
        "nombre": "resumen_informes",
        "descripcion": "Resumen del mes: documentos, páginas, tiempos y avisos. Solo revisores.",
        "parametros": {},
    },
    {
        "nombre": "consultar_auditoria",
        "descripcion": "Últimos eventos de auditoría. Un usuario no admin solo ve los suyos.",
        "parametros": {"desde": "opcional, ISO 8601", "hasta": "opcional, ISO 8601"},
    },
]


def catalogo_para_prompt() -> str:
    return json.dumps(CATALOGO, ensure_ascii=False)


def _texto(valor, maximo: int = 200) -> str | None:
    if valor is None:
        return None
    if not isinstance(valor, str):
        raise AppError("IA_PARAMETROS", "Parámetro de texto no válido", 422)
    return valor.strip()[:maximo] or None


def _entero(valor, defecto: int, maximo: int) -> int:
    if valor is None:
        return defecto
    try:
        numero = int(valor)
    except (TypeError, ValueError):
        raise AppError("IA_PARAMETROS", "Parámetro numérico no válido", 422) from None
    return max(1, min(numero, maximo))


def _uuid(valor) -> UUID:
    try:
        return UUID(str(valor))
    except (TypeError, ValueError, AttributeError):
        raise AppError("IA_PARAMETROS", "Falta un identificador de documento válido", 422) from None


def _fecha(valor) -> datetime | None:
    if not valor:
        return None
    try:
        return datetime.fromisoformat(str(valor))
    except ValueError:
        raise AppError("IA_PARAMETROS", "Fecha no válida; usa ISO 8601", 422) from None


def _solo_revisor(usuario: dict) -> None:
    if not docs.es_revisor(usuario):
        raise AppError("FORBIDDEN", "Esta consulta es solo para revisores", 403)


def _buscar(conexion: Connection, usuario: dict, p: dict) -> dict:
    limite = _entero(p.get("limite", 10), 10, MAX_FILAS)
    filas = conexion.execute(SQL["docs_listar"], {
        "estado": _texto(p.get("estado"), 40),
        "q": _texto(p.get("texto")),
        "solo_de": None if docs.es_revisor(usuario) else usuario["usuario_id"],
        "limit": limite, "offset": 0}).fetchall()
    items = [{k: v for k, v in dict(f).items() if k != "total"} for f in filas]
    return {"items": items, "total": filas[0]["total"] if filas else 0}


def _detalle(conexion: Connection, usuario: dict, p: dict) -> dict:
    return docs.detalle(docs.obtener(conexion, _uuid(p.get("id")), usuario))


def _progreso(conexion: Connection, usuario: dict, p: dict) -> dict:
    documento_id = _uuid(p.get("id"))
    docs.obtener(conexion, documento_id, usuario)
    return docs.progreso(conexion, documento_id)


def _anotaciones(conexion: Connection, usuario: dict, p: dict) -> dict:
    _solo_revisor(usuario)
    documento_id = _uuid(p.get("id"))
    docs.obtener(conexion, documento_id, usuario)
    filas = conexion.execute(SQL["anotaciones_listar"], {
        "documento_id": documento_id, "version_id": None, "categoria_id": None,
        "pendientes": bool(p.get("pendientes"))}).fetchall()
    return {"items": [dict(f) for f in filas[:MAX_FILAS]], "total": len(filas)}


def _informe(conexion: Connection, usuario: dict, _p: dict) -> dict:
    _solo_revisor(usuario)
    return dict(conexion.execute(SQL["informe_resumen"]).fetchone())


def _auditoria(conexion: Connection, usuario: dict, p: dict) -> dict:
    _solo_revisor(usuario)
    es_admin = "admin" in usuario["roles"]
    filas = conexion.execute(SQL["auditoria_listar"], {
        "entidad_tipo": None, "entidad_id": None,
        "usuario_id": None if es_admin else usuario["usuario_id"],
        "desde": _fecha(p.get("desde")), "hasta": _fecha(p.get("hasta")),
        "limit": MAX_FILAS, "offset": 0}).fetchall()
    items = []
    for fila in filas:
        evento = dict(fila)
        evento.pop("total", None)
        if not es_admin:
            evento.pop("ip_origen", None)
        items.append(evento)
    return {"items": items, "total": filas[0]["total"] if filas else 0}


MANEJADORES = {
    "buscar_documentos": _buscar,
    "detalle_documento": _detalle,
    "estado_documento": _progreso,
    "anotaciones_documento": _anotaciones,
    "resumen_informes": _informe,
    "consultar_auditoria": _auditoria,
}


def _envuelto(resultado):
    texto = json.dumps(resultado, ensure_ascii=False, default=str)
    if len(texto) <= MAX_CHARS_RESULTADO:
        return resultado
    return texto[:MAX_CHARS_RESULTADO] + "… (resultado recortado)"


def ejecutar(nombre: str, parametros, usuario: dict, request) -> dict | str:
    """Ejecuta una consulta del catálogo o devuelve un error legible para el modelo."""
    if nombre not in MANEJADORES:
        raise AppError("IA_CONSULTA_DESCONOCIDA", "Esa consulta no está permitida", 400)
    if not isinstance(parametros, dict):
        raise AppError("IA_PARAMETROS", "Los parámetros de la consulta no son válidos", 422)
    if not getattr(request.app.state, "bd_disponible", False):
        raise AppError("BD_NO_DISPONIBLE", "La base de datos no está disponible", 503)

    with tx() as conexion:
        try:
            resultado = MANEJADORES[nombre](conexion, usuario, parametros)
            error = None
        except AppError as fallo:
            resultado, error = None, fallo
        # Sin el texto de búsqueda ni datos personales: solo qué se consultó y cuánto salió.
        audit.registrar(conexion, "IA_CONSULTA", request=request,
                        usuario_id=usuario["usuario_id"], entidad_tipo="chat",
                        detalle={"consulta": nombre, "parametros": sorted(parametros),
                                 "error": error.code if error else None,
                                 "filas": len(resultado.get("items", []))
                                 if isinstance(resultado, dict) else None})
        if error:
            return {"error": error.message, "codigo": error.code}
        return _envuelto(resultado)
