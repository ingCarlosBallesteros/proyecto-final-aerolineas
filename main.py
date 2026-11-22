"""Entrada y composición del servidor. Python 3.10+ y biblioteca estándar."""
import argparse
import logging
from pathlib import Path
import signal
from tempfile import TemporaryDirectory
from threading import Thread, Timer
import webbrowser

from controller.api_controller import ApiController
from model.infraestructure.bootstrap import build_application
from server.http_server import AirlineHTTPServer


def main():
    parser = argparse.ArgumentParser(description='Aero · Proyecto final de Arquitectura Cliente Servidor')
    parser.add_argument('--data-dir', type=Path, default=Path(__file__).resolve().parent / 'runtime')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8766)
    parser.add_argument('--public-origin', help='Origen HTTPS canónico al publicar detrás de un proxy, sin barra final.')
    parser.add_argument('--open', action='store_true', help='Abrir la interfaz web en el navegador.')
    parser.add_argument('--email', action='store_true', help='Activar SMTP con variables AIRLINE_SMTP_*.')
    parser.add_argument('--self-check', action='store_true', help='Verificar instalación con una base temporal.')
    args = parser.parse_args()
    if args.self_check:
        with TemporaryDirectory(prefix='airline-check-') as folder:
            application = build_application(folder)
            try:
                assert ApiController(application).snapshot()['summary']['reservations'] == 0
                print('Correcto: dominio, SQLite, Builder, Strategy, State, Observer y Facade.')
                print('Interfaz web: view/web/index.html. Ejecuta unittest para verificar todos los flujos.')
            finally:
                application.close()
        return
    if not 0 <= args.port <= 65535:
        parser.error('El puerto debe estar entre 0 y 65535.')
    logging.basicConfig(level=logging.WARNING, format='%(levelname)s %(name)s: %(message)s')
    application = build_application(args.data_dir, enable_email=args.email)
    server = None
    try:
        server = AirlineHTTPServer((args.host, args.port), ApiController(application), public_origin=args.public_origin)
        host = '127.0.0.1' if args.host == '0.0.0.0' else args.host
        url = f'http://{host}:{server.server_port}'
        def stop(signum, frame):
            Thread(target=server.shutdown, daemon=True).start()
        signal.signal(signal.SIGINT, stop)
        signal.signal(signal.SIGTERM, stop)
        print(f'Aero disponible en {url}', flush=True)
        print(f'Datos: {args.data_dir.resolve()} · Ctrl+C para cerrar.', flush=True)
        if args.open:
            Timer(0.4, lambda: webbrowser.open(url)).start()
        server.serve_forever(poll_interval=0.2)
    except (OSError, ValueError) as error:
        parser.exit(1, f'No se pudo iniciar el servidor: {error}. Prueba otro --port.\n')
    finally:
        if server:
            server.server_close()
        application.close()


if __name__ == '__main__':
    main()
