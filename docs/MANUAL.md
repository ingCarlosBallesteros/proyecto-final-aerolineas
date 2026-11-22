# Manual de operación y API

## Instalación y ejecución

Requiere Python 3.10+ y un navegador con módulos JavaScript y soporte de `dialog`. No necesita `pip install`, Node ni cuentas externas para funcionar. Abre el lanzador de tu sistema o ejecuta `python3 -B main.py --open` desde la raíz. La URL predeterminada es `http://127.0.0.1:8766`.

| Opción | Uso |
|---|---|
| `--data-dir CARPETA` | Base SQLite separada; se crea si no existe |
| `--port NUMERO` | Cambiar 8766 si otro proceso lo utiliza |
| `--open` | Abrir el navegador al iniciar |
| `--self-check` | Comprobar composición y base temporal, sin abrir ventanas ni enviar correos |
| `--email` | Habilitar el canal SMTP configurado explícitamente |
| `--host DIRECCION` | Dirección de escucha; por defecto solo este equipo |

Para cerrar usa Ctrl+C en la terminal del servidor. El apagado espera a las solicitudes y entrega los avisos pendientes antes de cerrar SQLite. Si el servidor se detiene, la interfaz muestra el estado de desconexión al intentar actualizar.

Para respaldar datos, detén el servidor y copia la carpeta `runtime` completa. Para trabajar con una base nueva, selecciona otra carpeta mediante `--data-dir`; no necesitas borrar la anterior.

## Recorrido funcional

1. **Crear vuelo:** introduce código único, origen y destino diferentes, salida futura, tarifa base positiva y capacidades. Los horarios se interpretan en hora de Colombia. Admite de 0 a 60 asientos por cabina y entre 1 y 120 en total.
2. **Nueva reserva:** elige vuelo, cabina y asiento disponible; completa nombre/correo y extras. La cotización se calcula en el servidor y se recalcula al guardar. Si otro operador ocupó el asiento, la operación se rechaza sin guardar una reserva parcial.
3. **Detalle:** consulta precio, pagos, saldo e historial. La reserva inicia pendiente.
4. **Pago:** registra importe y referencia de un comprobante externo. La referencia no puede repetirse y el importe no puede superar el saldo. La aplicación no solicita datos de tarjeta.
5. **Confirmación:** cuando el saldo es cero aparece Confirmar reserva. Después pueden registrarse check-in y abordaje, en ese orden.
6. **Cambios:** asiento y cabina pueden cambiarse mientras la reserva esté pendiente; la mejora exige una categoría superior y un asiento libre. Se conservan los factores de cotización originales.
7. **Cancelación:** disponible en pendiente o confirmada, antes de la salida. Libera el asiento. Si hubo pagos, aparece un importe por reembolsar; registra el comprobante externo del reembolso para saldarlo.
8. **Reprogramación:** cambia a otra fecha futura un vuelo que no haya salido ni tenga pasajeros abordados. Conserva el precio de reservas existentes y notifica a los involucrados.
9. **Actividad:** consulta avisos y procesos del servidor; puedes marcar avisos como leídos. Los destinatarios son pasajeros y, cuando se especifica, agentes. La bandeja es compartida por el operador, no una bandeja autenticada por pasajero.
10. **Comprobante:** descarga HTML con los datos, estado y movimientos de la reserva; puede abrirse o imprimirse desde el navegador.

## Reglas tarifarias

Precio = tarifa base × factor de cabina × temporada × anticipación + extras. Económica: 1; Premium: 1,6; Primera: 2,5. Temporada en junio, julio y diciembre: 1,2; otros meses: 1. Anticipación por días calendario locales: 30 o más días → 0,9; entre 7 y 29 → 1; menos de 7 → 1,15.

Extras: equipaje 60.000 COP, comida 25.000 COP, prioridad 15.000 COP. El servidor usa `Decimal`, redondeo HALF_UP a centavos y cadenas decimales en JSON. Una reserva conserva su cotización; un cambio de fecha posterior no altera retroactivamente sus factores.

## HTTP/JSON

El servidor devuelve JSON UTF-8. Las consultas retornan objetos o listas directamente. Los comandos exitosos retornan `{"result": ...}`; los fallidos, `{"error": "mensaje"}`. Las operaciones se publican explícitamente, sin invocación arbitraria de métodos ni acceso a rutas locales del servidor.

| Método y ruta | Resultado |
|---|---|
| `GET /api/health` | Estado básico del servidor |
| `GET /api/catalog` | Cabinas y servicios adicionales |
| `GET /api/state` | Resumen, vuelos, reservas, notificaciones y hasta 150 trazas recientes |
| `GET /api/flights/{id}/seats` | Asientos y disponibilidad |
| `GET /api/reservations/{id}` | Detalle de reserva |
| `GET /api/reservations/{id}/receipt` | Archivo HTML descargable |
| `POST /api/commands/{operacion}` | Ejecutar un comando de la tabla siguiente |

Los POST requieren `Content-Type: application/json`, `Content-Length` y `X-Airline-Client: 1`. Si se recibe `Origin`, debe corresponder al mismo origen. El cuerpo está limitado a 64 KiB. La cabecera de cliente reduce solicitudes cruzadas desde páginas externas, pero **no es autenticación**.

| Operación | Campos JSON |
|---|---|
| `create_flight` | `code`, `origin`, `destination`, `departure`, `base_price`, `seat_counts` |
| `reschedule_flight` | `flight_id`, `departure` |
| `quote` | `flight_id`, `cabin`, `extras` |
| `create_reservation` | `passenger_name`, `passenger_email`, `agent_email`, `flight_id`, `cabin`, `seat`, `extras`, `preferences` opcional |
| `change_seat` | `reservation_id`, `seat` |
| `quote_upgrade` | `reservation_id`, `cabin` |
| `upgrade` | `reservation_id`, `cabin`, `seat` |
| `record_payment`, `record_refund` | `reservation_id`, `amount`, `reference` |
| `confirm`, `check_in`, `board` | `reservation_id` |
| `cancel` | `reservation_id`, `reason` |
| `mark_notifications_read` | Objeto vacío |

Los campos escalares se envían como texto; `seat_counts` es un objeto con cantidades enteras y `extras` una lista de claves. Ejemplo de cuerpo, cambiando la salida a una fecha futura cuando sea necesario:

```json
{
  "code": "AR101",
  "origin": "Pereira",
  "destination": "Bogotá",
  "departure": "2030-05-15T10:00:00-05:00",
  "base_price": "250000.00",
  "seat_counts": {"economy": 24, "premium": 4, "first": 4}
}
```

Códigos: 200 éxito; 400 JSON/mensaje inválido; 403 origen/cabecera no permitidos; 404 recurso u operación desconocida; 408 timeout; 411 longitud ausente o inválida; 413 cuerpo demasiado grande; 415 contenido no JSON; 422 regla o datos del dominio inválidos en comandos; 500 fallo interno con mensaje público genérico. Un identificador inexistente en una consulta GET responde 404; si se utiliza en un comando POST responde 422.

## SMTP opcional

Solo actívalo si cuentas con un servidor SMTP autorizado y destinatarios reales apropiados. Variables: `AIRLINE_SMTP_HOST`, `AIRLINE_SMTP_PORT` (587 por defecto), `AIRLINE_SMTP_FROM`, y juntas `AIRLINE_SMTP_USER`/`AIRLINE_SMTP_PASSWORD` si se requiere autenticación. Se usa STARTTLS y validación del certificado, con timeout de 10 segundos. No guardes contraseñas en el repositorio.

La entrega se verificó con notificaciones locales reales y pruebas de SMTP con dobles; no se ha verificado envío mediante una cuenta externa. Un fallo del canal se registra en Actividad y no revierte una reserva ya confirmada en la base.

## Resolución rápida de problemas

- **Puerto ocupado:** cambia `--port` o cierra tu otro servidor mediante su terminal.
- **Interfaz vacía:** inicia desde `main.py`; abrir `index.html` como archivo no conecta el API.
- **Asiento dejó de estar disponible:** vuelve a consultar y selecciona otro; el servidor protege la ocupación final.
- **No aparece Confirmar:** comprueba el saldo y el estado pendiente.
- **No aparecen avisos inmediatamente:** espera la actualización periódica o vuelve a Actividad.
- **Error al abrir el lanzador en macOS:** desde una terminal en la carpeta ejecuta `zsh 'Iniciar Aero.command'`; Python debe estar instalado.

## Uso publicado en Flycol

Abre https://flycol.online e inicia sesión con las credenciales de operador entregadas por separado. El navegador consume la misma API mediante HTTPS. Nginx protege también las consultas y descargas; la cabecera `X-Airline-Client` sigue siendo validación de transporte, no la contraseña. La configuración y mantenimiento están en [DESPLIEGUE.md](DESPLIEGUE.md).
