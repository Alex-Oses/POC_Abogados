FROM python:3.12-slim

WORKDIR /monkey
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

COPY scripts/monkey/requirements.txt .
# Chromium con sus librerías: la interfaz se prueba en el servidor, sin pantalla (capa 8).
RUN pip install --no-cache-dir -r requirements.txt \
    && playwright install --with-deps chromium

COPY scripts/monkey/ .
ENTRYPOINT ["python", "run.py"]
