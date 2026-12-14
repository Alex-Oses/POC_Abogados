# Monkey test — utilidades

Preparación de las sesiones del plan [`Pruebas de mono`](../../vault/Proyecto/Pruebas%20de%20mono%20(monkey%20testing).md).
Aquí solo hay el corpus y el informe; las pruebas se lanzan a mano contra el entorno de
desarrollo, nunca contra el servidor ni la VM que se enseña desde fuera.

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
