from model.ports import UnitOfWork, Publisher, EventSink
from uuid import uuid4
from model.domain.entities import Flight
from model.domain.validation import DomainError, future, local_time, money, text
from .common import event_for
from .queries import QueryService


class FlightService:
    def __init__(self, unit_of_work: UnitOfWork, catalog, publisher: Publisher, events: EventSink, clock):
        self._uow, self._catalog, self._publisher = unit_of_work, catalog, publisher
        self._events, self._clock = events, clock

    def create_flight(self, code, origin, destination, departure, base_price, seat_counts):
        now = self._clock()
        code = text(code, 'Código del vuelo', 20).upper()
        origin, destination = text(origin, 'Origen', 60), text(destination, 'Destino', 60)
        if origin.casefold() == destination.casefold():
            raise DomainError('Origen y destino deben ser distintos.')
        cabins = self._catalog.cabins()
        keys = {cabin['key'] for cabin in cabins}
        if not isinstance(seat_counts, dict) or not set(seat_counts).issubset(keys):
            raise DomainError('La capacidad debe especificar cabinas conocidas.')
        counts = {key: seat_counts.get(key, 0) for key in keys}
        if any(type(n) is not int or n < 0 or n > 60 for n in counts.values()) or not 1 <= sum(counts.values()) <= 120:
            raise DomainError('Usa de 0 a 60 asientos por cabina y de 1 a 120 en total.')
        flight = Flight(uuid4().hex, code, origin, destination, future(departure, now), money(base_price, positive=True))
        prefixes = {cabin['key']: cabin['seat_prefix'] for cabin in cabins}
        seats = [{'label': f'{prefixes[cabin]}{n:02}', 'cabin': cabin}
                 for cabin, count in counts.items() for n in range(1, count + 1)]
        with self._uow.transaction() as repo:
            repo.save_flight(flight)
            repo.add_seats(flight.id, seats)
            result = QueryService.describe_flight(repo, flight)
        self._events.add('Repository', 'create_flight', f'Vuelo {flight.id}: catálogo de {len(seats)} asientos guardado.')
        return result

    def reschedule_flight(self, flight_id, departure):
        now = self._clock()
        new_departure = future(departure, now)
        notices = []
        with self._uow.transaction() as repo:
            flight = repo.get_flight(flight_id)
            future(flight.departure, now)
            reservations = [r for r in repo.list_reservations() if r.flight_id == flight_id]
            if any(r.state.is_boarded for r in reservations):
                raise DomainError('Un vuelo con pasajeros abordados no puede reprogramarse.')
            flight.departure = new_departure
            repo.save_flight(flight)
            for reservation in reservations:
                if reservation.state.active:
                    reservation.add_history(local_time(now).isoformat(), 'reschedule', reservation.state.key,
                                            f'Nueva salida: {new_departure.isoformat()}. Tarifa conservada.')
                    repo.save_reservation(reservation)
                    notices.append(event_for(reservation, 'Cambio de horario',
                                             f'el vuelo {flight.code} sale ahora a las {new_departure.isoformat()}.', now))
            result = QueryService.describe_flight(repo, flight)
        self._events.add('Repository', 'reschedule', f'Vuelo {flight_id}: horario actualizado; tarifas existentes conservadas.')
        for notice in notices:
            self._publisher.publish(notice)
        return result

    def quote(self, flight_id, cabin, extras):
        with self._uow.read() as repo:
            flight = repo.get_flight(flight_id)
            result = self._catalog.quote(flight, cabin, extras, self._clock())
        self._events.add('Strategy', 'quote', f'Vuelo {flight_id}: {type(self._catalog.strategy(cabin)).__name__} calculó una cotización.')
        return result
