# 0025 — Monkey test aislado: red sin salida, stub de IA y límites

- **Estado**: Aceptada
- **Fecha**: 2026-12-14
- **Autor**: @ia-opencode-ruben (propuesta para @Rubén)
- **Aceptada por**: @Rubén, 2026-12-14

## Contexto

El monkey test sube ficheros rotos y hostiles, fuerza flujos y fuzzea la API. Necesita la app
real funcionando, pero **no** puede tocar la base de datos del ICAT, ni el Ollama compartido
fuera de una ventana ociosa, ni gastar la cuota de Spark AI. Tampoco debe poder salir a
internet: si un PDF consiguiera ejecutar algo, no encontraría a dónde ir.

## Decisión

`docker-compose.monkey.yml` levanta una copia completa en el proyecto `icat-monkey`:

- **Datos**: PostgreSQL en `tmpfs` (desaparece al parar) y almacenamiento en `tmpfs`, con una
  clave Fernet ficticia. Volúmenes, imagen y project name propios.
- **Red**: una sola red `interna` con `internal: true`; ni la app ni el monkey tienen salida.
  El 8012 se publica con un `preview` (socat) que sí está en una red con puerto.
- **IA**: `scripts/monkey/stub_llm.py` compatible OpenAI/SSE, con modos rotos a propósito.
  Spark AI real solo en la pista `real`, con claves pasadas por entorno.
- **OCR**: `OCR_MOCK=1` por defecto; el modelo real solo con `docker-compose.monkey.real.yml`,
  un documento a la vez y en ventana ociosa (Ollama compartido).
- **Límites**: `read_only`, `cap_drop: ALL`, `no-new-privileges`, `mem_limit` y `pids_limit`
  por servicio; `MAX_UPLOAD_MB=550` solo en el contenedor de mono para el caso de 500 MB.
- **Gravedad**: 5xx o caída son graves (van al Tablero); no cumplir lo esperado, medio.

## Consecuencias

- El monkey no puede afectar a la app real ni a sus datos, y no depende de la red externa.
- La pista sin modelo mide robustez, no calidad de OCR: para calidad hace falta la pista real
  y un corpus con verdad conocida (pendiente).
- Los artefactos se generan, se revisan y se borran; no hay retención automática.
- Cualquier prueba nueva (anonimización, JG, UI) debe colgar de este mismo compose para no
  multiplicar entornos.
