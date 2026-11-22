# Aero · Proyecto final de Arquitectura Cliente Servidor

Sistema de gestión de reservas de aerolíneas basado en el ejercicio 6. Implementa el **Proyecto Final 1** de la rúbrica: arquitectura principal **hexagonal**, presentación **MVC**, comunicación **HTTP/JSON** y persistencia **SQLite**. Python 3.10 o superior, sin paquetes de ejecución adicionales.

![Interfaz verificada con datos de prueba](evidence/interfaz.jpg)

## Versión publicada

Disponible en **https://flycol.online**, con HTTPS y acceso de operador protegido. Las credenciales se entregan por separado. Consulta [despliegue y operación](docs/DESPLIEGUE.md) para servicios, respaldos y actualizaciones.

## Iniciar

En macOS, abre **Iniciar Aero.command**. En Windows, **Iniciar Aero.bat**. También puedes ejecutar desde esta carpeta:

```sh
python3 -B main.py --open
```

Abre [http://127.0.0.1:8766](http://127.0.0.1:8766). Mantén la terminal abierta; **Ctrl+C** cierra el servidor y sus recursos. Si el puerto está ocupado: `python3 -B main.py --port 8767 --open`.

La primera ejecución crea una base vacía en `runtime/reservas.sqlite3`. No precarga vuelos ni pasajeros. Para mantener datos separados usa `--data-dir /ruta/a/otra/carpeta`. Dos pestañas pueden operar sobre el mismo servidor: la base valida nuevamente la disponibilidad al guardar.

## Qué se puede hacer

- Crear vuelos con fecha, ruta, tarifa base y capacidad por cabina; reprogramar vuelos elegibles.
- Cotizar y crear reservas con pasajero, asiento, preferencias y servicios adicionales.
- Cambiar de asiento o mejorar cabina mientras la reserva está pendiente.
- Registrar comprobantes de pagos y reembolsos; controlar saldo y referencias duplicadas.
- Confirmar una reserva pagada, realizar check-in y registrar abordaje.
- Cancelar una reserva elegible, liberar el asiento y consultar el importe por devolver.
- Descargar un comprobante HTML, consultar historial y buscar reservas por nombre, código, vuelo o estado.
- Consultar notificaciones persistentes y ver las trazas de los patrones en **Actividad**.

Los datos y las operaciones se guardan realmente en SQLite; el navegador llama al servidor mediante HTTP. Es una plataforma académica de operación: registra comprobantes externos, pero no mueve dinero ni emite tiquetes comerciales. El canal de notificaciones de la aplicación funciona sin cuentas externas; SMTP es opcional y está desactivado de forma predeterminada.

## Verificar

```sh
python3 -B main.py --self-check
python3 -B -m unittest discover -s tests -v
```

Las pruebas utilizan bases temporales y puertos locales efímeros. No modifican `runtime` ni envían correos. Resultado local documentado: **58 pruebas aprobadas**. Consulta [el informe de verificación](docs/VERIFICACION.md) y [la salida completa](evidence/tests.txt).

## Documentación de la entrega

| Documento | Contenido |
|---|---|
| [Matriz de la rúbrica](docs/RUBRICA.md) | Cada criterio, evidencia, alcance y pendientes personales |
| [Arquitectura y decisiones](docs/ARQUITECTURA.md) | Estilo principal, MVC, dependencias, flujo y alternativas |
| [SOLID y patrones](docs/SOLID_Y_PATRONES.md) | Archivos, clases, problema resuelto y pruebas |
| [Diagramas UML](docs/DIAGRAMAS.md) | Clases del dominio, aplicación/puertos y componentes |
| [Diagramas en PDF](docs/Diagramas_Aero.pdf) | Cuatro láminas para consulta e impresión |
| [Manual de uso y API](docs/MANUAL.md) | Recorrido funcional, reglas, rutas y configuración |
| [Bitácora y auditoría de IA](docs/AUDITORIA_IA.md) | Solicitudes reales, hallazgos, cambios y atribución |
| [Revisión manual del estudiante](docs/REVISION_ESTUDIANTE.md) | Registro pendiente de intervención personal verificable |
| [Guía de defensa](docs/DEFENSA.md) | Explicación y decisiones que se deben sustentar |
| [Verificación](docs/VERIFICACION.md) | Pruebas ejecutadas, comprobación visual y límites |
| [Despliegue en Hostinger](docs/DESPLIEGUE.md) | Dominio, HTTPS, acceso, servicio y respaldos |
| [Repositorio y publicación](docs/PUBLICACION.md) | Estado de GitHub y recuperación del historial incluido |

## Estructura

```text
main.py                         Composición y ciclo de vida del servidor
server/http_server.py           Adaptador de entrada HTTP concurrente
controller/api_controller.py    Traducción de solicitudes a operaciones explícitas
controller/ports.py             Contratos de presentación
view/web/                      Cliente web: API, control de acciones y vistas
model/domain/                  Entidades, Builder, Strategy, State y validaciones
model/usecase/                 Servicios de vuelos, reservas, pagos, consultas y Facade
model/ports.py                 Contratos de persistencia, publicación y notificación
model/infraestructure/         SQLite, observadores, exportación y composición
tests/                         Pruebas de dominio, integración, HTTP y arquitectura
docs/                          Explicaciones, rúbrica, auditoría y UML editable
evidence/                      Resultados y capturas con datos ficticios
scripts/                       Utilidades de documentación y empaquetado
```

Se mantiene el nombre `infraestructure` del ejercicio original para conservar los imports. `desktop.py`, `controller/airline_controller.py` y `view/desktop_app.py` conservan el adaptador Tkinter del ejercicio 6: `python3 -B desktop.py`. Es una entrada local alternativa; la demostración **cliente-servidor** corresponde a `main.py` y al navegador. Tkinter no es necesario para la entrada web.

## Estado académico

La implementación y la evidencia técnica están preparadas para revisión. La rúbrica exige **auditoría y refactorización manual del estudiante** y **defensa oral**: estos puntos no se acreditan por generar código o documentos con IA. El registro personal está sin completar deliberadamente. El PDF del docente rotula la rúbrica sobre 100, pero los cinco valores publicados suman 110; se conservan esos valores sin inventar una calificación.
