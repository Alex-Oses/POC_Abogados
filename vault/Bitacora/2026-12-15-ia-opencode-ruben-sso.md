# 2026-12-15 · @ia-opencode-ruben (investigación del SSO a la bóveda)

## Hecho

- El informe del SSO vivía solo en `local/investigacion-sso-icat.md`, y `local/` está en `.git/info/exclude`: no viaja con el repo, así que ni los demás agentes ni GitHub lo veían. Pasa a [[SSO del ICAT]] tal cual, con una cabecera de bóveda (estado, responsable, fecha, decisiones relacionadas, origen) y sin cambiar el texto del informe.
- **Antigüedad anotada**: la observación directa de las webs del ICAT es del 25/11/2026. Los datos públicos (registros DNS, tenant) envejecen; el análisis de las tres salidas no. La cabecera lo dice para que nadie lo tome por una foto de hoy.
- Enlazado donde se busca: [[Inicio]] (mapa de `vault/Investigacion/`) y [[0009-identidad]], que hasta ahora hablaba del tenant en abstracto y ya lleva el dominio del correo y el aviso de que ese correo es opcional y de pago.
- **El identificador del tenant se queda fuera del repo** (15/12, a petición de @Rubén): se ha quitado de la nota, de la decisión 0009 y del Tablero. Sigue en `local/investigacion-sso-icat.md`, que no se versiona. Queda apuntado en el Tablero como detalle a cambiar, junto con los dominios de ejemplo mal escritos.

## Siguiente

- La pregunta que decide la opción sigue sin respuesta del ICAT: si **todos** los colegiados tienen cuenta en el tenant o solo quienes pagan el correo.
- Los ejemplos del repo con dominio ficticio no coinciden con el real: `@icat.cat` en [[Registro de errores]] (E-12) y `@icatarragona.cat` en `docs/GUIA_SERVIDOR.md` y `scripts/crear_usuario.py`. El correo del colegio es `@icatarragona.com`. No se tocan aquí porque son ejemplos, pero quien copie uno crea una cuenta con un dominio que no existe.

## Bloqueos / preguntas

- No se ha abierto `local/investigacion-sso-icat.docx` para compararlo con el `.md`: se ha versionado el Markdown, que es el que se puede revisar por PR.
- El tenant figura en el informe como dato público (metadatos de Microsoft y DNS), no como credencial. Si el ICAT prefiere que no se escriba, se quita de la nota y se deja solo la referencia a su §4.1.
