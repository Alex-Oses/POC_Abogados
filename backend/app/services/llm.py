"""Cliente mínimo de Spark AI (API compatible OpenAI) para el chat y el resumen de JG."""

import json
import logging
import re
import threading

import httpx

from app.core.config import settings
from app.core.errors import AppError

log = logging.getLogger(__name__)
PIENSA_RX = re.compile(r"<think>.*?</think>", re.DOTALL)
# Cada llamada ocupa un hilo hasta minutos (modelo en frío): sin tope, unas pocas peticiones
# dejarían a toda la app sin hilos. La cuota de Spark AI por clave también es baja (RPM/concurrencia).
_HUECOS = threading.BoundedSemaphore(2)


def activo() -> bool:
    return bool(settings.llm_api_key)


def chat(mensajes: list[dict], temperatura: float = 0.3) -> str:
    if not activo():
        raise AppError("IA_DESACTIVADA", "Falta LLM_API_KEY en el .env", 503)
    if not _HUECOS.acquire(timeout=0):
        raise AppError("IA_OCUPADA", "La IA está atendiendo otras consultas. Vuelve a intentarlo en un momento.", 429)
    try:
        r = httpx.post(settings.llm_url.rstrip("/") + "/chat/completions",
                       headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                       json={"model": settings.llm_model, "messages": mensajes, "temperature": temperatura},
                       timeout=settings.llm_timeout_seg)
    except httpx.HTTPError as e:
        log.warning("llm_sin_respuesta", extra={"detalle": type(e).__name__})
        raise AppError("IA_SIN_RESPUESTA", "No se puede contactar con Spark AI", 502) from e
    finally:
        _HUECOS.release()
    # Spark AI arranca los modelos bajo demanda: mientras carga da 409 (GPU ocupada), 502 o 504.
    if r.status_code in (409, 502, 503, 504):
        raise AppError("IA_ARRANCANDO", "El modelo de IA se está iniciando en el servidor del centro. "
                       "Vuelve a intentarlo en unos minutos.", 503)
    if r.status_code == 401:
        raise AppError("IA_CLAVE", "La clave de Spark AI (LLM_API_KEY) no es válida", 502)
    if r.status_code != 200:
        log.warning("llm_error", extra={"detalle": f"{r.status_code} {r.text[:300]}"})
        raise AppError("IA_ERROR", f"Spark AI devolvió {r.status_code}", 502)
    texto = r.json()["choices"][0]["message"]["content"] or ""
    return PIENSA_RX.sub("", texto).strip()  # Qwen3 puede devolver su razonamiento entre <think>


def json_de(texto: str) -> dict:
    """Saca el primer objeto JSON de la respuesta (el modelo a veces lo envuelve en ```json)."""
    inicio, fin = texto.find("{"), texto.rfind("}")
    if inicio < 0 or fin < inicio:
        raise ValueError("La IA no devolvió datos legibles")
    datos = json.loads(texto[inicio:fin + 1])
    if not isinstance(datos, dict):
        raise ValueError("La IA no devolvió datos legibles")  # noqa: TRY004 (con_ia captura ValueError)
    return datos
