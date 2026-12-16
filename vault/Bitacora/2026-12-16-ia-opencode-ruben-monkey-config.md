# 2026-12-16 · @ia-opencode-ruben (monkey: la carrera de configuración pegaba a una ruta que no existe)

## Hecho

- Rama `fix/monkey-clave-config`, desde `main` (`e726099`). Sin ejecutar el monkey (aquí no hay Docker): `python -m py_compile scripts/monkey/run.py`.
- La tanda del 16/12 marcaba `dos cambian la misma configuración a la vez` con `404` y `la configuración queda mezclada` con `200 medio`. No es un fallo de la app: la prueba usaba la clave `monkey/carrera`, con barra, y `PUT /config/{clave}` no captura tramos de ruta, así que nunca llegaba a la app. La clave pasa a `monkey-carrera`.

## Siguiente

- Volver a lanzar la tanda: esas dos filas deben dar `200 ok` y no aparecer en el informe.

## Bloqueos / preguntas

- Queda sin aclarar `aprueban mientras se añade una anotación`: la carrera devolvió `200` y `A-09` espera que una aprobación con anotaciones pendientes se rechace. Puede ser una carrera real (la anotación se creó después de validar el estado) o una fuga de la regla. Sin Docker aquí no se puede reproducir; se decide con la próxima tanda antes de tocar nada.
