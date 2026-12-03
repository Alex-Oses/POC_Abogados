from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from psycopg import Connection
from pydantic import BaseModel, Field

from app.api.deps import connection, require_role
from app.services import documents as service
from app.services import jg, llm

router = APIRouter(tags=["chat"])
TR = require_role("transcriptor", "revisor")
SISTEMA = ("Eres el asistente del Il·lustre Col·legi de l'Advocacia de Tarragona. Responde en el idioma "
           "del usuario, breve y claro. No tomas decisiones jurídicas: solo orientas. Si te pasan un "
           "documento transcrito por OCR, puede tener errores de lectura.")


class Mensaje(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=8000)


class ChatIn(BaseModel):
    mensajes: list[Mensaje] = Field(min_length=1, max_length=30)
    documento_id: UUID | None = None


@router.post("/chat")
def chat(cuerpo: ChatIn, usuario: dict = Depends(TR), conexion: Connection = Depends(connection)):
    sistema = SISTEMA
    if cuerpo.documento_id:
        doc = service.obtener(conexion, cuerpo.documento_id, usuario)  # comprueba permisos
        texto = "\n".join(jg.textos_de(conexion, doc).values())[:jg.MAX_CHARS_IA]
        sistema += f"\n\nDocumento «{doc['nombre_original']}»:\n{texto}"
    respuesta = llm.chat([{"role": "system", "content": sistema}] + [m.model_dump() for m in cuerpo.mensajes])
    return {"respuesta": respuesta}


@router.get("/chat/estado")
def estado(usuario: dict = Depends(TR)):
    return {"activo": llm.activo()}
