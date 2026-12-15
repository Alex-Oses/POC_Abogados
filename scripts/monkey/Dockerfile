FROM python:3.12-slim

WORKDIR /monkey
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

COPY scripts/monkey/requirements.txt .
# El driver de Playwright trae su propio Node y ese Node necesita libatomic1, que
# python:3.12-slim no instala: sin ella `playwright install` ni siquiera arranca.
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*
# Chromium con sus librerías: la interfaz se prueba en el servidor, sin pantalla (capa 8).
RUN pip install --no-cache-dir -r requirements.txt \
    && DEBIAN_FRONTEND=noninteractive playwright install --with-deps chromium

COPY scripts/monkey/ .
ENTRYPOINT ["python", "run.py"]
