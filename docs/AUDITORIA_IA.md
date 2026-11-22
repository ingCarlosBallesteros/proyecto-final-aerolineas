# Bitácora y auditoría de IA

## Procedencia y atribución

Esta entrega continúa el ejercicio 6 de aerolíneas de la conversación con Carlos. El asistente preparó la evolución técnica, ejecutó pruebas y redactó esta documentación. **Las correcciones descritas aquí fueron realizadas por el asistente con IA; no se presentan como refactorización manual del estudiante.** La intervención personal debe registrarse en `REVISION_ESTUDIANTE.md` y quedar respaldada por diferencias de código y commits propios.

La fuente previa se conservó en el primer commit local, `6831ef5`, antes de incorporar HTTP y la vista web. Ese commit contiene únicamente el código base copiado, no bases de datos ni información de pasajeros. Los commits generados localmente por el asistente se identifican como `Codex <codex@localhost>`.

## Solicitudes reales relevantes

Estas citas son mensajes del usuario presentes en la conversación. No se inventan horas ni prompts que no estén disponibles. La fecha de preparación de esta entrega es 22 de noviembre de 2026.

| Orden | Solicitud del usuario | Respuesta técnica / decisión |
|---|---|---|
| Antecedente | «necesito que los ejercicios 3, 6 y 7 esten echos con modelo, vista y controlador , tengan una interfax grafica funcional, el 3 y 6 hechos con paytob y el 7 con java» | Base del ejercicio 6 en Python, con MVC y vista gráfica. Se preserva como antecedente, sin atribuir a esta sesión todos los cambios históricos. |
| Selección | «este es el proyecto final de cliente-servidor analiza las dos opciones de los dos proyectos que tenemos para implementar» | Lectura de las dos rúbricas. Se propuso aplicar el Proyecto Final 1 a aerolíneas y utilizar hexagonal como estilo principal. |
| Implementación | «perfecto, hagamos el proyecto final con todo lo que pida el docente aplicandolo al proyecto de las aerolineas... completo, revisa cada punto para verificar que todo este completo» | Evolución a cliente-servidor HTTP, GUI web, preservación del núcleo, auditoría de dependencias/extensibilidad, UML y matriz de requisitos. |

El registro recoge las solicitudes verificables que motivaron el trabajo, no una reconstrucción ficticia de prompts internos. Para la entrega definitiva, el estudiante puede adjuntar la exportación de su conversación y añadir los mensajes que utilice durante su revisión.

## Hallazgos y refactorizaciones asistidas

### A-01 · Extensión de cabinas incompleta

**Antes:** el catálogo admitía estrategias, pero `FlightService.create_flight` tenía un conjunto fijo de cabinas y prefijos; el controlador esperaba capacidades conocidas. Registrar una cuarta estrategia no bastaba para reservar un asiento de esa clase.

**Impacto:** incumplimiento práctico de OCP: la extensión obligaba a editar varias capas.

**Cambio:** cada `PricingStrategy` publica `seat_prefix` y `rank`; el catálogo valida unicidad. Servicio, controlador y formulario web derivan las cabinas del catálogo; el SQL ya no contiene un orden por categorías fijadas.

**Prueba:** `test_new_strategy_works_through_flights_reservations_and_persistence` agrega `BusinessPricing`, crea vuelo y reserva, comprueba asiento y recupera la reserva al reabrir SQLite. `test_pricing_implementations_respect_substitution_contract` verifica el contrato de las tarifas.

### A-02 · Controlador acoplado a infraestructura

**Antes:** `AirlineController` importaba `Application` desde `model.infraestructure.bootstrap` para su contrato.

**Impacto:** la presentación dependía de una clase concreta de la composición.

**Cambio:** `controller/ports.py` define `ApplicationPort`, `AirlineOperations` y contratos de trazas. Los dos controladores dependen de esos contratos estructurales.

**Prueba:** inspección AST de imports y pruebas del controlador; la aplicación concreta sigue funcionando sin herencia obligatoria.

### A-03 · Lecturas fragmentadas y bloqueo innecesario

**Antes:** consultas a listas y resumen podían formar instantáneas diferentes; se usaba la transacción de escritura incluso para consultar.

**Impacto:** una interfaz concurrente podía presentar totales que no correspondían a las listas y tomar bloqueos de escritura innecesarios.

**Cambio:** `UnitOfWork.read()` y `SQLiteStore._scope('BEGIN')`; `QueryService.snapshot()` obtiene datos operativos en una transacción. Las cotizaciones también utilizan lectura. Los avisos asíncronos permanecen separados y se documenta esa consistencia eventual.

**Prueba:** suite de aceptación y HTTP; restricciones atómicas al competir por un asiento. La correspondencia de lecturas dentro de un único bloque transaccional también se verificó en revisión del código.

### A-04 · Exportación local no adecuada para una API

**Antes:** la exportación escribía un archivo en una ruta proporcionada por la interfaz local.

**Impacto:** exponer directamente esa operación por HTTP permitiría a un cliente dirigir escrituras al sistema de archivos del servidor.

**Cambio:** `HTMLReservationExporter.render()` devuelve contenido; `GET /api/reservations/{id}/receipt` lo descarga con nombre fijo. La operación local `export()` se conserva solo para el adaptador Tkinter y no aparece en el registro de comandos HTTP.

**Prueba:** descarga HTTP, escape de contenido de pasajeros y rechazo de rutas fuera de la lista de archivos web autorizados.

### A-05 · Contrato de trazas incompleto detectado en revisión final

**Antes:** el controlador HTTP llamaba `events.add()`, pero `ApplicationPort.events` estaba anotado solo como `TraceReader`, que declaraba `snapshot()`.

**Impacto:** el objeto concreto funcionaba, pero el contrato de dependencia era incompleto para un sustituto o un analizador estático.

**Cambio:** `TraceLog` amplía el contrato de lectura con `add()`; `ApplicationPort` declara el contrato completo que usa la presentación.

**Verificación:** revisión de llamadas y suite completa. No se añadió una prueba que simplemente repitiera la declaración del protocolo.

### A-06 · Limpieza de pruebas cuando no se puede abrir el puerto

Durante la primera ejecución, el entorno restringido rechazó el bind local. El montaje de la prueba había iniciado antes el trabajador de notificaciones y no lo cerraba si fallaba `setUp`.

**Cambio:** las pruebas registran `addCleanup` inmediatamente después de crear la carpeta y la aplicación. El rechazo de un puerto ya no deja ese trabajador sin cierre. Se repitió la ejecución con permiso de red local y pasaron las pruebas HTTP.

### A-07 · Advertencia de compatibilidad en CI

La primera ejecución remota pasó en Python 3.10 y 3.13, pero GitHub informó que `actions/checkout@v4` y `actions/setup-python@v5` apuntaban a un runtime Node obsoleto. Se contrastó con la documentación oficial de [checkout](https://github.com/actions/checkout/blob/main/CHANGELOG.md) y [setup-python](https://github.com/actions/setup-python/blob/main/README.md) y se actualizaron ambas acciones a v7. Esto modifica la herramienta de verificación, no las dependencias de ejecución de Aero.

## Comprobaciones realizadas

- Línea base: 47 pruebas aprobadas antes de la evolución.
- Versión cliente-servidor: 56 pruebas aprobadas, incluidas HTTP real, concurrencia y extensión de cabinas.
- Interfaz verificada en navegador: vuelo → reserva → pago registrado → confirmación → check-in → abordaje → comprobante → avisos y trazas.
- GitHub: repositorio privado publicado conservando los commits; primera matriz de CI remota aprobada en las dos versiones de Python configuradas.
- No se enviaron correos reales. Los tests de SMTP usan dobles controlados.
- Los hallazgos pendientes de escala, autenticación y entrega durable de eventos se explican en `ARQUITECTURA.md`, sin presentarlos como funcionalidades implementadas.

## Evidencia reproducible

```sh
git log --oneline
git diff 6831ef5..HEAD -- model/usecase/flights.py controller/airline_controller.py
git diff 6831ef5..HEAD -- model/ports.py model/usecase/queries.py
python3 -B -m unittest discover -s tests -v
```

La copia ZIP incluye un bundle del historial local para recuperar los commits si se necesita. La aceptación final de estas decisiones y una intervención manual verificable corresponden al estudiante.

## Despliegue solicitado en flycol.online

El usuario solicitó publicar el proyecto funcional en su VPS Hostinger. Se añadió `--public-origin`: la validación anterior reconstruía un origen HTTP con Host y rechazaba los POST de un navegador conectado por HTTPS a Nginx. La configuración canónica explícita permite ese origen y conserva el rechazo de orígenes externos, sin confiar en cabeceras X-Forwarded enviadas por clientes. Dos pruebas nuevas cubren aceptación, rechazo y configuración inválida. Total: 58 pruebas aprobadas localmente y en Ubuntu/Python 3.12 del VPS.

Se incorporaron configuraciones reproducibles en `deploy/`: Nginx con TLS y autenticación de operador, servicio systemd sin root, respaldos SQLite consistentes y renovación TLS. Los datos permanecen fuera del directorio de código. El dominio, las credenciales de operador y la base publicada no se incluyen en el código; solo se documentan las rutas de operación. La contraseña se entrega en un archivo privado separado del repositorio.
