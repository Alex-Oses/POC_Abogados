from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from app.api.deps import bd_disponible, require_role
from app.core.errors import AppError
from app.db.pool import tx
from app.services import audit, jg, llm
from app.services import documents as service

router = APIRouter(tags=["chat"])
TR = require_role("transcriptor", "revisor")
MAX_CHARS_CONVERSACION = 16000  # cabe en el contexto de Qwen3 32B junto al documento
SISTEMA = ("Eres el asistente del Il·lustre Col·legi de l'Advocacia de Tarragona. Responde en el idioma "
           "del usuario, breve y claro. No tomas decisiones jurídicas: solo orientas. Si te pasan un "
           "documento transcrito por OCR, puede tener errores de lectura.")


class Mensaje(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class ChatIn(BaseModel):
    mensajes: list[Mensaje] = Field(min_length=1, max_length=30)
    documento_id: UUID | None = None


def _recortar(mensajes: list[dict]) -> list[dict]:
    """Quita los mensajes más antiguos hasta que la conversación quepa (siempre queda el último)."""
    while len(mensajes) > 1 and sum(len(m["content"]) for m in mensajes) > MAX_CHARS_CONVERSACION:
        mensajes = mensajes[1:]
    return mensajes


@router.post("/chat")
def chat(cuerpo: ChatIn, request: Request, usuario: dict = Depends(TR)):
    sistema = SISTEMA
    if cuerpo.documento_id:
        # Conexión solo para leer: la llamada a la IA (minutos en frío) va fuera para no agotar el pool.
        bd_disponible(request)
        with tx() as conexion:
            doc = service.obtener(conexion, cuerpo.documento_id, usuario)  # comprueba permisos
            try:
                texto = "\n".join(jg.textos_de(conexion, doc).values())[:jg.MAX_CHARS_IA]
            except AppError:
                texto = ""  # aún sin transcripción: se responde sin el documento
            if texto:
                # Registro RGPD: qué documento salió hacia Spark AI y quién lo pidió.
                audit.registrar(conexion, "IA_CONSULTA", request=request, usuario_id=usuario["usuario_id"],
                                entidad_tipo="documento", entidad_id=doc["id"],
                                detalle={"mensajes": len(cuerpo.mensajes)})
        if texto:
            sistema += f"\n\nDocumento «{doc['nombre_original']}»:\n{texto}"
    mensajes = _recortar([m.model_dump() for m in cuerpo.mensajes])
    return {"respuesta": llm.chat([{"role": "system", "content": sistema}] + mensajes)}


@router.get("/chat/estado")
def estado(usuario: dict = Depends(TR)):
    return {"activo": llm.activo()}
