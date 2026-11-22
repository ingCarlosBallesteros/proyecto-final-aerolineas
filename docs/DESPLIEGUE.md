# Flycol en Hostinger VPS

Destino: **https://flycol.online**, VPS `srv1189255.hstgr.cloud` (`72.61.11.101`). La instalación mantiene la arquitectura hexagonal y MVC del proyecto; Nginx añade HTTPS y la puerta de acceso de operador delante del adaptador HTTP de Python.

## Organización

```text
Navegador → HTTPS + autenticación Nginx → 127.0.0.1:8766
                                          ↓
                                   HTTP → controlador
                                          ↓
                                 casos de uso → dominio
                                          ↓
                              SQLite /var/lib/flycol
```

- DNS: registro A `@` hacia el VPS y CNAME `www` hacia `flycol.online`.
- HTTP redirige a HTTPS; `www` redirige al dominio principal. La ruta ACME queda disponible para renovar el certificado.
- Código: `/var/www/flycol/releases/20261122-01`; enlace activo `/var/www/flycol/current`.
- Servicio: `flycol.service`, usuario de sistema `flycol`, reinicio automático y arranque con el VPS. Python 3.12 de Ubuntu; sin dependencias pip.
- Datos: `/var/lib/flycol/reservas.sqlite3`, fuera de cada versión del código, permisos restringidos al servicio.
- Acceso: usuario de operador `admin`, contraseña aleatoria entregada en un archivo privado separado. Nginx guarda únicamente el hash. La contraseña no pertenece a Git, al ZIP ni a las capturas.
- Toda la interfaz y la API requieren autenticación. Es un único perfil de operador con acceso a todas las funciones; no es un portal de pasajeros con permisos individuales.
- TLS: Let's Encrypt, renovación gestionada por `certbot.timer`; hook de recarga de Nginx después de renovar.
- Respaldos: `flycol-backup.timer`, diario a partir de 08:00 UTC (03:00 Colombia), retención de 14 días en `/var/lib/flycol/backups`. Se usa la API de backup de SQLite y comprobación de integridad, compatible con WAL. Estas copias están en el mismo VPS; una pérdida total del servidor requiere una copia externa adicional.

Los archivos de configuración utilizados están en `deploy/`. El servidor Python escucha solamente en loopback; no se abre el puerto 8766 a Internet. `--public-origin https://flycol.online` permite validar el origen correcto detrás de TLS sin confiar en cabeceras enviadas por el navegador.

## Operar

Desde una sesión SSH autorizada:

```sh
systemctl status flycol.service
journalctl -u flycol.service -n 50 --no-pager
systemctl restart flycol.service
systemctl start flycol-backup.service
systemctl list-timers flycol-backup.timer certbot.timer
nginx -t
```

El reinicio conserva los datos. Para cerrar la sesión de autenticación básica, cierra la ventana privada usada para la presentación; el navegador conserva estas credenciales durante su sesión. No compartas el archivo privado junto con la entrega académica.

## Actualizar y revertir código

1. Ejecutar la suite y `--self-check` con una base temporal.
2. Crear una nueva carpeta en `/var/www/flycol/releases/` y copiar código revisado, sin `.git`, bases, claves ni archivos de runtime.
3. Generar un respaldo con `systemctl start flycol-backup.service`.
4. Cambiar el enlace `current` a la nueva versión y reiniciar `flycol.service`.
5. Verificar HTTPS, autenticación, estado y operaciones. Si falla, regresar el enlace a la versión anterior y reiniciar. Una versión con migraciones de datos requiere un plan de reversión específico.

No ejecutes el servicio como root ni copies sobre la base activa. Las actualizaciones de código no sustituyen `/var/lib/flycol`.

## Restaurar un respaldo

Escoger una copia verificada, detener `flycol.service` y conservar toda la carpeta de datos actual como recuperación. Crear otra carpeta `/var/lib/flycol` con propietario `flycol`, permisos 700, e instalar allí la copia escogida como `reservas.sqlite3` con permisos 600. No reutilizar archivos `-wal` ni `-shm` de una base diferente. Iniciar el servicio y comprobar integridad, reservas e importes. Conservar la carpeta anterior hasta confirmar la restauración.

## Alcance funcional

La interfaz gestiona vuelos, reservas, asientos, tarifas, cambios de estado, registros de pago/reembolso, comprobantes y notificaciones persistentes. Los pagos se registran con referencias externas: no se cobra una tarjeta ni se emite un tiquete de una aerolínea comercial. SMTP permanece desactivado hasta configurar una cuenta autorizada. No se precargan pasajeros o vuelos ficticios en la base publicada.
