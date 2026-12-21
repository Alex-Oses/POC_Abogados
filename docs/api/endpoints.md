# API REST — Contrato completo

**Responsable:** Rubén
**Estado:** propuesta, sujeta a cambios
**Base de datos:** `docs/architecture/` (migraciones Flyway)
**Reglas de negocio:** `docs/reglas/usuarios.md` y `docs/reglas/aprobacion.md`. Este documento solo define rutas, payloads y códigos: donde una regla aplique, se cita el nombre de la regla, no su número.
**Generación del PDF:** `docs/export/pdf.md`.

## Convenciones

- **Prefijo:** `{url}/api/v1`. La versión afecta a toda la API.
- **Formato:** JSON (`application/json`), salvo subida de ficheros (`multipart/form-data`) y descarga de PDF (`application/pdf`).
- **Auth:** `Authorization: Bearer <token>`. Token revocable guardado como hash en `sesiones_usuario`.
- **Paginación:** `?page=1&limit=20`. Respuesta `{ "items": [], "page": 1, "limit": 20, "total": 0 }`.
- **Nombres de campo:** `snake_case`, idénticos a las columnas.
- **Fechas:** ISO 8601 en UTC (`2026-11-16T10:00:00Z`).
- **Errores:** misma forma siempre.
- **Idempotencia:** todo `POST` que crea recursos acepta `Idempotency-Key` opcional.
- **Concurrencia:** el cierre de revisión exige `If-Match` con el `actualizado_en` leído; si no coincide, `409` (A-23). La toma de la cola no usa `If-Match` (A-05).

```json
{
  "error": {
    "code": "SESSION_NOT_FOUND",
    "message": "La sesión no existe o ha caducado"
  }
}
```

| Código | Uso |
| --- | --- |
| `200` | Correcto |
| `201` | Recurso creado |
| `202` | Aceptado, procesándose |
| `400` | Petición mal formada |
| `401` | Sin token o inválido |
| `403` | Sin permisos para el recurso |
| `404` | No existe |
| `409` | Conflicto (email duplicado, documento ya en revisión, revisión tomada por otro) |
| `410` | Token caducado o ya usado |
| `413` | Fichero demasiado grande |
| `415` | Formato no soportado |
| `422` | Petición correcta pero no procesable (anotaciones pendientes, sin texto, falta motivo) |
| `429` | Límite de peticiones |
| `500` | Fallo interno |

## Roles

`transcriptor` (T), `revisor` (R), `admin` (A). Un usuario puede tener **varios roles**; el permiso es la unión. **El rol `supervisor` se elimina** y sus funciones pasan al revisor ([[0012-identidad-y-roles]], aceptada).

Los roles se releen de la base de datos en cada petición: un token no arrastra los roles con los que se emitió. Las rutas marcadas `público` son las únicas que no exigen `Authorization`.

## Resumen

| Método | Ruta | Roles | Tablas |
| --- | --- | --- | --- |
| `GET` | `/api/v1/auth/sso/login` | público | — |
| `GET` | `/api/v1/auth/sso/callback` | público | `usuarios`, `sesiones_usuario` |
| `POST` | `/api/v1/user/login` | público | `usuarios`, `sesiones_usuario` |
| `POST` | `/api/v1/user/logout` | todos | `sesiones_usuario` |
| `GET` | `/api/v1/user/me` | todos | `usuarios` |
| `POST` | `/api/v1/user/password/change` | todos | `usuarios`, `sesiones_usuario` |
| `GET` | `/api/v1/admin/users` | A | `usuarios` |
| `PATCH` | `/api/v1/admin/users/{id}` | A | `usuarios`, `sesiones_usuario` |
| `DELETE` | `/api/v1/admin/users/{id}/sessions` | A | `sesiones_usuario` |
| `POST` | `/api/v1/transform/document` | T | `documentos`, `versiones_documento`, `bloques_layout`, `version_bloques`, `paginas_documento` |
| `POST` | `/api/v1/transform/plain-text` | T, R | `versiones_documento` |
| `POST` | `/api/v1/transform/build` | T, R | `versiones_documento` |
| `GET` | `/api/v1/documents` | T, R | `documentos` |
| `GET` | `/api/v1/documents/{id}` | T, R | `documentos`, `versiones_documento` |
| `GET` | `/api/v1/documents/{id}/pages` | T, R | `paginas_documento` |
| `GET` | `/api/v1/documents/{id}/original` | T (dueño), R | `documentos` |
| `DELETE` | `/api/v1/documents/{id}` | T (dueño), A | `documentos` |
| `GET` | `/api/v1/documents/{id}/versions` | R | `versiones_documento` |
| `GET` | `/api/v1/documents/{id}/versions/{numero_version}` | R | `versiones_documento` |
| `GET` | `/api/v1/documents/{id}/versions/{numero_version}/blocks` | R | `bloques_layout`, `version_bloques` |
| `POST` | `/api/v1/documents/{id}/anonymize` | T, R | `versiones_documento`, `anotaciones_entidad`, `reglas_anonimizacion` |
| `GET` | `/api/v1/documents/{id}/annotations` | R | `anotaciones_entidad` |
| `PATCH` | `/api/v1/annotations/{id}` | R | `anotaciones_entidad` |
| `DELETE` | `/api/v1/annotations/{id}` | R | `anotaciones_entidad` |
| `GET` | `/api/v1/reviews` | R | `revisiones` |
| `POST` | `/api/v1/documents/{id}/reviews` | R | `revisiones`, `documentos` |
| `POST` | `/api/v1/reviews/{id}/claim` | R | `revisiones` |
| `PATCH` | `/api/v1/reviews/{id}/assign` | R | `revisiones` |
| `PATCH` | `/api/v1/reviews/{id}` | R | `revisiones`, `versiones_documento`, `documentos`, `anotaciones_entidad` |
| `POST` | `/api/v1/documents/{id}/reopen` | R | `documentos`, `versiones_documento`, `revisiones` |
| `POST` | `/api/v1/documents/{id}/sign-off` | R | `documentos` |
| `POST` | `/api/v1/documents/{id}/export` | T (dueño), R | `documentos`, `versiones_documento` |
| `GET` | `/api/v1/rules` | A | `reglas_anonimizacion`, `regla_categorias` |
| `POST` | `/api/v1/rules` | A | `reglas_anonimizacion`, `regla_categorias` |
| `PATCH` | `/api/v1/rules/{id}` | A | `reglas_anonimizacion`, `regla_categorias` |
| `GET` | `/api/v1/categories` | A | `categorias_sensibles` |
| `POST` | `/api/v1/categories` | A | `categorias_sensibles` |
| `PATCH` | `/api/v1/categories/{id}` | A | `categorias_sensibles` |
| `GET` | `/api/v1/audit` | R, A | `auditoria` |
| `GET` | `/api/v1/config` | A | `configuracion_sistema` |
| `PUT` | `/api/v1/config/{clave}` | A | `configuracion_sistema` |

---

## 1. Autenticación

El camino de producción es el **SSO del ICAT**: no hay alta, invitación ni contraseñas de usuario. Las rutas `/user/*` de esta sección son el **camino local del admin de desarrollo**, no se exponen en producción y, desde el 18/11, no tienen reglas propias ([[0012-identidad-y-roles]], U-21). La implementación del SSO está **en pausa** hasta que el ICAT registre la aplicación OIDC; mientras tanto, el piloto se prueba con esa cuenta, que lleva los tres roles.

### `GET /auth/sso/login` *(propuesta)*

Redirige al proveedor del ICAT con `state` y `nonce`. 0009 está aceptada; falta que el ICAT registre la aplicación OIDC.

`302` → proveedor, con `redirect_uri` = `/api/v1/auth/sso/callback`.

### `GET /auth/sso/callback` *(propuesta)*

Recibe `code` y `state`, valida el `state` y canjea el `code`. Busca la ficha por `usuarios.sso_subject`; si no existe, la crea en `activo` y **sin roles**. Abre sesión y redirige a la aplicación.

- Con roles: sesión normal.
- Sin roles: sesión abierta y `GET /user/me` devuelve `roles: []`; el cliente muestra «sin permisos» hasta que un admin los asigne.

`401` si el `state` no coincide o el proveedor rechaza el `code`. Sin `sub` no se crea nada.

### Camino local de desarrollo

Estas rutas existen para arrancar y probar sin el ICAT. No hay autoregistro: la cuenta del admin de desarrollo se siembra por variable de entorno (U-21) y no se despliega en producción. Esa cuenta lleva **transcriptor, revisor y admin**, para poder recorrer el flujo completo sin cambiar de usuario. **Invitación y recuperación de contraseña se retiran** con U-10 a U-15 (18/11): no hay tabla `tokens_usuario` ni proveedor de correo.

### `POST /user/login`

Devuelve el token y lo guarda hasheado en `sesiones_usuario`.

```json
{ "email": "correo@electronico.com", "password": "contraseña" }
```

`200` → `{ "access_token": "...", "token_type": "Bearer", "expires_in": 3600 }`.

Errores: `401` genérico (no distingue email inexistente de contraseña incorrecta), `403` si la cuenta está `bloqueado` o `baja`, `429` tras N intentos.

Con la cuarta sesión simultánea se revoca la más antigua: el login responde `200` y la sesión desalojada recibe `401` en su siguiente petición.

### `POST /user/logout`

`204`. Marca `revocado_en` en la sesión actual.

### `GET /user/me`

`200` → `{ "id", "nombre", "apellidos", "email", "roles", "estado" }`.

### `POST /user/password/change`

Autenticado. Cambia la contraseña y revoca todas las sesiones del usuario, incluida la actual.

```json
{ "password_actual": "contraseña", "password_nueva": "contraseña-nueva" }
```

`204`. Errores: `400` si la nueva no cumple la política, `401` si la actual no coincide.

---

## 2. Usuarios (administración)

### `GET /admin/users?roles=&estado=&page=`

Listado paginado. `estado` filtra por `activo|bloqueado|baja`; `roles` acepta un rol y devuelve quien lo tenga (la unión de roles decide el permiso, no un rol único).

`200` → `{ "items": [ { "id", "email", "nombre", "apellidos", "roles", "estado" } ], "page", "limit", "total" }`.

No hay alta: la ficha nace en el primer acceso por SSO, sin roles (U-05). Los roles y el estado se cambian con `PATCH`, y la cuenta del admin de desarrollo se siembra por variable de entorno (U-21).

### `PATCH /admin/users/{id}`

```json
{ "roles": ["revisor"], "estado": "bloqueado", "motivo_baja": null }
```

`200`. Reglas:

- Cambiar `roles` o pasar a `bloqueado`/`baja` revoca todas las sesiones del usuario.
- `estado = baja` es irreversible y exige `motivo_baja`. No borra filas: rellena `eliminado_en`.
- `estado = activo` sobre un `bloqueado` desbloquea y reinicia `intentos_fallidos`.

Todo cambio se registra en `auditoria`.

### `DELETE /admin/users/{id}/sessions`

Cierra todas las sesiones abiertas de un usuario.

`204`. Idempotente: si no había sesiones, también `204`. No toca la contraseña ni el estado de la cuenta.

---

## 3. Documentos y OCR

### `POST /transform/document`

Sube el documento, guarda el fichero **cifrado** y ejecuta OCR y layout con PaddleOCR-VL. Crea:

- 1 fila en `documentos`, con el original cifrado
- versión `original` (sin texto)
- versión `ocr_texto` con los bloques en `bloques_layout` (inmutables y del documento) y una fila por bloque en el mapa `version_bloques` (`V16`)
- una fila por página en `paginas_documento`, con el contraste y el semáforo de calidad (`V14`)

**Aquí no se anonimiza** (decisión 0004): el original cifrado se conserva para la revisión y la anonimización se aplica al construir la versión que va a revisión y al exportar.

**Petición** (`multipart/form-data`): `file` (PDF, JPG, PNG; máx. 50 MB).

`201` → `{ "id": "uuid", "num_paginas": 3, "estado": "ocr_completado" }`.

Errores: `400`, `413`, `415`. Un documento ilegible **no** da `422`: se guarda en `pendiente` con `ocr.error = OCR_SIN_TEXTO` para que aparezca en la bandeja y se pueda reescanear (decisión del 27/11).

### `POST /transform/plain-text`

Texto de la versión vigente (la marcada con `es_actual`, que es la de mayor `numero_version`), sin formato. **Aplica las decisiones de las anotaciones**: el resultado nunca contiene el texto de origen de una entidad confirmada, modificada o marcada como falso negativo.

```json
{ "id": "uuid" }
```

`200` → `{ "result": "texto plano transformado" }`.

Errores: `404` si el documento no existe.

### `POST /transform/build`

PDF maquetado de la versión vigente. Es vista previa: **no** cierra el expediente ni marca `exportado`. Se compone desde la estructura guardada, sin píxeles del original ([docs/export/pdf.md](../export/pdf.md)). Si la vigente es `final_aprobado`, se usan los bloques de la versión revisada.

```json
{ "id": "uuid" }
```

`200` → binario, `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="documento.pdf"`.

Errores: `404` si el documento no existe, `500` si falla la generación.

### `GET /documents?estado=&page=&limit=`

Lista documentos. El transcriptor ve solo los suyos; el revisor ve todos. Excluye los que están en `eliminado`.

`200` → `{ "items": [ { "id", "nombre_original", "estado", "num_paginas", "creado_en" } ], ... }`.

### `GET /documents/{id}`

`200` → documento + `version_actual`:

```json
{
  "id": "uuid",
  "nombre_original": "escritura.pdf",
  "mime_type": "application/pdf",
  "num_paginas": 3,
  "estado": "ocr_completado",
  "creado_en": "2026-11-16T10:00:00Z",
  "version_actual": {
    "id": "uuid",
    "numero_version": 2,
    "tipo_version": "ocr_texto",
    "confianza_layout_promedio": 0.973,
    "metadatos_proceso": { "pipeline_version": "v1.6" }
  }
}
```

### `GET /documents/{id}/pages`

Semáforo por página: una entrada por fila de `paginas_documento`. Es lo que pinta la bandeja y el aviso de calidad antes de revisar.

```json
{
  "items": [
    {
      "numero": 1,
      "contraste": 62,
      "estado": "revisar",
      "avisos": [{ "tipo": "contraste_bajo", "mensaje": "Escaneo muy claro", "bbox": { "x": 120, "y": 340, "ancho": 800, "alto": 220 } }],
      "leida_ocr": true,
      "texto": "Texto del primer bloque",
      "bloques": [{ "id": "uuid", "texto": "Texto del primer bloque" }],
      "tablas": [{ "filas": 8, "columnas": 5, "origen": "paddleocr-vl", "celdas": [] }],
      "tablas_caducadas": 0,
      "imagenes": [{ "i": 0, "bbox": { "x": 120, "y": 640, "ancho": 220, "alto": 90 }, "w": 0.4, "x": 0.1, "borrada": false, "offset": 0 }]
    }
  ]
}
```

`bloques` son los `bloques_layout` de la página en orden de lectura. Las anotaciones se anclan a un bloque (`bloque_id`) y sus offsets son sobre el texto de ese bloque, así que el visor pinta un bloque detrás de otro.

`tablas` son las detectadas en la ingesta (decisiones 0022 y 0023): la rejilla, los `spans` de celdas combinadas y cada celda como tramo del texto de la página, para que la anonimización siga trabajando sobre ese mismo texto. El visor las pinta como tablas **editables dentro del texto**; el texto guardado separa las celdas con tabuladores y se copia a una hoja de cálculo en columnas. Si el revisor edita el texto, cada celda se recoloca por su texto; `tablas_caducadas` cuenta las que ya no se pudieron recolocar. `imagenes` son las cajas de fotos, firmas y sellos, con su índice `i` y los ajustes del revisor (`w`, `x`, `borrada`, `offset`); el visor recorta la imagen de la página. Los mismos campos llegan en el evento `page` de la subida.

`estado`: `ok | revisar | ilegible`. `404` si el documento no existe. El detalle de los avisos está en `docs/reglas/aprobacion.md` §8.

### `GET /documents/{id}/original`

Descarga el original **descifrado**, para comparar con la transcripción. Es la pantalla central de la revisión.

`200` → binario con el `mime_type` guardado y `Content-Disposition: inline`. Cada acceso se registra en `auditoria` (quién, cuándo, qué documento).

Errores: `404` si el documento o el fichero no existen, `410` si el original ya se purgó.

### `DELETE /documents/{id}`

`204`. Borrado lógico: pasa `estado` a `eliminado` y rellena `eliminado_en`. No borra las versiones, las anotaciones ni la auditoría. Roles: `transcriptor` dueño del documento o `admin`; un revisor no borra. Audita `DOCUMENTO_ELIMINADO` con el estado anterior.

---

## 4. Versiones y bloques

### `GET /documents/{id}/versions`

`200` → `{ "items": [ { "numero_version", "tipo_version", "motor_ocr", "confianza_layout_promedio", "creado_en" } ] }`.

### `GET /documents/{id}/versions/{numero_version}`

`200` → la versión completa. Desde `V16` `contenido_texto` se **deriva** de los bloques de la versión (resolviendo la revisada si es `final_aprobado`) y `contenido_html` es `null`: no se almacena texto en `versiones_documento`. El texto es el **de origen** de la versión: las sustituciones no se materializan aquí, sino al generar el PDF o el texto plano. Si la versión es `final_aprobado`, la ruta exige rol revisor o admin.

### `GET /documents/{id}/versions/{numero_version}/blocks?page=`

Lo que pinta el visor. Una entrada por fila de `version_bloques` unida a su bloque inmutable en `bloques_layout` (página y orden de lectura viven en el mapa, no en el bloque). Si la versión es `final_aprobado`, se resuelven los bloques de la versión revisada (`metadatos_proceso->>'version_revisada_id'`): la final no tiene filas propias en `version_bloques` ni duplica bloques.

```json
{
  "items": [
    {
      "id": "uuid",
      "pagina_numero": 1,
      "orden_lectura": 3,
      "etiqueta": "text",
      "confianza": 0.984,
      "forma": "rect",
      "bbox": { "x": 389.1, "y": 200.3, "ancho": 353.6, "alto": 95.3 },
      "pagina": { "ancho": 1600, "alto": 2200 },
      "contenido": "Yo, Juan Pérez, con DNI 12345678Z..."
    }
  ],
  "page": 1,
  "limit": 100,
  "total": 42
}
```

Las coordenadas están en píxeles de la página renderizada. Para `forma = "quad"` o `"poly"` se usa `puntos` en lugar de `bbox`.

---

## 5. Anonimización y anotaciones

### `POST /documents/{id}/anonymize`

Aplica una regla sobre la versión vigente y crea una versión `anonimizado_ia` con sus anotaciones.

Es el paso que prepara la revisión: el documento pasa a `anonimizando` y, al terminar, a `en_revision` con `anonimizado_ia` como versión vigente ([aprobacion.md](../reglas/aprobacion.md), A-03). El original cifrado no se toca: lo que se anonimiza es la copia que revisa el revisor y la que se exporta. Cada anotación se ancla al bloque de layout donde aparece (`bloque_id`); los offsets se cuentan dentro de ese bloque.

```json
{ "regla_id": "uuid" }
```

`201` → `{ "version_id": "uuid", "numero_version": 3, "anotaciones": 27 }`.

Errores: `404` si el documento o la regla no existen, `409` si ya hay un proceso en curso, `422` si no hay texto que anonimizar.

### `GET /documents/{id}/annotations?version=&categoria=&pendientes=true`

`200` → `{ "items": [ { "id", "bloque_id", "categoria", "inicio_offset", "fin_offset", "texto_original", "pagina_numero", "accion_aplicada", "confianza_deteccion", "decision_revisor" } ] }`.

Los offsets son índices de carácter dentro de `bloques_layout.contenido` del bloque `bloque_id`: **no** se cuentan sobre el texto completo de la versión. Una anotación sin `bloque_id` no se puede pintar en el PDF y el export la rechaza. `version` filtra por `version_id`, `categoria` por `categoria_id` y `pendientes=true` por `decision_revisor IS NULL` (A-09). `pagina_numero` se toma del mapa `version_bloques` de esa versión (para `final_aprobado` se resuelve la revisada).

### `PATCH /annotations/{id}`

Decisión del revisor sobre una entidad detectada.

```json
{
  "accion_aplicada": "pseudonimizado",
  "categoria_id": "uuid-de-la-categoria",
  "texto_sustitucion": "[NOMBRE_1]",
  "decision_revisor": "modificado",
  "observaciones_revisor": "El DNI estaba partido en dos líneas"
}
```

`200`. Rellena `revisado_por` y `revisado_en`. Cada cambio se audita. `categoria_id` es opcional: corrige el motivo de una detección (un CP marcado como IBAN) y recalcula la sustitución con el nuevo código.

Errores: `409` si la revisión de esa versión no está `en_proceso`: cerrada la revisión, la anotación es de solo lectura (A-11). `confirmado`, `modificado` y `falso_negativo` exigen `texto_sustitucion`: el export pinta esa sustitución y nunca deja visible el texto de origen.

### `DELETE /annotations/{id}`

Descarta una anotación (detección errónea o alta manual equivocada). `204`. Exige la revisión `en_proceso` (`409` si ya está cerrada) y audita `ENTIDAD_ELIMINADA`.

---

## 6. Revisión

### `GET /reviews?estado=&asignado_a=me&page=`

Cola de trabajo. `estado=en_cola` devuelve lo que nadie ha tomado; `asignado_a=me` lo que tengo yo.

`200` → `{ "items": [ { "id", "documento_id", "numero_intento", "estado", "asignado_a", "creado_en" } ] }`.

### `POST /documents/{id}/reviews`

Abre una revisión sobre la versión vigente. Nace en `en_cola` y **sin** revisor asignado: se toma después con `claim`. El documento pasa a `en_revision`.

`201` → `{ "id": "uuid", "numero_intento": 1, "estado": "en_cola" }`.

Sin plazo: A-20 está retirada. `revisiones.fecha_limite` y `aviso_24h_enviado_en` existen en `V15` y se quedan sin uso.

Errores: `409` si ya hay una revisión abierta o el documento no está anonimizado, `422` si no hay versión `anonimizado_ia`.

### `POST /reviews/{id}/claim`

Toma la revisión de la cola. Rellena `asignado_a` y `asignado_en`, y pasa la revisión a `en_proceso`.

`200` → `{ "id", "estado": "en_proceso", "asignado_a", "asignado_en" }`.

Errores: `409` si otro revisor la tomó primero o la revisión no está `en_cola`.

La toma es un único `UPDATE ... WHERE estado = 'en_cola'`: no usa `If-Match` y no puede dejar dos dueños.

### `PATCH /reviews/{id}/assign`

Cualquier revisor. Asigna una revisión en cola o reasigna una en proceso. **Excepción, no norma**: A-06 propone que el revisor elija libremente de la cola; si se confirma, la ruta desaparece.

```json
{ "asignado_a": "uuid", "comentario": "Expediente delicado" }
```

`200`. `asignado_a: null` la devuelve a la cola. La reasignación de una revisión `en_proceso` exige `comentario` y queda en `auditoria`.

Errores: `409` si la revisión ya está cerrada.

No hay comprobación de «nadie revisa lo suyo»: A-07 está retirada (18/11), así que un revisor puede asignarse un documento que subió él.

### `PATCH /reviews/{id}`

Cierra la revisión. Exige `If-Match` con el `actualizado_en` que devolvió la última lectura.

```json
{ "estado": "aprobado", "comentario_general": "Correcto" }
```

Efectos según `estado`:

| `estado` | Versión creada | `documentos.estado` |
| --- | --- | --- |
| `aprobado` | `final_aprobado` con el `numero_version` siguiente | `aprobado`, o `pendiente_visto_bueno` si `requiere_visto_bueno` (en pausa con A-15) |
| `rechazado_con_cambios` | `revisado_humano` | `rechazado` |
| `devuelto` | ninguna | `en_revision`, la revisión vuelve a `en_cola` |

`200` → `{ "id", "estado", "documento_estado", "requiere_visto_bueno" }`. Rellena `finalizado_en` y `tiempo_revision_seg`.

Errores:

- `422` con la lista de `anotacion_id` si quedan anotaciones pendientes y se intenta aprobar.
- `422` si faltan `comentario_general` en `rechazado_con_cambios` o `devuelto`.
- `409` si `If-Match` no coincide con el `actualizado_en` actual (otro revisor cerró antes), o si la revisión no está `en_proceso`.

### `POST /documents/{id}/reopen`

Devuelve al circuito un documento **rechazado o aprobado**. Crea una versión `anonimizado_ia` nueva con la regla vigente, una revisión nueva en `en_cola` con `numero_intento + 1` y deja el documento en `en_revision`.

```json
{ "comentario": "Se corrige el escaneo de la página 3" }
```

`201` → `{ "version_id": "uuid", "numero_version": 5, "revision_id": "uuid", "numero_intento": 2 }`.

Errores: `409` si el documento no está `rechazado` ni `aprobado`, `422` si no hay texto que anonimizar o falta `comentario` al reabrir un aprobado (A-19).

### `POST /documents/{id}/sign-off`

Cualquier revisor, **salvo quien cerró la revisión**. Libera un documento en `pendiente_visto_bueno`. No crea versión: `final_aprobado` ya se creó al aprobar el revisor.

**En pausa con A-15** (18/11): mientras la doble firma esté parada, `requiere_visto_bueno` es siempre `false` y esta ruta no se usa. Se conserva en el contrato para no reescribirlo si se retoma.

```json
{ "comentario": "Firmado" }
```

`200` → `{ "id", "estado": "aprobado", "visto_bueno_por", "visto_bueno_en" }`.

Errores: `409` si el documento no está en `pendiente_visto_bueno`.

### `POST /documents/{id}/export`

Cierra el expediente. Genera el PDF definitivo desde la versión revisada y sus decisiones aprobadas, guarda el hash en la versión (`metadatos_proceso->>'hash_export'`) y `exportado_en` en el documento, y lo pasa a `exportado`.

- Solo desde `aprobado`. Si ya está `exportado` y existen `ruta_pdf` y `hash_export`, devuelve el mismo binario y el mismo hash, sin regenerar.
- La versión exportada **no se regenera ni se sobrescribe** (A-18). Si el fichero falta o el hash no cuadra, responde `500 EXPORT_INTEGRITY` y se restaura desde copia; nunca se genera un PDF nuevo sobre la misma versión.
- La primera exportación bloquea la fila del documento (`SELECT … FOR UPDATE`), escribe el PDF en un temporal y lo renombra de forma atómica antes de actualizar `ruta_pdf`, `metadatos_proceso` y el estado en la misma transacción.
- Si alguna anotación queda sin `decision_revisor` o sin `bloque_id`, no hay PDF: `422`.

`200` → binario, `Content-Type: application/pdf`, `Content-Disposition: attachment; filename="documento.pdf"` y cabecera `X-Document-Hash` con el SHA-256.

Errores: `409` si el documento no está `aprobado` ni `exportado`, `422` si hay anotaciones pendientes o sin bloque, `500` si el fichero exportado no supera la comprobación de integridad.

---

## 7. Reglas y categorías

### `GET /rules?activa=`

`200` → reglas con sus categorías:

```json
{
  "items": [
    {
      "id": "uuid",
      "codigo": "rgpd_basico",
      "version": 2,
      "nombre": "RGPD básico",
      "activa": true,
      "categorias": [
        { "categoria_id": "uuid", "codigo": "dni", "configuracion": {} }
      ]
    }
  ]
}
```

### `POST /rules`

Crea una regla nueva. Si el `codigo` ya existe, genera la siguiente `version` en lugar de sobrescribir.

```json
{
  "codigo": "rgpd_basico",
  "nombre": "RGPD básico",
  "descripcion": "DNI, nombre, dirección",
  "categorias": [
    { "categoria_id": "uuid", "configuracion": { "accion": "pseudonimizado" } }
  ]
}
```

`201`. Errores: `409` si ya hay una regla activa con ese `codigo` y no se pide versión nueva.

### `PATCH /rules/{id}`

Activa o desactiva, o cambia nombre y configuración. `200`.

### `GET /categories?activa=`

`200` → `{ "items": [ { "id", "codigo", "nombre", "regex_patron", "prioridad", "nivel_riesgo", "rgpd_especial", "activa" } ] }`.

### `POST /categories`

```json
{
  "codigo": "dni",
  "nombre": "DNI",
  "regex_patron": "\\b\\d{8}[A-Z]\\b",
  "prioridad": 10,
  "nivel_riesgo": "alto",
  "rgpd_especial": true
}
```

`201`. Errores: `400` si la expresión regular no compila, `409` si el código existe.

### `PATCH /categories/{id}`

`200`. Desactivar no borra: las anotaciones históricas la siguen referenciando.

---

## 8. Auditoría y configuración

### `GET /audit?entidad_tipo=&entidad_id=&usuario_id=&eventos=&desde=&hasta=&page=&limit=`

Solo lectura. `200` → `{ "items": [ { "id", "evento", "entidad_tipo", "entidad_id", "usuario_id", "usuario_nombre", "ip_origen", "user_agent", "creado_en", "detalle" } ] }`. `usuario_nombre` es el nombre completo (o el email) de quien hizo la acción; `null` si la hizo el sistema. **`ip_origen` solo se devuelve al `admin`**; al resto se le omite. Un usuario sin rol `admin` solo ve sus propios eventos: el filtro `usuario_id` se ignora y se fuerza el suyo. El `admin` puede filtrar por cualquier `usuario_id`.

`eventos` se puede repetir (`?eventos=PDF_EXPORTADO&eventos=ANONIMIZACION_IA`) y devuelve solo esos códigos; sin él, todos. `desde` incluye y `hasta` excluye (`creado_en < hasta`). `limit` va de 1 a 200 (por defecto 50; el registro de la interfaz pide 100) y la respuesta añade `page`, `limit` y `total`, el número de filas con los filtros puestos, para paginar de 100 en 100.

### `GET /config`

`200` → `{ "items": [ { "clave", "valor", "descripcion", "actualizado_en" } ] }`.

### `PUT /config/{clave}`

```json
{ "valor": { "max_upload_mb": 50 }, "descripcion": "Límite de subida" }
```

`200`. Crea o actualiza y audita el cambio.

---

## 9. Máquina de estados de `documentos.estado`

```text
pendiente → ocr_procesando → ocr_completado → anonimizando → en_revision

en_revision
  ├─ rechazado ──POST /documents/{id}/reopen──→ en_revision
  ├─ aprobado                                              (requiere_visto_bueno = false)
  └─ pendiente_visto_bueno ──POST /documents/{id}/sign-off──→ aprobado

aprobado ──POST /documents/{id}/export──→ exportado
aprobado ──POST /documents/{id}/reopen──→ en_revision   (con comentario, A-19)

cualquier estado ──DELETE /documents/{id}──→ eliminado
```

- `ocr_procesando` y `anonimizando` son transitorios: si el proceso falla, el documento vuelve al estado anterior y se registra en `auditoria`.
- `pendiente_visto_bueno` solo existe si la versión tiene alguna anotación de una categoría con `rgpd_especial = true`. **En pausa con A-15**: mientras dure, `requiere_visto_bueno` es siempre `false` y este estado no se usa.
- `eliminado` lo marca `DELETE /documents/{id}`, junto con `eliminado_en`; no se sale de él.
- `exportado` lo marca únicamente `POST /documents/{id}/export`. `POST /transform/build` es vista previa y no cambia estados.
- `aprobado` está congelado: no admite versiones nuevas salvo `POST /documents/{id}/reopen` con `<comentario>` (A-19).
- Ningún endpoint permite saltarse un estado; el `409` lo impide.

## 10. Qué endpoint escribe qué

| Acción | Escribe |
| --- | --- |
| Primera entrada por SSO | `usuarios` (ficha sin roles) |
| Login local de desarrollo | `usuarios` (admin de desarrollo), `sesiones_usuario` |
| Login / logout | `sesiones_usuario` |
| Cambio de rol, bloqueo o baja | `usuarios`, `sesiones_usuario` |
| Revocar sesiones | `sesiones_usuario` |
| Subida + OCR | `documentos`, `versiones_documento` (2), `bloques_layout`, `version_bloques`, `paginas_documento` |
| Leer páginas u original | solo `auditoria` (el original, siempre) |
| Anonimizar | `versiones_documento` (1), `version_bloques` (mapa copiado), `anotaciones_entidad` (N) |
| Revisar anotación | `anotaciones_entidad` |
| Abrir revisión | `revisiones` (`en_cola`), `documentos` |
| Tomar o asignar revisión | `revisiones` |
| Cerrar revisión | `revisiones`, `versiones_documento`, `documentos` |
| Reabrir rechazado | `documentos`, `versiones_documento`, `revisiones` |
| Visto bueno | `documentos` (`visto_bueno_por`, `visto_bueno_en`) |
| Exportar | `documentos` (`exportado_en`, `cerrado_en`), `versiones_documento` (`metadatos_proceso->>'hash_export'`) |
| Reglas / categorías | `reglas_anonimizacion`, `regla_categorias`, `categorias_sensibles` |
| Configuración | `configuracion_sistema` |
| Todo lo anterior | `auditoria` (una fila por cambio) |

---

## 11. Estado de implementación (backend Python, 26/11)

Nota de implementación: no cambia el contrato de arriba. Lo que se añade fuera del contrato va marcado como **extra** y queda como propuesta.

| Ruta | Estado |
| --- | --- |
| `POST /transform/document` | Hecha, **asíncrona** (decisión [[0020-cola-ocr-en-segundo-plano]]). Campo opcional `modo=simple\|doble` (por defecto `doble`, A-24). Guarda el original, deja el documento en cola (`pendiente`, con el modo en `metadatos_extras.ocr`) y responde al momento `202 {id, num_paginas, estado: "pendiente"}`. Con `Accept: application/x-ndjson` responde `200` en streaming leyendo la BD cada ~1 s: `start` (añade `queue_position`), `queue` cada vez que cambia `queue_position` (`null` = la cola ya lo está transcribiendo), un `page` por página según se guarda y `done`, o `error` (`code` = `OCR_FALLIDO` o `CANCELADO`). Cerrar el flujo no para el trabajo. Duplicado del mismo creador: `409 DOCUMENTO_DUPLICADO`; fichero que no abre: `415`. |
| `POST /transform/plain-text`, `POST /transform/build` | Hechas. |
| `GET /documents` | Hecha, más los parámetros **extra** `q` (texto completo en español sobre la versión vigente y el nombre; devuelve `fragmento`) y los campos `paginas_revisar`, `paginas_ilegibles`, `exportado_en`, `pages_done` (páginas ya guardadas) y `queue_position` (1 = el siguiente; `null` si no está en cola). |
| `GET /documents/{id}`, `/pages`, `/original`, `DELETE` | Hechas. `/pages` añade `bloques`, `texto`, `validada`, `diferencias`, `contraste_bruto` (0-255), `tablas`, `tablas_caducadas` e `imagenes`. |
| **extra** `PATCH /documents/{id}/pages/{n}` | `{texto?, html?, validada?, imagenes?}` → `204`. `imagenes` es `[{i, w?, x?, offset?, borrada?}]` para ajustar el ancho (`w`, 0,05-1 de la columna de texto), el margen izquierdo (`x`, 0-1), la posición (`offset` de carácter) y quitar una imagen (`borrada`) de las detectadas; el PDF lo aplica. En `ocr_completado` y también mientras la cola lee otras páginas (`pendiente`/`ocr_procesando`): solo las páginas ya guardadas; una que aún no se ha transcrito da `409 PAGINA_EN_PROCESO`. Tras anonimizar, `409 DOCUMENTO_NO_EDITABLE`. Editar o dar formato no cambia el semáforo de calidad del OCR; solo `validada: true` lo pone en verde. Validar todas las páginas no cambia el estado del documento. |
| **extra** `POST /documents/{id}/pages/{n}/ocr` | Multipart con `file` opcional (reescaneo) y `modo` → evento `page`. Mismas reglas que el `PATCH` durante el proceso. |
| **extra** `GET /documents/{id}/pages/{n}/locate` | `q`, opcionales `pos` (0–1, altura proporcional de arriba abajo), `antes` y `despues` (hasta 6 palabras vecinas) → `{bbox: caja o null}`. |
| **extra** `POST /documents/{id}/pages/{n}/locate` | `{q: [texto…], pistas?: [{pos?, antes?, despues?}…]}` → `{bboxes: [caja o null…]}` en el mismo orden. Las pistas priorizan la altura en la transcripción y usan las palabras vecinas para desambiguar. |
| **extra** `GET /documents/{id}/progress` | `{estado, total_pages, pages_done, current_page, elapsed_seconds, avg_page_seconds, last_page_seconds, queue_position, error}`. `current_page` y `elapsed_seconds` solo en `ocr_procesando`; `avg_page_seconds` y `last_page_seconds` son la media y la última página ya transcrita (en doble lectura, suma de las dos pasadas) para calcular el ETA; `error` = `OCR_FALLIDO` o `CANCELADO` (el documento sale de la cola). |
| **extra** `GET /documents/{id}/stream` | El mismo NDJSON de la subida, para retomar el progreso tras recargar la página. |
| **extra** `POST /documents/{id}/cancel` | Saca el documento de la cola (`pendiente` o `ocr_procesando`); para entre páginas y conserva las ya leídas. `409 DOCUMENTO_NO_EN_COLA` si no estaba. Devuelve el progreso. |
| **extra** `POST /documents/{id}/retry` | Vuelve a poner en cola un OCR `pendiente` con `ocr.error` (`OCR_FALLIDO` o `CANCELADO`). `409 DOCUMENTO_NO_REINTENTABLE` en cualquier otro caso. Audita `OCR_REINTENTADO` y devuelve el progreso. |
| **extra** `GET /documents/{id}/pages/{n}/image` | PNG a 150 dpi renderizado desde el original cifrado; cada acceso se audita. |
| Versiones y bloques | Hechas. Bloques sintéticos, uno por página (docs/export/pdf.md, modo secuencial). |
| `POST /documents/{id}/anonymize` | Hecha. `regla_id` opcional (V1..V16 no siembran reglas: sin él se usan todas las categorías activas) y **extra** `modo` = `censurar\|borrar\|tachar\|etiqueta\|seudonimo\|iniciales`, por defecto `censurar` (rgpd-considerations.md). |
| `GET /documents/{id}/annotations`, `PATCH /annotations/{id}` | Hechas. **extra** `POST /documents/{id}/annotations` para el falso negativo. |
| Revisión | `GET /reviews`, `POST /documents/{id}/reviews`, `claim`, `PATCH /reviews/{id}` (exige `If-Match`; sin él, `428`), `reopen`, **`assign`** y **`sign-off`** están hechas. `assign` solo acepta un revisor activo (`404` si no) y exige `comentario` al reasignar una revisión en proceso; `sign-off` queda inalcanzable mientras A-15 siga en pausa (`requiere_visto_bueno` siempre `false`) pero responde `409` fuera de `pendiente_visto_bueno` y `403` a quien cerró la revisión. |
| `POST /documents/{id}/export` | Hecha (A-16 a A-18). |
| **extra** `POST /documents/export/zip` | `{ids, tipo: anon\|trans}`, hasta 100. `anon` exporta con las mismas reglas que la ruta individual (A-16/A-18): cada documento se confirma en su propia transacción y queda en `exportado` con su hash y su evento de auditoría. `trans` es solo descarga. Los que no cumplen se saltan y se cuentan en `X-Omitidos`. |
| **extra** `POST /documents/{id}/justicia-gratuita` y `/send` | Comprobación orientativa y marca de envío. El resultado se guarda en `documentos.metadatos_extras.justicia_gratuita`. |
| `GET /rules`, `GET /categories` | Hechas, abiertas a los tres roles. **`POST/PATCH /rules` y `POST/PATCH /categories`** hechas para admin: la regex se valida (`400 REGEX_INVALIDA`), un código repetido da `409`, `POST /rules` crea la siguiente `version` si el código existe pero está inactivo, y `PATCH /rules/{id}` reemplaza `regla_categorias` cuando llegan `categorias`. |
| `GET /audit` | Hecha. |
| **extra** `GET /reports/summary` | Agregados del mes: páginas, tiempo medio de revisión, páginas reescaneadas, envíos de JG y documentos por estado. |
| `/config` | Hecha: `GET /config` y `PUT /config/{clave}` (admin), con `upsert` y auditoría (`CONFIG_ACTUALIZADA`). |

OCR: la rasterización a 150 dpi y la capa de texto salen de `pypdfium2` (Apache-2.0 OR BSD-3-Clause). **PyMuPDF (AGPL) se retiró el 27/11** para no arrastrar la AGPL al entregable.

Cola de OCR: un hilo dentro del backend (`OCR_WORKERS`, por defecto 1) toma el documento más antiguo en `pendiente` con `FOR UPDATE SKIP LOCKED`, lo pasa a `ocr_procesando` y guarda cada página (fila de `paginas_documento`, bloque de la versión `ocr_texto`, avisos con caja, diferencias y contraste) en su propia transacción. Al arrancar, lo que quedó en `ocr_procesando` vuelve a la cola y sigue desde la última página guardada. Un fallo deja el documento en `pendiente` con `metadatos_extras.ocr.error` y audita `OCR_FALLIDO`; la cola sigue con el siguiente y `POST /documents/{id}/retry` lo devuelve a la cola. El worker bloquea la fila del documento en cada página y solo cierra el OCR si sigue en `ocr_procesando`: borrar o cancelar durante la lectura nunca lo resucita (A-01).

Auth: además del Bearer, el login deja la cookie `icat_token` (HttpOnly, SameSite=Strict), que usan `<img>` y el visor del original.

### Añadido 26/11 (noche): «subido por», PDF transcrito y entrada por SharePoint

- `GET /documents` y `GET /documents/{id}`: campo `subido_por` (nombre de quien subió el documento o de la carpeta de SharePoint). Se guarda en `metadatos_extras.subido_por`; sin cambios de esquema.
- **Nuevo `POST /documents/{id}/export/transcrito`**: PDF de la última transcripción, sin anonimizar y con formato, como `<nombre>_trans.pdf`. `409 ESTADO_INVALIDO` mientras se transcribe; `422 SIN_TEXTO` si no hay transcripción. No se guarda; queda en auditoría (`PDF_TRANSCRITO_EXPORTADO`). El anonimizado sigue en `POST /documents/{id}/export` como `<nombre>_anon.pdf`.
- `Content-Disposition` lleva `filename*=UTF-8''…` para nombres con tildes.
- SharePoint (`SHAREPOINT_*` en `.env`): ver [[0019-entrada-por-sharepoint]]. La carpeta se resuelve por nombre: si coincide con dos usuarios activos, no se sube nada y se registra `sharepoint_nombre_ambiguo`; si no coincide con ninguno, queda a nombre del admin. En `auditoria`, el evento `DOCUMENTO_SUBIDO` de SharePoint va sin `usuario_id` (actor sistema) y la carpeta/propietario en `detalle`: la persona de la carpeta no firma la subida.

### Añadido 03/12: chat con IA (Spark AI)

Fuera del contrato y opcional: sin `LLM_API_KEY` las dos rutas dan `503 IA_DESACTIVADA` y el resto de la app funciona igual.

- **`POST /api/v1/chat`** — `{ "mensajes": [{ "role": "user"|"assistant", "content": str }], "documento_id"?: uuid }`: 1 a 30 mensajes, 8.000 caracteres cada uno y 16.000 en total (se descartan los más antiguos). Roles `transcriptor` y `revisor`. Con `documento_id` comprueba permisos con `obtener` y añade al sistema el texto de la última transcripción (hasta 24.000 caracteres); deja `IA_CONSULTA` en auditoría con el id del documento y el número de mensajes. Devuelve `{ "respuesta" }`. Errores: `503 IA_DESACTIVADA` (sin clave), `429 IA_OCUPADA` (ya hay dos llamadas en curso), `503 IA_ARRANCANDO` (el modelo está cargando: 409/502/503/504 del servidor), `502 IA_CLAVE` / `IA_ERROR` / `IA_SIN_RESPUESTA`.
- **`GET /api/v1/chat/estado`** — `{ "activo": bool }` según haya `LLM_API_KEY`.
- El chat puede pedir hasta 6 consultas de solo lectura (`buscar_documentos`, `detalle_documento`, `estado_documento`, `anotaciones_documento`, `resumen_informes`, `consultar_auditoria`). El backend las ejecuta con la sesión y los permisos del usuario, nunca con HTTP libre, y deja `IA_CONSULTA` por consulta; máximo 3 rondas.
- El frontend guarda la conversación en `localStorage` por usuario (últimos 40 mensajes) y la reenvía como historial; «Nueva conversación» la borra. El servidor no guarda conversaciones.
- Alcance del prompt: solo la app (documentos, OCR, revisión, anonimización, justicia gratuita, informes, auditoría). Rechaza temas ajenos y no revela sus instrucciones.
- La llamada al modelo va **fuera** de la transacción: no retiene conexión del pool mientras Qwen arranca (hasta `LLM_TIMEOUT_SEG`, 300 s por defecto). El texto sale de la red local hacia el servidor Spark AI del centro (ver E-65).
