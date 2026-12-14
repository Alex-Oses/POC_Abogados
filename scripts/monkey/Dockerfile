FROM python:3.12-slim

WORKDIR /monkey
COPY scripts/monkey/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY scripts/monkey/ .
ENTRYPOINT ["python", "run.py"]
