# Investigación del SSO del ICAT

- **Estado**: investigado; informe completo. **No es una decisión**: la toma el ICAT
- **Actualización (22/12/2026, @Rubén)**: no habrá registro OIDC porque el proyecto es una POC. La opción ideal sería la 1 (SSO) y el diseño queda preparado para soportarla, pero se desarrolla con la opción 3 actual (cuentas locales) salvo que el ICAT decida lo contrario.
- **Responsable**: @Rubén
- **Fecha**: 25/11/2026. **Antigüedad**: antes de usarlo, revalidar los datos públicos (registros DNS y tenant de Microsoft cambian); el análisis de las tres salidas no caduca
- **Decisiones relacionadas**: [[0009-identidad]] (SSO como vía normal), [[0012-identidad-y-roles]] (roles y sesión propia), [[0015-identidad-en-v15]]
- **Contexto**: [[Propuesta ICAT]], [[Enfoque tecnico]] §5
- **Origen**: `local/investigacion-sso-icat.md` (esa carpeta no se versiona), con sus exportaciones a Word y PDF

## 1. Para qué sirve este informe

Este documento responde a una pregunta concreta: **cómo deben entrar los abogados y abogadas en la aplicación que estamos construyendo**, y qué implica cada camino posible.

No es una decisión cerrada ni una propuesta comercial. Es el estado de la cuestión: qué sabemos, qué no sabemos, qué tendría que hacer cada parte y qué cuesta cada salida.

El informe se apoya en tres fuentes distintas, y conviene no mezclarlas:

1. **La documentación del proyecto** (bóveda y carpeta `docs/`), que recoge lo decidido y lo pendiente.
2. **La observación directa de las webs públicas del ICAT**, hecha el 25 de noviembre de 2026. Es información limitada: solo se ve lo que hay antes de iniciar sesión.
3. **Datos técnicos públicos de Internet** (registros DNS y metadatos de Microsoft), que permiten afirmar que el ICAT tiene un espacio de identidad de Microsoft, aunque no quién está dentro.

Cuando algo es una inferencia y no un hecho, el texto lo dice. Esa distinción es la parte más importante del informe.

## 2. Resumen ejecutivo

Hay tres salidas posibles, y no cuestan lo mismo ni las paga la misma persona:

- **Opción 1 — Entra ID (Microsoft).** La aplicación se registra en el espacio de identidad que el ICAT ya tiene contratado con Microsoft. El ICAT solo tiene que dar de alta la aplicación y sus permisos. Es la opción más barata en trabajo y la más rápida, pero depende de un dato que hoy no tenemos: **si todos los colegiados tienen cuenta en ese espacio o solo quienes pagan el correo corporativo**.
- **Opción 2 — SSO propio del ICAT.** El ICAT expone un servicio de identidad sobre su base de usuarios de la extranet. Es gratis en licencias, pero **el trabajo lo hace el ICAT**: desarrollar y mantener ese servicio. Nuestro lado cambia poco.
- **Opción 3 — Sin SSO.** Cada usuario tiene una cuenta y una contraseña en nuestra aplicación. El ICAT no hace nada, pero nosotros asumimos el ciclo de vida completo de las cuentas (altas, invitaciones, recuperación de contraseña, bloqueos, bajas) y hay que rehacer buena parte de las reglas, el contrato de la API y, con él, la documentación del modelo de datos.

La recomendación provisional es **pedir la Opción 1**, con la Opción 3 como red de seguridad para la demo, y **no reescribir nada** hasta que el ICAT conteste a tres preguntas que se detallan en la sección 9. Mantener el diseño actual (SSO en el código, admin local para pruebas) permite que la demo no dependa de terceros.

## 3. Vocabulario, porque aquí cada palabra pesa

Antes de comparar opciones conviene fijar qué significa cada término. Muchos malentendidos vienen de usar «SSO», «cuenta» y «contraseña» como si fueran lo mismo.

- **ICAT.** Il·lustre Col·legi de l'Advocacia de Tarragona, el colegio profesional al que pertenecen los usuarios finales de la aplicación. Es el cliente del proyecto.
- **Identidad.** El conjunto de datos que dicen quién es una persona: un identificador estable, un nombre, un correo, quizá sus grupos o roles.
- **Autenticación.** El acto de comprobar que alguien es quien dice ser. Se hace con contraseña, con un código en el móvil, con un certificado o delegando en otro sistema.
- **Autorización.** Decidir qué puede hacer una persona ya autenticada. En nuestro caso: si es transcriptor, revisor o administrador.
- **SSO (Single Sign-On, inicio de sesión único).** Un mecanismo por el cual una persona inicia sesión una vez en un proveedor de identidad y varias aplicaciones confían en esa sesión, sin volver a pedir la contraseña. **SSO no es «la misma contraseña en varios sitios»**: eso es compartir credenciales, y no es federación.
- **Proveedor de identidad (IdP).** El sistema que autentica y emite la prueba de identidad. Puede ser Microsoft, Google, un servicio del propio colegio o uno que construyamos nosotros.
- **OIDC (OpenID Connect).** Un estándar abierto, construido sobre OAuth 2.0, que define cómo una aplicación pide a un proveedor de identidad que autentique a un usuario y cómo recibe el resultado. Es lo que la documentación del proyecto da por elegido.
- **Registro de aplicación (app registration).** El trámite por el que el dueño del proveedor de identidad da de alta a una aplicación externa y le entrega un identificador de cliente (`client_id`), un secreto (`client_secret`) y una dirección de retorno autorizada (`redirect_uri`). Sin este trámite, la aplicación no puede hablar con el proveedor.
- **Tenant (inquilino).** En el mundo Microsoft, el espacio aislado de una organización dentro de Microsoft 365. Tiene un identificador propio y contiene sus usuarios, sus grupos y sus aplicaciones. El ICAT tiene uno, aunque no sabemos cuántos usuarios incluye.
- **Entra ID.** El nombre actual del servicio de identidad en la nube de Microsoft, antes llamado Azure Active Directory. Es el «portero» que valida usuarios y contraseñas cuando alguien inicia sesión con una cuenta de Microsoft 365.
- **Token.** La prueba que emite el proveedor tras autenticar. En OIDC llega un **ID token** firmado que contiene datos del usuario llamados **claims**, entre ellos `sub`.
- **`sub` (subject).** El identificador estable del usuario dentro del proveedor. No cambia aunque la persona cambie de nombre o de correo. Es el dato que nuestra base de datos debe guardar en `usuarios.sso_subject`.
- **PKCE.** Una protección adicional del flujo OIDC para aplicaciones web y móviles que evita que un tercero intercepte el código de autorización. No es obligatoria, pero es la práctica recomendada.
- **Extranet.** El área privada de colegiados del ICAT, accesible en `extranet.icatarragona.com`. Hoy pide usuario y contraseña propios.
- **UNITRAM.** La plataforma de trámites y citas previas del ICAT. También tiene su propio inicio de sesión.
- **EPJ.** La Escola de Pràctica Jurídica, la plataforma de formación del colegio. Su login indica que se usan «las mismas credenciales que el Àrea Privada Col·legial», pero eso es compartir contraseña, no SSO.

## 4. Situación actual: lo que se puede comprobar y lo que no

### 4.1. Qué se ha comprobado

El 25 de noviembre de 2026 se revisaron las páginas públicas de acceso y los datos técnicos del dominio del colegio. El resultado, en corto:

- La **extranet de colegiados** presenta un formulario de **usuario y contraseña** que envía los datos a `/procesos/login.php`. Está construida en **PHP** y gestiona sus propias cuentas. No muestra ningún botón de «entrar con Microsoft» ni ningún otro proveedor externo.
- **UNITRAM** y la **Escola de Pràctica Jurídica (EPJ)** están construidas con **ASP.NET**, una tecnología de Microsoft para aplicaciones web. También tienen formularios de usuario y contraseña propios. En el login de EPJ, el bloque reservado a proveedores externos está desactivado y el propio sistema declara: «No existen servicios de autenticación externos configurados».
- El **correo corporativo** del colegio funciona sobre **Microsoft 365**. Los registros públicos del dominio apuntan a los servidores de correo de Microsoft y el dominio figura verificado dentro de un espacio de identidad de Microsoft (un *tenant*). Su identificador no se reproduce aquí: queda **privado**, en la copia local del informe.
- Ese correo **es un servicio de pago y opcional**: la propia web explica que la cuenta `@icatarragona.com` cuesta 85 € más IVA al año y que, si no se tiene, se puede solicitar. Es decir, **no consta que todos los colegiados la tengan**.

### 4.2. Qué no se puede comprobar desde fuera

- **Cuántos colegiados tienen cuenta en el tenant de Microsoft.** Es el dato decisivo para la Opción 1 y solo lo sabe el ICAT.
- **Si la extranet guarda las cuentas en una base propia o sincronizada** con algún sistema del colegio. Se ve el formulario, no la trastienda.
- **Si existe algún servicio de identidad interno** que no esté publicado y que pudiera exponerse como OIDC.
- **Qué ocurre después del login**: si hay doble factor, políticas de bloqueo, caducidad de contraseñas, etc.

### 4.3. La consecuencia práctica

Hoy **no hay un SSO en uso** en las webs públicas del ICAT. Hay cuentas locales, aplicaciones distintas y, en paralelo, un espacio de identidad de Microsoft que se usa para el correo. «SSO Office 365» en la documentación del proyecto es un **requisito y una posibilidad**, no una realidad ya montada.

## 5. Lo que dice la documentación del proyecto

Para que este informe no invente antecedentes, esto es lo que ya está escrito y aceptado:

- La decisión **0009** (aceptada el 20 de noviembre de 2026) elige **SSO como vía normal de entrada** y un **administrador local solo para desarrollo y pruebas**, no desplegado en producción. Si el proveedor de identidad falla o no llega a tiempo, la alternativa son cuentas locales.
- La decisión **0012** define tres roles (transcriptor, revisor y administrador), varios roles por usuario y una tabla intermedia de asignación. Además, la sesión es **propia de la aplicación**, con límite de dispositivos, no delegada por completo al proveedor.
- La decisión **0015** lleva la identidad al final de la migración `V15`, sin crear migraciones nuevas: la tabla de usuarios gana el estado explícito, el identificador del proveedor (`sso_subject`) y una contraseña opcional para el administrador de desarrollo; aparece la tabla de sesiones.
- El contrato de la API ya incluye `GET /auth/sso/login` y `GET /auth/sso/callback` como propuesta, y deja las rutas de contraseña como camino exclusivo del entorno de desarrollo.
- El documento `docs/pendientes.md` lo resume así: falta que el ICAT **registre la aplicación OIDC** (dirección de retorno, secreto y grupos), con una estimación de una o dos semanas de terceros.

Es decir: el proyecto ya está diseñado para **ser cliente** de un proveedor de identidad, no para construir uno. Esa es la lectura correcta de «registro OIDC». La pregunta abierta es **cuál es el proveedor**.

## 6. Las tres salidas posibles

### 6.1. Opción 1: SSO con Entra ID (Microsoft 365 del ICAT)

**Qué es.** La aplicación se da de alta como aplicación externa dentro del tenant de Microsoft del colegio. Cuando un abogado pulsa «entrar», la aplicación lo redirige a la pantalla de Microsoft, este comprueba su identidad y devuelve a nuestra aplicación una prueba firmada con un identificador estable. Nosotros creamos entonces la sesión interna.

**Qué tendría que hacer el ICAT.** Únicamente el trámite de alta: entregar el identificador de cliente, generar un secreto, autorizar la dirección de retorno y conceder permiso para leer el identificador y, si se acuerda, los grupos del usuario. **No tiene que tocar la extranet, UNITRAM ni EPJ**: sus webs siguen como están. Nuestra aplicación sería un cliente más del mismo directorio.

**Qué tendríamos que hacer nosotros.** El flujo estándar: redirección con `state` y `nonce`, código de autorización con PKCE, validación de la firma y vigencia del token, lectura del `sub` y de los grupos, búsqueda o alta del usuario en `usuarios`, y apertura de nuestra propia sesión. Es trabajo acotado y bien conocido; la documentación ya lo contempla.

**Ventajas.**

- Es la opción con menos desarrollo propio y menos mantenimiento: Microsoft ya resuelve contraseñas, doble factor, bloqueos y recuperación.
- No requiere cambios en la base de datos: las columnas y tablas necesarias ya existen.
- El ICAT no tiene que construir nada; solo autorizar.
- Los usuarios no tienen una contraseña más que recordar, si ya usan su cuenta de Microsoft a diario.

**Inconvenientes y dudas.**

- **Cobertura.** El correo de Microsoft es opcional y de pago. Si el tenant solo contiene a quienes lo contratan, habría colegiados que no podrían entrar. Este es el punto que puede tumbar la opción o limitarla a un piloto.
- **Dependencia externa.** Si el ICAT retira el permiso o el tenant sufre una caída, no se entra. La sesión propia mitiga el problema a corto plazo, pero no elimina la dependencia.
- **Gobierno.** Hay que acordar quién administra la aplicación dentro del tenant, quién rota el secreto y quién responde si algo falla.

**Impacto en el proyecto.** Bajo. El modelo de datos no cambia y el contrato ya está escrito. Lo que falta es el trámite y la configuración.

### 6.2. Opción 2: SSO propio del ICAT (OIDC sobre la extranet)

**Qué es.** El ICAT expone un servicio de identidad sobre su base de usuarios de la extranet, de forma que aplicaciones externas puedan autenticar contra ella mediante OIDC. Nuestra aplicación sería cliente de ese servicio.

**Qué tendría que hacer el ICAT.** Bastante más que en la Opción 1: construir y mantener un proveedor OIDC (o adaptar uno existente), definir identificadores estables, gestionar secretos, permisos, grupos y auditoría, y asumir la disponibilidad del servicio. No es un trámite: es un desarrollo con mantenimiento.

**Qué tendríamos que hacer nosotros.** Lo mismo que en la Opción 1. El cambio para nuestro lado es mínimo; el coste se traslada al ICAT.

**Ventajas.**

- **Cobertura universal**, al menos sobre los colegiados que ya tienen cuenta en la extranet, que deberían ser todos.
- Sin coste de licencias adicionales para el colegio.
- La fuente de verdad de quién es colegiado sigue siendo el ICAT.

**Inconvenientes.**

- **No está hecho y no se ve que exista.** Hoy la extranet es un formulario de usuario y contraseña.
- Plazo incierto y dependiente de un tercero. Podría no llegar para la demo.
- El ICAT asume un sistema crítico de identidad que antes no tenía que operar como proveedor.
- Si el servicio se cae, no se entra, igual que en la Opción 1, pero sin el respaldo de una infraestructura como la de Microsoft.

**Impacto en el proyecto.** Bajo en código (idéntico a la Opción 1), alto en calendario.

### 6.3. Opción 3: sin SSO (cuentas propias en nuestra aplicación)

**Qué es.** Cada usuario tiene una cuenta y una contraseña gestionadas por nuestra aplicación. Nosotros emitimos las credenciales, las enviamos, las recuperamos, las bloqueamos y las damos de baja.

**Qué tendría que hacer el ICAT.** Nada. Solo facilitar la lista de personas que deben tener acceso, si se acuerda así.

**Qué tendríamos que hacer nosotros.** Todo el ciclo de vida:

- Alta de usuarios e invitaciones.
- Envío de correo transaccional: hace falta un proveedor de correo y su configuración.
- Recuperación y cambio de contraseña.
- Política de contraseñas, bloqueo por intentos, caducidad y doble factor si se exige.
- Bajas, suspensión temporal y auditoría de cada paso.
- Soporte: cada contraseña olvidada es una incidencia.

**Ventajas.**

- No depende de nadie de fuera. La demo y el piloto pueden arrancar mañana.
- Control total del alta y de la baja.
- Cobertura universal por definición.

**Inconvenientes.**

- **Más superficie de riesgo**: contraseñas, correos de recuperación, suplantaciones y errores de configuración pasan a ser responsabilidad nuestra.
- **Más documentación y más contrato**: hay que devolver al contrato las rutas de registro, invitación y recuperación que se retiraron al adoptar SSO, reescribir las reglas de usuarios y explicar el ciclo de vida completo.
- **Impacto en el modelo y en la documentación del modelo.** La tabla de usuarios ya contempla una contraseña opcional para el administrador de desarrollo, así que el esquema no se rompe; pero el identificador del proveedor (`sso_subject`) queda sin uso y la documentación que hoy describe «SSO como única entrada» deja de ser cierta. Hay que decidir si se limpia el esquema, con el riesgo que eso tiene sobre una base declarada definitiva, o si se deja la columna como residuo documentado.
- **Coste operativo permanente**: el ICAT o nosotros tendremos que atender altas, bajas y contraseñas de forma continua.

**Impacto en el proyecto.** Alto en documentación y reglas; medio en base de datos; alto en operación.

## 7. Comparativa

| Criterio | Opción 1: Entra ID | Opción 2: OIDC del ICAT | Opción 3: sin SSO |
|---|---|---|---|
| Quién trabaja | Nosotros configuramos; el ICAT autoriza | El ICAT desarrolla y mantiene; nosotros integramos | Nosotros lo hacemos todo |
| Plazo realista | Días, si el ICAT responde | Semanas o meses, sin garantía | Días, pero con trabajo continuo después |
| Coste de licencias | El que ya paga el ICAT por Microsoft 365 | Ninguno añadido | Coste de correo transaccional y soporte |
| Cobertura de colegiados | Depende de si todos tienen cuenta de Microsoft | Amplia, si la extranet es la fuente de verdad | Total |
| Cambios en la base de datos | Ninguno | Ninguno | Ninguno obligatorio, pero deja columnas sin uso |
| Cambios en reglas y contrato | Mínimos | Mínimos | Importantes: altas, invitaciones, recuperación, bloqueos |
| Riesgo para la demo | Medio: depende del trámite | Alto: depende de un desarrollo ajeno | Nulo |
| Esfuerzo de mantenimiento | Bajo | Repartido, pero el ICAT asume un sistema crítico | Alto y permanente |
| Dependencia externa | Microsoft y el ICAT | El ICAT | Ninguna |

## 8. Recomendación

**Pedir la Opción 1 y preparar la Opción 3 como respaldo.** Los motivos:

1. **Es la que menos trabajo añade a ambas partes.** El ICAT no construye nada y nosotros ya tenemos el diseño.
2. **No toca la base de datos ni el modelo entidad-relación**, que es la parte más cara de cambiar y la que ya está cerrada.
3. **La demo no depende de ella.** La decisión 0009 ya prevé un administrador local de desarrollo. La regla práctica es: SSO en el diseño y en el código, pero ninguna demostración que se caiga si el ICAT no contesta.
4. **La Opción 2 no es descartable**, pero no debería ser la primera petición: es más trabajo para el ICAT y más tardanza para el proyecto. Si el ICAT prefiere no abrir su tenant a aplicaciones externas, la Opción 2 es la alternativa razonable.
5. **La Opción 3 debe evitarse como solución definitiva** si hay SSO posible, porque traslada al proyecto un riesgo y un coste operativo que hoy no tiene.

## 9. Las tres preguntas que hay que hacer al ICAT

No hace falta un cuestionario largo. Bastan tres respuestas para decidir:

1. **¿Todos los colegiados tienen cuenta en el espacio de identidad de Microsoft del colegio, o solo quienes contratan el correo de pago?** Si la respuesta es «solo quienes pagan», la Opción 1 no cubre a todos y hay que replantear.
2. **¿Podemos leer los grupos del directorio para asignar roles automáticamente, o los roles se gestionan en nuestra aplicación?** Cambia el trabajo de administración, no el diseño.
3. **¿Quién firma la autorización de la aplicación y con qué plazo?** Sin un responsable y una fecha, el trámite se eterniza.

Conviene añadir una cuarta, de higiene: **¿qué pasa si mañana se retira el permiso o se cambia de proveedor?** La respuesta debería ser que nuestras sesiones y nuestros datos siguen siendo nuestros, y que solo se pierde el mecanismo de entrada.

## 10. Detalle técnico común a las opciones 1 y 2

Si la salida es SSO, el trabajo es el mismo en ambos casos y ya está previsto en el diseño:

- Rutas `GET /auth/sso/login` y `GET /auth/sso/callback`.
- Redirección al proveedor con `state` y `nonce` para evitar ataques de repetición.
- Intercambio del código de autorización por un token, con PKCE.
- Validación de la firma, el emisor, la audiencia y la caducidad del token.
- Lectura del `sub` y búsqueda del usuario en `usuarios` por `sso_subject`; si no existe y la política lo permite, alta automática.
- Mapeo de roles desde grupos del directorio o desde la tabla de roles propia, según lo que responda el ICAT.
- Apertura de la sesión interna en `sesiones_usuario`, con sus límites y su cierre remoto.
- Registro en auditoría de cada alta, entrada y baja.

**Cuidado importante:** hay que guardar el `sub`, no el correo. El correo puede cambiar; el identificador estable no. La base ya tiene la columna adecuada.

## 11. Riesgos y mitigaciones

| Riesgo | Qué pasaría | Mitigación |
|---|---|---|
| El ICAT no responde al trámite | No hay SSO real para la demo | Admin local de desarrollo y demo sin dependencia externa |
| Solo una parte de los colegiados tiene cuenta de Microsoft | Unos entran por SSO y otros no | Confirmarlo antes; si no cubre, Opción 2 o cuentas locales para el resto |
| El ICAT retira el permiso | Nadie puede entrar por SSO | Sesiones propias y posibilidad de volver a cuentas locales |
| El secreto de la aplicación se filtra | Suplantación de la aplicación | Rotación de secretos, almacenamiento seguro, auditoría |
| Se usa el correo como identificador | Duplicados y cuentas rotas al cambiar de correo | Usar siempre `sub` |
| La Opción 3 se elige tarde | Se rehacen reglas, contrato y documentación con prisa | Decidir antes de la entrega, no después |

## 12. Qué no afirma este informe

- No afirma que todos los colegiados tengan cuenta de Microsoft.
- No afirma que la extranet pueda convertirse en proveedor OIDC sin trabajo del ICAT.
- No afirma que el ICAT haya decidido nada: la documentación recoge una propuesta y una decisión de nuestro lado, no una autorización suya.
- No sustituye a una reunión con el responsable técnico del colegio.

## 13. Conclusión

El proyecto no necesita construir un SSO: necesita **conectarse al que el ICAT decida ofrecer**. La opción más razonable es la de Microsoft, porque el proveedor ya existe y el trámite es pequeño, siempre que la cobertura alcance a todos los colegiados. Si no alcanza, la alternativa es que el ICAT exponga su propia identidad, con más trabajo y más plazo. Y si nada de eso llega, las cuentas locales permiten arrancar, pero a cambio de asumir un ciclo de vida de usuarios que hoy no está documentado y que obligaría a revisar reglas, contrato y modelo.

La decisión no es técnica: es de cobertura, de plazos y de quién asume el mantenimiento. Las tres preguntas de la sección 9 son el camino más corto para cerrarla.
