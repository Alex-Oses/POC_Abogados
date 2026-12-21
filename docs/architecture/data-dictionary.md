# Diccionario de Datos - Anonimización iCAT

> Describe el esquema que resulta de `V1`-`V16` (14 tablas del modelo + `version_bloques`, que implementa el versionado «solo cambios» de `V16`; ver [versionado-bloques-inmutables.md](versionado-bloques-inmutables.md)). El modelo objetivo es `Modelo-ER-POC-ICAT-v0.3` (24/11), con el [diagrama](../../vault/Proyecto/Modelo%20de%20datos.md) y el [resumen](../../vault/Proyecto/Base%20de%20datos.md). Las diferencias entre ambos se recogen al final (E-53).

## Convenciones
- **PK** = Primary Key | **FK** = Foreign Key | **UK** = Unique Key | **NN** = NOT NULL
- Tipos: `uuid` (gen_random_uuid), `timestamptz` (UTC), `jsonb` (flexible), `decimal(p,s)`

---

## usuarios
| Campo | Tipo | Nulos | Clave | Descripción |
|-------|------|-------|-------|-------------|
| id | uuid | NO | PK | Identificador único |
| email | varchar(255) | NO | UK | Email corporativo (login) |
| nombre | varchar(200) | NO | | Nombre |
| apellidos | varchar(200) | NO | | Apellidos |
| estado | varchar(20) | NO | | activo / bloqueado / baja |
| motivo_baja | text | SÍ | | Motivo de la baja lógica |
| eliminado_en | timestamptz | SÍ | | Fecha de baja lógica |
| sso_subject | text | SÍ, UK | | Identificador `sub` del proveedor OIDC del ICAT |
| password_hash | text | SÍ | | Solo admin local de desarrollo; nulo con SSO |
| creado_en | timestamptz | NO | | Alta en sistema |
| actualizado_en | timestamptz | NO | | Última modificación perfil |

## usuarios_roles
| Campo | Tipo | Nulos | Clave | Descripción |
|-------|------|-------|-------|-------------|
| usuario_id | uuid | NO | PK, FK→usuarios | Usuario al que pertenece el rol |
| rol | varchar(50) | NO | PK | transcriptor / revisor / admin |

## sesiones_usuario
| Campo | Tipo | Nulos | Clave | Descripción |
|-------|------|-------|-------|-------------|
| id | uuid | NO | PK | Identificador de sesión |
| usuario_id | uuid | NO | FK→usuarios | Usuario de la sesión |
| token_hash | text | NO | UK | Hash del token opaco; nunca el token |
| creado_en | timestamptz | NO | | Inicio de sesión |
| expira_en | timestamptz | NO | | Caducidad absoluta o de renovación |
| ultimo_uso_en | timestamptz | NO | | Último uso; permite renovación deslizante hasta el tope duro |
| revocado_en | timestamptz | SÍ | | Logout, cambio de roles, bloqueo o baja |
| ip_origen | inet | SÍ | | IP de origen, si está disponible |
| user_agent | text | SÍ | | Agente del cliente |

---

## categorias_sensibles
| Campo | Tipo | Nulos | Clave | Descripción |
|-------|------|-------|-------|-------------|
| id | uuid | NO | PK | Identificador |
| codigo | varchar(50) | NO | UK | Clave técnica (DNI_NIE, SALUD, MENORES...) |
| nombre | varchar(150) | NO | | Nombre legible UI |
| descripcion | text | SÍ | | Definición funcional |
| regex_patron | varchar(500) | SÍ | | Regex validación post-detección |
| nivel_riesgo | varchar(20) | NO | | alto / medio / bajo |
| rgpd_especial | boolean | NO | | TRUE = Art. 9 RGPD (salud, genéticos, etc.) |
| activa | boolean | NO | | Baja lógica catálogo |
| prioridad | int | NO | | Orden cuando se solapan categorías |
| creado_en | timestamptz | NO | | Alta del catálogo |
| actualizado_en | timestamptz | NO | | Última modificación |

---

## documentos
| Campo | Tipo | Nulos | Clave | Descripción |
|-------|------|-------|-------|-------------|
| id | uuid | NO | PK | Identificador |
| nombre_original | varchar(500) | NO | | Nombre archivo subido |
| hash_sha256 | char(64) | NO | | SHA-256 binario; único por creador mientras el documento no esté eliminado |
| mime_type | varchar(100) | NO | | application/pdf, image/png, image/jpeg... |
| tamano_bytes | bigint | NO | | Tamaño en bytes |
| ruta_almacenamiento | varchar(1000) | NO | | Ruta S3/MinIO/FS |
| estado | varchar(50) | NO | | pendiente → ocr_procesando → ocr_completado → anonimizando → en_revision → aprobado/rechazado → exportado |
| metadatos_extras | jsonb | NO | | folio, juzgado, fecha_doc, tipo_procedimiento, numero_procedimiento... |
| creado_por | uuid | SÍ | FK→usuarios | Usuario que sube |
| creado_en | timestamptz | NO | | Timestamp subida |
| actualizado_en | timestamptz | NO | | Último cambio estado/metadatos |

---

## versiones_documento
| Campo | Tipo | Nulos | Clave | Descripción |
|-------|------|-------|-------|-------------|
| id | uuid | NO | PK | Identificador versión |
| documento_id | uuid | NO | FK | Documento padre |
| numero_version | int | NO | | 1,2,3... secuencial por documento |
| tipo_version | varchar(30) | NO | | original / ocr_texto / anonimizado_ia / revisado_humano / final_aprobado |
| ruta_pdf | varchar(1000) | SÍ | | PDF renderizado de esta versión |
| motor_ocr | varchar(50) | SÍ | | tesseract / paddleocr / azure / google |
| modelo_ia | varchar(100) | SÍ | | presidio-es / spacy-es-lg / custom-ner-v1 |
| pipeline_version | varchar(100) | SÍ | | Versión del pipeline OCR/layout |
| confianza_layout_promedio | decimal(4,3) | SÍ | | Media de confianza del layout (0-1) |
| metadatos_proceso | jsonb | NO | | {tiempo_ms, params, warnings, tokens, estructura_path, hash_export} |
| regla_id | uuid | SÍ | FK→reglas_anonimizacion | Regla aplicada |
| es_actual | boolean | NO | | Una sola versión actual por documento; la mantiene `trg_version_auto_number` |
| creado_por | uuid | SÍ | FK→usuarios | NULL si automático |
| creado_en | timestamptz | NO | | Timestamp creación versión |

Desde `V16` **no se guarda texto en `versiones_documento`**: `contenido_texto` se deriva de los bloques enlazados por `version_bloques` y `contenido_html` ya no existe (la API devuelve `null`). En `final_aprobado`, la versión revisada se guarda en `metadatos_proceso->>'version_revisada_id'` y las lecturas resuelven sus bloques; `final_aprobado` no tiene filas propias en `version_bloques`.

## bloques_layout y version_bloques (V16)

- **`bloques_layout`** es inmutable y pertenece al **documento** (`documento_id`, FK→`documentos`): geometría, etiqueta, `contenido`, `calidad_semaforo`, `puntos`, etc. No tiene `version_id`; nunca se modifica su contenido (si cambia se crea otro bloque con UUID nuevo).
- **`version_bloques`** es el mapa por versión: `(version_id, bloque_id)` PK, `(version_id, pagina_numero, orden_lectura)` único, `(bloque_id, version_id)` único; FKs compuestas a `versiones_documento (id, documento_id)` y `bloques_layout (id, documento_id)` con `ON DELETE CASCADE`. `pagina_numero` y `orden_lectura` viven aquí, no en el bloque.
- La migración `V16` conserva los UUID de bloque existentes y crea bloques sintéticos para versiones antiguas con `contenido_texto` sin bloques (salvo `final_aprobado` con `version_revisada_id`).

---

## reglas_anonimizacion
| Campo | Tipo | Nulos | Clave | Descripción |
|-------|------|-------|-------|-------------|
| id | uuid | NO | PK | Identificador |
| codigo | varchar(50) | NO | UK por versión | RGPD_ES / LOPD / CAT_CIVIL / PENAL_MENORES |
| nombre | varchar(200) | NO | | Nombre legible |
| descripcion | text | SÍ | | Qué cubre la regla |
| configuracion | jsonb | NO | | Ver estructura abajo |
| version | int | NO | | Versionado regla |
| activa | boolean | NO | | Vigente |
| creado_por | uuid | SÍ | FK→usuarios | Admin que crea |
| creado_en | timestamptz | NO | | |
| actualizado_en | timestamptz | NO | | |

## regla_categorias
| Campo | Tipo | Nulos | Clave | Descripción |
|-------|------|-------|-------|-------------|
| regla_id | uuid | NO | PK, FK→reglas_anonimizacion | Regla |
| categoria_id | uuid | NO | PK, FK→categorias_sensibles | Categoría incluida |
| configuracion | jsonb | NO | | Acción, umbral y excepciones del par |

**Estructura `configuracion` (JSONB):**
```json
{
  "entidades_obligatorias": ["DNI_NIE", "NOMBRE_PERSONA", "DIRECCION", "TELEFONO", "EMAIL", "IBAN", "NUSS"],
  "entidades_opcionales": ["MATRICULA", "IP", "FECHA_NACIMIENTO", "REF_CATASTRAL"],
  "accion_por_defecto": "tachado",
  "acciones_por_categoria": {"SALUD": "pseudonimizado", "MENORES": "eliminado"},
  "excepciones": {"NOMBRE_PERSONA": ["juez", "fiscal", "notario", "letrado_admin"]},
  "umbral_confianza": 0.85,
  "preservar_formato": true,
  "pseudonimizado_prefijo": "[ENTIDAD_",
  "pseudonimizado_sufijo": "]"
}

## anotaciones_entidad (campos de relación)
| Campo | Tipo | Nulos | Clave | Descripción |
|-------|------|-------|-------|-------------|
| regla_id | uuid | SÍ | FK→reglas_anonimizacion | Regla que produjo la anotación |
| bloque_id | uuid | SÍ | FK compuesta→version_bloques | Bloque cuyo `contenido` contiene los offsets; debe estar en `version_bloques` de la misma `version_id` |

`inicio_offset` y `fin_offset` cuentan caracteres sobre `bloques_layout.contenido` del bloque enlazado, no sobre texto agregado de la versión (que ya no se almacena). La FK `(bloque_id, version_id) → version_bloques(bloque_id, version_id)` lleva `ON UPDATE CASCADE`, así que al reapuntar el mapa en copy-on-write la anotación sigue al bloque nuevo. Una anotación sin `bloque_id` no se puede pintar en el PDF: el export la rechaza.

---

## Relaciones del modelo v0.3 (19)

| Relación | FK | Cardinalidad |
|---|---|---|
| `tiene_rol` | `usuarios_roles.usuario_id` | 1 : N |
| `abre` | `sesiones_usuario.usuario_id` | 1 : N |
| `crea` | `documentos.creado_por` | 1 : N |
| `registra` | `auditoria.usuario_id` | 1 : N |
| `actualiza` | `configuracion_sistema.actualizado_por` | 1 : N |
| `configura` | `reglas_anonimizacion.creado_por` | 1 : N |
| `valida` | `anotaciones_entidad.revisado_por` | 1 : N |
| `asignado` | `revisiones.asignado_a` | 1 : N |
| `genera` | `versiones_documento.creado_por` | 1 : N |
| `tiene_paginas` | `paginas_documento.documento_id` | 1 : N |
| `tiene_versiones` | `versiones_documento.documento_id` | 1 : N |
| `se_divide_en_bloques` | `bloques_layout.documento_id` + `version_bloques` | N : M por versión (bloques compartidos del documento) |
| `genera_revisiones` | `revisiones.version_id` | 1 : N |
| `aplica_regla` | `versiones_documento.regla_id` | N : 0..1 |
| `incluye` | `regla_categorias.regla_id` | 1 : N |
| `participa_en` | `regla_categorias.categoria_id` | 1 : N |
| `clasifica` | `anotaciones_entidad.categoria_id` | 1 : N |
| `produce` | `anotaciones_entidad.regla_id` | 1 : N |
| `contiene_entidades` | `anotaciones_entidad.bloque_id` | 1 : N |

Sin relación nombrada: `documentos.visto_bueno_por`, `revisiones.documento_id`, `anotaciones_entidad.version_id` y la referencia externa `documentos.clave_cifrado`.

## Desfase entre la v0.3 y el SQL (E-53)

- **Faltan en el SQL**: `usuarios.intentos_fallidos`, `bloqueado_hasta`, `ultimo_acceso`, `password_cambiado_en` y `usuarios_roles.otorgado_en`/`otorgado_por`.
- **Sobra en el SQL**: `sesiones_usuario.ultimo_uso_en` y los campos de geometría legacy de `anotaciones_entidad` (`pagina_numero`, `bbox_*`, E-51).
- **Ubicación distinta**: la v0.3 pone `hash_export` en `documentos`; B8 cerró que el hash vive en `versiones_documento.metadatos_proceso->>'hash_export'`.
- **Correcciones aplicadas al modelo**: `documento_id` y `actualizado_en` son de `revisiones`, no de `anotaciones_entidad`; el parcial de A-04 es por documento, no por versión.
- **Estado**: B3 y B8 están cerrados; las diferencias de columnas siguen abiertas a la espera de una decisión.
