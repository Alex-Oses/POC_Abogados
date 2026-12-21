import json
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import Response, StreamingResponse
from psycopg import Connection
from pydantic import BaseModel, Field

from app.api.deps import bd_disponible, connection, require_role
from app.core.errors import AppError
from app.db.queries import SQL
from app.services import anonymize, audit, cola, jg, sharepoint
from app.services import documents as service

router = APIRouter(tags=["documentos"])
T = require_role("transcriptor")
TR = require_role("transcriptor", "revisor")
R = require_role("revisor")


class IdIn(BaseModel):
    id: UUID


class PaginaIn(BaseModel):
    texto: str | None = Field(default=None, max_length=200_000)
    validada: bool | None = None
    html: str | None = Field(default=None, max_length=200_000)
    imagenes: list[dict] | None = None


class PistaIn(BaseModel):
    pos: float | None = Field(default=None, ge=0, le=1)
    antes: str | None = Field(default=None, max_length=500)
    despues: str | None = Field(default=None, max_length=500)


class LocalizarIn(BaseModel):
    q: list[str] = Field(max_length=100)
    pistas: list[PistaIn | None] | None = None


class JgEditarIn(BaseModel):
    """Corrección manual de los datos o «no aplica» de un tipo de documentación."""

    datos: dict[str, str | float | int | None] | None = None
    no_aplica: list[str] | None = None


# --- Subida y transformaciones --------------------------------------------------------------

@router.post("/transform/document", status_code=202, summary="Subir documento (OCR)")
async def subir(
    request: Request,
    file: UploadFile = File(...),
    modo: Literal["simple", "doble"] = Form("doble"),
    usuario: dict = Depends(T),
):
    """Sube y deja en la cola de OCR (0017). Con `Accept: application/x-ndjson` sigue el
    progreso leyendo la BD; cerrar el flujo no detiene el trabajo."""
    datos = await file.read()
    subido = service.registrar_subida(file.filename or "documento", datos, modo == "doble",
                                      usuario, request)
    cola.despertar.set()
    if "application/x-ndjson" in request.headers.get("accept", ""):
        return _ndjson(service.seguir_ocr(subido["id"], usuario))
    return subido


def _ndjson(eventos):
    lineas = (json.dumps(e, ensure_ascii=False, default=str) + "\n" for e in eventos)
    return StreamingResponse(lineas, media_type="application/x-ndjson")


@router.post("/transform/plain-text", summary="Texto plano del documento")
def plain_text(datos: IdIn, usuario: dict = Depends(TR), conexion: Connection = Depends(connection)):
    doc = service.obtener(conexion, datos.id, usuario)
    if not doc["v_id"]:
        raise AppError("SIN_TEXTO", "El documento no tiene versión", 422)
    version = doc["v_id"]
    if doc["v_tipo"] == "final_aprobado":
        version = doc["v_meta"]["version_revisada_id"]
    return {"result": "\n\n".join(anonymize.texto_plano(conexion, version, version))}


# --- Documentos -----------------------------------------------------------------------------

@router.get("/documents", summary="Listar documentos")
def listar(
    estado: str | None = None,
    q: str | None = Query(default=None, max_length=200),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    usuario: dict = Depends(TR),
    conexion: Connection = Depends(connection),
):
    filas = conexion.execute(SQL["docs_listar"], {
        "estado": estado, "q": (q or "").strip() or None,
        "solo_de": None if service.es_revisor(usuario) else usuario["usuario_id"],
        "limit": limit, "offset": (page - 1) * limit}).fetchall()
    total = filas[0]["total"] if filas else 0
    for fila in filas:
        fila.pop("total")
    return {"items": filas, "page": page, "limit": limit, "total": total}


@router.get("/documents/{documento_id}", summary="Detalle del documento")
def detalle(documento_id: UUID, usuario: dict = Depends(TR), conexion: Connection = Depends(connection)):
    return service.detalle(service.obtener(conexion, documento_id, usuario))


@router.get("/documents/{documento_id}/progress", summary="Progreso del OCR")
def progreso(documento_id: UUID, usuario: dict = Depends(TR),
             conexion: Connection = Depends(connection)):
    service.obtener(conexion, documento_id, usuario)
    return service.progreso(conexion, documento_id)


@router.get("/documents/{documento_id}/stream", summary="Seguir el OCR (NDJSON)")
def seguir(documento_id: UUID, usuario: dict = Depends(TR)):
    """NDJSON de progreso de un documento ya subido (p. ej. tras recargar la página).

    Sin dependencia de BD: si no, la conexión del pool quedaría retenida durante todo el OCR.
    """
    return _ndjson(service.seguir_ocr(documento_id, usuario))


@router.post("/documents/{documento_id}/cancel", summary="Cancelar el OCR")
def cancelar(documento_id: UUID, request: Request, usuario: dict = Depends(TR),
             conexion: Connection = Depends(connection)):
    return service.cancelar(conexion, service.obtener(conexion, documento_id, usuario),
                            usuario, request)


@router.post("/documents/{documento_id}/retry", summary="Reintentar el OCR")
def reintentar(documento_id: UUID, request: Request, usuario: dict = Depends(TR),
               conexion: Connection = Depends(connection)):
    """Vuelve a poner en cola un OCR fallido o cancelado (0017)."""
    estado = service.reintentar(conexion, service.obtener(conexion, documento_id, usuario),
                                usuario, request)
    cola.despertar.set()
    return estado


@router.delete("/documents/{documento_id}", status_code=204, summary="Eliminar documento")
def eliminar(documento_id: UUID, request: Request,
             usuario: dict = Depends(require_role("transcriptor", "admin")),
             conexion: Connection = Depends(connection)) -> None:
    doc = service.obtener(conexion, documento_id, usuario)
    if "admin" not in usuario["roles"] and doc["creado_por"] != usuario["usuario_id"]:
        raise AppError("FORBIDDEN", "Solo el dueño o un admin borra", 403)
    conexion.execute(SQL["doc_eliminar"], {"id": documento_id})
    audit.registrar(conexion, "DOCUMENTO_ELIMINADO", request=request,
                    usuario_id=usuario["usuario_id"], entidad_tipo="documento",
                    entidad_id=documento_id, detalle={"estado_anterior": doc["estado"]})


@router.get("/documents/{documento_id}/original", summary="Descargar el original")
def original(documento_id: UUID, request: Request, usuario: dict = Depends(TR),
             conexion: Connection = Depends(connection)):
    doc = service.obtener(conexion, documento_id, usuario)
    datos = service._original(doc)
    audit.registrar(conexion, "ORIGINAL_CONSULTADO", request=request,
                    usuario_id=usuario["usuario_id"], entidad_tipo="documento",
                    entidad_id=documento_id, detalle={})
    return Response(datos, media_type=doc["mime_type"],
                    headers={"Content-Disposition": "inline", "Cache-Control": "no-store"})


# --- Páginas --------------------------------------------------------------------------------

@router.get("/documents/{documento_id}/pages", summary="Páginas del documento")
def paginas(documento_id: UUID, usuario: dict = Depends(TR), conexion: Connection = Depends(connection)):
    doc = service.obtener(conexion, documento_id, usuario)
    return {"items": service.paginas(conexion, doc)}


@router.patch("/documents/{documento_id}/pages/{numero}", status_code=204,
              summary="Editar una página")
def editar_pagina(documento_id: UUID, numero: int, datos: PaginaIn, request: Request,
                  usuario: dict = Depends(TR), conexion: Connection = Depends(connection)) -> None:
    doc = service.obtener(conexion, documento_id, usuario)
    service.editar_pagina(conexion, doc, numero, datos.texto, datos.validada, usuario, request,
                          datos.html, datos.imagenes)


@router.post("/documents/{documento_id}/pages/{numero}/ocr",
              summary="Releer una página (OCR)")
async def releer_pagina(documento_id: UUID, numero: int, request: Request,
                        file: UploadFile | None = File(None),
                        modo: Literal["simple", "doble"] = Form("doble"),
                        usuario: dict = Depends(TR), conexion: Connection = Depends(connection)):
    fichero = await file.read() if file else None
    doc = service.obtener(conexion, documento_id, usuario)
    return service.releer_pagina(conexion, doc, numero, fichero or None, modo == "doble",
                                 usuario, request)


@router.get("/documents/{documento_id}/pages/{numero}/image", summary="Imagen de la página")
def imagen_pagina(documento_id: UUID, numero: int, request: Request, usuario: dict = Depends(TR),
                  conexion: Connection = Depends(connection)):
    doc = service.obtener(conexion, documento_id, usuario)
    png = service.imagen_pagina(doc, numero)
    audit.registrar(conexion, "ORIGINAL_CONSULTADO", request=request,
                    usuario_id=usuario["usuario_id"], entidad_tipo="documento",
                    entidad_id=documento_id, detalle={"pagina": numero})
    return Response(png, media_type="image/png", headers={"Cache-Control": "private, no-store"})


@router.get("/documents/{documento_id}/pages/{numero}/locate",
              summary="Localizar un texto en la página")
def localizar(documento_id: UUID, numero: int, q: str = Query(..., max_length=200),
              pos: float | None = Query(None, ge=0, le=1),
              antes: str | None = Query(None, max_length=500),
              despues: str | None = Query(None, max_length=500),
              usuario: dict = Depends(TR), conexion: Connection = Depends(connection)):
    """Caja (píxeles de la imagen a 150 dpi) de un texto en la página, o null."""
    doc = service.obtener(conexion, documento_id, usuario)
    pista = ({"pos": pos, "antes": antes, "despues": despues}
             if pos is not None or antes or despues else None)
    return {"bbox": service.localizar(doc, numero, [q], [pista])[0]}


@router.post("/documents/{documento_id}/pages/{numero}/locate",
              summary="Localizar varios textos en la página")
def localizar_varios(documento_id: UUID, numero: int, datos: LocalizarIn,
                     usuario: dict = Depends(TR), conexion: Connection = Depends(connection)):
    """Lote de `locate`: una caja (o null) por texto, en el mismo orden."""
    doc = service.obtener(conexion, documento_id, usuario)
    pistas = [p.model_dump() if p else None for p in datos.pistas] if datos.pistas else None
    return {"bboxes": service.localizar(doc, numero, [q[:200] for q in datos.q], pistas)}


# --- Versiones y bloques --------------------------------------------------------------------

@router.get("/documents/{documento_id}/versions", summary="Versiones del documento")
def versiones(documento_id: UUID, usuario: dict = Depends(R), conexion: Connection = Depends(connection)):
    service.obtener(conexion, documento_id, usuario)
    return {"items": conexion.execute(SQL["versiones_listar"],
                                      {"documento_id": documento_id}).fetchall()}


def _version(conexion, documento_id, numero, usuario):
    service.obtener(conexion, documento_id, usuario)
    fila = conexion.execute(SQL["version_por_numero"],
                            {"documento_id": documento_id, "numero": numero}).fetchone()
    if not fila:
        raise AppError("VERSION_NO_ENCONTRADA", "La versión no existe", 404)
    return fila


@router.get("/documents/{documento_id}/versions/{numero}", summary="Una versión")
def version(documento_id: UUID, numero: int, usuario: dict = Depends(R),
            conexion: Connection = Depends(connection)):
    return _version(conexion, documento_id, numero, usuario)


@router.get("/documents/{documento_id}/versions/{numero}/blocks",
              summary="Bloques de una versión")
def bloques(documento_id: UUID, numero: int, page: int = Query(1, ge=1),
            limit: int = Query(100, ge=1, le=500), pagina: int | None = None,
            usuario: dict = Depends(R), conexion: Connection = Depends(connection)):
    fila = _version(conexion, documento_id, numero, usuario)
    version_id = fila["metadatos_proceso"].get("version_revisada_id", fila["id"])
    filas = conexion.execute(SQL["bloques_version"], {
        "version_id": version_id, "pagina": pagina, "limit": limit,
        "offset": (page - 1) * limit}).fetchall()
    total = filas[0]["total"] if filas else 0
    items = [{
        "id": b["id"], "pagina_numero": b["pagina_numero"], "orden_lectura": b["orden_lectura"],
        "etiqueta": b["etiqueta"], "confianza": b["confianza"], "forma": b["forma"],
        "bbox": {"x": b["bbox_x"], "y": b["bbox_y"], "ancho": b["bbox_ancho"], "alto": b["bbox_alto"]},
        "puntos": b["puntos"], "pagina": {"ancho": b["pagina_ancho"], "alto": b["pagina_alto"]},
        "contenido": b["contenido"], "calidad_semaforo": b["calidad_semaforo"]} for b in filas]
    return {"items": items, "page": page, "limit": limit, "total": total}


# --- Justicia gratuita (fuera del contrato) -------------------------------------------------

@router.post("/documents/{documento_id}/justicia-gratuita",
              summary="Comprobar justicia gratuita")
def comprobar_jg(documento_id: UUID, request: Request, tareas: BackgroundTasks,
                 recalcular: bool = False, fondo: bool = False,
                 usuario: dict = Depends(TR)):
    """`recalcular=true` vuelve a llamar a la IA; sin él se reutiliza el resumen guardado
    mientras no cambie la transcripción. `fondo=true` responde al momento con la
    documentación y los datos de las expresiones regulares, y deja el resumen a la IA en
    segundo plano: la interfaz lo consulta después."""
    bd_disponible(request)
    if fondo:
        resultado = jg.comprobar(documento_id, usuario, request, recalcular, solo_regex=True)
        tareas.add_task(jg.completar_con_ia, documento_id, usuario, request)
        return resultado
    return jg.comprobar(documento_id, usuario, request, recalcular)  # la IA va fuera del pool


@router.patch("/documents/{documento_id}/justicia-gratuita",
              summary="Corregir los datos de justicia gratuita")
def editar_jg(documento_id: UUID, datos: JgEditarIn, request: Request,
              usuario: dict = Depends(TR), conexion: Connection = Depends(connection)):
    """Corrige los datos extraídos y marca tipos de documentación como «no aplica»."""
    doc = service.obtener(conexion, documento_id, usuario)
    return jg.editar(conexion, doc, datos.model_dump(exclude_unset=True), usuario, request)


@router.post("/documents/{documento_id}/justicia-gratuita/send",
              summary="Enviar a justicia gratuita")
def enviar_jg(documento_id: UUID, request: Request, usuario: dict = Depends(TR),
              conexion: Connection = Depends(connection)):
    return jg.enviar(conexion, service.obtener(conexion, documento_id, usuario), usuario, request)



@router.get("/sharepoint/carpeta", summary="Mi carpeta de entrada")
def ver_carpeta(usuario: dict = Depends(TR)):
    """Carpeta personal del usuario (si ya la tiene) con lo que hay en cada subcarpeta."""
    return {"configurada": bool(sharepoint.configurado() or sharepoint.settings.carpeta_entrada),
            "carpeta": sharepoint.mi_carpeta(usuario)}


@router.post("/sharepoint/carpeta", status_code=201, summary="Crear mi carpeta de entrada")
def crear_carpeta(request: Request, usuario: dict = Depends(TR),
                  conexion: Connection = Depends(connection)):
    """Carpeta personal (SharePoint o carpeta compartida): lo que se deja en ella entra solo en la cola de OCR.
    El nombre lo pone el servidor con el del usuario: lo que mande el cliente se ignora."""
    nombre = sharepoint.crear_carpeta(service.nombre_de(usuario))
    audit.registrar(conexion, "CARPETA_PERSONAL_CREADA", request=request,
                    usuario_id=usuario["usuario_id"], detalle={"nombre": nombre})
    return {"nombre": nombre, "ruta": sharepoint.ruta_visible(nombre)}
