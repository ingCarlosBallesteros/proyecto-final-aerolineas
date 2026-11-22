# Guía de sustentación y demostración

## Explicación de 8 a 10 minutos

**1. Problema y alcance · 1 minuto.** Aero administra vuelos y el ciclo de una reserva. El Proyecto Final 1 pide justificar un estilo arquitectónico, aplicar SOLID e integrar al menos tres patrones GoF. La entrega incluye un cliente web, un servidor Python y SQLite. No representa una conexión con inventarios comerciales ni realiza transferencias de dinero.

**2. Arquitectura principal · 2 minutos.** Mostrar el diagrama de componentes. Explicar que el dominio y los casos de uso se encuentran en el centro; HTTP, Tkinter, SQLite y notificaciones son adaptadores. Las dependencias del núcleo apuntan a contratos. `bootstrap.py` conecta implementaciones. MVC organiza la presentación, mientras que hexagonal define los límites del sistema completo.

**3. Patrones integrados · 2 minutos.** Seguir una reserva: Strategy calcula la tarifa, Builder construye un objeto válido, State determina las siguientes acciones, Observer entrega avisos después del commit y Facade simplifica la entrada a servicios especializados. Señalar sus archivos reales y diferenciar Repository/Unit of Work de los patrones GoF.

**4. SOLID y auditoría · 2 minutos.** Explicar la separación de servicios, la extensión de una cuarta cabina y el contrato común de tarifas. Mostrar que el controlador ya no importa la infraestructura concreta. Comparar el commit base con la refactorización. Explicar personalmente qué cambios se revisaron y cuáles se realizaron manualmente, usando el registro completado por el estudiante; no atribuirse el trabajo generado por IA.

**5. Integridad y pruebas · 1 minuto.** Explicar que guardar reserva y ocupar asiento son una transacción. Dos clientes pueden ver el mismo asiento libre, pero solo una escritura puede ganarlo. Mostrar prueba concurrente, rollback, protección de referencias duplicadas y estados inválidos.

**6. Límites y evolución · 1 minuto.** El prototipo es local, sin roles ni HTTPS público. La cola de avisos no es durable; una evolución usaría outbox e idempotencia. SQLite y una sola conexión son adecuados para esta escala, sin prometer concurrencia masiva. La traza en memoria no es Event Sourcing.

## Demostración breve

1. Iniciar el servidor y abrir dos pestañas en la misma dirección.
2. Crear un vuelo futuro y una reserva con un asiento.
3. Mostrar cotización, detalle y saldo; registrar un comprobante ficticio de demostración claramente identificado.
4. Confirmar, realizar check-in y registrar abordaje; observar cómo desaparecen acciones no permitidas.
5. Abrir Actividad y señalar Builder, Strategy, State, Repository, HTTP y Observer.
6. Descargar el comprobante.
7. Para cancelaciones o cambios, crear otra reserva pendiente: la ya abordada no debe poder cancelarse.
8. Mostrar `python3 -B -m unittest discover -s tests -v` y los diagramas de clases.

Usar datos de prueba propios y explicar que registrar un pago guarda un comprobante; no se está cobrando al pasajero.

## Preguntas que debes poder responder

| Pregunta | Idea central para la respuesta |
|---|---|
| ¿Por qué hexagonal? | Mantiene reglas de reservas independientes de transporte, interfaz y almacenamiento mediante puertos. |
| ¿Por qué no basta con decir MVC? | MVC organiza la interacción de presentación; no describe por sí solo la inversión de dependencias de persistencia y notificaciones. |
| ¿Qué cambia al añadir una cabina? | Nueva estrategia y registro en composición; se reutilizan servicios, formulario dinámico y persistencia. |
| ¿Dónde está LSP? | Todas las tarifas respetan el mismo contrato monetario; el catálogo puede sustituirlas sin cambiar al cliente. |
| ¿Por qué no eliminar cada `if`? | Las validaciones y decisiones de protocolo son legítimas; se evita la selección masiva de comportamiento por tipo. |
| ¿Por qué notificar después del commit? | Evita anunciar una reserva que luego se revierte por un conflicto. |
| ¿Observer garantiza entrega ante un apagón? | No con esta cola en memoria; para eso se necesita persistir el evento transaccionalmente y reintentar. |
| ¿Qué evita la doble venta del asiento? | Transacción de escritura, restricción única por vuelo/asiento y rollback. El color del botón no garantiza integridad. |
| ¿Una fachada con muchos métodos viola SRP? | Su responsabilidad es ofrecer una entrada coherente; las reglas se mantienen en servicios. Se podría dividir su contrato por capacidades si el sistema crece. |
| ¿Por qué no Singleton? | La composición administra una instancia e inyecta dependencias; el alcance no necesita acceso global oculto. |
| ¿Qué pruebas demuestran arquitectura? | La prueba AST detecta imports prohibidos y las pruebas de extensión ejercitan el contrato; la justificación también requiere revisión humana. |
| ¿Qué hiciste tú frente a la IA? | Mostrar únicamente intervenciones reales, decisiones, cambios manuales y commits registrados por el estudiante. |

## Antes de entregar

Revisar el acceso al repositorio, completar el registro manual, comprobar que los diagramas siguen coincidiendo con el código modificado por el estudiante y confirmar con el docente la discrepancia 100/110 de la rúbrica.
