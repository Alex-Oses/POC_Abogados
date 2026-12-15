# 2026-12-15 · @ia-opencode-ruben (monkey: Chromium y HTTP)

## Hecho

- Rama `fix/monkey-https-upgrade`, desde `main` (`a92ba2c`). Sin ejecutar el monkey (aquí no hay Docker): solo `python -m py_compile scripts/monkey/ui.py`.
- **La capa 8 moría al empezar**: `pag.goto` daba `net::ERR_SSL_PROTOCOL_ERROR at http://app:8000/` y en el log de la app aparecían dos `Invalid HTTP request received` (los saludos TLS llegando a un servidor HTTP). Chromium intenta la versión `https://` de una navegación `http://` antes de probarla (función *HttpsUpgrades*); la app del compose no tiene TLS, así que ese primer intento falla y Playwright corta ahí en vez de dejar que el navegador vuelva al HTTP.
- Arreglo: `--disable-features=HttpsUpgrades,HttpsFirstBalancedModeAutoEnable,HttpsFirstModeIncognito` en `ARGS`. Nombres de función que Chromium ignora si no existen, así que no rompe versiones viejas ni nuevas.

## Siguiente

- Volver a lanzar la tanda en el servidor y comprobar que la sección «Interfaz (Chromium sin pantalla)» pasa de `_entrar` y llega a las tres comprobaciones (subida y revisión, anonimización, dos a la vez).

## Bloqueos / preguntas

- No verificado en un navegador real: el diagnóstico sale del log (`ERR_SSL_PROTOCOL_ERROR` + `Invalid HTTP request received`), no de una reproducción. Si tras el cambio sigue fallando, la alternativa es fijar la versión de Playwright/Chromium en `requirements.txt` en vez de `>=1.47`.
- Un fallo inesperado en `ui.corre` (como este) se lleva por delante el informe entero: la excepción sube hasta `main` y no se escribe ningún `.md`, aunque las capas anteriores ya habían pasado. No se toca aquí; merece su propio arreglo (envolver la capa 8 en `try/except` y devolver una fila grave).
