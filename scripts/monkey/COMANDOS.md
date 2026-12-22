# Monkey test · comandos

```bash
# Mocks: OCR simulado y stub de IA (por defecto)
bash scripts/monkey/ejecutar.sh

# OCR real (Ollama del host y Spark AI con las claves de .env)
bash scripts/monkey/ejecutar.sh real

# Volver a mocks explícitamente
bash scripts/monkey/ejecutar.sh mock

# OCR real sin el PDF de 100 páginas
MONKEY_EXCLUIR=pdf_100_paginas.pdf bash scripts/monkey/ejecutar.sh real

# OCR real sin el PDF de 100 páginas ni la tabla de 1.000 filas
MONKEY_EXCLUIR=pdf_100_paginas.pdf,tabla_1000_filas.pdf bash scripts/monkey/ejecutar.sh real

# Dejar la app encendida al terminar (http://127.0.0.1:8012, transcriptor@monkey.local / monkey-ficticio)
MONKEY_MANTENER=1 bash scripts/monkey/ejecutar.sh

# Igual con OCR real y sin el PDF de 100 páginas
MONKEY_MANTENER=1 MONKEY_EXCLUIR=pdf_100_paginas.pdf bash scripts/monkey/ejecutar.sh real

# Segundos sin avance antes de dar un documento por atascado (no un tope por documento)
MONKEY_ESPERA_OCR=3600 bash scripts/monkey/ejecutar.sh real

# Solo la fase de anonimización con OCR real (sin corpus base/tortura, interfaz ni fuzzing)
MONKEY_SOLO_ANONIMIZACION=1 bash scripts/monkey/ejecutar.sh real

# Solo la fase de IA con Spark AI real (sin corpus, anonimización, interfaz ni fuzzing)
MONKEY_IA=1 bash scripts/monkey/ejecutar.sh real
# Igual dejando la app encendida en http://127.0.0.1:8012 al terminar
MONKEY_MANTENER=1 MONKEY_IA=1 bash scripts/monkey/ejecutar.sh real

# Calidad del OCR: umbral más estricto o desactivarla en la pista real
MONKEY_CALIDAD_MIN=0.75 bash scripts/monkey/ejecutar.sh real
MONKEY_CALIDAD_OCR=0 bash scripts/monkey/ejecutar.sh real

# Anonimización con OCR real (activa por defecto en la pista real; apagar con 0)
MONKEY_ANONIMIZACION=0 bash scripts/monkey/ejecutar.sh real

# Más tiempo de espera por pregunta a la IA (por defecto 960 s)
MONKEY_ESPERA_IA=1200 bash scripts/monkey/ejecutar.sh real

# Sin navegador (solo API, permisos y carreras)
MONKEY_UI=0 bash scripts/monkey/ejecutar.sh

# Añadir el PDF de 500 MB
MONKEY_ENORME=1 bash scripts/monkey/ejecutar.sh

# Fuzz más estricto y más ejemplos
MONKEY_CHECKS=all MONKEY_EXAMPLES=20 bash scripts/monkey/ejecutar.sh

# Otro puerto para la web del monkey
MONKEY_PUERTO=8013 MONKEY_MANTENER=1 bash scripts/monkey/ejecutar.sh

# Siempre en modo real sin escribir el argumento (en el .env de la raíz)
# MONKEY_REAL=1

# Parar y borrar la app temporal del monkey (mocks)
docker compose -f docker-compose.monkey.yml down -v

# Parar y borrar la app temporal del monkey (OCR real)
docker compose -f docker-compose.monkey.yml -f docker-compose.monkey.real.yml down -v
```
