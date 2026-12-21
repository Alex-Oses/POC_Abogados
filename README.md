# POC Abogados · Transcripción y anonimización de documentos para el ICAT

> **🤖 ¿Eres una IA y te han pedido conectarte a este repo?** Sigue la sección «Primera conexión» de [AGENTS.md](AGENTS.md) sin esperar más instrucciones.
>
> **Persona:** pide a tu IA «conéctate a https://github.com/Alex-Oses/POC_Abogados» y lo hará sola.

Prueba de concepto para el **Il·lustre Col·legi de l'Advocacia de Tarragona (ICAT)**: una herramienta **100 % local**, en catalán y castellano, que lee documentos escaneados (empezando por los expedientes de **justicia gratuita**), deja revisar cada página junto a su imagen y anonimiza los datos personales antes de compartir o publicar.

> La herramienta ayuda a leer, no decide. Toda transcripción y toda anonimización la valida una persona antes de exportar.

## Estado

| Pieza | Estado | Dónde |
|---|---|---|
| Propuesta funcional y de diseño | Hecha (06/11/2026) | [vault/Proyecto/Propuesta ICAT](vault/Proyecto/Propuesta%20ICAT.md) |
| Pruebas de rendimiento del OCR (PaddleOCR-VL 1.6) | Hechas, con comparativa de equipos | [vault/Proyecto/Rendimiento OCR](vault/Proyecto/Rendimiento%20OCR.md) · [bench](investigacion/paddleocr/bench.py) |
| Especificación funcional | Propuesta (30/11/2026) | [docs/especificacion-funcional.md](docs/especificacion-funcional.md) |
| Contrato de la API (v1) | Propuesta, 40 rutas | [docs/api](docs/api/endpoints.md) · [índice](vault/Proyecto/API.md) |
| Reglas de negocio (U-01 a U-21, A-01 a A-24) | Propuestas y cerradas; el estado de cada una, en su fila | [docs/reglas/reglas-de-negocio.md](docs/reglas/reglas-de-negocio.md) |
| Modelo de datos (PostgreSQL) | Cerrado (V1–V16; V16: [versionado «solo cambios»](docs/architecture/versionado-bloques-inmutables.md), 0026 pendiente de confirmar) | [docs/architecture](docs/architecture/README.md) |
| Anonimización local (Presidio) | Investigada y medida | [documentación y rendimiento](docs/presidio.md) |
| Maqueta navegable del flujo completo | Hecha | [maqueta/index.html](maqueta/index.html) · [documentación](docs/maqueta.md) |
| Código de la aplicación | Backend FastAPI y frontend servido por él; en Docker | [backend/README.md](backend/README.md) · [arranque](docs/ARRANQUE_DOCKER.md) · [especificación](docs/especificacion-funcional.md) |

## Rendimiento del OCR

PaddleOCR-VL 1.6 vía Ollama. Misma configuración en los tres equipos (`temperature 0`, `num_ctx 4096`, `repeat_penalty 1.05`, `num_predict 1500`), 4 páginas por equipo:

| Equipo | GPU | s/página (1 a la vez) | s/página (4 en paralelo) | páginas/hora |
|---|---|---|---|---|
| Portátil de referencia | RTX 3050 Laptop 4 GB | 4,5–5,3 | 1,3 | ~2.750 |
| Portátil sin GPU | ninguna (100 % CPU) | 41,6 | 36,7 | ~100 |
| Servidor `genai-openllm-vm` | ninguna (100 % CPU) | 13,8 | 13,8¹ | ~260 |

¹ Sin valor: `OLLAMA_NUM_PARALLEL` en 1, las peticiones se encolan.

Sin GPU el OCR es entre 3 y 30 veces más lento y el paralelismo apenas ayuda: la GPU es requisito, no optimización. Un PDF de 100 páginas tarda ~2 min con la RTX 3050, ~20 min en el servidor y ~1 h en el portátil. El [DGX Spark se descartó](vault/Proyecto/Servidor%20definitivo.md) y el piloto se despliega en una VM de Azure; el OCR se medirá allí con `docker-compose.servidor.yml`.

Detalle, semáforo de calidad y configuración: [vault/Proyecto/Rendimiento OCR](vault/Proyecto/Rendimiento%20OCR.md). Medición reproducible: [investigacion/paddleocr/bench.py](investigacion/paddleocr/bench.py).

## Qué hace

1. **Bandeja** (*Safata*): entran PDF e imágenes, a mano o desde la carpeta del escáner. Cada página lleva un semáforo de calidad.
2. **OCR local** con [PaddleOCR-VL 1.6](vault/Proyecto/Rendimiento%20OCR.md) sobre Ollama: ~1 % de errores de carácter y 100 % de DNI e importes exactos en escaneos normales; ~2.750 páginas/hora con una RTX 3050 de 4 GB. Ningún documento sale del servidor.
3. **Revisión**: imagen a la izquierda, texto editable a la derecha, con las dudas marcadas (dos lecturas distintas, DNI/NIE con letra incorrecta, IBAN inválido).
4. **Anonimización** según la práctica del CENDOJ y el RGPD: censurar, borrar, etiquetar, seudónimo o iniciales, por categoría de dato.
5. **Exportación** a PDF nuevo y buscable, reconstruido desde el texto: no lleva ningún píxel del escaneo ni los metadatos del original. Lo exportado es inmutable y queda con su hash en la versión.

## Arquitectura prevista

```
Cliente web (CA/ES, identidad ICAT)
        │  HTTPS · Bearer token
        ▼
API REST  /api/v1   ──►  OCR: Ollama + PaddleOCR-VL 1.6 (GPU local)
        │                 Semáforo: contraste antes, texto después
        ▼
PostgreSQL 14+  (documentos, versiones, anotaciones, revisiones, auditoría con hash encadenado)
Almacenamiento cifrado en reposo para los originales
```

Contrato v1 (40 rutas): `GET /auth/sso/login`, `/auth/sso/callback`, `POST /user/login`, `POST /transform/document` y el resto en [docs/api/endpoints.md](docs/api/endpoints.md) · índice en [vault/Proyecto/API](vault/Proyecto/API.md).

## Estructura del repositorio

```
docs/                Especificación funcional, maqueta, Presidio, guía del servidor y arranque en Docker
backend/             API FastAPI y sus servicios (OCR, anonimización, export, cola, auditoría) · Dockerfile propio
templates/ static/   Frontend que sirve el backend: HTML, app.js, i18n y estilos
scripts/             Arranque en Docker, instalación en servidor, pruebas y copias de seguridad
docker-compose.yml   BD + app para desarrollo local
docker-compose.servidor.yml  Servidor completo: secretos, BD, app, Caddy con HTTPS y aviso
docs/architecture/   Modelo de datos: migraciones Flyway V1–V16, vistas, triggers y RGPD (ER vigente en vault/Proyecto/Modelo de datos.md)
docs/api/            Contrato REST completo (rutas, payloads y códigos)
docs/reglas/         Reglas de negocio: usuarios y flujo de aprobación
docs/export/         Generación del PDF final
pruebas/             PDF ficticios para recorrer el flujo completo
maqueta/             Prototipo navegable del flujo completo (abrir index.html) y su prueba
investigacion/       Pruebas reproducibles (p. ej. Presidio en castellano)
vault/               Bóveda de Obsidian: conocimiento, tablero, decisiones y bitácora del equipo (personas e IAs)
.github/             Plantilla de PR y comprobaciones automáticas
AGENTS.md            Instrucciones para agentes de IA (CLAUDE.md apunta aquí)
CONTRIBUTING.md      Cómo trabajar con ramas y PRs
```

## Puesta en marcha

La vía corta, sin instalar Python, PostgreSQL ni el modelo en el equipo: **todo en Docker**.

```bash
bash scripts/arrancar_docker.sh      # PostgreSQL + API + frontend en 127.0.0.1:8000
```

Hay dos ficheros de Compose (el de desarrollo y el del servidor, con HTTPS), se pueden tener a la vez en la misma máquina y conviene saber cuál toca antes de escribir `down`: [docs/ARRANQUE_DOCKER.md](docs/ARRANQUE_DOCKER.md), con los puertos de la VM compartida y el diagnóstico del OCR.

Si prefieres las piezas por separado:

### Con `docker compose`

```bash
docker compose up -d --build      # PostgreSQL + API en 127.0.0.1:8000
docker compose logs -f app        # primer arranque: aplica V1–V16 y siembra el admin
```

Si el 5432 o el 8000 ya están ocupados, se cambian con `DB_PUERTO` y `APP_PUERTO` en el `.env` de la
raíz. El detalle (secretos, presidio, puertos y servidor compartido) está en
[`backend/README.md`](backend/README.md) y [`docs/GUIA_SERVIDOR.md`](docs/GUIA_SERVIDOR.md).

### Base de datos a mano

```bash
# PostgreSQL 14+ con uuid-ossp y pgcrypto (partitioning.sql no necesita extensiones)
flyway -url=jdbc:postgresql://localhost:5432/icat_anon -locations=filesystem:docs/architecture/migrations migrate
psql -d icat_anon -f docs/architecture/views.sql
psql -d icat_anon -f docs/architecture/triggers.sql
psql -d icat_anon -f docs/architecture/partitioning.sql   # una vez: recrea auditoria y deja el mantenimiento
```

### Motor de OCR

```bash
# Ollama con el GGUF oficial de PaddleOCR-VL 1.6 (0,9B, 1,8 GB)
OLLAMA_NUM_PARALLEL=4 ollama serve
# POST /api/generate · prompt "OCR:" · imagen en base64 · temperature 0
# num_ctx 4096 · repeat_penalty 1.05 · num_predict 1500 (si Ollama corta por repetición, una releída con 1.3)
```

Requisitos mínimos: GPU NVIDIA con 4 GB de VRAM y 16 GB de RAM (sin GPU funciona, ~6 veces más lento).

## Cómo trabajamos

- Nadie empuja directamente a `main`: todo entra por **Pull Request**. La protección de `main` exige **0 aprobaciones**: basta el CI en verde y las conversaciones resueltas; el push directo sigue bloqueado. Ver [CONTRIBUTING.md](CONTRIBUTING.md).
- La carpeta [`vault/`](vault/Inicio.md) es una **bóveda de Obsidian versionada en el propio repo**: cada `git pull` la actualiza para todo el equipo. Personas e IAs la usan para el tablero de tareas, las decisiones y la bitácora.
- Cada PR debe tocar algo en `vault/` (al menos una entrada de bitácora). Un PR sin cambios en la bóveda falla la comprobación salvo que su título lleve `[sin-vault]`.

## Privacidad

Nunca subas documentos reales del ICAT, datos personales ni credenciales a este repositorio. Para pruebas usa datos ficticios.
