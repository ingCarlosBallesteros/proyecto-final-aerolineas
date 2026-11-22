# Revisión punto por punto de la rúbrica

Fuente: `ProyectoFinalRubrica.pdf`, páginas 1 y 2, Proyecto Final 1, IS294, Arquitectura Cliente Servidor, docente Oscar Andrés Sierra Jaramillo. Se evalúa la opción seleccionada; las páginas 3 a 6 describen el Proyecto Final 2 y no se mezclan como obligaciones de esta entrega.

**Estados:** verificado = evidencia técnica local disponible; preparado = material listo para que el estudiante lo revise; pendiente = requiere acción personal o publicación externa. Ningún estado equivale a una nota del docente.

| Criterio y valor publicado | Requisito desglosado | Evidencia | Estado |
|---|---|---|---|
| Estilos arquitectónicos · **30** | Elegir y fundamentar un estilo principal | ADR-01 de `ARQUITECTURA.md`: hexagonal, motivación y alternativas | Preparado |
|  | Implementar límites claros y evitar acoplamiento cruzado | Dominio/casos de uso/puertos/adaptadores; prueba AST de dependencias | Verificado |
|  | Dominar el flujo de datos | Flujo numerado de reserva, diagrama de componentes y secuencia UML | Preparado; explicación personal pendiente |
| SOLID · **25** | Alta cohesión y bajo acoplamiento | Servicios separados y contratos de entrada/salida | Verificado mediante estructura y pruebas; valoración final del docente |
|  | SRP, OCP y LSP | Matriz `SOLID_Y_PATRONES.md`; cuarta cabina sin editar servicios; pruebas contractuales | Verificado |
|  | Sustituir grandes condicionales por polimorfismo | `PricingStrategy` y `ReservationState`; controladores sin selección masiva de tarifas/estados | Verificado |
|  | Aplicación complementaria de ISP y DIP | Puertos pequeños, composición y ausencia de imports de adaptadores en casos de uso | Verificado |
| GoF · **20** | Integrar al menos tres patrones | Builder, Strategy, State, Observer y Facade | Verificado: cinco patrones |
|  | Justificar un problema concreto por patrón | Tabla de problema/participantes/evidencia | Preparado |
| Auditoría crítica de IA · **20** | Bitácora detallada de prompts | `AUDITORIA_IA.md`: solicitudes reales, alcance del registro y hallazgos | Preparado con evidencia disponible; estudiante debe completar sus interacciones posteriores |
|  | Identificar errores o malas prácticas | Cabinas fijadas, dependencia concreta del controlador, lectura fragmentada, contrato de trazas incompleto | Verificado en revisión asistida e historial Git |
|  | Demostrar refactorización **manual** y criterio propio | `REVISION_ESTUDIANTE.md` y comparación de commits | **Pendiente del estudiante**; no se atribuye trabajo de IA como manual |
| UML y defensa · **15** | Repositorio organizado en GitHub | Carpetas, README, pruebas, documentación, CI e historial; URL privada en `PUBLICACION.md` | Publicado; acceso del docente por gestionar |
|  | UML fiel a arquitectura y patrones | SVG y fuentes DOT editables; diagramas de dominio, aplicación/puertos, componentes, estados y secuencia | Preparado y contrastado con clases reales |
|  | Explicar decisiones con solvencia | `DEFENSA.md`, recorrido de demostración y preguntas técnicas | **Pendiente de sustentación personal** |

## Discrepancia de puntaje

El documento anuncia **100 puntos**, pero los valores de Proyecto Final 1 son **30 + 25 + 20 + 20 + 15 = 110**. Se reproducen sin reescalarlos. El estudiante debe solicitar al docente la forma de cálculo; esta entrega no asigna ni garantiza una nota.

## Qué sí está cerrado técnicamente

Interfaz web funcional, servidor HTTP, persistencia SQLite, operaciones de vuelos/reservas, validaciones, transacciones, cuatro patrones heredados más Facade, contratos SOLID, pruebas de concurrencia, comprobantes, avisos y UML. Los datos de prueba están aislados de la base que utilizará el estudiante.

## Qué no puede acreditarse automáticamente

La autoría de una revisión manual, la comprensión del estudiante y el resultado de la defensa. La bitácora identifica la asistencia de IA; no contiene firmas ni afirmaciones ficticias de intervención humana. Tampoco se afirma que SMTP real o CI remoto hayan sido ejecutados si no existe evidencia de esas ejecuciones.
