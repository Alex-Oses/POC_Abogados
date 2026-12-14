# Monkey test — utilidades

Preparación de las sesiones del plan [`Pruebas de mono`](../../vault/Proyecto/Pruebas%20de%20mono%20(monkey%20testing).md).
Hay un modo automático (abajo) y el corpus e informe para las sesiones a mano, siempre contra
el entorno de desarrollo, nunca contra el servidor ni la VM que se enseña desde fuera.

## Todo automático, con base de datos temporal

```bash
bash scripts/monkey/ejecutar.sh
```

Levanta **otra** app con `docker-compose.monkey.yml`: proyecto `icat-monkey`, PostgreSQL en
RAM (desaparece al parar), almacenamiento temporal, sin puertos publicados, sin leer
`backend/.env` y con `OCR_MOCK=1` (no toca Ollama). Después, dentro de un contenedor:

1. espera a `/health`,
2. entra como `transcriptor@monkey.local`,
3. sube el corpus de ficheros rotos a `POST /transform/document`,
4. fuzzea la API con schemathesis,
5. escribe el informe en `salida-monkey/` (`monkey-*.md`, `*.json`, `schemathesis.log`).

Al terminar borra los contenedores y volúmenes de `icat-monkey`; la app real y su base de
datos no se tocan. Devuelve código 1 si hay algún 5xx.

Ajustes: `MONKEY_EXAMPLES=20` (ejemplos de schemathesis) y `MONKEY_CHECKS=all` (chequeos
estrictos, más ruidosos). Requiere Docker en marcha; la primera vez construye la imagen de
la app (la reutiliza si ya está).

### Ver la web y convivir con la app real

Sí, las dos pueden estar encendidas a la vez: son proyectos de Compose distintos
(`icat`/el de desarrollo y `icat-monkey`), con volúmenes y base de datos propios. La de mono
publica **`127.0.0.1:8012`** (cambiable con `MONKEY_PUERTO`) y la normal usa 8010 o 8443, así
que no chocan.

- Con el test automático, la web está viva mientras dura; para que **se quede**:
  `MONKEY_MANTENER=1 bash scripts/monkey/ejecutar.sh` (no borra nada al terminar).
- Solo la web, sin lanzar el test:

  ```bash
  docker compose -f docker-compose.monkey.yml up -d --build
  # http://127.0.0.1:8012/
  docker compose -f docker-compose.monkey.yml down -v    # al terminar
  ```

- En VS Code remoto: pestaña **Ports → Forward a Port → 8012**, y abre
  `http://localhost:8012/`. El reenvío funciona igual que con el 8010.

`down -v` en este compose solo borra `icat-monkey`; nunca uses `down -v` con
`docker-compose.servidor.yml` ni en el proyecto de la app real.

## Antes de empezar

```bash
printf 'DB_PUERTO=5433\nAPP_PUERTO=8010\n' > .env
bash scripts/arrancar_docker.sh
curl -s http://127.0.0.1:8010/health
bash scripts/usuarios_dev.sh
docker compose logs -f app          # en otra terminal
```

Solo datos ficticios. No uses `docker compose down -v` en una máquina compartida.

## Herramientas (aparte de la app)

```bash
pip install -r scripts/monkey/requirements.txt
```

| Capa | Herramienta |
|---|---|
| 1. Contratos de API | `schemathesis run http://127.0.0.1:8010/openapi.json --checks all` |
| 2. Subida y 3. OCR/texto | `generar.py` (corpus) |
| 4. Editor y 5. Exportación | a mano + `sesion.py` para el informe |
| 6. Auth y permisos | a mano (no fuerces el login: `limitar_login` bloquea la cuenta) |
| 7. Concurrencia | dos pestañas o dos `curl` en paralelo |
| 8. Frontend | Playwright (`page.route()` para simular red caída, zoom 400 %, dobles clics) |

## Corpus

```bash
python scripts/monkey/generar.py                  # a la carpeta temporal del sistema
python scripts/monkey/generar.py --salida D:\monkey
python scripts/monkey/generar.py --enorme         # + PDF de 500 MB (ocupa disco)
python scripts/monkey/generar.py --check          # autocomprobación, sin escribir
```

Genera: PDF vacío, truncado, cifrado, con JavaScript y de 1.000 páginas; PNG con color no
soportado; JPEG con EXIF girado; ZIP renombrado a `.jpg`; SVG renombrado a `.pdf`; y textos
de 10.000 caracteres, de control, bidi y emoji. No se versiona ningún fichero generado.

## Sesión

```bash
python scripts/monkey/sesion.py "Subida de ficheros" --salida D:\monkey
```

Crea `monkey-AAAA-MM-DD-<capa>.md` con el commit, el estado de `docker compose ps` y la tabla
del punto 6 del plan. Se rellena caso a caso, con la petición y la respuesta reales.

Al cerrar: resumen con casos y hallazgos por gravedad. Los **graves** van al
[`Tablero`](../../vault/Tablero.md) como tarea; los medios y leves, a una lista aparte.

## Orden

1. Contratos + subida (las que más 500 y fugas destapan).
2. Exportación + permisos.
3. Concurrencia.
4. Frontend y editor.

Entre capas, revisa la coherencia de la base de datos con
[`data-dictionary.md`](../../docs/architecture/data-dictionary.md).
