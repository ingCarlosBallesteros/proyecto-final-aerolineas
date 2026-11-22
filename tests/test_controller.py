"""Contratos MVC: acciones reales del controlador sin importar ni abrir Tkinter."""
import ast
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from controller.airline_controller import AirlineController
from model.infraestructure.bootstrap import build_application


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory(prefix='airline-controller-')
        self.application = build_application(self.directory.name, clock=lambda: datetime(2031, 5, 1, 10, tzinfo=timezone(timedelta(hours=-5))))
        self.controller = AirlineController(self.application)
        self.renders = []
        self.controller.bind_view(self.renders.append)

    def tearDown(self):
        self.controller.close()
        self.directory.cleanup()

    def flight(self, **changes):
        form = {'code': ' MVC601 ', 'origin': 'Bogotá', 'destination': 'Cali',
                'departure': '2031-07-04 10:00', 'price': '100000.00',
                'economy': '3', 'premium': '2', 'first': '1'}
        form.update(changes)
        return self.controller.create_flight(form)

    def reservation(self, **changes):
        flight = self.flight()
        form = {'name': ' Persona MVC ', 'email': 'mvc@example.test', 'agent': '',
                'flight_id': flight['id'], 'cabin': 'economy', 'seat': 'E01',
                'extras': ['baggage'], 'preferences': 'Ventana'}
        form.update(changes)
        return self.controller.create_reservation(form)

    def test_form_text_is_converted_before_model_and_refreshes_bound_view(self):
        flight = self.flight()
        self.assertEqual('MVC601', flight['code'])
        self.assertEqual(6, len(self.controller.list_seats(flight['id'])))
        self.assertEqual(1, len(self.renders))
        self.assertEqual(1, self.renders[-1]['summary']['flights'])

    def test_invalid_form_never_mutates_or_emits_a_successful_update(self):
        for value in ('2.5', '-1', '', 'dos'):
            with self.assertRaises(ValueError):
                self.flight(economy=value)
        self.assertEqual(0, self.controller.snapshot()['summary']['flights'])
        self.assertEqual([], self.renders)

    def test_required_selection_is_checked_in_controller(self):
        with self.assertRaisesRegex(ValueError, 'vuelo'):
            self.controller.create_reservation({'flight_id': None, 'seat': ''})
        self.assertEqual([], self.controller.snapshot()['reservations'])

    def test_reservation_projection_is_detached_and_filters_are_in_controller(self):
        row = self.reservation()
        self.assertEqual('Persona MVC', row['passenger_name'])
        self.renders[-1]['reservations'][0]['passenger_name'] = 'MUTADO'
        self.assertEqual('Persona MVC', self.controller.get_reservation(row['id'])['passenger_name'])
        self.assertEqual(1, len(self.controller.list_reservations('persona', 'Pendiente')))
        self.assertEqual([], self.controller.list_reservations('persona', 'Confirmada'))

    def test_payment_upgrade_preview_and_state_changes_are_mediated(self):
        row = self.reservation()
        self.controller.record_payment(row['id'], {'amount': '50000.00', 'reference': 'MVC-P1'})
        preview = self.controller.upgrade_preview(row['id'], 'premium')
        self.assertEqual('232800.00', preview['quote']['total'])
        self.assertEqual('182800.00', preview['balance'])
        self.assertIn('P01', preview['seats'])
        self.controller.upgrade(row['id'], 'premium', {'seat': 'P01'})
        self.controller.record_payment(row['id'], {'amount': preview['balance'], 'reference': 'MVC-P2'})
        self.controller.transition(row['id'], 'confirm')
        self.controller.transition(row['id'], 'check_in')
        self.controller.transition(row['id'], 'board')
        self.assertEqual('boarded', self.renders[-1]['reservations'][0]['status'])
        self.assertEqual([], self.controller.get_reservation(row['id'])['ui_actions'])

    def test_ui_actions_exclude_upgrade_for_highest_cabin(self):
        row = self.reservation(cabin='first', seat='F01')
        self.assertNotIn('upgrade', self.controller.get_reservation(row['id'])['ui_actions'])
        with self.assertRaisesRegex(ValueError, 'Transición'):
            self.controller.transition(row['id'], 'export_reservation')

    def test_cancellation_refund_and_seat_release_through_controller(self):
        row = self.reservation()
        self.controller.change_seat(row['id'], {'seat': 'E02'})
        self.controller.record_payment(row['id'], {'amount': '10000', 'reference': 'MVC-PAGO'})
        self.controller.cancel(row['id'], {'reason': 'Cambio solicitado'})
        self.controller.record_refund(row['id'], {'amount': '10000', 'reference': 'MVC-DEVOLUCION'})
        self.assertEqual('0.00', self.controller.get_reservation(row['id'])['refund_due'])
        self.assertIn('E02', self.controller.available_seats(row['flight_id'], 'economy'))

    def test_poll_prepares_notifications_and_only_new_events(self):
        self.reservation()
        self.application.publisher.drain()
        first = self.controller.poll()
        self.assertTrue(first['events_changed'])
        self.assertTrue(first['notifications'])
        first['events'].clear()
        second = self.controller.poll()
        self.assertFalse(second['events_changed'])
        self.assertTrue(second['events'])
        self.controller.mark_notifications_read()
        self.assertTrue(all(n['read'] for n in self.controller.notifications()))

    def test_controller_export_and_normal_close_preserve_model_data(self):
        row = self.reservation()
        report = Path(self.directory.name) / 'mvc.html'
        self.controller.export_reservation(row['id'], report)
        self.assertIn('Persona MVC', report.read_text())
        self.controller.close()
        self.controller.close()
        with self.assertRaises(ValueError):
            self.controller.transition(row['id'], 'confirm')
        reopened = build_application(self.directory.name)
        try:
            self.assertEqual(row['id'], reopened.facade.list_reservations()[0]['id'])
        finally:
            reopened.close()


class ArchitectureTests(unittest.TestCase):
    def test_mvc_dependency_directions_are_enforced(self):
        root = Path(__file__).resolve().parents[1]
        for layer, forbidden in [('view', ('model',)), ('model', ('view', 'controller', 'tkinter')), ('controller', ('view', 'tkinter'))]:
            for path in (root / layer).rglob('*.py'):
                tree = ast.parse(path.read_text())
                imports = []
                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom):
                        imports.append(node.module or '')
                    elif isinstance(node, ast.Import):
                        imports.extend(alias.name for alias in node.names)
                self.assertFalse([name for name in imports if name.split('.')[0] in forbidden], path)
        view = (root / 'view' / 'desktop_app.py').read_text()
        for bypass in ('self.facade', 'self.app.facade', 'build_application', '.publisher', '.events.snapshot'):
            self.assertNotIn(bypass, view)
        self.assertIn('bind_view(self.render_snapshot)', view)
        self.assertFalse((root / 'interfaces').exists())


if __name__ == '__main__':
    unittest.main()
