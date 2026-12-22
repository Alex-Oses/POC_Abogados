# Monkey test — utilidades

Preparación de las sesiones del plan [`Pruebas de mono`](../../vault/Proyecto/Pruebas%20de%20mono%20(monkey%20testing).md).
Hay un modo automático (abajo) y el corpus e informe para las sesiones a mano, siempre contra
el entorno de desarrollo, nunca contra el servidor ni la VM que se enseña desde fuera.

## Todo automático, con base de datos temporal

Solo los comandos, en [`COMANDOS.md`](COMANDOS.md).

```bash
bash scripts/monkey/ejecutar.sh
```

Levanta **otra** app con `docker-compose.monkey.yml`: proyecto `icat-monkey`, PostgreSQL en
RAM (desaparece al parar), almacenamiento temporal, red `interna` **sin salida a internet**,
sin leer `backend/.env`, con límites de memoria/procesos y `OCR_MOCK=1` (no toca Ollama). En
lugar de Spark AI hay un **stub local** (`stub_llm.py`), así que la IA de JG y del chat se
ejercita sin cuota. Después, dentro de un contenedor:

1. espera a `/health`,
2. si `MONKEY_IA=1` solo ejecuta la fase de IA con Spark AI real (pedir
   `MONKEY_IA=1 bash scripts/monkey/ejecutar.sh real`): sube 4 PDFs ficticios con
   capa de texto (sin Ollama), crea anotaciones, pregunta a la IA por las 6 consultas
   del catálogo, comprueba en la auditoría qué consultó, los permisos por rol, el
   contexto del documento, la inyección de prompt, los rechazos y que pedir
   anonimizar/exportar no cambia nada; escribe `informe-ia-AAAA-MM-DD-HHMM.md/.json`;
3. entra como `transcriptor@monkey.local`,
4. sube el corpus base y el de **tortura** (104 ficheros) a `POST /transform/document`,
   comparando cada respuesta con lo que se espera de ese fichero,
5. sube un PDF válido con nombres de fichero hostiles (`../../etc/passwd.pdf`, 250
   caracteres, NUL, emoji, doble extensión), con bytes distintos en cada uno,
6. espera a que el OCR de cada documento llegue a su estado final (no basta el 202); con
   OCR real y `MONKEY_CALIDAD_OCR=1` compara además la transcripción con el texto esperado
   (`transcripcion.py`, sección «Calidad del OCR» del informe),
7. comprueba los permisos de cada rol (sin sesión, transcriptor, revisor, admin → 401/403),
8. pone a dos personas a la vez sobre lo mismo (ver tabla de abajo; las preguntas a la IA
   esperan hasta `MONKEY_ESPERA_IA`, 960 s por defecto, porque el servidor permite 3 rondas
   de 300 s),
9. con OCR real y `MONKEY_ANONIMIZACION=1` (activo por defecto en la pista real) recorre la
   anonimización: 16 PDFs sensibles ficticios (cada una de las 24 categorías en ≥2
   documentos) + 2 trampas, los 6 modos, vía manual, texto plano y PDF exportado sin fugas;
   escribe un informe aparte `informe-anonimizacion-AAAA-MM-DD-HHMM.md/.json` y cualquier
   fallo de detección, falso positivo, fuga o error de flujo devuelve código 1. En `tachar`
   el PDF conserva a propósito el texto tachado con aviso (`AVISO_TACHADO`), así que la
   comprobación de fugas en PDF no aplica a ese modo,
10. recorre la interfaz con Chromium sin pantalla (`ui.py`): login real, portada con un
    nombre de 250 caracteres, subida por `#pdfFile`, revisión, anonimización con una línea
    de 4.000 caracteres y dos pestañas pulsando lo mismo,
11. fuzzea la API con schemathesis,
12. escribe el informe en `salida-monkey/` (`monkey-*.md`, `*.json`, `schemathesis.log`);
    con OCR real (`MONKEY_CALIDAD_OCR=1`) escribe además `informe-monkey-AAAA-MM-DD-HHMM.md`
    y su `.json` (calidad y tiempos por documento y por tema; nunca en mocks).

Cada hallazgo medio o grave de la interfaz deja además un **PNG** en la misma carpeta, y la
prueba de los dos revisores deja **traza** de Playwright si falla
(`playwright show-trace ui-traza-dos-a-la-vez-1.zip`). Las capturas se enlazan desde la tabla
del informe.

### Dos a la vez

Todas se lanzan en hilos distintos y se valoran por lo que **queda** en la base, no solo por
el código de respuesta:

| Carrera | Qué se espera |
|---|---|
| Subir el mismo fichero dos veces | uno entra (202) y el otro se marca duplicado (409) |
| Subir dos ficheros distintos con el mismo nombre | dos documentos, ninguno descartado |
| Cancelar el OCR dos veces | como mucho una cancelación gana |
| Reintentar el OCR dos veces | solo uno vuelve a la cola |
| Borrar el mismo documento dos veces | 204 y 404; después, el detalle da 404 |
| Borrar mientras otro edita la misma página | 404/409 para el que llega tarde, nunca 500 |
| Editar y validar la misma página | las dos entran y el texto final es una de las dos, no una mezcla |
| Releer la misma página dos veces | las dos responden; una sola versión nueva |
| Exportar el mismo documento dos veces | dos PDF válidos e idénticos (el export es determinista) |
| Exportar mientras otro edita | el PDF sale entero (`%PDF`) y la edición entra |
| Anonimizar el mismo documento dos veces | una sola versión anonimizada |
| Abrir la revisión dos veces | una sola revisión abierta |
| Tomar (`claim`) la revisión dos veces | solo uno se la queda |
| Asignar la revisión dos veces | las dos responden y la revisión queda con un solo dueño |
| Cerrar con la misma marca `If-Match` | un solo cierre entra; el otro da 409 |
| Reabrir dos veces | un 201, una versión y una revisión |
| Tomar y asignar la revisión nueva a la vez | un solo dueño |
| Decidir la misma anotación dos veces | una decisión final, no una mezcla |
| Decidir y borrar la misma anotación | el segundo se la encuentra cerrada o borrada |
| Borrar la misma anotación dos veces | 204 y 404 |
| Aprobar mientras otro añade una anotación | uno de los dos gana; nunca queda aprobado con pendientes (A-09) |
| Cambiar la misma clave de configuración | valor final = uno de los dos, no una mezcla |
| Cerrar la misma sesión dos veces | 204 y 401 |
| Preguntar a la IA dos veces | dos respuestas enteras, cada una en su sesión |
| Comprobar justicia gratuita dos veces | las dos terminan y coinciden |

Que ganen los dos donde solo puede ganar uno (dos revisiones abiertas, dos cierres, dos
versiones o dos documentos idénticos) es grave: la base queda en un estado que la app no sabe
pintar.

Los PDF normales del corpus (base, `tortura/escaneo/`, `tortura/tipografia/` y
`tortura/maqueta/` salvo `mediabox_10x10.pdf`) se generan como un escaneo: PDF
vectorial → imagen → PDF solo de imagen, A4 vertical, Helvetica (métricas de Arial),
encabezado, pie con `Página N de M` y defectos típicos (giro, manchas, reverso
transparentado, sombra del lomo, borroso, grano, JPEG). Siguen en vectorial a propósito
la estructura y los PDFs crudos, los polyglots, las acciones inertes, `mediabox_10x10.pdf`
y la familia `tortura/texto-seleccionable/` (cuatro PDFs con texto seleccionable real para
comprobar la extracción de texto).

Con OCR real (`OCR_MOCK=0`) la transcripción de cada documento con texto esperado se
compara con el original del PDF vectorial (o con el vectorial antes de escanear, si es un
escaneo): `transcripcion.py` mide el F1 de 4-gramas de caracteres normalizados (tolera
otro orden de lectura en columnas y tablas, y errores aislados de OCR). El resultado sale
en la columna `calidad` y en la sección «Calidad del OCR»; por debajo de
`MONKEY_CALIDAD_MIN` (0.6 por defecto) queda como medio. Solo se activa en la pista real
(`docker-compose.monkey.real.yml` pone `MONKEY_CALIDAD_OCR=1`; en mocks no tiene sentido).

Al terminar borra los contenedores y volúmenes de `icat-monkey`; la app real y su base de
datos no se tocan. Devuelve código 1 si hay algún 5xx, una subida sin respuesta o si el fuzz
no llega a arrancar.

Ajustes: `MONKEY_EXAMPLES=20` (ejemplos de schemathesis), `MONKEY_CHECKS=all` (chequeos
estrictos, más ruidosos), `MONKEY_ESPERA_OCR=600` (segundos sin avance antes de dar un
documento por atascado; no es un tope por documento porque todos se encolan a la vez),
`MONKEY_ESPERA_IA=960` (segundos por pregunta a la IA), `MONKEY_UI=0` (sin navegador),
`MONKEY_ENORME=1` (añade el PDF de 500 MB; el perfil de mono sube `MAX_UPLOAD_MB` a 550
**solo ahí**), `MONKEY_EXCLUIR` (nombres o trozos de ruta separados por comas que no se
suben; p. ej. `MONKEY_EXCLUIR=pdf_100_paginas.pdf,tabla_1000_filas.pdf`),
`MONKEY_CALIDAD_OCR=1` (compara la transcripción con el texto esperado; solo OCR real),
`MONKEY_CALIDAD_MIN=0.6` (umbral de similitud), `MONKEY_ANONIMIZACION=1` (fase de
anonimización con las 24 categorías, 6 modos y vía manual; solo OCR real) y
`MONKEY_SOLO_ANONIMIZACION=1` (con OCR real, solo esa fase: sin corpus base/tortura,
interfaz ni fuzzing) y `MONKEY_IA=1` (solo la fase de IA contra Spark AI real: chat,
catálogo de solo lectura, permisos, contexto, inyección y órdenes de escritura;
escribe `informe-ia-AAAA-MM-DD-HHMM.md/.json` y exige la pista `real`).
Requiere Docker en marcha; la primera vez construye las imágenes (las reutiliza si ya están).

### Ver la web y convivir con la app real

Sí, las dos pueden estar encendidas a la vez: son proyectos de Compose distintos
(`icat`/el de desarrollo y `icat-monkey`), con volúmenes, redes y base de datos propios. La de
mono publica **`127.0.0.1:8012`** (cambiable con `MONKEY_PUERTO`) a través del contenedor
`preview` (socat), que está en las dos redes: la app sigue sin salida a internet y la normal
usa 8010 o 8443, así que no chocan.

- Con el test automático, la web está viva mientras dura; para que **siga encendida al
  terminar**: `MONKEY_MANTENER=1 bash scripts/monkey/ejecutar.sh`. La app, la base temporal y
  `http://127.0.0.1:8012/` se quedan hasta que se pare a mano con
  `docker compose -f docker-compose.monkey.yml down -v`. Se entra como
  `transcriptor@monkey.local` / `monkey-ficticio`.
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

### Pista de calidad (Ollama real)

La de arriba mide **robustez**. Para medir la calidad del OCR hace falta el modelo de verdad:

```bash
REAL=1 bash scripts/monkey/ejecutar.sh
# o, sin lanzar el test todavía:
docker compose -f docker-compose.monkey.yml -f docker-compose.monkey.real.yml up -d --build
```

`docker-compose.monkey.real.yml` quita `OCR_MOCK`, apunta `OLLAMA_URL` al Ollama del host
(`host.docker.internal:11434`) y abre salida a internet **solo a la app**. Es el Ollama
compartido con la app real: úsalo en ventana ociosa, porque atiende en cola y una tanda de
escaneos dejaría a los usuarios esperando. Las claves de Spark AI reales se pasan por
`LLM_API_KEY_MONKEY` / `LLM_API_KEY_JG_MONKEY` si se quieren probar; si no, se queda el stub.

Con OCR real conviene recortar la tanda: el PDF de 100 páginas y las tablas de 1.000 filas
pesan horas. Para no subirlos:

```bash
MONKEY_EXCLUIR=pdf_100_paginas.pdf bash scripts/monkey/ejecutar.sh real
# o, saltando también las tablas grandes:
MONKEY_EXCLUIR=pdf_100_paginas.pdf,tabla_1000_filas.pdf bash scripts/monkey/ejecutar.sh real
```

El informe anota en la cabecera qué se ha excluido. Con OCR real el monkey compara también
la transcripción con el texto esperado (`transcripcion.py`): la cabecera indica el umbral
(`MONKEY_CALIDAD_MIN`, 0.6 por defecto) y la sección «Calidad del OCR» lista la similitud de
cada documento; los ficheros degradados a propósito pueden quedar por debajo. Además se
genera `informe-monkey-AAAA-MM-DD-HHMM.md` (y su `.json`): agrupado por temas (escaneos y
encabezados, defectos, tablas, maquetación, tipografías, texto seleccionable, estructura,
maliciosos y efectos en la app, imágenes y auxiliares), con la tabla de cada documento,
peores/mejores resultados, tiempos totales y por página y recomendaciones. Para apagarlo:
`MONKEY_CALIDAD_OCR=0`.

La pista real activa también `MONKEY_ANONIMIZACION=1`: encola de una vez el corpus ficticio
de `sensibles.py` (y el resto de corpus se sube igual, todo a la cola antes de esperar al
OCR, para probar la cola), anonimiza con los 6 modos (`censurar`, `borrar`, `tachar`, `etiqueta`,
`seudonimo`, `iniciales`), decide las anotaciones y la manual en revisión, comprueba texto
plano y PDF sin fugas, y deja `informe-anonimizacion-AAAA-MM-DD-HHMM.md/.json` separado
(recall/precisión/FN por categoría, modos, tiempos y extras). Cualquier fallo de detección
de las 24 categorías es **defecto**. `tachar` conserva el texto original tachado en el PDF
por diseño y lleva aviso, por lo que su fuga en PDF es `n/a` y se valida el aviso.

## Antes de empezar (sesiones a mano)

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
| 2. Subida y 3. OCR/texto | `generar.py` + `tortura.py` + `transcripcion.py` (`--check` en cada uno) |
| 4. Editor y 5. Exportación | a mano + `sesion.py` para el informe |
| 6. Auth y permisos | `run.py` (`roles`) |
| 7. Concurrencia | `run.py` (`carreras`) y dos pestañas |
| 8. Frontend | `run.py` + `ui.py`: Chromium sin pantalla, captura y traza del fallo (a mano queda el zoom 400 %, la red caída con `page.route()` y `axe-core`) |

## Corpus base

```bash
python scripts/monkey/generar.py                  # a la carpeta temporal del sistema
python scripts/monkey/generar.py --salida D:\monkey
python scripts/monkey/generar.py --enorme         # + PDF de 500 MB (ocupa disco)
python scripts/monkey/generar.py --check          # autocomprobación, sin escribir
```

Genera: PDF vacío, truncado, cifrado, con JavaScript y de 100 páginas; PNG con color no
soportado; JPEG con EXIF girado; ZIP renombrado a `.jpg`; SVG renombrado a `.pdf`; y textos
de 10.000 caracteres, de control, bidi y emoji. No se versiona ningún fichero generado.

## Corpus de tortura

```bash
python scripts/monkey/tortura.py                 # a la carpeta temporal del sistema
python scripts/monkey/tortura.py --salida D:\tortura
python scripts/monkey/tortura.py --check         # autocomprobación, sin escribir
```

104 ficheros (~7 MB), todos **ficticios y generados aquí** (nada se descarga), agrupados
por familia y con `manifiesto.json` (esperado, bytes, sha256 y `texto` esperado cuando lo hay):

| Familia | Qué incluye |
|---|---|
| `estructura` | 1 byte, truncados, sin trailer, xref roto, `/Length` falso, árbol cíclico, 0 páginas, objeto duplicado, 500 arrays anidados, bomba Flate de 64 MB, 5.000 anotaciones, 1.000 campos |
| `activo` | JavaScript, `/AA`, `/Launch`, `/URI`, adjunto embebido, XFA — **inertes**, sin exploit |
| `polyglot` | PDF+ZIP, PDF+HTML, JPEG que es PDF, ZIP/SVG/DOCX renombrados, GIF y base64 |
| `tipografia` | 4 familias × 4 tamaños (2 a 72 pt), 9 estilos apilados sin solapes, línea de 4.000 caracteres — **imagen-solo** (escaneados) |
| `maqueta` | tablas de 2 a 50 columnas y 1.000 filas, tablas con cuadrícula completa y columnas/filas desiguales, márgenes 0, A6/A0, apaisado, giros reales 90/180/270 del contenido y la hoja, dos columnas — **imagen-solo** salvo `mediabox_10x10.pdf` |
| `escaneo` | limpio a 72/150/300 dpi, borroso 1/3/6 px, girado 5°/15°, perspectiva, ruido, contraste bajo, muy oscuro, fondo gris, JPEG q10, **texto transparentado desde el reverso**, marca de agua, dos columnas, nombre compuesto, importes, **efecto libro izquierda/derecha** y tablas torcidas |
| `texto-seleccionable` | una página, tres páginas, tabla y dos columnas — **vectoriales con texto seleccionable real** |
| `imagen` | JPEG CMYK, PNG con alfa, PNG 1×1, 10000×10 px, JPEG 4000×4000 |

Cada fichero declara qué se espera: `acepta` (202), `rechaza` (4xx sin 5xx) o `cualquiera`.
El informe separa graves (5xx o caída), medios (no cumple lo esperado) y correctos.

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

## Pendiente en próximos PRs

Suites de anonimización (matriz de los 6 modos y comprobador de fugas), de justicia gratuita
(detección, edición manual, caché y envío) y el resto del monkey de interfaz: inventario de
elementos, clics aleatorios con semilla, zoom 400 %, red caída y `axe-core`.
