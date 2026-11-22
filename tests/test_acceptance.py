"""Aceptación independiente de la API: datos reales en SQLite, sin red externa.

Cada prueba crea su propia base temporal y reloj. Los comprobantes son registros
manuales de prueba; ninguna prueba cobra dinero ni envía correos.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch
import os
import time
import unittest

from model.infraestructure.bootstrap import build_application

TZ = timezone(timedelta(hours=-5))


class AirlineAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory(prefix="airline-acceptance-")
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name)
        self.now = datetime(2026, 5, 1, 10, 0, tzinfo=TZ)
        self.apps = []
        self.app = self.open_app()
        self.api = self.app.facade
        self.flight = self.api.create_flight(
            "TEST-101", "Bogotá", "Medellín", "2026-06-01 09:00",
            "100000.00", {"economy": 4, "premium": 2, "first": 1},
        )

    def open_app(self):
        app = build_application(self.path, clock=lambda: self.now)
        self.apps.append(app)
        self.addCleanup(app.close)
        return app

    def reserve(self, *, api=None, email="pasajero@example.invalid", cabin="economy", seat="E01", extras=None, name="Pasajero de prueba", preferences=""):
        return (api or self.api).create_reservation(
            name, email, "agente@example.invalid", self.flight["id"], cabin,
            seat, [] if extras is None else extras, preferences,
        )

    def pay_all(self, reservation, reference="COMPROBANTE-01"):
        return self.api.record_payment(reservation["id"], reservation["balance"], reference)

    def wait_notifications(self, predicate, timeout=4):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            rows = self.api.notifications()
            if predicate(rows):
                return rows
            time.sleep(0.01)
        self.fail("Observer no entregó las notificaciones esperadas dentro del plazo.")

    def seat(self, label):
        return next(row for row in self.api.list_seats(self.flight["id"]) if row["label"] == label)

    def test_initial_summary_has_exact_zero_balances_without_reservations(self):
        summary = self.api.summary()
        self.assertEqual(summary["flights"], 1)
        for key in ("reservations", "active", "confirmed", "pending", "cancelled"):
            self.assertEqual(summary[key], 0)
        self.assertEqual(summary["paid"], "0.00")
        self.assertEqual(summary["refund_due"], "0.00")

    def test_fixed_clock_pricing_uses_calendar_days_and_exact_decimals(self):
        quote = self.api.quote(self.flight["id"], "economy", ["baggage", "meal"])
        self.assertEqual(quote["advance_days"], 31)
        self.assertEqual(Decimal(quote["season_multiplier"]), Decimal("1.2"))
        self.assertEqual(Decimal(quote["advance_multiplier"]), Decimal("0.9"))
        self.assertEqual(quote["fare"], "108000.00")
        self.assertEqual(quote["extras_total"], "85000.00")
        self.assertEqual(quote["total"], "193000.00")
        self.assertEqual(quote["currency"], "COP")
        self.assertEqual(self.api.quote(self.flight["id"], "premium", [])["total"], "172800.00")
        self.assertEqual(self.api.quote(self.flight["id"], "first", [])["total"], "270000.00")

    def test_anticipation_boundaries_and_half_up_rounding(self):
        for days, expected in [(6, "115000.00"), (7, "100000.00"), (29, "100000.00"), (30, "90000.00")]:
            departure = (self.now + timedelta(days=days)).isoformat()
            flight = self.api.create_flight(f"DAYS-{days}", "A", "B", departure, "100000.00", {"economy": 1, "premium": 0, "first": 0})
            self.assertEqual(self.api.quote(flight["id"], "economy", [])["total"], expected)
        flight = self.api.create_flight("HALF-UP", "A", "B", "2026-05-07 10:00", "0.10", {"economy": 1})
        self.assertEqual(self.api.quote(flight["id"], "economy", [])["fare"], "0.12")

    def test_offset_departure_uses_local_calendar_for_season_and_anticipation(self):
        flight = self.api.create_flight("UTC-TIME", "A", "B", "2026-06-01T02:00:00+00:00", "100000.00", {"economy": 1})
        self.assertEqual(flight["departure"], "2026-05-31T21:00:00-05:00")
        quote = self.api.quote(flight["id"], "economy", [])
        self.assertEqual(quote["advance_days"], 30)
        self.assertEqual(Decimal(quote["season_multiplier"]), Decimal("1"))
        self.assertEqual(quote["total"], "90000.00")

    def test_reopen_recovers_reservation_ledger_history_and_notifications(self):
        reservation = self.reserve(extras=["meal"], preferences="Pasillo si está disponible")
        self.api.record_payment(reservation["id"], "50000.00", "PERSIST-01")
        before = self.api.get_reservation(reservation["id"])
        self.app.close()  # cierre normal drena Observer antes de cerrar SQLite
        replacement = self.open_app()
        after = replacement.facade.get_reservation(reservation["id"])
        for key in ("code", "passenger_email", "seat", "extras", "preferences", "total", "paid", "balance", "quote", "payments", "history"):
            self.assertEqual(after[key], before[key], key)
        self.assertTrue(replacement.facade.notifications())
        self.assertEqual(replacement.facade.summary()["reservations"], 1)
        occupied = next(s for s in replacement.facade.list_seats(self.flight["id"]) if s["label"] == "E01")
        self.assertFalse(occupied["available"])
        self.assertEqual(occupied["reservation_id"], reservation["id"])
        self.assertTrue(list(self.path.rglob("*.sqlite3")))

    def test_cross_application_concurrent_reservation_has_single_winner(self):
        other = self.open_app()
        barrier = Barrier(2)

        def create(api, email):
            barrier.wait(timeout=3)
            try:
                return self.reserve(api=api, email=email)
            except ValueError as exc:
                return exc

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(create, self.api, "uno@example.invalid"),
                       pool.submit(create, other.facade, "dos@example.invalid")]
            results = [future.result(timeout=10) for future in futures]
        winners = [result for result in results if isinstance(result, dict)]
        rejected = [result for result in results if isinstance(result, ValueError)]
        self.assertEqual(len(winners), 1)
        self.assertEqual(len(rejected), 1)
        self.assertEqual(len(self.api.list_reservations()), 1)
        self.assertEqual(self.seat("E01")["reservation_id"], winners[0]["id"])

    def test_same_passenger_cannot_hold_two_active_reservations_for_flight(self):
        original = self.reserve(email="Unique@example.invalid")
        with self.assertRaises(ValueError):
            self.reserve(email="unique@example.invalid", seat="E02")
        self.assertTrue(self.seat("E02")["available"])
        self.assertEqual(len(self.api.list_reservations()), 1)
        self.api.cancel(original["id"], "Cambio de planes")
        self.assertEqual(self.reserve(email="unique@example.invalid", seat="E02")["seat"], "E02")

    def test_failed_seat_change_preserves_every_reservation_field_and_allocation(self):
        original = self.reserve()
        other = self.reserve(email="otro@example.invalid", seat="E02")
        before = self.api.get_reservation(original["id"])
        with self.assertRaises(ValueError):
            self.api.change_seat(original["id"], "E02")
        self.assertEqual(self.api.get_reservation(original["id"]), before)
        self.assertEqual(self.seat("E01")["reservation_id"], original["id"])
        self.assertEqual(self.seat("E02")["reservation_id"], other["id"])
        with self.assertRaises(ValueError):
            self.api.change_seat(original["id"], "P01")
        self.assertEqual(self.api.get_reservation(original["id"]), before)

    def test_failed_upgrade_is_atomic_and_success_preserves_partial_payments(self):
        original = self.reserve(extras=["baggage"])
        occupied = self.reserve(email="premium@example.invalid", cabin="premium", seat="P01")
        self.api.record_payment(original["id"], "50000.00", "UPGRADE-PARTIAL")
        before = self.api.get_reservation(original["id"])
        with self.assertRaises(ValueError):
            self.api.upgrade(original["id"], "premium", "P01")
        self.assertEqual(self.api.get_reservation(original["id"]), before)
        self.assertEqual(self.seat("E01")["reservation_id"], original["id"])
        self.assertEqual(self.seat("P01")["reservation_id"], occupied["id"])
        upgraded = self.api.upgrade(original["id"], "premium", "P02")
        self.assertEqual(upgraded["total"], "232800.00")
        self.assertEqual(upgraded["paid"], "50000.00")
        self.assertEqual(upgraded["balance"], "182800.00")
        self.assertEqual(upgraded["payments"], before["payments"])
        self.assertEqual(upgraded["extras"], ["baggage"])
        self.assertTrue(self.seat("E01")["available"])
        self.assertEqual(self.seat("P02")["reservation_id"], original["id"])
        with self.assertRaises(ValueError):
            self.api.upgrade(original["id"], "economy", "E01")

    def test_upgrade_reuses_original_pricing_snapshot_after_clock_and_flight_change(self):
        reservation = self.reserve(extras=["meal"])
        original_quote = reservation["quote"]
        self.now = datetime(2026, 5, 29, 10, 0, tzinfo=TZ)
        self.api.reschedule_flight(self.flight["id"], "2026-10-15 14:00")
        self.assertEqual(self.api.get_reservation(reservation["id"])["quote"], original_quote)
        quote = self.api.quote_upgrade(reservation["id"], "premium")
        for key in ("base_price", "season_multiplier", "advance_multiplier", "advance_days", "extras_total"):
            self.assertEqual(quote[key], original_quote[key], key)
        self.assertEqual(quote["total"], "197800.00")
        self.assertNotEqual(quote["season_multiplier"], self.api.quote(self.flight["id"], "premium", ["meal"])["season_multiplier"])
        upgraded = self.api.upgrade(reservation["id"], "premium", "P01")
        self.assertEqual(upgraded["quote"], quote)

    def test_invalid_payment_values_and_overpayment_leave_ledger_unchanged(self):
        reservation = self.reserve()
        before = self.api.get_reservation(reservation["id"])
        for amount in ("NaN", "sNaN", "Infinity", "-Infinity", "0", "-1", "108000.01", "1.001", True):
            with self.subTest(amount=amount):
                with self.assertRaises(ValueError):
                    self.api.record_payment(reservation["id"], amount, f"BAD-{amount}")
                self.assertEqual(self.api.get_reservation(reservation["id"]), before)

    def test_receipt_reference_is_unique_globally_and_duplicate_is_atomic(self):
        first = self.reserve()
        second = self.reserve(email="second@example.invalid", seat="E02")
        self.api.record_payment(first["id"], "100.00", "GLOBAL-REF")
        before_second = self.api.get_reservation(second["id"])
        with self.assertRaises(ValueError):
            self.api.record_payment(second["id"], "100.00", "GLOBAL-REF")
        self.assertEqual(self.api.get_reservation(second["id"]), before_second)
        cancelled = self.api.cancel(first["id"], "Cancelación solicitada")
        with self.assertRaises(ValueError):
            self.api.record_refund(first["id"], "50.00", "GLOBAL-REF")
        self.assertEqual(self.api.get_reservation(first["id"]), cancelled)

    def test_state_requires_full_payment_before_confirmation_and_explicit_transitions(self):
        reservation = self.reserve()
        self.assertIn("pay", reservation["actions"])
        self.assertNotIn("check_in", reservation["actions"])
        with self.assertRaises(ValueError):
            self.api.confirm(reservation["id"])
        with self.assertRaises(ValueError):
            self.api.board(reservation["id"])
        paid = self.pay_all(reservation)
        self.assertIn("confirm", paid["actions"])
        self.assertNotIn("pay", paid["actions"])
        confirmed = self.api.confirm(reservation["id"])
        self.assertIn("check_in", confirmed["actions"])
        for action in (lambda: self.api.change_seat(reservation["id"], "E02"),
                       lambda: self.api.upgrade(reservation["id"], "premium", "P01"),
                       lambda: self.api.record_payment(reservation["id"], "1", "LATE-PAY"),
                       lambda: self.api.confirm(reservation["id"])):
            with self.assertRaises(ValueError):
                action()
        self.assertEqual(self.api.get_reservation(reservation["id"]), confirmed)
        checked = self.api.check_in(reservation["id"])
        self.assertIn("board", checked["actions"])
        with self.assertRaises(ValueError):
            self.api.cancel(reservation["id"], "No permitida tras check-in")
        boarded = self.api.board(reservation["id"])
        self.assertEqual(boarded["actions"], [])
        for action in (lambda: self.api.board(reservation["id"]),
                       lambda: self.api.check_in(reservation["id"]),
                       lambda: self.api.cancel(reservation["id"], "No permitida")):
            with self.assertRaises(ValueError):
                action()
        self.assertEqual(self.api.get_reservation(reservation["id"]), boarded)

    def test_cancellation_releases_seat_and_records_refund_due_without_faking_transfer(self):
        reservation = self.reserve()
        self.api.record_payment(reservation["id"], "50000.00", "CANCEL-PAY")
        cancelled = self.api.cancel(reservation["id"], "Cambio de planes")
        self.assertEqual(cancelled["balance"], "0.00")
        self.assertEqual(cancelled["refund_due"], "50000.00")
        self.assertEqual(cancelled["refunded"], "0.00")
        self.assertEqual(len(cancelled["payments"]), 1)
        self.assertEqual(cancelled["actions"], ["refund"])
        self.assertTrue(self.seat("E01")["available"])
        for operation in (lambda: self.api.record_payment(reservation["id"], "1.00", "CANCEL-BAD"),
                          lambda: self.api.confirm(reservation["id"]),
                          lambda: self.api.upgrade(reservation["id"], "premium", "P01")):
            with self.assertRaises(ValueError):
                operation()
        self.assertEqual(self.api.get_reservation(reservation["id"]), cancelled)
        self.now = datetime(2026, 8, 1, 10, 0, tzinfo=TZ)
        refunded = self.api.record_refund(reservation["id"], "20000.00", "MANUAL-REFUND")
        self.assertEqual(refunded["refund_due"], "30000.00")
        self.assertEqual(refunded["refunded"], "20000.00")
        for bad in ("30000.01", "-1", "NaN"):
            with self.assertRaises(ValueError):
                self.api.record_refund(reservation["id"], bad, "BAD-REFUND")
        self.assertEqual(self.api.get_reservation(reservation["id"]), refunded)
        self.assertEqual(self.api.summary()["paid"], "30000.00")
        self.assertEqual(self.api.summary()["refund_due"], "30000.00")

    def test_past_departure_blocks_operations_except_manual_refund(self):
        pending = self.reserve()
        confirmed = self.reserve(email="confirmed@example.invalid", seat="E02")
        self.pay_all(confirmed, "TEMPORAL-PAID")
        self.api.confirm(confirmed["id"])
        self.now = datetime(2026, 6, 2, 10, 0, tzinfo=TZ)
        operations = [lambda: self.api.record_payment(pending["id"], "1", "TOO-LATE"),
                      lambda: self.api.change_seat(pending["id"], "E03"),
                      lambda: self.api.cancel(pending["id"], "Demasiado tarde"),
                      lambda: self.api.check_in(confirmed["id"]),
                      lambda: self.reserve(email="late@example.invalid", seat="E03")]
        for action in operations:
            with self.assertRaises(ValueError):
                action()

    def test_boarded_reservation_prevents_rescheduling_atomically(self):
        reservation = self.reserve()
        self.pay_all(reservation)
        self.api.confirm(reservation["id"])
        self.api.check_in(reservation["id"])
        self.api.board(reservation["id"])
        before = self.api.list_flights()
        with self.assertRaises(ValueError):
            self.api.reschedule_flight(self.flight["id"], "2026-08-01 09:00")
        self.assertEqual(self.api.list_flights(), before)

    def test_observer_notifications_only_follow_committed_changes(self):
        reservation = self.reserve()
        self.wait_notifications(lambda rows: len(rows) >= 2)
        self.app.close()
        replacement = self.open_app()
        self.api = replacement.facade
        before = self.api.notifications()
        self.assertEqual({row["recipient"] for row in before}, {"pasajero@example.invalid", "agente@example.invalid"})
        with self.assertRaises(ValueError):
            self.api.record_payment(reservation["id"], "999999.00", "REJECTED-PAY")
        replacement.close()
        final = self.open_app()
        self.api = final.facade
        self.assertEqual(self.api.notifications(), before)
        self.api.record_payment(reservation["id"], "100.00", "POST-COMMIT")
        self.wait_notifications(lambda rows: len(rows) > len(before))
        self.assertEqual(self.api.get_reservation(reservation["id"])["paid"], "100.00")

    def test_optional_email_uses_verified_starttls_and_individual_recipients(self):
        values = {"AIRLINE_SMTP_HOST": "smtp.example.invalid", "AIRLINE_SMTP_PORT": "587",
                  "AIRLINE_SMTP_FROM": "remitente@example.invalid", "AIRLINE_SMTP_USER": "local-test",
                  "AIRLINE_SMTP_PASSWORD": "only-a-test-not-a-real-secret"}
        with patch.dict(os.environ, values), patch("smtplib.SMTP") as smtp:
            emailed = build_application(self.path, clock=lambda: self.now, enable_email=True)
            self.addCleanup(emailed.close)
            try:
                self.reserve(api=emailed.facade)
            finally:
                emailed.close()  # drena el envío mientras la conexión sigue sustituida
            connection = smtp.return_value.__enter__.return_value
            self.assertTrue(connection.starttls.called)
            context = connection.starttls.call_args.kwargs["context"]
            self.assertTrue(context.check_hostname)
            messages = [call.args[0] for call in connection.send_message.call_args_list]
            self.assertEqual({str(message["To"]) for message in messages},
                             {"pasajero@example.invalid", "agente@example.invalid"})
            self.assertEqual(len(messages), 2)
            self.assertTrue(connection.login.called)

    def test_export_escapes_passenger_content_and_states_local_document_scope(self):
        reservation = self.reserve(name='<script>alert("x")</script>', preferences='<img src=x onerror="boom">')
        path = self.path / "reserva.html"
        returned = self.api.export_reservation(reservation["id"], path)
        self.assertEqual(Path(returned), path.resolve())
        html = path.read_text(encoding="utf-8")
        self.assertNotIn('<script>alert("x")</script>', html)
        self.assertNotIn('<img src=x onerror="boom">', html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("&lt;img", html)
        self.assertIn("no es un boleto", html.casefold())
        self.assertIn("108000", html.replace(",", "").replace(".", ""))

    def test_returned_values_are_detached_and_event_trace_excludes_personal_content(self):
        reservation = self.reserve(name="PERSONAL-NAME-ABC", email="personal-marker@example.invalid", preferences="PREFERENCE-SECRET-ABC")
        reservation["extras"].append("priority")
        reservation["quote"]["total"] = "0.00"
        reservation["history"].clear()
        fresh = self.api.get_reservation(reservation["id"])
        self.assertEqual(fresh["extras"], [])
        self.assertEqual(fresh["total"], "108000.00")
        self.assertTrue(fresh["history"])
        traces = str(self.app.events.snapshot())
        for private in ("PERSONAL-NAME-ABC", "personal-marker@example.invalid", "PREFERENCE-SECRET-ABC"):
            self.assertNotIn(private, traces)

    def test_builder_validation_leaves_no_partial_reservation_or_seat_claim(self):
        for options in ({"name": ""}, {"email": "correo-invalido"}, {"extras": ["meal", "meal"]}, {"extras": ["unknown"]}, {"cabin": "first", "seat": "E01"}):
            with self.subTest(options=options):
                with self.assertRaises(ValueError):
                    self.reserve(**options)
                self.assertEqual(self.api.list_reservations(), [])
                self.assertTrue(all(row["available"] for row in self.api.list_seats(self.flight["id"])))

    def test_flight_validation_rejects_invalid_money_capacity_and_duplicate_code(self):
        invalid = [
            ("BAD-NAN", "NaN", {"economy": 1}),
            ("BAD-INF", "Infinity", {"economy": 1}),
            ("BAD-ZERO", "0", {"economy": 1}),
            ("BAD-PRECISION", "0.001", {"economy": 1}),
            ("BAD-CAPACITY", "100", {"economy": 61}),
            ("BAD-FRACTION", "100", {"economy": 1.5}),
            ("BAD-EMPTY", "100", {"economy": 0, "premium": 0, "first": 0}),
            ("BAD-TOTAL", "100", {"economy": 60, "premium": 60, "first": 1}),
            ("test-101", "100", {"economy": 1}),
        ]
        before = self.api.list_flights()
        for code, price, seats in invalid:
            with self.subTest(code=code):
                with self.assertRaises(ValueError):
                    self.api.create_flight(code, "A", "B", "2026-06-15 10:00", price, seats)
                self.assertEqual(self.api.list_flights(), before)


if __name__ == "__main__":
    unittest.main()
