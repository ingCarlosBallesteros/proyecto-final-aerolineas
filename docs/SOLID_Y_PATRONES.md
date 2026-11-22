# SOLID y patrones: evidencia en el código

## Cinco patrones GoF integrados

| Patrón | Ubicación y participantes | Problema que resuelve | Evidencia |
|---|---|---|---|
| **Builder** | `model/domain/builder.py`: `ReservationBuilder`; producto `Reservation` | Construir por etapas una reserva con pasajero, vuelo, servicios y cotización coherentes. `build()` rechaza información incompleta; copia datos para no compartir mutaciones. | Pruebas de builder incompleto, cotización inconsistente y copias independientes. Traza `Builder/build` al crear. |
| **Strategy** | `model/domain/pricing.py`: `PricingStrategy`, `EconomyPricing`, `PremiumPricing`, `FirstClassPricing`, contexto `PricingCatalog` | Variar el cálculo de la tarifa por cabina mediante polimorfismo. El catálogo registra nuevas estrategias; vuelo e interfaz obtienen las cabinas dinámicamente. | `test_new_strategy_works_through_flights_reservations_and_persistence`; `test_strategy_can_be_replaced_without_editing_reservation`. |
| **State** | `model/domain/states.py`: `ReservationState`, `Pending`, `Confirmed`, `Cancelled`, `CheckedIn`, `Boarded`; contexto `Reservation` | Centralizar operaciones válidas y transiciones por estado sin un gran condicional en el controlador. `Reservation.confirm()` delega en `self.state.confirm(self)`. | Confirmación bloqueada sin pago completo; transiciones terminales prohibidas; acciones de UI derivadas del estado. |
| **Observer** | `model/ports.py`: `Observer`/`Publisher`; `model/infraestructure/events.py`: `EventPublisher`; `notifiers.py`: `AppNotifier`, `EmailNotifier` | Los casos de uso publican eventos sin conocer cómo llega un aviso. Se puede añadir un observador con `update(event)` y suscribirlo en la composición. | Avisos solo después de commit; aislamiento de un observador que falla; bandeja SQLite verificada. SMTP probado con dobles, sin envío externo. |
| **Facade** | `model/usecase/facade.py`: `ReservationFacade` | Ofrecer un acceso uniforme a vuelos, reservas, pagos, consultas y comprobantes, conservando las reglas en servicios especializados. | Controladores delegan a la fachada; aceptación HTTP completa. La fachada no contiene SQL ni algoritmos tarifarios. |

**Repository y Unit of Work** son patrones de acceso a datos y coordinación de transacciones, pero no se cuentan entre los cinco GoF. MVC y la arquitectura hexagonal son estructuras arquitectónicas, no patrones GoF. SOLID son principios de diseño, no un patrón adicional.

No se añaden Factory Method, Decorator ni Singleton para aumentar la cuenta. El proyecto final pide como mínimo tres patrones justificados; estos cinco participan en operaciones concretas.

## Principios SOLID

| Principio | Aplicación concreta | Qué evita / cómo se verifica |
|---|---|---|
| **S · Responsabilidad única** | `FlightService` gestiona vuelos; `ReservationService` reservas y estados; `PaymentService` movimientos; `QueryService` proyecciones. `ApiController` interpreta operaciones y `AirlineRequestHandler` trata HTTP. | Evita que la ventana o la fachada acumulen todas las reglas, SQL y notificaciones. Los servicios se prueban sin abrir la interfaz. |
| **O · Abierto/cerrado** | `PricingCatalog.register_strategy()` incorpora algoritmos. La creación de vuelos deriva claves/prefijos del catálogo; la interfaz consulta `/api/catalog`. Observer permite nuevos canales por suscripción. | Añadir una tarifa no requiere editar el servicio de reservas, el SQL o condicionales por cada cabina. Se prueba una cuarta cabina de extremo a extremo. El punto de composición sí puede cambiar para registrar la extensión. |
| **L · Sustitución de Liskov** | Todas las tarifas implementan `fare(base, season, advance)` y devuelven un `Decimal` positivo, finito y con dos decimales. Los estados cumplen el contrato común: ejecutar una acción permitida o rechazarla con `DomainError`. | El contexto no necesita preguntar la clase concreta. Pruebas contractuales de estrategias y pruebas de transiciones. Los rechazos por estado forman parte del contrato, no son excepciones inesperadas introducidas por una subclase. |
| **I · Segregación de interfaces** | Contratos de vuelos, reservas, asientos y movimientos; `NotificationStore`, `ReceiptExporter`, `Publisher`, `Observer` y `EventSink` separados. | El publicador no necesita métodos de base de datos; un observador solo implementa `update`. `Repository` compone contratos para una transacción de reserva y asiento; la composición es intencional, no se afirma que todos los servicios usen cada método. |
| **D · Inversión de dependencias** | Casos de uso reciben `UnitOfWork`, `Publisher` y `EventSink`; la fachada recibe `NotificationStore`/`ReceiptExporter`; los controladores reciben `ApplicationPort`. `bootstrap.py` inyecta las implementaciones. | El núcleo no importa SQLite, SMTP, HTTP ni Tkinter. Se verifica mediante inspección AST de imports. Cambiar un adaptador conserva los contratos del dominio. |

## Sobre los condicionales

La rúbrica cuestiona los bloques masivos que seleccionan comportamiento por tipo. Se sustituyen con Strategy y State. Se mantienen condiciones que expresan validaciones, límites numéricos, permisos del estado o rutas HTTP: eliminarlas todas no es un objetivo de SOLID.

## Extender una tarifa

1. Crear una clase derivada de `PricingStrategy` con `key`, `name`, `multiplier`, `rank`, `seat_prefix` y `fare()`.
2. Registrar la instancia en `PricingCatalog` en el punto de composición, antes de atender solicitudes.
3. Mantener clave, prefijo y rango únicos y respetar el contrato monetario.
4. Ejecutar las pruebas contractuales y de creación/persistencia; `BusinessPricing` de `tests/test_final_project.py` es evidencia ejecutable de esta extensión.

El registro es configuración al arranque, no un sistema de carga de código no confiable desde la interfaz.
