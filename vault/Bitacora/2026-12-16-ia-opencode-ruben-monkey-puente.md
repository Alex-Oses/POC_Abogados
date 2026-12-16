# 2026-12-16 · @ia-opencode-ruben (monkey: el puente local de la capa 8)

## Hecho

- Rama `fix/monkey-puente-local`, desde `main` (`e726099`). Sin ejecutar el monkey (aquí no hay Docker): `python -m py_compile scripts/monkey/ui.py` y una autocomprobación del puente contra un servidor HTTP falso en `127.0.0.1`.
- **El arreglo del 15/12 no funcionó**: la tanda del 16/12 vuelve a morir en `_entrar` con `net::ERR_SSL_PROTOCOL_ERROR at http://app:8000/`, y en el log de la app salen los dos `Invalid HTTP request received` (TLS llegando al puerto HTTP). Los `--disable-features=HttpsUpgrades,…` de `ARGS` no surten efecto: Playwright lanza Chromium con su propio `--disable-features=…` y, al repetirse el conmutador, gana el último.
- Arreglo nuevo, independiente de la causa: el navegador entra por `http://127.0.0.1:<puerto libre>` (el bucle local no se sube a HTTPS) y un puente TCP dentro del contenedor del monkey reenvía a `MONKEY_BASE`. Si `MONKEY_BASE` es `https`, el puente no se levanta y se usa tal cual. Se retiran las tres funciones de `ARGS`, que no hacían nada.
- Comprobado que el frontend llama a la API con rutas relativas y sin dominio fijo (`static/app.js`), así que cambia el origen sin tocar nada más: la cookie de sesión es `SameSite=Strict` en el host del puente.

## Siguiente

- Volver a lanzar la tanda en el servidor: la capa de interfaz debe pasar de `_entrar` y llegar a las tres comprobaciones.

## Bloqueos / preguntas

- Sigue sin reproducirse aquí: el diagnóstico sale del log. Si aun así fallara, el siguiente sospechoso es la navegación por el `Host: 127.0.0.1:<puerto>` (algún middleware de host permitido), no el TLS.
- Un fallo inesperado en `ui.corre` se lleva por delante el informe entero: la excepción sube hasta `main` y no se escribe ningún `.md`. Anotado el 15/12 y todavía sin arreglar; merece su propio PR (envolver la capa 8 en `try/except` y devolver una fila grave).
