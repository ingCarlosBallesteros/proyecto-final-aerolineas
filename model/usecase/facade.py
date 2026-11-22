"""Punto de entrada fino: delega reglas a casos de uso especializados."""
from model.ports import NotificationStore, ReceiptExporter


class ReservationFacade:
    def __init__(self, flights, reservations, payments, queries, catalog, notification_store: NotificationStore, exporter: ReceiptExporter, events):
        self._flights, self._reservations, self._payments = flights, reservations, payments
        self._queries, self._catalog, self._notifications = queries, catalog, notification_store
        self._exporter, self._events = exporter, events

    def summary(self): return self._queries.summary()
    def snapshot(self):
        return self._queries.snapshot() | {'notifications': self.notifications()}
    def cabins(self): return self._catalog.cabins()
    def extras(self): return self._catalog.extras()
    def create_flight(self, code, origin, destination, departure, base_price, seat_counts):
        return self._flights.create_flight(code, origin, destination, departure, base_price, seat_counts)
    def list_flights(self): return self._queries.list_flights()
    def list_seats(self, flight_id): return self._queries.list_seats(flight_id)
    def reschedule_flight(self, flight_id, departure): return self._flights.reschedule_flight(flight_id, departure)
    def quote(self, flight_id, cabin, extras): return self._flights.quote(flight_id, cabin, extras)
    def create_reservation(self, passenger_name, passenger_email, agent_email, flight_id, cabin, seat, extras, preferences=''):
        return self._reservations.create_reservation(passenger_name, passenger_email, agent_email, flight_id, cabin, seat, extras, preferences)
    def list_reservations(self): return self._queries.list_reservations()
    def get_reservation(self, reservation_id): return self._queries.get_reservation(reservation_id)
    def change_seat(self, reservation_id, seat): return self._reservations.change_seat(reservation_id, seat)
    def quote_upgrade(self, reservation_id, cabin): return self._reservations.quote_upgrade(reservation_id, cabin)
    def upgrade(self, reservation_id, cabin, seat): return self._reservations.upgrade(reservation_id, cabin, seat)
    def record_payment(self, reservation_id, amount, reference): return self._payments.record_payment(reservation_id, amount, reference)
    def confirm(self, reservation_id): return self._reservations.confirm(reservation_id)
    def cancel(self, reservation_id, reason): return self._reservations.cancel(reservation_id, reason)
    def record_refund(self, reservation_id, amount, reference): return self._payments.record_refund(reservation_id, amount, reference)
    def check_in(self, reservation_id): return self._reservations.check_in(reservation_id)
    def board(self, reservation_id): return self._reservations.board(reservation_id)
    def notifications(self): return self._notifications.notifications()
    def mark_notifications_read(self): return self._notifications.mark_notifications_read()
    def render_reservation(self, reservation_id):
        return self._exporter.render(self._queries.get_reservation(reservation_id))

    def export_reservation(self, reservation_id, path):
        result = self._exporter.export(self._queries.get_reservation(reservation_id), path)
        self._events.add('Repository', 'export', f'Reserva {reservation_id}: comprobante local HTML exportado.')
        return result
