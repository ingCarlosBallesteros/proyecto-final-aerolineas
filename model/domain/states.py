"""State: permisos y transiciones se resuelven por despacho polimórfico."""
from abc import ABC
from .validation import DomainError


class ReservationState(ABC):
    key = ''
    label = ''
    active = True
    is_pending = False
    is_confirmed = False
    is_cancelled = False
    is_boarded = False

    def _forbidden(self):
        raise DomainError(f'Esta operación no está permitida en estado {self.label}.')

    def modify(self, reservation): self._forbidden()
    def pay(self, reservation): self._forbidden()
    def confirm(self, reservation): self._forbidden()
    def cancel(self, reservation): self._forbidden()
    def check_in(self, reservation): self._forbidden()
    def board(self, reservation): self._forbidden()
    def refund(self, reservation): self._forbidden()
    def actions(self, reservation): return []


class Pending(ReservationState):
    key, label, is_pending = 'pending', 'Pendiente', True

    def modify(self, reservation): pass
    def pay(self, reservation): pass

    def confirm(self, reservation):
        if reservation.balance != 0:
            raise DomainError('La reserva debe estar pagada en su totalidad para confirmar.')
        reservation.state = Confirmed()

    def cancel(self, reservation):
        reservation.state = Cancelled()

    def actions(self, reservation):
        actions = ['upgrade', 'change_seat', 'cancel']
        return (['pay'] if reservation.balance > 0 else ['confirm']) + actions


class Confirmed(ReservationState):
    key, label, is_confirmed = 'confirmed', 'Confirmada', True

    def cancel(self, reservation): reservation.state = Cancelled()
    def check_in(self, reservation): reservation.state = CheckedIn()
    def actions(self, reservation): return ['check_in', 'cancel']


class Cancelled(ReservationState):
    key, label, active, is_cancelled = 'cancelled', 'Cancelada', False, True

    def refund(self, reservation): pass
    def actions(self, reservation): return ['refund'] if reservation.refund_due > 0 else []


class CheckedIn(ReservationState):
    key, label = 'checked_in', 'Check-in realizado'

    def board(self, reservation): reservation.state = Boarded()
    def actions(self, reservation): return ['board']


class Boarded(ReservationState):
    key, label, is_boarded = 'boarded', 'Abordada', True


STATES = {s.key: s for s in (Pending, Confirmed, Cancelled, CheckedIn, Boarded)}


def restore_state(key):
    try:
        return STATES[key]()
    except KeyError as error:
        raise DomainError('Estado persistido desconocido.') from error
