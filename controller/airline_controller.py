"""Controlador MVC independiente de Tk: entrada, acciones y proyecciones para la vista."""
from copy import deepcopy
from decimal import Decimal
from model.infraestructure.bootstrap import Application


class AirlineController:
    """La vista nunca recibe la fachada ni la aplicación del modelo.

    Convierte formularios, limita los comandos y publica una nueva instantánea
    después de cada cambio. Las invariantes de negocio siguen en el modelo.
    """

    def __init__(self, application: Application):
        self._application = application
        self._model = application.facade
        self._render = None
        self._event_cursor = 0
        self._history = []
        self._closed = False

    def bind_view(self, render):
        """Conecta una función de presentación, sin importar ninguna GUI."""
        self._render = render

    def cabins(self):
        return self._model.cabins()

    def extras(self):
        return self._model.extras()

    def snapshot(self):
        return {'summary': self._model.summary(), 'flights': self._model.list_flights(),
                'reservations': self._model.list_reservations(), 'notifications': self._model.notifications()}

    def refresh(self):
        data = self.snapshot()
        if self._render:
            self._render(deepcopy(data))
        return data

    def _change(self, operation, *args):
        if self._closed:
            raise ValueError('El controlador está cerrado.')
        result = operation(*args)
        self.refresh()
        return result

    @staticmethod
    def _required(values, key, label):
        value = values.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f'Completa {label}.')
        return value.strip()

    def create_flight(self, values):
        """El formulario entrega texto; la conversión pertenece al controlador."""
        seats = {}
        for key in ('economy', 'premium', 'first'):
            raw = str(values.get(key, '')).strip()
            if not raw.isdecimal():
                raise ValueError('La cantidad de asientos debe ser un número entero no negativo.')
            seats[key] = int(raw)
        return self._change(self._model.create_flight,
                            self._required(values, 'code', 'el código del vuelo'),
                            self._required(values, 'origin', 'el origen'),
                            self._required(values, 'destination', 'el destino'),
                            self._required(values, 'departure', 'la salida'),
                            self._required(values, 'price', 'el precio base'), seats)

    def reschedule_flight(self, flight_id, values):
        return self._change(self._model.reschedule_flight, flight_id,
                            self._required(values, 'departure', 'la nueva salida'))

    def create_reservation(self, values):
        flight_id = self._required(values, 'flight_id', 'un vuelo')
        seat = self._required(values, 'seat', 'un asiento disponible')
        return self._change(self._model.create_reservation,
                            self._required(values, 'name', 'el nombre del pasajero'),
                            self._required(values, 'email', 'el correo del pasajero'),
                            values.get('agent', '').strip(), flight_id,
                            self._required(values, 'cabin', 'una clase'), seat,
                            list(values.get('extras', [])), values.get('preferences', '').strip())

    def list_seats(self, flight_id):
        return self._model.list_seats(flight_id)

    def available_seats(self, flight_id, cabin):
        if not flight_id or not cabin:
            return []
        return [s['label'] for s in self.list_seats(flight_id) if s['available'] and s['cabin'] == cabin]

    def quote(self, flight_id, cabin, extras):
        return self._model.quote(flight_id, cabin, list(extras))

    def list_reservations(self, term='', state='Todas'):
        needle = term.strip().casefold()
        return [row for row in self._model.list_reservations()
                if (state == 'Todas' or row['status_label'] == state)
                and (not needle or needle in ' '.join(str(row[k]) for k in
                     ('code', 'passenger_name', 'flight_code')).casefold())]

    def get_reservation(self, reservation_id):
        row = self._model.get_reservation(reservation_id)
        higher = self.upgrade_choices(row)
        row['ui_actions'] = [a for a in row['actions'] if a != 'upgrade' or higher]
        return row

    def upgrade_choices(self, reservation):
        cabins = self.cabins()
        rank = next(c['rank'] for c in cabins if c['key'] == reservation['cabin'])
        return {c['name']: c['key'] for c in cabins if c['rank'] > rank}

    def upgrade_preview(self, reservation_id, cabin):
        row = self._model.get_reservation(reservation_id)
        quote = self._model.quote_upgrade(reservation_id, cabin)
        return {'quote': quote, 'seats': self.available_seats(row['flight_id'], cabin),
                'balance': str(Decimal(quote['total']) - Decimal(row['paid']))}

    def record_payment(self, reservation_id, values):
        return self._change(self._model.record_payment, reservation_id,
                            self._required(values, 'amount', 'el importe'),
                            self._required(values, 'reference', 'la referencia del comprobante'))

    def record_refund(self, reservation_id, values):
        return self._change(self._model.record_refund, reservation_id,
                            self._required(values, 'amount', 'el importe devuelto'),
                            self._required(values, 'reference', 'la referencia del comprobante'))

    def change_seat(self, reservation_id, values):
        return self._change(self._model.change_seat, reservation_id,
                            self._required(values, 'seat', 'un asiento'))

    def upgrade(self, reservation_id, cabin, values):
        return self._change(self._model.upgrade, reservation_id, cabin,
                            self._required(values, 'seat', 'un asiento de la nueva clase'))

    def cancel(self, reservation_id, values):
        return self._change(self._model.cancel, reservation_id,
                            self._required(values, 'reason', 'el motivo de cancelación'))

    def transition(self, reservation_id, action):
        commands = {'confirm': self._model.confirm, 'check_in': self._model.check_in,
                    'board': self._model.board}
        if action not in commands:
            raise ValueError('Transición de presentación desconocida.')
        return self._change(commands[action], reservation_id)

    def notifications(self):
        return self._model.notifications()

    def mark_notifications_read(self):
        return self._change(self._model.mark_notifications_read)

    def export_reservation(self, reservation_id, path):
        if not path:
            raise ValueError('Selecciona la ruta del comprobante.')
        return self._model.export_reservation(reservation_id, path)

    def poll(self):
        events = self._application.events.snapshot(after=self._event_cursor)
        if events:
            self._event_cursor = events[-1]['id']
            self._history = (self._history + events)[-500:]
        return {'events': deepcopy(self._history), 'events_changed': bool(events),
                'notifications': self.notifications()}

    def close(self):
        if not self._closed:
            self._application.close()
            self._closed = True
            self._render = None
