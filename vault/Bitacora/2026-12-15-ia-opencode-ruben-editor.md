# 2026-12-15 · @ia-opencode-ruben (editor y tiempos)

## Hecho

- Rama `feat/editor-zoom-tiempos`, desde `main` (`6500cc4`). Sin ejecutar la app (aquí no hay servidor ni Docker): solo `node --check` de `app.js` e `i18n.js`.
- **Zoom del editor**: la hoja del editor gana el mismo juego que el original — `−`, el porcentaje (que vuelve al 100 %) y `+` — en la cabecera de la columna de texto, entre el contraste y la hora. Escala la hoja y el texto con `zoom` de CSS (50–300 % en pasos de 25), así que el contenido sigue siendo el mismo DOM: los offsets, los avisos, las tablas y el arrastre de imágenes no cambian. Por encima del 100 % la hoja se sale y se desplaza dentro de `.hoja-wrap`; el zoom del PDF original no se toca.
- **Doble lectura sin tercera vía**: el aviso de una discrepancia solo ofrecía «Usar la lectura 2» y «Mantener la lectura 1». Cuando la buena no es ninguna de las dos, ahora hay «Editar a mano»: deja la lectura 1 en el hueco, la selecciona y el revisor escribe encima (mismo camino que ya tenía el aviso de DNI/IBAN).
- **ETA que descuenta la página en curso**: `marcaPaginas` apunta cuándo cambió el número de páginas hechas y `etaSeg` resta los segundos transcurridos desde entonces. Antes la ETA se quedaba clavada entre página y página y daba un salto al terminar cada una.
- **Tiempos en el progreso del documento**: la pantalla del documento en transcripción muestra «Páginas 3/10 · 30 % · En proceso 1:23 · Restante ~4:10» sobre la rejilla de páginas, con reloj propio cada segundo (el sondeo va a 2 s). `pollDoc` guarda `elapsed`, `elapsedAt`, `avg_page` y `last_page`, que antes solo rellenaba la lista de la cola.
- Textos nuevos en catalán y castellano (`zoom_ed_out`, `zoom_ed_in`, `zoom_ed_fit`) y tres reglas CSS para los botones del zoom dentro de `.tool`.
- **Segunda vuelta** (la cabecera se salía de la pantalla): `.tool` pasa a `flex-wrap:wrap`, así que el zoom baja a una segunda línea cuando no cabe en vez de empujar los botones fuera; y se quita el texto «Contrast 255 · Ctrl+→ següent avís» de esa cabecera, con su clave `seg` en los dos idiomas (el atajo `Ctrl+→` sigue funcionando, solo no se anuncia ahí).

## Siguiente

- Probar en el navegador: zoom al 200–300 % con una tabla y una imagen (arrastre y clic en los avisos con la hoja escalada), «Editar a mano» sobre una discrepancia real, y la ETA en un documento largo mientras pasan los segundos.

## Bloqueos / preguntas

- El zoom usa la propiedad CSS `zoom`, que Firefox acepta desde la 126 (mayo de 2024). En navegadores más viejos el botón no haría nada; no se ha añadido una alternativa con `transform: scale()` porque complica el desplazamiento y el arrastre.
- La ETA resta los segundos de la página en curso del total estimado: si una página tarda mucho más que la media, se queda en «0 s» hasta que termina. Es una estimación, no una promesa; preferible a que el número no se mueva.
- No se ha medido en un documento de muchas páginas: `avg_page` solo existe cuando hay al menos una página terminada, y con una sola página la estimación es la de esa página.
