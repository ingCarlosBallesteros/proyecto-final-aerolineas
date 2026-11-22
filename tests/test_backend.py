"""Pruebas del dominio, aislamiento de canales y reglas temporales reales."""
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, MagicMock

from model.domain.builder import ReservationBuilder
from model.domain.entities import Flight, ReservationEvent
from model.domain.pricing import PricingCatalog, EconomyPricing
from model.domain.validation import DomainError, LOCAL_TZ, money
from model.infraestructure.bootstrap import build_application
from model.infraestructure.notifiers import EmailNotifier


class PricingAndBuilderTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 5, 1, 12, tzinfo=LOCAL_TZ)
        self.catalog = PricingCatalog()

    def flight(self, departure):
        return Flight('flight-1', 'AC1', 'Bogotá', 'Cali', departure, Decimal('100000.01'))

    def test_strategies_season_and_advance_boundaries(self):
        cases = [(6, '1.15'), (7, '1'), (29, '1'), (30, '0.9')]
        for days, factor in cases:
            quote = self.catalog.quote(self.flight(self.now + timedelta(days=days)), 'economy', [], self.now)
            self.assertEqual(factor, quote['advance_multiplier'])
        peak = self.catalog.quote(self.flight(datetime(2026, 6, 15, tzinfo=LOCAL_TZ)), 'first', ['meal'], self.now)
        self.assertEqual('1.2', peak['season_multiplier'])
        self.assertEqual('2.5', peak['cabin_multiplier'])
        self.assertEqual('270000.03', peak['fare'])
        self.assertEqual('295000.03', peak['total'])

    def test_builder_incomplete_and_inconsistent_quote_rejected(self):
        with self.assertRaises(DomainError):
            ReservationBuilder(self.catalog).passenger('Ana', 'ana@example.com').build(self.now)
        quote = self.catalog.quote(self.flight(self.now + timedelta(days=10)), 'economy', [], self.now)
        builder = (ReservationBuilder(self.catalog).passenger('Ana', 'ana@example.com')
                   .flight('flight-1', 'economy', 'E01').services([]).pricing(quote))
        result = builder.build(self.now)
        self.assertEqual('pending', result.state.key)
        changed = deepcopy(quote)
        changed['total'] = '1.00'
        with self.assertRaises(DomainError):
            builder.pricing(changed).build(self.now)

    def test_builder_returns_independent_snapshots(self):
        quote = self.catalog.quote(self.flight(self.now + timedelta(days=10)), 'economy', ['meal'], self.now)
        builder = (ReservationBuilder(self.catalog).passenger('Ana', 'ana@example.com').flight('flight-1', 'economy', 'E01')
                   .services(['meal']).pricing(quote))
        one, two = builder.build(self.now), builder.build(self.now)
        quote['total'] = '1.00'
        one.extras.append('priority')
        self.assertEqual(['meal'], two.extras)
        self.assertNotEqual(one.id, two.id)
        self.assertEqual('125000.01', two.quote['total'])

    def test_strategy_can_be_replaced_without_editing_reservation(self):
        class RevisedEconomy(EconomyPricing):
            multiplier = Decimal('1.1')
        self.catalog.register_strategy(RevisedEconomy(), replace=True)
        quote = self.catalog.quote(self.flight(self.now + timedelta(days=10)), 'economy', [], self.now)
        self.assertEqual('110000.01', quote['fare'])
        with self.assertRaises(DomainError):
            self.catalog.register_strategy(object())
        with self.assertRaises(DomainError):
            self.catalog.register_strategy(RevisedEconomy())

    def test_invalid_money_and_extras(self):
        for invalid in ('NaN', 'Infinity', '-1', '1.001', True, 1.5, None):
            with self.subTest(value=invalid), self.assertRaises(DomainError):
                money(invalid)
        with self.assertRaises(DomainError):
            self.catalog.validate_extras(['meal', 'meal'])
        with self.assertRaises(DomainError):
            self.catalog.validate_extras(['unknown'])


class ApplicationRulesTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.now = datetime(2026, 9, 27, 12, tzinfo=LOCAL_TZ)
        self.app = build_application(self.temp.name, clock=lambda: self.now)
        self.api = self.app.facade
        self.flight = self.api.create_flight('LOCAL1', 'Bogotá', 'Cali', '2026-10-10 15:00', '100000',
                                              {'economy': 2, 'premium': 1, 'first': 1})

    def tearDown(self):
        self.app.close()
        self.temp.cleanup()

    def reserve(self, address='ana@example.com', seat='E01'):
        return self.api.create_reservation('Ana Pérez', address, 'agent@example.com', self.flight['id'],
                                           'economy', seat, [], 'Ventana')

    def test_all_terminal_transitions_forbidden(self):
        reservation = self.reserve()
        key = reservation['id']
        self.api.record_payment(key, reservation['total'], 'PAY-FULL')
        self.api.confirm(key)
        self.api.check_in(key)
        boarded = self.api.board(key)
        self.assertEqual([], boarded['actions'])
        for operation in (
            lambda: self.api.cancel(key, 'Cambio'), lambda: self.api.confirm(key),
            lambda: self.api.upgrade(key, 'premium', 'P01'), lambda: self.api.change_seat(key, 'E02'),
            lambda: self.api.record_payment(key, '1', 'ILLEGAL'), lambda: self.api.record_refund(key, '1', 'ILLEGAL'),
            lambda: self.api.check_in(key), lambda: self.api.board(key),
            lambda: self.api.reschedule_flight(self.flight['id'], '2026-11-10 15:00')):
            with self.assertRaises(DomainError):
                operation()
        self.assertEqual('boarded', self.api.get_reservation(key)['status'])

    def test_operations_reject_departed_but_refund_still_allowed(self):
        reservation = self.reserve()
        key = reservation['id']
        self.api.record_payment(key, '50000', 'PARTIAL')
        self.api.cancel(key, 'No viajará')
        self.now = datetime(2026, 11, 1, tzinfo=LOCAL_TZ)
        result = self.api.record_refund(key, '50000', 'RETURN')
        self.assertEqual('0.00', result['refund_due'])
        for operation in (
            lambda: self.api.quote(self.flight['id'], 'economy', []),
            lambda: self.api.create_reservation('Ana', 'other@example.com', '', self.flight['id'], 'economy', 'E02', []),
            lambda: self.api.reschedule_flight(self.flight['id'], '2026-12-01 12:00')):
            with self.assertRaises(DomainError):
                operation()

    def test_failure_has_no_notification_and_success_fans_out(self):
        reservation = self.reserve()
        self.app.publisher.drain()
        count = len(self.api.notifications())
        self.assertEqual(2, count)
        with self.assertRaises(DomainError):
            self.api.confirm(reservation['id'])
        self.app.publisher.drain()
        self.assertEqual(count, len(self.api.notifications()))
        self.api.mark_notifications_read()
        self.assertTrue(all(n['read'] for n in self.api.notifications()))

    def test_observer_failure_does_not_block_other_observers(self):
        captured = []
        class Failing:
            def update(self, event): raise RuntimeError('secret@example.com')
        class Recording:
            def update(self, event): captured.append(event)
        self.app.publisher.subscribe(Failing())
        self.app.publisher.subscribe(Recording())
        self.reserve()
        self.app.publisher.drain()
        self.assertEqual(1, len(captured))
        traces = str(self.app.events.snapshot())
        self.assertNotIn('secret@example.com', traces)
        self.assertNotIn('Ana Pérez', traces)
        self.assertNotIn('ana@example.com', traces)
        self.assertIn('entrega fallida', traces)

    def test_seat_and_ledger_rollback_preserve_everything(self):
        one = self.reserve()
        two = self.reserve('second@example.com', 'E02')
        before = deepcopy(self.api.get_reservation(one['id']))
        with self.assertRaises(DomainError):
            self.api.change_seat(one['id'], 'E02')
        self.assertEqual(before, self.api.get_reservation(one['id']))
        self.api.record_payment(one['id'], '10000', 'UNIQUE')
        before = deepcopy(self.api.get_reservation(two['id']))
        with self.assertRaises(DomainError):
            self.api.record_payment(two['id'], '10000', 'UNIQUE')
        self.assertEqual(before, self.api.get_reservation(two['id']))
        self.assertEqual(0, self.api.list_flights()[0]['available'] - 2)

    def test_cancelled_has_no_charges_and_seat_reusable(self):
        one = self.reserve()
        self.api.record_payment(one['id'], '10000', 'PAY')
        result = self.api.cancel(one['id'], 'Cambio')
        self.assertEqual('0.00', result['balance'])
        self.assertEqual('10000.00', result['refund_due'])
        with self.assertRaises(DomainError):
            self.api.record_payment(one['id'], '1', 'EXTRA')
        replacement = self.reserve()
        self.assertNotEqual(one['id'], replacement['id'])

    def test_invalid_capacity_and_duplicate_flight_are_atomic(self):
        for counts in ({'economy': True}, {'economy': -1}, {'economy': 61}, {},
                       {'economy': 60, 'premium': 60, 'first': 1}, {'unknown': 2}):
            with self.subTest(counts=counts), self.assertRaises(DomainError):
                self.api.create_flight('NEW', 'A', 'B', '2026-10-01 12:00', '1', counts)
        with self.assertRaises(DomainError):
            self.api.create_flight('local1', 'A', 'B', '2026-10-01 12:00', '1', {'economy': 1})
        self.assertEqual(1, self.api.summary()['flights'])


class SMTPTests(unittest.TestCase):
    def test_smtp_verifies_tls_and_sends_individual_messages(self):
        event = ReservationEvent('id', 'R-123', ('passenger@example.com', 'agent@example.com'),
                                 'Confirmación', 'Contenido', '2026-09-27T00:00:00-05:00')
        with patch('model.infraestructure.notifiers.smtplib.SMTP') as factory:
            smtp = factory.return_value.__enter__.return_value
            EmailNotifier('smtp.example.com', 587, 'sender@example.com', 'user', 'password').update(event)
            self.assertEqual(2, factory.call_count)
            self.assertEqual(2, smtp.starttls.call_count)
            for call in smtp.starttls.call_args_list:
                self.assertTrue(call.kwargs['context'].check_hostname)
            recipients = [str(call.args[0]['To']) for call in smtp.send_message.call_args_list]
            self.assertEqual(list(event.recipients), recipients)
            smtp.login.assert_called_with('user', 'password')

    def test_smtp_failure_does_not_skip_second_recipient(self):
        event = ReservationEvent('id', 'R-123', ('one@example.com', 'two@example.com'), 'Aviso', 'Texto', 'time')
        with patch('model.infraestructure.notifiers.smtplib.SMTP') as factory:
            smtp = factory.return_value.__enter__.return_value
            smtp.send_message.side_effect = [OSError('falló'), None]
            with self.assertRaises(RuntimeError):
                EmailNotifier('smtp.example.com', 587, 'sender@example.com').update(event)
            self.assertEqual(2, smtp.send_message.call_count)

    def test_optional_channel_requires_explicit_valid_config(self):
        with patch.dict('os.environ', {'AIRLINE_SMTP_HOST': 'smtp.example.com', 'AIRLINE_SMTP_FROM': 'x@example.com',
                                      'AIRLINE_SMTP_USER': 'user'}, clear=True), self.assertRaises(DomainError):
            EmailNotifier.from_environment()


if __name__ == '__main__':
    unittest.main()
