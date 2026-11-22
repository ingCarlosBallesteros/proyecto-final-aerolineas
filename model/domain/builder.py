"""Construcción fluida: no se publica ninguna reserva incompleta."""
from copy import deepcopy
from uuid import uuid4
from .entities import Reservation
from .validation import DomainError, email, money, text, local_time


class ReservationBuilder:
    def __init__(self, catalog):
        self._catalog = catalog
        self._data = {}

    def passenger(self, name, address, agent=''):
        self._data.update(passenger_name=text(name, 'Nombre del pasajero'),
                          passenger_email=email(address), agent_email=email(agent, optional=True))
        return self

    def flight(self, flight_id, cabin, seat):
        self._catalog.strategy(cabin)
        self._data.update(flight_id=text(flight_id, 'Identificador del vuelo'), cabin=cabin,
                          seat=text(seat, 'Asiento', 10).upper())
        return self

    def services(self, extras, preferences=''):
        self._data.update(extras=self._catalog.validate_extras(extras),
                          preferences=text(preferences, 'Preferencias', 500, optional=True))
        return self

    def pricing(self, quote):
        if not isinstance(quote, dict) or quote.get('currency') != 'COP':
            raise DomainError('Cotización inválida.')
        money(quote.get('total'), positive=True)
        self._data['quote'] = deepcopy(quote)
        return self

    def build(self, now):
        required = {'passenger_name', 'passenger_email', 'agent_email', 'flight_id', 'cabin', 'seat',
                    'extras', 'preferences', 'quote'}
        if set(self._data) != required:
            raise DomainError('La reserva está incompleta: faltan pasajero, vuelo, servicios o precio.')
        self._catalog.validate_quote(self._data['quote'], self._data['cabin'], self._data['extras'])
        reservation_id = uuid4().hex
        data = deepcopy(self._data)
        result = Reservation(id=reservation_id, code='R-' + reservation_id[:10].upper(),
                             created_at=local_time(now).isoformat(), **data)
        result.add_history(result.created_at, 'create', '', 'Reserva creada; asiento asignado.')
        return result
