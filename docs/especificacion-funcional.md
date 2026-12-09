# Especificación funcional — piloto ICAT

| | |
|---|---|
| **Qué es** | Qué debe hacer la aplicación, para quién y **cómo se comprueba** cada cosa |
| **Estado** | Propuesta para revisión del equipo (30/11/2026) |
| **Para la entrega** | Demo del 02/12/2026 (ver `vault/Equipo.md`) |
| **Autor** | @ia-opencode-kevin |
| **Fuente de verdad** | [Contrato REST](api/endpoints.md), [reglas de negocio](reglas/reglas-de-negocio.md) y esquema `V1`–`V15` de [`docs/architecture/`](architecture/README.md). Si este documento discrepa, mandan ellos |

> La herramienta **ayuda a leer, no decide**. Ninguna transcripción, anonimización ni comprobación de
> justicia gratuita sustituye a la persona que revisa. Los datos de todas las pruebas son ficticios.

## 0. Cómo se lee

Cada requisito lleva un identificador `RF-NN`, su **estado** y un apartado **«Cómo comprobarlo»** con
pasos concretos y el resultado esperado. Los estados son:

| Estado | Significado |
|---|---|
| **Hecho** | Implementado y comprobable hoy en `main` |
| **Parcial** | Funciona el camino principal; falta un caso o una prueba |
| **Pendiente** | Especificado, aún sin implementar |
| **Fuera** | No entra en el piloto (se cita para que no se espere) |

Las comprobaciones manuales usan `BASE=http://127.0.0.1:8000/api/v1` y un `TOKEN` de sesión
(`POST /user/login`). El arranque completo está en el [README](../README.md#puesta-en-marcha) y en
[`docs/GUIA_SERVIDOR.md`](GUIA_SERVIDOR.md).

## 1. Objetivo y alcance

El ICAT recibe expedientes en papel o escaneados. Hoy se transcriben a mano y los datos personales se
tapan uno a uno. El piloto hace tres cosas, **siempre en local**:

1. **Leer**: transcribir el PDF página a página con OCR y marcar qué páginas no son fiables.
2. **Revisar**: comparar imagen y texto, corregir, validar página a página y comprobar la documentación
   de justicia gratuita.
3. **Anonimizar y exportar**: tapar los datos personales con la forma que elija el revisor y generar un
   PDF nuevo, sin ningún píxel del escaneo, con su huella y su registro de auditoría.

**Dentro del piloto**: bandeja, OCR asíncrono, semáforo de calidad, revisión, justicia gratuita
orientativa, anonimización en seis modos, cola de revisión, exportación individual y por ZIP,
auditoría encadenada, administración de usuarios, reglas, categorías y configuración, búsqueda e
interfaz en catalán y castellano.

**Fuera del piloto**: firma con certificado ACA, integración con UNITRAM, envío automático de correo,
resúmenes periódicos y los perfiles de secretaría/Comisión/colegiados de la propuesta inicial.

## 2. Actores y permisos

| Actor | Cómo entra | Qué puede hacer |
|---|---|---|
| **Transcriptor** (`transcriptor`) | SSO del ICAT (en pausa) o admin local de desarrollo | Subir documentos, ver su bandeja, editarlas páginas, lanzar OCR, anonimizar, exportar lo suyo |
| **Revisor** (`revisor`) | Ídem | Ver todo, tomar y asignar revisiones, decidir anotaciones, validar páginas, aprobar, reabrir, exportar |
| **Admin** (`admin`) | Ídem | Todo lo anterior y, además, usuarios, roles, reglas, categorías y configuración |
| **Sistema** | Worker interno y entrada por SharePoint | Procesa la cola de OCR y registra la subida desde SharePoint sin firmarla como persona |

- Un usuario puede tener **varios roles**; el permiso es la unión (`usuarios_roles`).
- Los roles se releen de la base en cada petición: un token no arrastra roles viejos.
- El **SSO del ICAT está en pausa** hasta que el Colegio registre la aplicación OIDC. Mientras tanto se
  usa una cuenta local de desarrollo con los tres roles (U-21).

**Cómo comprobarlo**

1. `GET /user/me` con el token devuelve `roles: [...]` y el nombre.
2. Con un usuario solo `transcriptor`, `GET /reviews` responde `403`; con un `revisor`, `200`.
3. Cambiar los roles de un usuario y repetir la petición **con el mismo token**: el permiso cambia sin
   volver a iniciar sesión (U-09).

## 3. Recorrido completo

```text
Subida ──► pendiente ──► ocr_procesando ──► ocr_completado ──► anonimizando ──► en_revision
                                                                                   │
              ┌────────────────────────────────────────────────────────────────────┤
              │ aprobado ◄── (A-15 en pausa: no hay visto bueno)                    │
              │    │                                                                │
              │    └──► exportado                                                   │
              └── rechazado ──► reopen ──► en_revision ◄───────────────────────────┘

Cualquier estado ──► eliminado (DELETE /documents/{id})
```

- `ocr_procesando` y `anonimizando` son transitorios: si fallan, el documento vuelve atrás y queda
  registrado en `auditoria`.
- **`pendiente_visto_bueno` no se usa** mientras A-15 esté en pausa: `requiere_visto_bueno` es siempre
  `false`.
- `aprobado` está congelado: solo se sale con `POST /documents/{id}/reopen` y comentario (A-19), o
  exportando.
- Ningún endpoint permite saltarse un estado; el servidor responde `409`.

**Cómo comprobarlo**: subir un PDF y seguir `GET /documents/{id}/progress` hasta `ocr_completado`;
anonimizar, abrir revisión, aprobar y exportar. En cada paso, `GET /documents/{id}` devuelve el estado
esperado y `GET /audit?entidad_tipo=documento&entidad_id=<id>` la fila del cambio.

## 4. Requisitos funcionales

### Resumen

| RF | Qué | Estado |
|---|---|---|
| RF-01 | Acceso, sesión y cierre | **Hecho** (SSO pendiente de terceros) |
| RF-02 | Alta de documentos | **Hecho** |
| RF-03 | OCR asíncrono por página | **Hecho** |
| RF-04 | Semáforo de calidad y doble lectura | **Hecho** |
| RF-05 | Revisión imagen/texto | **Hecho** |
| RF-06 | Justicia gratuita orientativa | **Hecho** |
| RF-07 | Anonimización | **Hecho** |
| RF-08 | Cola, asignación y cierre de revisión | **Hecho** |
| RF-09 | Exportación a PDF | **Hecho** |
| RF-10 | Auditoría | **Hecho** (encadenado con E-23 abierto) |
| RF-11 | Bandeja, búsqueda y archivo | **Hecho** |
| RF-12 | Administración | **Hecho** |
| RF-13 | Idiomas y accesibilidad | **Parcial** (CA/ES hecho; falta revisión WCAG con lector) |
| RF-14 | Informes | **Parcial** (resumen del mes; resto es fase 2) |
| RF-15 | Envío del PDF por correo | **Pendiente** |

---

### RF-01 · Acceso, sesión y cierre

**Qué debe hacer.** Entrar con la identidad del Colegio; en el piloto, con la cuenta local de
desarrollo. Abrir una sesión revocable, caducarla y permitir cerrarla. Máximo **3 sesiones** por
usuario: al abrir la cuarta se revoca la más antigua (U-17). El cierre es revocación, no borrado (U-20).

**Reglas.** U-01, U-02, U-04, U-05, U-16 a U-21, 0009, 0012.

**Cómo comprobarlo**

```bash
curl -s -X POST $BASE/user/login -H 'Content-Type: application/json' \
     -d '{"email":"admin@icat.local","password":"..."}'          # 200 + token
curl -s $BASE/user/me -H "Authorization: Bearer $TOKEN"          # roles del usuario
```

1. Abrir 4 sesiones seguidas del mismo usuario: la primera deja de valer (`401`) y quedan 3.
2. `POST /user/logout` → `204`; repetir `GET /user/me` con ese token → `401`.
3. Token inventado → `401`; ruta de admin con token de transcriptor → `403`.
4. **SSO**: `GET /auth/sso/login` está redactado pero devuelve error controlado mientras el ICAT no
   entregue el registro OIDC. No es un fallo del piloto.

---

### RF-02 · Alta de documentos

**Qué debe hacer.** Aceptar un PDF (o imagen) por `multipart/form-data`, guardar el original
**cifrado** (Fernet) y encolarlo. Responder al momento con `202 {id, num_paginas, estado}`. Rechazar
un fichero que no abre (`415`) y un duplicado del mismo creador (`409 DOCUMENTO_DUPLICADO`).

**Reglas.** 0004 (original cifrado; se anonimiza al construir la versión), 0020 (cola), A-01.

**Cómo comprobarlo**

```bash
curl -s -X POST $BASE/transform/document \
     -H "Authorization: Bearer $TOKEN" -F "file=@pruebas/08_expediente_jg_completo.pdf"
# 202 con id y num_paginas

curl -s -X POST $BASE/transform/document \
     -H "Authorization: Bearer $TOKEN" -F "file=@pruebas/17_no_es_pdf.pdf"
# 415

curl -s -X POST $BASE/transform/document \
     -H "Authorization: Bearer $TOKEN" -F "file=@pruebas/08_expediente_jg_completo.pdf"
# 409 DOCUMENTO_DUPLICADO (mismo creador)
```

- El fichero en `backend/storage/` no empieza por `%PDF`: está cifrado.
- `GET /documents/{id}/original` devuelve el PDF descifrado y deja una fila en auditoría.

---

### RF-03 · OCR asíncrono por página

**Qué debe hacer.** Procesar en segundo plano, página a página, sin bloquear la subida. Mostrar el
progreso real por NDJSON y permitir cancelar, reintentar y recuperar el trabajo tras recargar o
reiniciar el backend.

**Reglas.** 0001, 0017/0020, A-02.

**Cómo comprobarlo**

```bash
curl -sN -X POST $BASE/transform/document \
     -H "Authorization: Bearer $TOKEN" -H 'Accept: application/x-ndjson' \
     -F "file=@pruebas/11_largo_20_paginas.pdf"
# start → page × N → done

curl -s $BASE/documents/$ID/progress -H "Authorization: Bearer $TOKEN"
# {estado, total_pages, pages_done, current_page, queue_position, error}
```

1. Durante el proceso, `POST /documents/{id}/cancel` lo saca de la cola y **conserva** las páginas ya
   guardadas; `retry` lo devuelve a la cola.
2. Borrar el documento mientras se procesa **no lo resucita**: termina en `eliminado` (A-01).
3. Parar el backend a mitad y arrancarlo: lo que estaba en `ocr_procesando` vuelve a la cola y sigue
   desde la última página guardada.
4. Con un PDF ilegible, el documento queda en `pendiente` con `error = OCR_SIN_TEXTO`, no `422`.

---

### RF-04 · Semáforo de calidad y doble lectura

**Qué debe hacer.** Antes de transcribir, medir el **contraste** de cada página (escala 0–255). Por
debajo de `contraste_minimo = 80` la página **no se transcribe**: se marca ilegible y se pide volver a
escanear, porque el modelo inventaría texto. En modo doble (A-24) se hacen dos lecturas y se marcan las
palabras en que no coinciden. Además se avisa de DNI/NIE con letra incorrecta e IBAN con dígito de
control inválido.

**Reglas.** Semáforo de calidad (nota de [[Rendimiento OCR]]), A-24, E-44.

**Cómo comprobarlo**

1. Subir `pruebas/10_pagina_ilegible.pdf`: la página queda `ilegible`, sin texto y con el aviso
   `contraste_bajo`; la barra muestra el contraste real y el umbral.
2. Subir `pruebas/13_escaneo_torcido_ruido.pdf` con `modo=doble`: las páginas con dudas traen
   `diferencias: [{a, b, caja}]` y `paginas_documento.avisos`.
3. Un DNI con la letra cambiada aparece marcado y el frontend propone la letra correcta; un IBAN con un
   dígito cambiado, lo mismo. El validador está en `static/app.js` y la letra de control también en
   `backend/app/services/jg.py`.
4. `contraste` se guarda **recortado a 0–100** por el `CHECK` de `V14`; el valor real 0–255 va en
   `metadatos_proceso.paginas.N.contraste_bruto` y en `GET /documents/{id}/pages`. Es una decisión de
   @Marina: no es un porcentaje.

---

### RF-05 · Revisión imagen/texto

**Qué debe hacer.** Mostrar, página a página, la imagen del escaneo y el texto editable con las dudas
marcadas. Permitir corregir el texto, guardar el formato, **validar** la página y marcar una página
como ilegible para reescanear. Al señalar un aviso se marca la misma zona en la imagen. La tabla detectada se pinta dentro del texto y se puede editar; debajo van los recortes de fotos, firmas y sellos.

**Reglas.** A-03, A-09, A-10, A-23, E-21/E-25 (offsets por bloque).

**Cómo comprobarlo**

```bash
curl -s "$BASE/documents/$ID/pages" -H "Authorization: Bearer $TOKEN"
# numero, contraste, estado, avisos, texto, validada, diferencias, contraste_bruto,
# tablas, tablas_caducadas, imagenes

curl -s -X PATCH "$BASE/documents/$ID/pages/1" -H "Authorization: Bearer $TOKEN" \
     -H 'Content-Type: application/json' -d '{"texto":"...","validada":true}'   # 204

curl -s -X POST "$BASE/documents/$ID/pages/1/locate" -H "Authorization: Bearer $TOKEN" \
     -H 'Content-Type: application/json' -d '{"q":["Juan Pérez"]}'              # {bboxes:[...]}
```

1. Editar el texto **no** pone la página en verde; solo `validada: true` lo hace.
2. Una página aún no transcrita da `409 PAGINA_EN_PROCESO`; tras anonimizar, `409 DOCUMENTO_NO_EDITABLE`.
3. `GET /documents/{id}/pages/{n}/image` devuelve el PNG y cada acceso queda auditado.
4. Los avisos se pintan también con el teclado (foco visible), no solo con el ratón.
5. Las tablas detectadas salen con su rejilla y sus celdas, editables dentro del texto, y las celdas se
   copian separadas por tabuladores; si se edita el texto, cada celda se recoloca por su texto y
   `tablas_caducadas` cuenta las que ya no se pudieron recolocar.

---

### RF-06 · Justicia gratuita orientativa

**Qué debe hacer.** Clasificar las páginas del expediente por tipo de documento (DNI, empadronamiento,
nóminas, IRPF, certificado de bienes, notificación del juzgado), listar lo que falta y extraer los datos
básicos (solicitante, DNI validado, ingresos, procedimiento, domicilio). Debe llevar siempre el aviso
**«Orientativo, no vinculante»**: la decisión es de la Comisión.

**Reglas.** AGENTS.md (la herramienta no decide), propuesta funcional.

**Cómo comprobarlo**

1. Subir `pruebas/08_expediente_jg_completo.pdf` → todos los tipos requeridos aparecen como
   encontrados y el DNI sale validado.
2. Subir `pruebas/09_expediente_jg_incompleto.pdf` → los que faltan salen como «Falta» y se puede
   generar el mensaje de requerimiento.
3. `POST /documents/{id}/justicia-gratuita` guarda el resultado en
   `documentos.metadatos_extras.justicia_gratuita` y no cambia el estado del documento.
4. La ficha no afirma si procede o no la justicia gratuita: solo enumera documentación y datos.

---

### RF-07 · Anonimización

**Qué debe hacer.** Detectar los datos personales por categoría y sustituirlos con la forma elegida:
**censurar** (por defecto), borrar, tachar, etiqueta, seudónimo o iniciales. El revisor puede revisar
cada anotación, añadir un falso negativo, corregir el motivo de una detección o descartarla, y decidir
las pendientes. Categorías de menores y salud
siempre activas; personas jurídicas y matrículas, desactivadas por defecto.

**Reglas.** 0004, 0006, A-03, A-09, I1, I2. Presidio con `es_core_news_md` (decisión del 27/11).

**Cómo comprobarlo**

```bash
curl -s -X POST "$BASE/documents/$ID/anonymize" -H "Authorization: Bearer $TOKEN" \
     -H 'Content-Type: application/json' -d '{"modo":"censurar"}'
# 201 + versión de revisión y anotaciones

curl -s "$BASE/documents/$ID/annotations?pendientes=true" -H "Authorization: Bearer $TOKEN"
curl -s -X PATCH "$BASE/annotations/$ANOT" -H "Authorization: Bearer $TOKEN" \
     -H 'Content-Type: application/json' \
     -d '{"decision_revisor":"confirmado","accion_aplicada":"censurar"}'
# para corregir el motivo, añadir "categoria_id"; para descartarla: DELETE /annotations/$ANOT
```

1. El texto anonimizado sustituye DNI/NIE, IBAN, nombre, teléfono, correo y dirección; las palabras de
   la lista de ignorados (`JUSTICIA`, `JUTJAT`, `IBAN`…) no se tapan.
2. `modo=borrar` deja el texto sin el dato; `tachar` avisa de que **no** anonimiza.
3. Una anotación pendiente impide aprobar (`422 ANOTACIONES_PENDIENTES`) y exportar.
4. `PATCH` con `categoria_id` recalcula la sustitución con el código nuevo, y `DELETE` descarta la
   anotación; ambos exigen la revisión `en_proceso` (`409` si ya está cerrada) y quedan auditados.
5. **No hay tabla de seudónimos** (E-38): el seudónimo es coherente dentro del documento, no entre
   documentos. No se promete lo contrario en la demo.

---

### RF-08 · Cola, asignación y cierre de revisión

**Qué debe hacer.** Al terminar la anonimización, el documento pasa a `en_revision` y su revisión nace en
la cola (`revisiones.estado = en_cola`). Un revisor la **toma** de forma atómica (nadie más la puede
tomar), o un revisor se la **asigna** a otro. Al cerrar: aprobar (con `If-Match`) o rechazar con motivo obligatorio. Un rechazo se
puede reabrir; no mata el documento.

**Reglas.** A-04, A-05, A-06, A-08, A-09, A-11, A-12, A-13, A-14, A-19, A-23.

**Cómo comprobarlo**

```bash
curl -s -X POST "$BASE/documents/$ID/reviews" -H "Authorization: Bearer $TOKEN"   # 201, en_cola
curl -s -X POST "$BASE/reviews/$REV/claim" -H "Authorization: Bearer $TOKEN"      # toma atómica
curl -s -X PATCH "$BASE/reviews/$REV" -H "Authorization: Bearer $TOKEN" \
     -H "If-Match: $ACTUALIZADO_EN" -H 'Content-Type: application/json' \
     -d '{"decision":"aprobado"}'                                                 # 200
```

1. Dos `claim` simultáneos: uno responde `200` y el otro `409`.
2. `PATCH /reviews/{id}` sin `If-Match` → `428`; con un valor viejo → `409` (A-23).
3. Rechazar sin motivo → `422`; reabrir un rechazado con comentario → `201` y vuelve a `en_revision`.
4. Abrir una segunda revisión para el mismo documento → `409` (A-04).
5. Un documento aprobado no admite versiones nuevas salvo `reopen` (A-19).

---

### RF-09 · Exportación a PDF

**Qué debe hacer.** Generar un PDF **nuevo** desde la estructura guardada con ReportLab: sin ningún
píxel del escaneo, sin su capa de texto ni sus metadatos. Solo se exporta lo **aprobado**; lo exportado
es **inmutable** y **idempotente**: repetir la exportación devuelve el mismo PDF y el mismo hash. El
hash vive en `versiones_documento.metadatos_proceso->>'hash_export'`.

**Reglas.** 0007, A-16, A-17, A-18.

**Cómo comprobarlo**

```bash
curl -s -X POST "$BASE/documents/$ID/export" -H "Authorization: Bearer $TOKEN" -o anon.pdf
# 200 application/pdf, <nombre>_anon.pdf

curl -s -X POST "$BASE/documents/$ID/export" -H "Authorization: Bearer $TOKEN" -o anon2.pdf
cmp anon.pdf anon2.pdf        # idénticos: no se regenera
```

1. Exportar un documento no aprobado → `409 ESTADO_INVALIDO` (A-17).
2. Abrir el PDF: buscable, sin imágenes del original, con el texto anonimizado y los recortes de
   solapes aplicados (nunca se pierde una anotación).
3. `POST /documents/export/zip` con `tipo=anon` omite los que no cumplen y los cuenta en
   `X-Omitidos`; cada uno se confirma en su propia transacción.
4. `POST /documents/{id}/export/transcrito` da el PDF sin anonimizar; no se guarda y queda auditado.
5. Las tablas se reconstruyen con `reportlab.Table` y las celdas llevan ya las sustituciones (0022,
   0023); las fotos, firmas y sellos salen como «[Imagen]» en el anonimizado y como recorte en el
   transcrito.

---

### RF-10 · Auditoría

**Qué debe hacer.** Registrar una fila por cambio relevante (subida, OCR, corrección, validación,
decisión, exportación, acceso al original) con actor, momento y detalle. La tabla `auditoria` encadena
los hashes (`hash_previo` → `hash`) para detectar manipulación.

**Reglas.** RGPD, `docs/architecture/triggers.sql`, `backend/app/services/audit.py`.

**Cómo comprobarlo**

1. `GET /audit?entidad_tipo=documento&entidad_id=<id>` devuelve los eventos en orden, con
   `usuario_id` (o sin él si es el sistema, p. ej. SharePoint).
2. Abrir el original deja un evento de lectura.
3. Recalcular la cadena de una fila y compararla con `hash`: coincide. **E-23 sigue abierto**: el
   trigger SQL y el backend calculan la fila de forma distinta; no se mezclan escrituras de los dos
   caminos en la misma cadena.

---

### RF-11 · Bandeja, búsqueda y archivo

**Qué debe hacer.** Listar documentos con estado, páginas, semáforo, autor, fecha y progreso. Buscar
por nombre, DNI, expediente o texto completo de la versión vigente. Paginar y filtrar por estado.
Mantener un archivo consultable de lo exportado.

**Reglas.** Propuesta funcional; contrato §3.

**Cómo comprobarlo**

1. `GET /documents?estado=en_revision&page=1&limit=20` devuelve `items`, `total` y los contadores de
   páginas por revisar/ilegibles.
2. `GET /documents?q=12345678Z` encuentra el documento y devuelve `fragmento` con el contexto.
3. Un transcriptor solo ve lo suyo (U-03); un revisor ve todo.
4. Los cuatro indicadores de la bandeja cuadran con la lista del mismo filtro.

---

### RF-12 · Administración

**Qué debe hacer.** Gestionar usuarios y roles, dar de baja sin borrar, revocar sesiones, y mantener
categorías sensibles, reglas de anonimización y configuración del sistema. La baja no elimina la ficha
(U-08) y el cambio de roles es inmediato (U-09).

**Reglas.** U-01, U-02, U-04, U-08, U-09; contrato §2, §7 y §8.

**Cómo comprobarlo**

```bash
curl -s -X POST "$BASE/categories" -H "Authorization: Bearer $ADMIN" \
     -H 'Content-Type: application/json' -d '{"codigo":"PRUEBA","nombre":"Prueba","patron":"\\bX\\b"}'
# 201; regex inválida → 400 REGEX_INVALIDA; código repetido → 409
```

1. `PATCH /admin/users/{id}` con `estado: baja` conserva la ficha y revoca sus sesiones.
2. `DELETE /admin/users/{id}/sessions` deja al usuario sin sesiones activas.
3. `POST /rules` con un código inactivo crea la **siguiente versión**; con uno activo, `409`.
4. `PUT /config/{clave}` solo con rol admin y deja evento `CONFIG_ACTUALIZADA`.
5. `GET /rules` y `GET /categories` los pueden leer los tres roles; escribirlos, solo admin.

---

### RF-13 · Idiomas y accesibilidad

**Qué debe hacer.** Interfaz completa en **catalán** (por defecto) y **castellano**, con el mismo
recorrido y los mismos textos legales. El color nunca es la única señal: el semáforo lleva icono y
texto; el foco de teclado es visible; los avisos y los datos tapados se manejan con teclado.

**Estado.** CA/ES **hecho**; la revisión formal WCAG 2.2 AA con lector de pantalla queda **parcial**.

**Cómo comprobarlo**

1. Cambiar CA/ES en la cabecera: no queda ningún texto sin traducir ni ningún flujo bloqueado.
2. Recorrer la revisión solo con teclado (Tab, Enter, Ctrl+→): se llega a todo y el foco se ve.
3. Los estados no se distinguen solo por color (texto «Fiable»/«Revisar»/«Tornar a escanejar»).

---

### RF-14 · Informes

**Qué debe hacer.** Mostrar un resumen del mes: páginas procesadas, tiempo medio de revisión, páginas
reescaneadas, envíos de justicia gratuita y documentos por estado. El resto de indicadores de la
propuesta es fase 2.

**Cómo comprobarlo**: `GET /reports/summary` con rol revisor o admin devuelve los agregados del mes y
cuadra con `GET /documents` del mismo periodo.

---

### RF-15 · Envío del PDF por correo

**Qué debe hacer.** Enviar el PDF exportado (anonimizado o transcrito) a quien deba recibirlo, dejando
constancia en auditoría. Hoy solo existe la marca de envío de justicia gratuita
(`POST /documents/{id}/justicia-gratuita/send`); **no hay proveedor de correo elegido** (B2) y la
integración con `yagmail` está por evaluar.

**Estado: pendiente.** No se promete en la demo del 02/12. Antes de implementarlo hace falta decidir
proveedor, credenciales, límites y qué se registra (destinatario, asunto, hash del adjunto).

## 5. Requisitos no funcionales

| Requisito | Cómo se cumple | Cómo se comprueba |
|---|---|---|
| **100 % local** | OCR en Ollama local; Presidio en proceso. La IA generativa (chat y resumen de justicia gratuita, #93) es **opcional**: sin `LLM_API_KEY` no hay ninguna salida a la red y el flujo completo es local; con clave, el texto se envía a Spark AI, en la red del centro | Con el servidor sin salida a Internet y sin `LLM_API_KEY`, el flujo completo funciona; con clave, comprobar que solo se usan documentos de prueba (E-65) |
| **RGPD** | Original cifrado; export reconstruido sin metadatos; auditoría; sin datos reales en el repo | `docs/architecture/rgpd-considerations.md` y revisión del PDF exportado |
| **Licencias** | Sin AGPL: PyMuPDF retirado el 27/11; `pypdfium2` (Apache/BSD), ReportLab, Presidio | `backend/pyproject.toml`; `grep -ri pymupdf` sin resultados |
| **Rendimiento** | OCR ~1,3 s/página con RTX 3050; cola de 1 worker por defecto | Medición en [[Rendimiento OCR]]; `OCR_WORKERS` configurable |
| **Tamaño de subida** | `max_upload_mb = 50` | PDF mayor → `413` |
| **Concurrencia** | Cierre con `If-Match`; cola con `FOR UPDATE SKIP LOCKED`; versiones con bloqueo de fila | Pruebas de dos cierres y dos tomas simultáneas |
| **Recuperación** | Al arrancar, `ocr_procesando` vuelve a la cola y sigue desde la última página | Parar y arrancar el backend a mitad de OCR |

## 6. Trazabilidad

| RF | Contrato | Reglas / decisión | Pantalla | Prueba |
|---|---|---|---|---|
| RF-01 | §1, §2 | U-16 a U-21, 0009, 0012 | Acceso | `test_auth_bd.py` |
| RF-02 | `POST /transform/document` | 0004, 0020 | Bandeja | `test_documentos_bd.py` |
| RF-03 | progreso, cancel, retry, stream | 0017/0020, A-02 | Transcripción | `test_cola_ocr_bd.py` |
| RF-04 | `GET /documents/{id}/pages` | A-24 | Transcripción, Revisión | `test_cola_ocr_bd.py` |
| RF-05 | pages, blocks, locate, image | A-03, A-09, A-10, A-23 | Revisión | `test_documentos_bd.py` |
| RF-06 | `justicia-gratuita` | AGENTS.md | Justicia gratuita | `test_jg.py` |
| RF-07 | `anonymize`, `annotations` | 0004, 0006, A-03 | Anonimización | `test_presidio.py` |
| RF-08 | `reviews`, `claim`, `assign`, `reopen` | A-04 a A-23 | Revisión | `test_documentos_bd.py` |
| RF-09 | `export`, `export/zip`, `export/transcrito` | 0007, A-16 a A-18 | Exportación | `test_export.py` |
| RF-10 | `GET /audit` | RGPD, E-23 | Exportación | `test_auth_bd.py` |
| RF-11 | `GET /documents` | U-03 | Bandeja, Archivo | `test_documentos_bd.py` |
| RF-12 | admin, rules, categories, config | U-01 a U-09 | Administración | `test_auth_bd.py` |
| RF-13 | — | Propuesta | Todas | Manual / `maqueta/recorrido.py` |
| RF-14 | `reports/summary` | Propuesta | Informes | Manual |
| RF-15 | `justicia-gratuita/send` | B2 | — | Pendiente |

Las pruebas marcadas `bd` necesitan `DATABASE_TEST_URL` con `V1`–`V15` aplicadas; el resto corre sin
base de datos.

## 7. Guion de comprobación de la demo

> Actualizado el 03/12 con lo que dejaron #89 (tramos por bloque, corrección y borrado de entidades,
> cola de OCR), #92 (auditoría con usuario) y #93 (chat y resumen con Spark AI). El guion del 02/12 se
> escribió antes de esos PR: el flujo es el mismo, pero han cambiado el panel de anonimización, la cola,
> el registro de auditoría y hay un chat nuevo.

**Antes de la demo**

1. `git pull` y después `docker compose up -d --build --force-recreate` (o el arranque del servidor, ver
   [`docs/GUIA_SERVIDOR.md`](GUIA_SERVIDOR.md)); esperar a `GET /health` → `{"estado":"ok"}`. Sin
   `--build --force-recreate` se reutiliza la imagen anterior y no entran los cambios de backend
   (#86, #87, #88, #89).
2. **Acceso**: el SSO del ICAT sigue **en pausa** (falta que el ICAT registre la aplicación OIDC), así
   que la demo entra con la cuenta de desarrollo `admin@icat.local` y la contraseña de `backend/.env`
   (`grep -E '^ADMIN' backend/.env`; la imprime `scripts/arrancar_docker.sh` al arrancar). No se promete
   acceso con la cuenta del Colegio.
3. OCR: el modelo de PaddleOCR-VL tiene que responder en el Ollama de la máquina. Si no está, `OCR_MOCK=1`
   en `backend/.env` transcribe desde la capa de texto del PDF y deja recorrer el flujo completo. Comprobar
   además que `es_core_news_md` está instalado (si falta, Presidio no ve personas).
4. `cd backend && pytest -q`: sin BD deben pasar las pruebas que no la necesitan; con `DATABASE_TEST_URL`,
   las de base. El 02/12 eran 33 en verde con 12 de BD saltadas; #89 añade cuatro pruebas sin BD
   (`test_anonymize_sin_bd.py`) y #93 dos de justicia gratuita con el LLM simulado (`test_jg.py`), que
   no se han vuelto a ejecutar en esta máquina (falta `fastapi`).
5. Tener a mano los PDF ficticios de [`pruebas/`](../pruebas/README.md), sobre todo el 08 (expediente
   completo), el 10 (página ilegible) y el 17 (no es PDF).
6. Dejar vacía la carpeta personal: se crea con el nombre del usuario y lo pone el servidor, el nombre que
   mande el cliente se ignora (#87).

**Recorrido de 8 pasos**

| Paso | Qué se enseña | Qué debe pasar |
|---|---|---|
| 1 | Acceso con la cuenta de desarrollo (SSO en pausa) | Entra y ve la bandeja |
| 2 | Subir el expediente 08 | Contadores y semáforo por página |
| 3 | Transcripción en directo | Progreso real y página ilegible que no se transcribe; la **cola de OCR** de la safata con posición, páginas, tiempo en proceso y restante (#89) |
| 4 | Revisión | Avisos marcados, imagen y texto sincronizados, validar página; **añadir a mano** un dato que el detector no vio: marcar el tramo, elegir categoría y «Añadir» (#88) |
| 5 | Justicia gratuita | Lista de documentos, «Orientativo, no vinculante»; si hay `LLM_API_KEY`, el **resumen de Qwen** y los datos que completa la IA van marcados con el chip «IA» (#93); si Spark AI no responde se ve el aviso y siguen los datos de las expresiones regulares |
| 6 | Anonimización | Un solo modo para todo el documento, tapar/destapar, ficha del dato; pulsar una entidad de la lista la carga para **cambiar el motivo**, guardar o **eliminarla** (#89) |
| 7 | Exportación | Confirmación obligatoria, PDF sin el escaneo, auditoría; en **Informes**, el registro muestra quién hizo cada acción y al pulsar una fila se abre el detalle (navegador, entidad, JSON); solo el admin ve la IP y tiene filtro por usuario (#92) |
| 8 | Archivo | Búsqueda por texto y por DNI |
| 9 | Chat IA (opcional) | El botón «Assistent IA» de la esquina inferior izquierda; con un documento abierto, la casilla «Preguntar sobre el document obert» pasa su texto (queda `IA_CONSULTA` en auditoría). Sin clave o con Spark AI inestable, decirlo y no enseñarlo |

> El tramo manual (#88) y la corrección/borrado de entidades (#89) se han validado de forma estática
> (`node --check`, `ruff`, pruebas sin BD): conviene recorrerlos en el ensayo antes de enseñarlos, sobre
> todo que el PDF final aplique la sustitución del tramo manual. Ya **no** existen el selector de modo por
> tramo ni el campo «Sustituir por»: el modo es el de arriba y la sustitución la genera el backend.
>
> El 03/12 el servidor Spark AI del centro dio 502/504 casi todo el rato: la app lo muestra bien, pero no
> se puede contar con la IA en directo. El chat y el resumen se enseñan, si acaso, como opcionales.

**Frase que no se debe decir**: que la herramienta decide sobre justicia gratuita, que borra píxeles
del escaneo (el PDF se reconstruye sin imagen) o que los seudónimos son estables entre documentos.

## 8. Lo que no entra en el piloto

- Firma con certificado ACA e integración con UNITRAM (propuesta, fase posterior).
- Perfiles de secretaría, Comisión y colegiados: el piloto tiene tres roles.
- Plazos y avisos automáticos (A-20 y A-22, retiradas).
- Doble firma en categorías especiales (A-15, **en pausa**): la columna existe, el flujo no se usa.
- Tabla de seudónimos estable entre documentos (E-38).
- Envío por correo (RF-15) y programación de informes.
- El mantenimiento mensual de particiones de `auditoria` no se enseña en la demo, pero **sí está implementado**: cron del host + `auditoria_mantenimiento()` ([[0017-particionado-auditoria]]).
