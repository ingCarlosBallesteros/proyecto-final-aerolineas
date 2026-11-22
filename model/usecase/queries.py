"""Consultas y proyecciones para la presentación; no exponen objetos mutables."""
from model.domain.validation import formatted
from model.ports import Repository, UnitOfWork


class QueryService:
    def __init__(self, unit_of_work: UnitOfWork):
        self._uow = unit_of_work

    @staticmethod
    def describe_flight(repo: Repository, flight):
        seats = repo.list_seats(flight.id)
        return flight.to_dict() | {'seats': len(seats), 'available': sum(s['available'] for s in seats)}

    @staticmethod
    def describe(repo: Repository, reservation):
        flight = repo.get_flight(reservation.flight_id)
        return reservation.to_record() | {
            'flight_code': flight.code, 'origin': flight.origin, 'destination': flight.destination,
            'departure': flight.departure.isoformat(), 'status_label': reservation.state.label,
            'total': formatted(reservation.total), 'paid': formatted(reservation.paid),
            'balance': formatted(reservation.balance), 'refunded': formatted(reservation.refunded),
            'refund_due': formatted(reservation.refund_due), 'actions': reservation.actions()}

    def list_flights(self):
        with self._uow.read() as repo:
            return [self.describe_flight(repo, f) for f in repo.list_flights()]

    def list_seats(self, flight_id):
        with self._uow.read() as repo:
            return repo.list_seats(flight_id)

    def get_reservation(self, reservation_id):
        with self._uow.read() as repo:
            return self.describe(repo, repo.get_reservation(reservation_id))

    def list_reservations(self):
        with self._uow.read() as repo:
            return [self.describe(repo, r) for r in repo.list_reservations()]

    def summary(self):
        with self._uow.read() as repo:
            return self.summarize(repo.list_flights(), repo.list_reservations())

    def snapshot(self):
        """Todos los datos operativos pertenecen a la misma transacción de lectura."""
        with self._uow.read() as repo:
            flights = repo.list_flights()
            reservations = repo.list_reservations()
            return {'summary': self.summarize(flights, reservations),
                    'flights': [self.describe_flight(repo, flight) for flight in flights],
                    'reservations': [self.describe(repo, reservation) for reservation in reservations]}

    @staticmethod
    def summarize(flights, items):
        return {'flights': len(flights), 'reservations': len(items),
                    'active': sum(r.state.active for r in items),
                    'confirmed': sum(r.state.is_confirmed for r in items),
                    'pending': sum(r.state.is_pending for r in items),
                    'cancelled': sum(r.state.is_cancelled for r in items),
                    'paid': formatted(sum((r.paid - r.refunded for r in items), 0)),
                    'refund_due': formatted(sum((r.refund_due for r in items), 0))}
