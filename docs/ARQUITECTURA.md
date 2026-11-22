# Arquitectura y decisiones

## Alcance elegido

Se implementa el **Proyecto Final 1: Estilos Arquitectónicos, Patrones de Diseño y SOLID**, aplicado a reservas de aerolíneas. La rúbrica no impone microservicios, un motor específico de base de datos, autenticación por roles ni sockets TCP/UDP manuales para esta opción. Las exigencias de telemetría y servidores TCP/UDP pertenecen al Proyecto Final 2.

## ADR-01 · Arquitectura hexagonal como estilo principal

El problema central es mantener las reglas de reserva independientes de la interfaz, el transporte y la persistencia. El dominio contiene las tarifas, la construcción de reservas, los estados y sus invariantes. Los casos de uso coordinan el trabajo a través de puertos; los adaptadores externos implementan esos puertos.

| Área | Responsabilidad | Dependencias permitidas |
|---|---|---|
| `model/domain` | Entidades y reglas de reserva | Biblioteca estándar y otros elementos del dominio |
| `model/usecase` | Coordinar transacciones, reglas y eventos | Dominio y `model/ports.py` |
| `model/ports.py` | Contratos de salida | Tipos del dominio y `typing` |
| `controller` | Interpretar acciones y devolver proyecciones | Contratos de presentación y validaciones del dominio |
| `server` | HTTP, JSON, códigos de respuesta y archivos web | Controlador y validaciones para traducir errores |
| `model/infraestructure` | SQLite, cola Observer, SMTP y HTML | Puertos, dominio y bibliotecas técnicas |
| `bootstrap.py` | Construir e inyectar objetos concretos | Todos los componentes necesarios para componer la aplicación |

`ApplicationPort` y `AirlineOperations` son contratos estructurales de entrada. `ReservationFacade` satisface `AirlineOperations` sin heredar explícitamente de él. Los puertos de salida incluyen `UnitOfWork`, los repositorios, `Publisher`, `Observer`, `EventSink`, `NotificationStore` y `ReceiptExporter`.

La composición puede conocer adaptadores concretos: esa es precisamente su responsabilidad. En cambio, `ReservationService` no importa `SQLiteStore`, `smtplib`, HTTP o Tkinter. La prueba `test_hexagonal_dependencies_are_enforced` examina los imports de las capas internas; es una comprobación de límites definidos, no una demostración automática de todas las propiedades arquitectónicas.

## ADR-02 · MVC en la presentación y cliente-servidor en ejecución

MVC organiza la interacción del usuario; complementa el estilo hexagonal del sistema:

- **Modelo:** entidades, casos de uso y contratos dentro de `model`.
- **Vista:** `index.html`, `styles.css` y las funciones puras de `views.js`.
- **Control de presentación:** `app.js` interpreta clics/formularios; `api.js` encapsula `fetch`; `ApiController` traduce operaciones en el servidor.

El navegador y el servidor son procesos distintos que intercambian mensajes HTTP/JSON. La interfaz nunca abre SQLite ni decide si una operación es válida. Presenta las acciones que el servidor devuelve; el servidor verifica las reglas aunque un cliente intente enviar una acción oculta.

El adaptador Tkinter heredado utiliza `AirlineController` sobre los mismos casos de uso. Permite conservar el ejercicio original y demuestra que el núcleo puede atender otra interfaz. No es la ruta de ejecución de la demostración web.

## Flujo de una reserva

1. La vista recoge pasajero, vuelo, cabina, asiento y extras.
2. `app.js` usa `api.js` para enviar `POST /api/commands/create_reservation`.
3. `AirlineRequestHandler` comprueba tamaño, formato y cabeceras. `ApiController` selecciona una operación de su registro explícito.
4. `ReservationFacade` delega a `ReservationService`.
5. El servicio abre una unidad de trabajo. `PricingCatalog` ejecuta la estrategia; `ReservationBuilder` valida y construye el objeto en estado `Pending`.
6. El repositorio guarda la reserva y reclama el asiento en **la misma transacción**. Un conflicto provoca rollback completo.
7. Después del commit se publica `ReservationEvent`. `EventPublisher` entrega el evento a sus observadores; `AppNotifier` guarda el aviso.
8. El servidor devuelve una proyección JSON; la interfaz muestra la reserva. La consulta periódica actualiza avisos y trazas.

![Componentes y flujo](diagramas/arquitectura.svg)

## ADR-03 · SQLite y unidad de trabajo

SQLite mantiene la instalación sencilla y da transacciones reales. `BEGIN IMMEDIATE` serializa las escrituras antes de leer/modificar el estado; un `RLock` protege la conexión compartida del proceso. Las claves únicas protegen el asiento, el pasajero activo por vuelo y la referencia contable, incluso entre aplicaciones conectadas a la misma base. Las lecturas usan `BEGIN` y una instantánea conjunta evita mezclar listas y totales operativos de momentos diferentes.

Las notificaciones y las trazas se consultan por separado: **no se promete una instantánea atómica entre la operación, sus avisos asíncronos y el registro técnico**. El estado operativo es consistente; el aviso puede aparecer en la siguiente actualización.

El archivo contiene vuelos, asientos, reservas, ocupaciones, movimientos y avisos. La reserva almacena un documento JSON con su cotización e historial, acompañado por índices y tablas relacionales para las restricciones. El historial de la reserva es persistente; `EventStore` es una traza técnica en memoria, limitada a 3000 entradas. Esta solución **no implementa Event Sourcing**.

Migrar a otro motor requiere un adaptador que respete `UnitOfWork` y los contratos de repositorio, mantenga las restricciones y pase las pruebas de atomicidad. No basta con cambiar la cadena de conexión.

## ADR-04 · Concurrencia y notificaciones

HTTP se atiende con hilos, con máximo 32 conexiones en atención y timeout de 8 segundos. Al alcanzar el límite se cierra la conexión entrante; no se promete una cola de reintentos ni un HTTP 503. Este modelo es suficiente para una demostración académica con pocos operadores. Las escrituras a SQLite se serializan: no se promete escalabilidad de miles de clientes.

Observer usa una cola en memoria y un trabajador independiente. Un fallo de un observador no impide entregar a los demás y queda registrado. El apagado espera a las solicitudes en curso, drena los avisos y cierra la base. Un cierre abrupto entre el commit y la entrega puede perder una notificación; la evolución para garantías durables sería un **outbox transaccional** con reintentos e idempotencia.

El navegador consulta cada cuatro segundos cuando no hay un formulario abierto, una edición activa o la pestaña oculta. Son actualizaciones periódicas; no se presentan como WebSockets ni entrega instantánea garantizada.

## ADR-05 · Alternativas y alcance operativo

- Un monolito de interfaz y SQL mezclados facilitaría el inicio, pero dificultaría sustituir interfaces y probar reglas.
- Microservicios añadirían despliegue, red y coordinación de transacciones sin una necesidad del alcance. Se elige un servidor modular.
- Singleton no es necesario: la composición crea e inyecta una aplicación por servidor, sin estado global escondido. No se cuenta como patrón implementado.
- HTTP de biblioteca estándar evita dependencias para la entrega académica. En el VPS se mantiene en loopback, detrás de Nginx, que termina TLS, autentica al operador y limita solicitudes.
- La aplicación inicia en `127.0.0.1`. El despliegue Flycol incorpora autenticación de operador en Nginx, HTTPS, servicio systemd y respaldos SQLite; todos los operadores autorizados comparten las mismas funciones. No implementa cuentas de pasajeros ni autorización por roles. Véase `DESPLIEGUE.md`.

El alcance incluye registro académico de pagos y estados; no incluye procesamiento bancario, inventario de una aerolínea comercial ni emisión de tiquetes oficiales.
