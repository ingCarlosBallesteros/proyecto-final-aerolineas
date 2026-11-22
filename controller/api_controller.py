"""Adaptador de entrada. Publica operaciones explícitas de la fachada por HTTP."""
from inspect import signature
from controller.ports import ApplicationPort
from model.domain.validation import DomainError


class ApiController:
    def __init__(self, application: ApplicationPort):
        self.application = application
        facade = application.facade
        self.commands = {
            'create_flight': facade.create_flight,
            'reschedule_flight': facade.reschedule_flight,
            'quote': facade.quote,
            'create_reservation': facade.create_reservation,
            'change_seat': facade.change_seat,
            'quote_upgrade': facade.quote_upgrade,
            'upgrade': facade.upgrade,
            'record_payment': facade.record_payment,
            'confirm': facade.confirm,
            'cancel': facade.cancel,
            'record_refund': facade.record_refund,
            'check_in': facade.check_in,
            'board': facade.board,
            'mark_notifications_read': facade.mark_notifications_read,
        }

    def catalog(self):
        facade = self.application.facade
        return {'cabins': facade.cabins(), 'extras': facade.extras()}

    def snapshot(self):
        facade = self.application.facade
        return facade.snapshot() | {'events': self.application.events.snapshot()[-150:]}

    def execute(self, name, payload):
        if name not in self.commands:
            raise KeyError('Operación desconocida.')
        if not isinstance(payload, dict):
            raise DomainError('El cuerpo de la solicitud debe ser un objeto JSON.')
        operation = self.commands[name]
        try:
            signature(operation).bind(**payload)
        except TypeError as error:
            raise DomainError('Los campos enviados no corresponden a esta operación.') from error
        for key, value in payload.items():
            if key not in ('extras', 'seat_counts') and not isinstance(value, str):
                raise DomainError(f'El campo {key} debe ser texto; los importes se envían como decimales exactos.')
        self.application.events.add('HTTP', name, 'Solicitud recibida por el controlador del servidor.')
        result = operation(**payload)
        self.application.events.add('Facade', name, 'Caso de uso completado por el servidor.')
        return result

    def seats(self, flight_id):
        return self.application.facade.list_seats(flight_id)

    def reservation(self, reservation_id):
        return self.application.facade.get_reservation(reservation_id)

    def receipt(self, reservation_id):
        return self.application.facade.render_reservation(reservation_id)
