# 2026-11-30 · @ia-claude-alex

## Hecho
- Visor de revisión: la imagen de la página se cachea cifrada (`<id>/pagina_N.png`) al pasar por la cola y en la primera petición; antes se descifraba y re-renderizaba el PDF entero en cada vista y tardaba o no cargaba con el OCR en marcha. Además se muestra ya mientras la página está en cola.
- Editor: la opción «Tipus de lletra / Tipo de letra» queda como rótulo, no seleccionable.
- Corrección de dudas: se conserva el espacio o salto de línea pegado al tramo corregido (antes se juntaban las palabras).
- Carpeta personal en SharePoint: botón «Añadir carpeta personal» en la safata → `POST /api/v1/sharepoint/carpeta` crea `<SHAREPOINT_CARPETA>/<nombre>` con `en_cola`, `documentos_transcritos` y `finalizados`. El sondeo sube PDF/JPG/PNG, los mueve a `en_cola` y, al acabar el OCR, deja el `_trans.pdf` en `documentos_transcritos` y el original en `finalizados`. Tests con Graph falso.

## Siguiente
- Probar contra un SharePoint real (Entra ID) y en navegador con el stack levantado.

## Bloqueos / preguntas
- El nombre de la carpeta debe coincidir con el del usuario para que los documentos sean suyos; si no, quedan a nombre del admin (comportamiento ya existente).

## Hecho (2)
- Carpeta personal sin SharePoint: `CARPETA_ENTRADA` (clase `Local` en `sharepoint.py`, misma interfaz que Graph). SharePoint configurado tiene prioridad.
- Compose: `./entrada` (o `CARPETA_ENTRADA_HOST`) montada en `/data/entrada` en los dos compose; `arrancar_docker.sh` la crea escribible (uid 10001); `arrancar_demo.bat` usa `<repo>\entrada`. `entrada/` en `.gitignore`.

## Hecho (3)
- Safata: si ya tienes carpeta personal (misma regla de nombre que la propiedad), el botón pasa a «Abrir carpeta personal» y muestra nuevos/en_cola/documentos_transcritos/finalizados, ruta copiable y enlace a SharePoint si lo hay (`GET /api/v1/sharepoint/carpeta`).
- Arreglado: crear carpeta daba error aunque la creaba (`.json()` sobre `sendJ`).
- `/` y `/static/` con `Cache-Control: no-cache` para no quedarse con el app.js viejo.
- Fix: crear carpeta daba 500 en el servidor (bind mount de root, app uid 10001). Ahora volumen `icat_entrada` con dueño icat y error claro `CARPETA_SIN_PERMISO`.
- Carpeta personal ahora en el equipo del usuario (File System Access API, Chrome/Edge): se elige dónde crearla; mientras la app está abierta sube lo nuevo, guarda `_trans.pdf` en documentos_transcritos y mueve el original a finalizados (no admitidos a rechazados). Lógica probada con handles simulados en Node.
