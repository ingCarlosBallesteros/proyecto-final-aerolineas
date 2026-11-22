"""Transporte HTTP con JSON acotado, rutas explícitas y cierre de clientes."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore
from urllib.parse import urlsplit
import json
import logging
import socket

from model.domain.validation import DomainError

LOGGER = logging.getLogger('airline.http')
WEB_ROOT = Path(__file__).resolve().parents[1] / 'view' / 'web'
ASSETS = {'/': ('index.html', 'text/html; charset=utf-8'),
          '/styles.css': ('styles.css', 'text/css; charset=utf-8'),
          '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
          '/api.js': ('api.js', 'text/javascript; charset=utf-8'),
          '/views.js': ('views.js', 'text/javascript; charset=utf-8')}


class AirlineHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = False
    block_on_close = True

    def __init__(self, address, controller, max_clients=32, public_origin=None):
        if public_origin is not None:
            origin = urlsplit(public_origin)
            if (origin.scheme not in ('http', 'https') or not origin.hostname
                    or origin.username or origin.password or origin.path
                    or origin.query or origin.fragment):
                raise ValueError('public_origin debe ser un origen HTTP(S), sin ruta ni credenciales.')
        self.public_origin = public_origin
        self.controller = controller
        self.slots = BoundedSemaphore(max_clients)
        super().__init__(address, AirlineRequestHandler)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            request.close()
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class AirlineRequestHandler(BaseHTTPRequestHandler):
    server_version = 'AeroAcademico/1.0'
    max_body = 65536

    def setup(self):
        self.request.settimeout(8)
        super().setup()

    def log_message(self, format, *args):
        # Los datos de pasajeros y los cuerpos de solicitudes nunca se registran.
        LOGGER.info('%s %s', self.command, str(args[1]) if len(args) > 1 else '')

    def respond(self, status, body, content_type='application/json; charset=utf-8', headers=None):
        data = body.encode('utf-8') if isinstance(body, str) else body
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'DENY')
        if content_type.startswith('text/html') and urlsplit(self.path).path == '/':
            self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, socket.timeout):
            pass

    def json_response(self, status, value):
        self.respond(status, json.dumps(value, ensure_ascii=False, allow_nan=False))

    def failure(self, status, message):
        self.json_response(status, {'error': message})

    def do_GET(self):
        path = urlsplit(self.path).path
        controller = self.server.controller
        try:
            if path in ASSETS:
                name, content_type = ASSETS[path]
                return self.respond(200, (WEB_ROOT / name).read_bytes(), content_type)
            routes = {'/api/health': lambda: {'status': 'ok'},
                      '/api/catalog': controller.catalog, '/api/state': controller.snapshot}
            if path in routes:
                return self.json_response(200, routes[path]())
            parts = path.strip('/').split('/')
            if len(parts) == 4 and parts[:2] == ['api', 'flights'] and parts[3] == 'seats':
                return self.json_response(200, controller.seats(parts[2]))
            if len(parts) == 3 and parts[:2] == ['api', 'reservations']:
                return self.json_response(200, controller.reservation(parts[2]))
            if len(parts) == 4 and parts[:2] == ['api', 'reservations'] and parts[3] == 'receipt':
                return self.respond(200, controller.receipt(parts[2]), 'text/html; charset=utf-8',
                                    {'Content-Disposition': 'attachment; filename="comprobante-reserva.html"'})
            self.failure(404, 'Recurso no encontrado.')
        except DomainError as error:
            self.failure(404, str(error))
        except Exception:
            LOGGER.exception('Error interno en una consulta')
            self.failure(500, 'No se pudo completar la consulta.')

    def do_POST(self):
        # Un formulario de otro sitio no puede ejecutar comandos en el servidor local.
        origin = self.headers.get('Origin')
        # El origen público se configura explícitamente detrás de Nginx/TLS;
        # no se confía en cabeceras X-Forwarded-* aportadas por un cliente.
        allowed_origin = self.server.public_origin or 'http://' + self.headers.get('Host', '')
        if self.headers.get('X-Airline-Client') != '1' or (origin and origin != allowed_origin):
            return self.failure(403, 'Origen de solicitud no autorizado.')
        if self.headers.get('Content-Type', '').split(';')[0] != 'application/json':
            return self.failure(415, 'Se requiere Content-Type application/json.')
        if self.headers.get('Transfer-Encoding'):
            return self.failure(400, 'Usa Content-Length para enviar el cuerpo JSON.')
        length = self.headers.get('Content-Length', '')
        if not length.isdecimal():
            return self.failure(411, 'Content-Length inválido o ausente.')
        size = int(length)
        if size > self.max_body:
            return self.failure(413, 'La solicitud supera 64 KiB.')
        path = urlsplit(self.path).path
        parts = path.strip('/').split('/')
        if len(parts) != 3 or parts[:2] != ['api', 'commands']:
            return self.failure(404, 'Operación no encontrada.')
        try:
            raw = self.rfile.read(size)
            if len(raw) != size:
                return self.failure(400, 'Cuerpo incompleto.')
            payload = json.loads(raw.decode('utf-8'), parse_constant=self.reject_constant)
            result = self.server.controller.execute(parts[2], payload)
            self.json_response(200, {'result': result})
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.failure(400, 'JSON inválido.')
        except DomainError as error:
            self.failure(422, str(error))
        except KeyError:
            self.failure(404, 'Operación desconocida.')
        except (socket.timeout, TimeoutError):
            self.failure(408, 'Se agotó el tiempo para recibir la solicitud.')
        except Exception:
            LOGGER.exception('Error interno en una operación')
            self.failure(500, 'No se pudo completar la operación. Consulta el estado antes de reintentar.')

    @staticmethod
    def reject_constant(value):
        raise DomainError('JSON debe contener números finitos.')
