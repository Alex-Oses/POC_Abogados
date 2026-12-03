"""Cliente mínimo de Spark AI (API compatible OpenAI) para el chat y el resumen de JG."""

import json
import re

import httpx

from app.core.config import settings
from app.core.errors import AppError

PIENSA_RX = re.compile(r"<think>.*?</think>", re.DOTALL)


def activo() -> bool:
    return bool(settings.llm_api_key)


def chat(mensajes: list[dict], temperatura: float = 0.3) -> str:
    if not activo():
        raise AppError("IA_DESACTIVADA", "Falta LLM_API_KEY en el .env", 503)
    try:
        r = httpx.post(settings.llm_url.rstrip("/") + "/chat/completions",
                       headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                       json={"model": settings.llm_model, "messages": mensajes, "temperature": temperatura},
                       timeout=settings.llm_timeout_seg)
    except httpx.HTTPError as e:
        raise AppError("IA_SIN_RESPUESTA", f"Spark AI no responde: {e}", 502) from e
    if r.status_code != 200:
        raise AppError("IA_ERROR", f"Spark AI devolvió {r.status_code}: {r.text[:200]}", 502)
    texto = r.json()["choices"][0]["message"]["content"] or ""
    return PIENSA_RX.sub("", texto).strip()  # Qwen3 puede devolver su razonamiento entre <think>


def json_de(texto: str) -> dict:
    """Saca el primer objeto JSON de la respuesta (el modelo a veces lo envuelve en ```json)."""
    inicio, fin = texto.find("{"), texto.rfind("}")
    if inicio < 0 or fin < inicio:
        raise ValueError("sin JSON")
    return json.loads(texto[inicio:fin + 1])
