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
# Con dos claves, chat y JG no se quitan los huecos entre sí.
_HUECOS = {"chat": threading.BoundedSemaphore(2), "jg": threading.BoundedSemaphore(2)}
SERVIDOR_CAIDO = ("El servidor de IA del instituto (Spark AI, Qwen) no responde ahora mismo. "
                  "No es un fallo de la aplicación: el resto funciona igual. Vuelve a intentarlo más tarde.")


def clave(grupo: str = "chat") -> str:
    """Clave de Spark AI: la de JG si está configurada; si no, la general."""
    if grupo == "jg" and settings.llm_api_key_jg:
        return settings.llm_api_key_jg
    return settings.llm_api_key


def activo(grupo: str = "chat") -> bool:
    return bool(clave(grupo))


def chat(mensajes: list[dict], temperatura: float = 0.3, grupo: str = "chat") -> str:
    api_key = clave(grupo)
    if not api_key:
        raise AppError("IA_DESACTIVADA", "Falta LLM_API_KEY en el .env", 503)
    huecos = _HUECOS.get(grupo, _HUECOS["chat"])
    if not huecos.acquire(timeout=0):
        raise AppError("IA_OCUPADA", "La IA está atendiendo otras consultas. Vuelve a intentarlo en un momento.", 429)
    # En streaming: el proxy de Spark AI corta a los 60 s sin datos (504), y un resumen largo tarda más.
    # Con stream los tokens llegan desde el principio y la conexión no se corta.
    partes: list[str] = []
    try:
        with httpx.stream("POST", settings.llm_url.rstrip("/") + "/chat/completions",
                          headers={"Authorization": f"Bearer {api_key}"},
                          json={"model": settings.llm_model, "messages": mensajes,
                                "temperature": temperatura, "stream": True},
                          timeout=settings.llm_timeout_seg) as r:
            if r.status_code == 401:
                raise AppError("IA_CLAVE", "La clave de Spark AI (LLM_API_KEY) no es válida", 502)
            if r.status_code != 200:
                # 409 (GPU ocupada por otro modelo), 502/504 (modelo arrancando o caído) y demás: culpa del servidor.
                log.warning("llm_error", extra={"detalle": f"{r.status_code} {r.read()[:300]!r}"})
                raise AppError("IA_SERVIDOR", SERVIDOR_CAIDO, 503)
            for linea in r.iter_lines():
                if linea.startswith("data:") and linea[5:].strip() != "[DONE]":
                    try:
                        evento = json.loads(linea[5:])
                        eleccion = (evento.get("choices") or [{}])[0] if isinstance(evento, dict) else {}
                        partes.append(((eleccion or {}).get("delta") or {}).get("content") or "")
                    except (ValueError, AttributeError, TypeError):
                        continue  # línea rara del gateway (error, choices nulo...): no rompe la petición
    except (httpx.HTTPError, ValueError) as e:  # corte a medias o línea SSE rota
        log.warning("llm_sin_respuesta", extra={"detalle": type(e).__name__})
        raise AppError("IA_SERVIDOR", SERVIDOR_CAIDO, 503) from e
    finally:
        huecos.release()
    return PIENSA_RX.sub("", "".join(partes)).strip()  # Qwen3 puede devolver su razonamiento entre <think>


def json_de(texto: str) -> dict:
    """Saca el primer objeto JSON de la respuesta (el modelo a veces lo envuelve en ```json)."""
    inicio, fin = texto.find("{"), texto.rfind("}")
    if inicio < 0 or fin < inicio:
        raise ValueError("La IA no devolvió datos legibles")
    datos = json.loads(texto[inicio:fin + 1])
    if not isinstance(datos, dict):
        raise ValueError("La IA no devolvió datos legibles")  # noqa: TRY004 (con_ia captura ValueError)
    return datos
