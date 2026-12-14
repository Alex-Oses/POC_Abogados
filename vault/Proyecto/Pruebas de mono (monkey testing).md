# Pruebas de mono (monkey testing)

Plan para comprobar que la aplicación aguanta entradas absurdas, malformadas o aleatorias sin romperse, sin perder datos y sin filtrar información. Complementa los tests de regresión (`backend/tests`), no los sustituye.

Relacionado: [[API]] · [[Base de datos]] · [[Anonimizacion con Presidio]] · [[Coherencia]] · [[0025-monkey-test-aislado]].

## 1. Reglas de la partida

- **Entorno aislado**: `docker-compose.monkey.yml` (proyecto `icat-monkey`, base de datos temporal) para el modo automático y el `docker-compose.yml` de desarrollo para las sesiones a mano. Nunca `docker-compose.servidor.yml` ni la VM que se enseña desde fuera.
- **Solo datos ficticios**. Nada real del ICAT ni datos personales de verdad.
- Una sesión = una capa (ver tabla del punto 4), con límite de tiempo y de recursos.
- **Anotar todo**: petición, respuesta, código HTTP, tiempo y si la base de datos quedó inconsistente.
- **No hacer fuerza bruta contra el login real**: `limitar_login` bloquea cuentas y ensucia la sesión.
- No usar `down -v` en una máquina compartida: borra volúmenes con datos de otras personas.

## 2. Preparación del entorno

```bash
cd ~/POC_Abogados
printf 'DB_PUERTO=5433\nAPP_PUERTO=8010\n' > .env
bash scripts/arrancar_docker.sh                # construye, arranca BD + app y espera /health
curl -s http://127.0.0.1:8010/health           # {"estado":"ok",...}
bash scripts/usuarios_dev.sh                   # cuentas y contraseña de desarrollo
```

Cuentas de desarrollo (`ENTORNO=desarrollo`): `transcriptor@icat.local`, `revisor@icat.local`, `trabajador1..4@icat.local` y el admin (misma contraseña). Sirven para repetir cada caso con cada rol.

La imagen de Docker instala `es_core_news_md` (`backend/Dockerfile:24`). **La anonimización con nombres y lugares solo se puede probar aquí**: en un venv normal, Presidio y spaCy pueden faltar y `/anonymize` responde `PRESIDIO_UNAVAILABLE` (503).

Tras cambiar código: `docker compose up -d --build --force-recreate`. Sin `--build` se sigue sirviendo la imagen vieja.

Logs durante la sesión: `docker compose logs -f app`.

### Modo automático (recomendado para las capas 1 y 2)

```bash
bash scripts/monkey/ejecutar.sh
```

Levanta **otra** copia en el proyecto de Compose `icat-monkey` (ver [[0025-monkey-test-aislado]]) y ejecuta solas las capas 1 y 2, sin tocar la app real:

- PostgreSQL y almacenamiento en `tmpfs`: desaparecen al parar;
- red `interna` sin salida a internet, `read_only`, `cap_drop: ALL` y límites de memoria y procesos;
- `OCR_MOCK=1` y un **stub de IA** local en lugar de Spark AI;
- sube el corpus base y el de tortura, compara cada respuesta con lo esperado, prueba nombres de fichero hostiles y fuzzea la API con `schemathesis`;
- deja el informe en `salida-monkey/` (`monkey-*.md`, `.json`, `schemathesis.log`).

`MONKEY_MANTENER=1` deja la app en `http://127.0.0.1:8012` para mirarla (reenvía el puerto en VS Code). `REAL=1` cambia a Ollama y claves reales, solo en ventana ociosa. Las capas 3 a 8 siguen siendo manuales.

## 3. Herramientas

| Necesidad | Herramienta | Notas |
|---|---|---|
| Fuzz de la API desde el OpenAPI | [`schemathesis`](https://schemathesis.readthedocs.io) | `schemathesis run http://127.0.0.1:8010/openapi.json` |
| Propiedades de funciones puras | `hypothesis` | offsets, `tablas.ubicar`, `con_tabs`, paginación |
| Corpus de ficheros rotos | generador propio | `scripts/monkey/generar.py` (13 ficheros base) y `tortura.py` (88 de tortura, con `manifiesto.json` y lo esperado de cada uno); se generan **fuera del repo** |
| IA de JG y del chat | stub propio | `scripts/monkey/stub_llm.py`: compatible OpenAI/SSE, con respuestas rotas a propósito; no gasta cuota |
| UI | Playwright | `page.route()` para simular red caída |
| Texto aleatorio | generador propio | unicode, bidi, control chars, longitudes extremas |

`schemathesis`, `hypothesis`, Playwright y Pillow/ReportLab/PDFium para el corpus están en `scripts/monkey/requirements.txt`, **aparte** de las dependencias de la app:

## 4. Capas y casos

Ejecutar en este orden: primero donde suele haber 500, al final lo más difícil de reproducir.

| # | Capa | Casos | Qué se espera |
|---|---|---|---|
| 1 | Contratos de API | tipos cambiados, `null` donde no toca, strings de 10 MB, emojis, RTL, JSON anidado, `Content-Type` erróneo, campos de más | 4xx con JSON de error; nunca 500 crudo |
| 2 | Subida de ficheros | PDF de 0 bytes, truncado, cifrado, con contraseña, 1.000 páginas, 500 MB, PNG CMYK, EXIF girado, `.jpg` que es un ZIP, SVG renombrado, PDF con JavaScript o adjuntos | rechazo limpio, sin agotar disco ni memoria |
| 3 | OCR y texto | página en blanco, contraste 0, rotada 90/180, línea de 10.000 caracteres, caracteres de control, bidi, tabla de 50 columnas, celdas combinadas, filas separadas por líneas en blanco | no inventar tablas ni perder offsets |
| 4 | Editor y offsets | borrar todo, pegar HTML con `<script>`, tablas anidadas, emojis, 500 × `Ctrl+Z`, imagen con caja fuera de la página | offsets válidos, sin XSS, sin corromper el texto |
| 5 | Exportación | exportar sin revisar, tras editar, dos exports a la vez, documento eliminado, documento de otro usuario (IDOR), ZIP con 200 documentos, nombre con `../` | idempotencia y hash estable; sin path traversal ni fugas |
| 6 | Auth y permisos | token caducado o alterado, cookie manipulada, rol cambiado en caliente, UUID inválidos, cabeceras inyectadas, 100 logins seguidos | 401/403 correctos y bloqueo del login |
| 7 | Concurrencia | dos revisores reclamando la misma revisión, cancelar durante el OCR, reintentar en bucle, borrar mientras se exporta, SSE cortado y reconectado | sin dobles asignaciones ni estados zombis |
| 8 | Frontend | zoom 400 %, textos gigantes, sin red, doble clic en todo, `Esc`/`Tab`/`Ctrl+Z` a destajo, nombres de fichero larguísimos | sin pantallas rotas ni pérdida de datos |

## 5. Cómo se ejecuta una sesión

1. **Elegir la capa** y anotar la versión: `git rev-parse --short HEAD` y `docker compose ps`.
2. **Preparar el corpus** de esa capa (ficheros o payloads) en una carpeta temporal fuera del repo: `python scripts/monkey/generar.py` y `python scripts/monkey/tortura.py`.
3. **Ejecutar los casos a mano o con script**, de uno en uno, guardando la pareja petición/respuesta.
4. **Clasificar cada hallazgo**:
   - **Grave**: 500 sin control, pérdida o corrupción de datos, fuga entre usuarios, path traversal, cuelgue del worker.
   - **Medio**: 4xx con mensaje inútil, estado inconsistente recuperable, lentitud desproporcionada.
   - **Leve**: mensaje mejorable, log ruidoso.
5. **Comprobar la base de datos** al terminar la capa: documentos en estados imposibles, revisiones duplicadas, auditoría sin evento. Usar el diccionario de datos (`docs/architecture/data-dictionary.md`).
6. **Reiniciar el entorno** entre capas si una sesión dejó basura: `docker compose down -v` **solo** en una máquina de pruebas propia.

## 6. Evidencia y reporte

Por cada hallazgo, una fila:

| Campo | Ejemplo |
|---|---|
| Capa | Subida de ficheros |
| Caso | PDF truncado de 12 KB |
| Petición | `POST /api/v1/transform/document` con `file=roto.pdf` |
| Respuesta | 500 `Internal Server Error` (texto plano) |
| Esperado | 400 con `{"codigo": "PDF_INVALIDO", ...}` |
| Impacto | Grave |
| Reproducible | Sí, siempre |
| Notas | El log muestra `PdfiumError` sin capturar |

Al cerrar la sesión: resumen con número de casos, hallazgos por gravedad y enlaces a los logs guardados. Los graves se convierten en tarea del [[Tablero]]; los medios y leves, en una lista aparte.

## 7. Criterios de salida

- Ningún 500 sin cuerpo JSON de error.
- El original nunca se modifica ni se pierde; un fichero rechazado no deja basura.
- Los límites (tamaño, páginas, longitud) devuelven 4xx con mensaje útil.
- La auditoría no registra datos personales ni expone la IP a un revisor no admin.
- El hash del export no cambia entre dos ejecuciones idénticas.
- Tras cada capa, la base de datos queda coherente.

## 8. Orden y esfuerzo

| Sesión | Capas | Duración orientativa |
|---|---|---|
| 1 | Contratos + subida | media jornada |
| 2 | Exportación + permisos | media jornada |
| 3 | Concurrencia | una sesión |
| 4 | Frontend y editor | una sesión |

Si hay poco tiempo, las capas 1, 2 y 5 son las que más riesgo destapan (500 y fuga de datos).

## 9. Límites del plan

- No sustituye los tests de regresión ni la revisión manual con documentos reales anonimizados.
- La calidad de la anonimización (`PERSON`/`LOCATION`) depende del modelo de spaCy: hay que medirla, no solo comprobar que no rompe.
- El modo automático por defecto (`OCR_MOCK=1` + stub) mide **robustez**, no calidad: que el stub conteste bien no demuestra que Spark AI conteste bien. Para calidad hace falta `REAL=1` y un corpus con verdad conocida (pendiente).
- Sigue sin probarse contra la app real: mientras no haya una ejecución en el servidor, todo lo anterior es preparación.
- Un monkey test que pasa no demuestra ausencia de fallos; solo que ese caso concreto no lo rompe.
