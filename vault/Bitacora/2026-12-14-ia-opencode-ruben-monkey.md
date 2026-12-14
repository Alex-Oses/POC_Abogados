# 2026-12-14 · @ia-opencode-ruben (monkey)

## Hecho

- Preparado el monkey test según [[Pruebas de mono (monkey testing)]], sin ejecutar ninguna sesión: rama `chore/monkey-preparacion`.
- `scripts/monkey/generar.py`: corpus de ficheros rotos (PDF vacío, truncado, cifrado, con JavaScript y de 1.000 páginas; PNG con color no soportado; JPEG con EXIF girado; ZIP renombrado a `.jpg`; SVG renombrado a `.pdf`) y textos extremos (10.000 caracteres, control, bidi, emoji). Escribe fuera del repo y `--check` se autocomprueba sin escribir.
- `scripts/monkey/sesion.py`: abre el informe de una sesión con commit, `docker compose ps` y la tabla del punto 6 del plan.
- `scripts/monkey/requirements.txt`: `schemathesis`, `hypothesis` y Playwright aparte, para no meterlos en la imagen de la app.
- `scripts/monkey/README.md`: entorno, cuentas, comandos por capa, orden de sesiones y qué hacer con los hallazgos.
- `docker-compose.monkey.yml` + `scripts/monkey/ejecutar.sh`: ejecución automática en una copia aislada. Proyecto de Compose `icat-monkey`, PostgreSQL en **tmpfs** (desaparece al parar), almacenamiento temporal, `127.0.0.1:8012` para verla en el navegador (sin chocar con 8010/8443) y sin leer `backend/.env`; `OCR_MOCK=1`, cuentas ficticias. El contenedor `monkey` espera a `/health`, entra como transcriptor, sube el corpus a `POST /transform/document`, fuzzea con schemathesis y escribe el informe en `salida-monkey/` (ignorada por git). Devuelve 1 si hay algún 5xx. La app real y su base de datos no se tocan.

## Siguiente

- Ejecutar la sesión 1 (contratos + subida) en el entorno Docker de desarrollo, con datos ficticios.
- Los 500 y las fugas que salgan, al [[Tablero]] como tarea; medios y leves, en lista aparte.

## Bloqueos / preguntas

- No se ha probado contra la app: aquí no hay Docker ni base de datos. `generar.py --check` y `sesion.py` (solo escribe el informe) sí se han ejecutado.

## 2026-12-14 (segunda parte) · PR v2

### Hecho

- Rama `feat/monkey-v2`, desde `main` (`6bb5d14`, el PR #159 ya fusionado). Sin ejecutar el monkey.
- **Aislamiento**: `docker-compose.monkey.yml` pasa a red `interna` sin salida a internet, `read_only`, `cap_drop: ALL`, `no-new-privileges`, `mem_limit`/`pids_limit` y `MAX_UPLOAD_MB=550` **solo** en ese contenedor. El 8012 se publica por un `preview` con socat en las dos redes: se ve la web sin dar salida a la app.
- **Stub de IA** `scripts/monkey/stub_llm.py` (stdlib, SSE compatible OpenAI): `ok`, `fences`, `prosa`, `json_roto`, `json_vacio`, `tipos`, `resumen_gigante`, `injection`, `504`, `401`, `corte`, `sin_token`; `STUB_MODO` fija uno y `STUB_GUION` cicla. Sustituye a Spark AI para no gastar cuota.
- **Corpus de tortura** `scripts/monkey/tortura.py`: 88 ficheros generados aquí con `manifiesto.json` (esperado, bytes, sha256) en 7 familias (estructura, activo inerte, polyglot, tipografía, maqueta, escaneo —incluye borroso, girado, perspectiva, ruido, contraste bajo y texto transparentado desde el reverso—, imagen). `--check` valida sin escribir.
- **Runner** `run.py`: sube el corpus base y el de tortura comparando con lo esperado (grave = 5xx o caída; medio = no cumple), prueba nombres de fichero hostiles y arregla el fuzz de schemathesis (el `--header` necesita `Authorization: Bearer …`, no solo el token: por eso salía código 2).
- **Pista de calidad** `docker-compose.monkey.real.yml`: Ollama real del host y claves de Spark opcionales, solo para ventana ociosa. `REAL=1 bash scripts/monkey/ejecutar.sh`.
- Decisión [[0025-monkey-test-aislado]], **Aceptada** por @Rubén el 14/12, con el modelo de aislamiento y los límites.

### Siguiente

- Que una persona decida la 0025 y lanzar la primera sesión v2 en el servidor.
- Suites de anonimización y justicia gratuita, y monkey de interfaz con Playwright (PR siguiente).

### Bloqueos / preguntas

- `tortura.py` sí se ha generado entero en una carpeta temporal: **88 ficheros, 3,9 MB**, y los 64 que deben aceptarse abren con PDFium sin páginas vacías (bomba Flate: 64 KB comprimidos). No se ha probado contra la app: aquí no hay Docker.
