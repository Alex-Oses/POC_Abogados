# 2026-12-03 · @ia-claude-alex

## Hecho
- `services/llm.py`: cliente mínimo de Spark AI (API compatible OpenAI, modelo `qwen32`). Quita los bloques `<think>` de Qwen3.
- Chat: `POST /api/v1/chat` y `GET /api/v1/chat/estado`; widget flotante abajo a la izquierda en todas las pantallas. Si hay documento abierto, lo pasa como contexto (recortado a 24.000 caracteres).
- Justicia gratuita: `jg.con_ia` pide a Qwen un resumen y los mismos datos en JSON. La IA completa o corrige los datos de las regex; el DNI se vuelve a validar con la letra. Si la IA falla, se quedan las regex y se muestra el aviso.
- Config: `LLM_URL`, `LLM_API_KEY`, `LLM_MODEL` en `backend/.env.example`. Sin clave no cambia nada.
- Tests: 2 nuevos en `test_jg.py` (con el LLM simulado).

## Siguiente
- Probar con la clave real y medir cuánto tarda Qwen en arrancar en frío.
- Si los expedientes pasan de ~24.000 caracteres, resumir por trozos.

## Bloqueos / preguntas
- Ver Preguntas abiertas: datos que salen al servidor del instituto.
