from model.ports import UnitOfWork, Publisher, EventSink
from model.domain.builder import ReservationBuilder
from model.domain.validation import future, local_time, text
from .common import event_for
from .queries import QueryService


class ReservationService:
    def __init__(self, unit_of_work: UnitOfWork, catalog, publisher: Publisher, events: EventSink, clock):
        self._uow, self._catalog, self._publisher = unit_of_work, catalog, publisher
        self._events, self._clock = events, clock

    def create_reservation(self, passenger_name, passenger_email, agent_email, flight_id, cabin, seat, extras, preferences=''):
        now = self._clock()
        with self._uow.transaction() as repo:
            flight = repo.get_flight(flight_id)
            quote = self._catalog.quote(flight, cabin, extras, now)
            reservation = (ReservationBuilder(self._catalog).passenger(passenger_name, passenger_email, agent_email)
                           .flight(flight_id, cabin, seat).services(extras, preferences).pricing(quote).build(now))
            repo.save_reservation(reservation)
            repo.allocate(reservation)
            result = QueryService.describe(repo, reservation)
        self._events.add('Strategy', 'price_snapshot', f'{reservation.code}: tarifa calculada y congelada.')
        self._events.add('Builder', 'build', f'{reservation.code}: pasajero, vuelo, cabina, servicios y precio validados.')
        self._events.add('Repository', 'commit', f'{reservation.code}: reserva y ocupación del asiento guardadas atómicamente.')
        self._publisher.publish(event_for(reservation, 'Reserva pendiente',
                                          f'reserva creada en estado pendiente. Total {quote["total"]} COP; aún sin confirmar.', now))
        return result

    def quote_upgrade(self, reservation_id, cabin):
        with self._uow.transaction() as repo:
            reservation = repo.get_reservation(reservation_id)
            future(repo.get_flight(reservation.flight_id).departure, self._clock())
            reservation.modify()
            return self._catalog.upgrade_quote(reservation.quote, reservation.cabin, cabin, reservation.extras)

    def change_seat(self, reservation_id, seat):
        return self._modify(reservation_id, text(seat, 'Asiento', 10).upper())

    def upgrade(self, reservation_id, cabin, seat):
        return self._modify(reservation_id, text(seat, 'Asiento', 10).upper(), cabin)

    def _modify(self, reservation_id, seat, cabin=None):
        now = self._clock()
        action = 'upgrade' if cabin is not None else 'change_seat'
        with self._uow.transaction() as repo:
            reservation = repo.get_reservation(reservation_id)
            future(repo.get_flight(reservation.flight_id).departure, now)
            reservation.modify()
            if cabin is not None:
                reservation.quote = self._catalog.upgrade_quote(reservation.quote, reservation.cabin, cabin, reservation.extras)
                reservation.cabin = cabin
            reservation.seat = seat
            repo.release(reservation.id)
            repo.allocate(reservation)
            reservation.add_history(local_time(now).isoformat(), action, reservation.state.key,
                                    f'Cabina {reservation.cabin}; asiento {seat}.')
            repo.save_reservation(reservation)
            result = QueryService.describe(repo, reservation)
        self._events.add('State', action, f'{reservation.code}: Pending autorizó la modificación.')
        self._events.add('Strategy' if cabin is not None else 'Repository', action,
                         f'{reservation.code}: asiento actualizado de forma atómica; factores originales conservados.')
        self._publisher.publish(event_for(reservation, 'Reserva actualizada',
                                          f'asiento {seat}, cabina {reservation.cabin}; total {result["total"]} COP.', now))
        return result

    def confirm(self, reservation_id):
        return self._transition(reservation_id, 'confirm', 'Reserva confirmada', 'Confirmación registrada.')

    def cancel(self, reservation_id, reason):
        reason = text(reason, 'Motivo de cancelación', 500)
        return self._transition(reservation_id, 'cancel', 'Reserva cancelada',
                                f'Cancelación: {reason}. Los reembolsos se registran por separado.')

    def check_in(self, reservation_id):
        return self._transition(reservation_id, 'check_in', 'Check-in registrado',
                                'Check-in local registrado; no es un pase de abordar de aerolínea.')

    def board(self, reservation_id):
        return self._transition(reservation_id, 'board', 'Abordaje registrado', 'Abordaje local registrado por el operador.')

    def _transition(self, reservation_id, action, title, detail):
        now = self._clock()
        with self._uow.transaction() as repo:
            reservation = repo.get_reservation(reservation_id)
            future(repo.get_flight(reservation.flight_id).departure, now)
            before = reservation.state.key
            getattr(reservation, action)()
            if not reservation.state.active:
                repo.release(reservation.id)
            reservation.add_history(local_time(now).isoformat(), action, before, detail)
            repo.save_reservation(reservation)
            result = QueryService.describe(repo, reservation)
        self._events.add('State', action, f'{reservation.code}: {before} → {reservation.state.key}.')
        self._events.add('Repository', 'commit', f'{reservation.code}: cambio de estado confirmado en SQLite.')
        self._publisher.publish(event_for(reservation, title, detail, now))
        return result
