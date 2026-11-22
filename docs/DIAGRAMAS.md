# Diagramas de la implementación

Los SVG son ampliables y se abren en cualquier navegador. Las fuentes DOT son editables. El UML se divide por responsabilidad para mantener legibilidad: muestra clases y miembros relevantes, no cada método auxiliar ni cada campo de implementación.

## Componentes y dependencias

![Arquitectura](diagramas/arquitectura.svg)

Las flechas «implementa» apuntan desde adaptadores a puertos. El flujo de una llamada puede ir hacia el almacenamiento, pero la dependencia de código del caso de uso permanece en el contrato. `main.py` y `bootstrap.py` componen estos objetos.

## Clases del dominio

![UML de dominio](diagramas/dominio.svg)

Incluye Builder, Strategy y State. El vínculo reserva–vuelo se guarda por `flight_id`, no como referencia directa a un objeto en memoria. `ReservationEvent` contiene un identificador de reserva y es inmutable. El contexto mantiene una instancia de su estado actual.

## Clases de aplicación, puertos y adaptadores

![UML de aplicación](diagramas/aplicacion.svg)

Incluye Facade, Observer, controladores, composición, persistencia y exportación. Los `Protocol` se satisfacen estructuralmente: una línea de realización no implica una herencia Python explícita. `Repository` compone los cuatro contratos indicados en su caja. `TraceLog` amplía `TraceReader`; `EventStore` satisface además `EventSink`.

Para evitar saturación se muestran dependencias representativas: también `FlightService` y `PaymentService` usan `EventSink`; los servicios de vuelos/reservas usan `PricingCatalog`; `ReservationService` construye mediante `ReservationBuilder`; `EventPublisher` utiliza el registro de trazas. Estas relaciones se observan en sus constructores y en el diagrama de componentes.

**Leyenda UML:** triángulo vacío + línea continua = herencia; triángulo vacío + línea discontinua = realización de contrato; rombo vacío = agregación de colaboradores; rombo lleno = composición del estado; flecha discontinua simple = dependencia; flecha simple = asociación/uso. La multiplicidad se anota donde resulta relevante.

## Estados

![Estados](diagramas/estados.svg)

## Secuencia de creación de reserva

```mermaid
sequenceDiagram
    actor Operador
    participant Web as Cliente web
    participant HTTP as HTTP / ApiController
    participant Facade as ReservationFacade
    participant Service as ReservationService
    participant Domain as PricingCatalog / ReservationBuilder
    participant Store as SQLiteStore
    participant Publisher as EventPublisher
    participant Observer as AppNotifier
    Operador->>Web: Crear reserva
    Web->>HTTP: POST /api/commands/create_reservation
    HTTP->>Facade: create_reservation(...)
    Facade->>Service: create_reservation(...)
    Service->>Store: transaction() / BEGIN IMMEDIATE
    Service->>Store: get_flight(id)
    Service->>Domain: quote(...) y build(now)
    Domain-->>Service: Reservation(Pending)
    Service->>Store: save_reservation + allocate
    alt Asiento libre y datos válidos
        Store-->>Service: COMMIT
        Service->>Publisher: publish(ReservationEvent)
        Publisher-->>Service: Encolado
        Service-->>Facade: Proyección de reserva
        Facade-->>HTTP: Resultado
        HTTP-->>Web: 200 JSON
        Publisher->>Observer: update(event), asíncrono
        Observer->>Store: add_notification(event, recipient)
        Web->>HTTP: GET /api/state, actualización periódica
        HTTP-->>Web: Estado y avisos disponibles
    else Conflicto de asiento o validación
        Store-->>Service: ROLLBACK / DomainError
        Service-->>HTTP: Error propagado por fachada
        HTTP-->>Web: 422 JSON, sin aviso de éxito
    end
```

La entrega del aviso puede ocurrir antes o después de la respuesta HTTP. El diagrama presenta una intercalación posible; la garantía es publicación posterior al commit, no un orden global entre hilos.

## Regenerar

Los SVG ya vienen generados. Para editarlos se puede usar Graphviz sobre los `.dot` o la utilidad opcional `scripts/render_diagrams.mjs` con `@viz-js/viz`. Node y Graphviz **no se necesitan para ejecutar la aplicación**.
