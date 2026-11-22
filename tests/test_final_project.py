"""Aceptación del proyecto final: HTTP real, extensión de tarifas y arquitectura."""
import ast
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal
import http.client
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Barrier, Thread
import time
import unittest

from controller.api_controller import ApiController
from model.domain.entities import Flight
from model.domain.pricing import PricingCatalog, PricingStrategy
from model.domain.validation import LOCAL_TZ
from model.infraestructure.bootstrap import build_application
from server.http_server import AirlineHTTPServer


class BusinessPricing(PricingStrategy):
    key, name, multiplier, rank, seat_prefix = 'business', 'Ejecutiva', Decimal('2'), 3, 'B'

    def fare(self, base, season, advance):
        return (base * self.multiplier * season * advance).quantize(Decimal('0.01'))


class ExtensibilityTests(unittest.TestCase):
    def test_new_strategy_works_through_flights_reservations_and_persistence(self):
        catalog = PricingCatalog()
        catalog.register_strategy(BusinessPricing())
        with TemporaryDirectory() as folder:
            app = build_application(folder, catalog=catalog,
                                    clock=lambda: datetime(2030, 5, 1, tzinfo=LOCAL_TZ))
            try:
                flight = app.facade.create_flight('EXT1', 'Pereira', 'Cali', '2030-05-15 10:00',
                                                 '100000', {'business': 2})
                row = app.facade.create_reservation('Pasajero', 'ext@example.test', '', flight['id'],
                                                    'business', 'B01', [])
                self.assertEqual(row['total'], '200000.00')
                self.assertEqual(row['cabin'], 'business')
                self.assertEqual(app.facade.list_seats(flight['id'])[1]['label'], 'B02')
                app.publisher.drain()
                self.assertEqual(len(app.facade.notifications()), 1)
            finally:
                app.close()
            reopened = build_application(folder, catalog=catalog)
            try:
                self.assertEqual(reopened.facade.get_reservation(row['id'])['seat'], 'B01')
            finally:
                reopened.close()

    def test_pricing_implementations_respect_substitution_contract(self):
        catalog = PricingCatalog()
        catalog.register_strategy(BusinessPricing())
        for cabin in catalog.cabins():
            strategy = catalog.strategy(cabin['key'])
            with self.subTest(cabin=cabin['key']):
                value = strategy.fare(Decimal('100000'), Decimal('1.2'), Decimal('0.9'))
                self.assertIsInstance(value, Decimal)
                self.assertTrue(value.is_finite())
                self.assertGreater(value, 0)
                self.assertEqual(value, value.quantize(Decimal('0.01')))

    def test_hexagonal_dependencies_are_enforced(self):
        root = Path(__file__).resolve().parents[1]
        policies = {
            'model/domain': ('sqlite3', 'tkinter', 'http', 'socket', 'controller', 'server', 'view', 'model.infraestructure', 'model.usecase'),
            'model/usecase': ('sqlite3', 'tkinter', 'http', 'socket', 'controller', 'server', 'view', 'model.infraestructure'),
            'controller': ('sqlite3', 'tkinter', 'http', 'socket', 'model.infraestructure', 'server', 'view'),
        }
        for folder, forbidden in policies.items():
            for path in (root / folder).rglob('*.py'):
                tree = ast.parse(path.read_text())
                imports = []
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom):
                        imports.append(node.module or '')
                    elif isinstance(node, ast.Import):
                        imports.extend(alias.name for alias in node.names)
                for dependency in imports:
                    self.assertFalse(any(dependency == name or dependency.startswith(name + '.') for name in forbidden),
                                     f'{path.relative_to(root)} depende de {dependency}')


class HTTPAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.app = build_application(self.directory.name,
                                     clock=lambda: datetime(2030, 5, 1, tzinfo=LOCAL_TZ))
        self.addCleanup(self.app.close)
        self.server = AirlineHTTPServer(('127.0.0.1', 0), ApiController(self.app))
        self.thread = Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.01})
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def request(self, method, path, value=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=5)
        body = json.dumps(value) if value is not None else None
        base = {'Content-Type': 'application/json', 'X-Airline-Client': '1'}
        base.update(headers or {})
        try:
            connection.request(method, path, body=body, headers=base)
            response = connection.getresponse()
            data = response.read().decode('utf-8')
            return response.status, json.loads(data) if 'application/json' in response.getheader('Content-Type', '') else data
        finally:
            connection.close()

    def command(self, name, data=None):
        return self.request('POST', '/api/commands/' + name, data or {})

    def flight(self):
        status, data = self.command('create_flight', {'code': 'HTTP1', 'origin': 'Pereira', 'destination': 'Bogotá',
            'departure': '2030-05-15T10:00', 'base_price': '100000', 'seat_counts': {'economy': 3, 'premium': 2}})
        self.assertEqual(status, 200, data)
        return data['result']

    def reserve(self, flight_id, email='uno@example.test', seat='E01'):
        return self.command('create_reservation', {'passenger_name': 'Pasajero de prueba', 'passenger_email': email,
            'agent_email': '', 'flight_id': flight_id, 'cabin': 'economy', 'seat': seat, 'extras': []})

    def test_full_trip_through_network_and_download(self):
        flight = self.flight()
        status, data = self.reserve(flight['id'])
        self.assertEqual(status, 200, data)
        reservation = data['result']
        rid = reservation['id']
        self.assertEqual(self.command('confirm', {'reservation_id': rid})[0], 422)
        self.assertEqual(self.command('record_payment', {'reservation_id': rid, 'amount': reservation['total'], 'reference': 'NET-1'})[0], 200)
        for action, expected in [('confirm', 'confirmed'), ('check_in', 'checked_in'), ('board', 'boarded')]:
            status, data = self.command(action, {'reservation_id': rid})
            self.assertEqual(status, 200, data)
            self.assertEqual(data['result']['status'], expected)
        status, html = self.request('GET', f'/api/reservations/{rid}/receipt')
        self.assertEqual(status, 200)
        self.assertIn(reservation['code'], html)
        self.assertIn('Abordada', html)
        self.app.publisher.drain()
        _, snapshot = self.request('GET', '/api/state')
        self.assertEqual(snapshot['summary']['reservations'], 1)
        self.assertEqual(snapshot['summary']['paid'], reservation['total'])
        self.assertTrue(snapshot['notifications'])

    def test_two_clients_compete_for_same_seat_and_only_one_succeeds(self):
        flight = self.flight()
        barrier = Barrier(2)
        def reserve(index):
            barrier.wait(timeout=3)
            return self.reserve(flight['id'], email=f'client{index}@example.test')
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(reserve, range(2)))
        self.assertEqual(sorted(status for status, data in results), [200, 422])
        _, snapshot = self.request('GET', '/api/state')
        self.assertEqual(snapshot['summary']['reservations'], 1)
        self.assertEqual(snapshot['flights'][0]['available'], 4)

    def test_partial_client_does_not_block_other_requests(self):
        with socket.create_connection(('127.0.0.1', self.server.server_port), timeout=3) as slow:
            slow.sendall(b'POST /api/commands/quote HTTP/1.0\r\nContent-Length: 50\r\nContent-Type: application/json\r\nX-Airline-Client: 1\r\n\r\n{')
            start = time.monotonic()
            status, data = self.request('GET', '/api/health')
            self.assertEqual(status, 200)
            self.assertLess(time.monotonic() - start, 2)

    def test_invalid_input_origin_and_path_do_not_change_data(self):
        cases = [
            ('/api/commands/create_flight', {'code': 'incompleto'}, {}, 422),
            ('/api/commands/create_flight', [], {}, 422),
            ('/api/commands/close', {}, {}, 404),
            ('/api/commands/quote', {}, {'Origin': 'https://otro.example'}, 403),
            ('/api/commands/quote', {}, {'X-Airline-Client': ''}, 403),
            ('/api/commands/quote', {}, {'Content-Type': 'text/plain'}, 415),
            ('/api/commands/quote', {'x': 'a' * 65536}, {}, 413),
        ]
        for path, body, headers, expected in cases:
            with self.subTest(path=path, expected=expected):
                self.assertEqual(self.request('POST', path, body, headers)[0], expected)
        self.assertEqual(self.request('GET', '/../../model/domain/entities.py')[0], 404)
        self.assertEqual(self.request('GET', '/api/state')[1]['summary']['flights'], 0)

    def test_cancellation_refund_and_duplicate_receipt_are_atomic_over_http(self):
        flight = self.flight()
        _, data = self.reserve(flight['id'])
        rid = data['result']['id']
        for index, status in [(1, 200), (2, 422)]:
            self.assertEqual(self.command('record_payment', {'reservation_id': rid, 'amount': '20000', 'reference': 'DUP'})[0], status)
        self.command('cancel', {'reservation_id': rid, 'reason': 'Cambio de planes'})
        status, result = self.command('record_refund', {'reservation_id': rid, 'amount': '20000', 'reference': 'REF'})
        self.assertEqual(status, 200)
        self.assertEqual(result['result']['refund_due'], '0.00')
        _, seats = self.request('GET', f'/api/flights/{flight["id"]}/seats')
        self.assertTrue(all(seat['available'] for seat in seats))

    def test_every_web_asset_is_served_from_allowlist(self):
        for path in ('/', '/styles.css', '/app.js', '/views.js', '/api.js'):
            with self.subTest(path=path):
                status, content = self.request('GET', path)
                self.assertEqual(status, 200)
                self.assertTrue(content)

    def test_https_proxy_origin_accepts_own_site_and_rejects_cross_site(self):
        self.server.public_origin = 'https://flycol.online'
        status, result = self.request('POST', '/api/commands/mark_notifications_read', {},
                                      {'Origin': 'https://flycol.online'})
        self.assertEqual(status, 200, result)
        for origin in ('http://flycol.online', 'https://otro.example'):
            with self.subTest(origin=origin):
                self.assertEqual(self.request('POST', '/api/commands/mark_notifications_read', {},
                                               {'Origin': origin, 'X-Forwarded-Proto': 'https'})[0], 403)

    def test_invalid_public_origin_is_rejected_before_binding(self):
        for origin in ('https://flycol.online/', 'https://user:secret@flycol.online',
                       'https://flycol.online?x=1', 'file:///tmp/test', 'flycol.online'):
            with self.subTest(origin=origin), self.assertRaises(ValueError):
                AirlineHTTPServer(('127.0.0.1', 0), ApiController(self.app), public_origin=origin)


if __name__ == '__main__':
    unittest.main()
