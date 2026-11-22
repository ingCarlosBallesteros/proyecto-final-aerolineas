# Informe de verificación

Fecha: 22 de noviembre de 2026. Entorno local: macOS, Python 3.13.2. Pruebas realizadas sobre el proyecto final en una carpeta separada del ejercicio 6 original.

## Resultados

| Comprobación | Resultado y alcance |
|---|---|
| Línea base del ejercicio 6 | 47 pruebas aprobadas antes de adaptar la aplicación |
| Suite final | 58 pruebas aprobadas; salida reproducible en `evidence/tests.txt` |
| GitHub Actions | Primera ejecución remota aprobada en Ubuntu con Python 3.10 y 3.13; [ejecución 44992905199](https://github.com/ingCarlosBallesteros/proyecto-final-aerolineas/actions/runs/44992905199) |
| Composición aislada | `python3 -B main.py --self-check` aprobado con base temporal |
| Arquitectura | Pruebas AST para imports prohibidos en dominio, casos de uso y controladores; límites MVC heredados |
| Extensibilidad | Cuarta estrategia/cabina, asientos B01/B02, reserva y reapertura de base aprobadas |
| Tarifas | Factores de temporada/anticipación, Decimal, redondeo y cotización original conservada |
| Estados | Rechazo sin pago, transiciones válidas y estados terminales protegidos |
| Concurrencia | Dos clientes HTTP por un asiento: un éxito y un rechazo; una sola reserva persistida |
| Cliente lento | Una solicitud incompleta no impidió responder al endpoint de salud |
| Atomicidad | Fallo de asiento/upgrade/referencia contable conserva los datos anteriores |
| Persistencia | Reapertura conserva reserva, pagos, historial y avisos |
| Observer | Publicación posterior a commit y aislamiento de observador fallido |
| Exportación | HTML escapa contenido; descarga HTTP verificada y sin rutas de escritura suministradas por cliente |
| Entradas HTTP | JSON, campos, tamaño, origen, cabeceras y rutas inválidas rechazados |
| SMTP | TLS y destinatarios individuales probados con dobles; ningún correo externo enviado |

## Verificación visual con navegador

Se usó una base aislada en `/private/tmp/aero-final-qa`, con un vuelo y un pasajero ficticio (`example.com`). Se verificó:

- Crear vuelo AR101, Pereira–Bogotá, 32 asientos.
- Abrir mapa de asientos; seleccionar E01 y equipaje; observar cotización recalculada.
- Crear reserva y recuperar su detalle persistido.
- Registrar comprobante de prueba por 360.000 COP; ver saldo cero.
- Confirmar, registrar check-in y abordaje; comprobar el cambio de acciones disponibles.
- Descargar `comprobante-reserva.html` mediante el enlace de la interfaz.
- Abrir Actividad y observar cinco avisos y trazas de los patrones.
- Consultar registros del navegador: no se observaron errores ni advertencias de la aplicación durante este recorrido.

Capturas: [interfaz](../evidence/interfaz.jpg) y [actividad](../evidence/actividad.jpg). Los datos de esas capturas no se incluyen en la base inicial de la entrega.

Los flujos de cancelación, reembolso, upgrade y reprogramación están cubiertos por pruebas automatizadas del dominio/controlador y, donde corresponde, HTTP. No se afirma haber ejecutado visualmente cada variante de esos formularios. Tampoco se declara una certificación exhaustiva de accesibilidad, navegadores o seguridad.

## Reproducir

```sh
python3 -B main.py --self-check
python3 -B -m unittest discover -s tests -v
```

No se necesitan servicios externos. Los tests abren sockets solo en loopback y crean bases temporales. El test gráfico histórico `tests/gui_smoke.py` es opcional y requiere Tkinter/pantalla; no forma parte del conteo de 58 pruebas automáticas.

## Límites de la evidencia

- La primera ejecución de GitHub Actions aprobó ambos trabajos y señaló una advertencia por las versiones de sus acciones. Se actualizaron a v7; los resultados posteriores se consultan en [Actions](https://github.com/ingCarlosBallesteros/proyecto-final-aerolineas/actions).
- Una ejecución satisfactoria no garantiza ausencia de todos los defectos ni una nota académica.
- No se ejecutaron pruebas de carga masiva, un servidor SMTP real, pasarelas de pago ni APIs comerciales.
- La revisión manual del estudiante y la defensa oral permanecen fuera de esta verificación técnica asistida.

## Publicación en Flycol · 22 de noviembre de 2026

- VPS Hostinger, Ubuntu 24.04 y Python 3.12.3: las 58 pruebas aprobaron con bases temporales; [salida](../evidence/tests-vps.txt).
- DNS verificado con resolutores públicos: `flycol.online` apunta a `72.61.11.101`.
- Certificado válido para `flycol.online` y `www.flycol.online`, emitido por Let's Encrypt, vencimiento 20 de febrero de 2027. Renovación automática habilitada.
- HTTPS autenticado: interfaz, recursos JavaScript, salud, catálogo y estado responden 200. Sin autenticación, la interfaz y la API responden 401.
- HTTP y `www` redirigen al dominio HTTPS principal.
- Comando con origen permitido: 200; campos inválidos: 422; origen externo: 403. Rutas al código y a la base no se sirven: 404.
- Navegador real: inicio de sesión, conexión al servidor, formulario de vuelo y navegación a reservas comprobados. Sin errores ni advertencias de JavaScript observados. [Captura](../evidence/flycol-publicado.jpg).
- Servicio reiniciado y comprobado de nuevo: escucha únicamente en `127.0.0.1:8766`; base persistente fuera de la carpeta de código. Servicios existentes del VPS siguen activos.
- Respaldo SQLite creado y restaurado en una carpeta temporal: `PRAGMA integrity_check` correcto y tablas recuperadas. Temporizador diario habilitado.
- La base pública contiene cero vuelos y cero reservas; los flujos completos se probaron con datos aislados, sin dejar pasajeros o pagos ficticios en el sitio.

La comprobación pública verifica el despliegue y el transporte; no equivale a una prueba de carga ni a una auditoría de seguridad independiente. Los límites funcionales de pagos externos y SMTP descritos arriba siguen vigentes.
