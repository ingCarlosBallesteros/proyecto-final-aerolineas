from model.ports import UnitOfWork, Publisher, EventSink
from uuid import uuid4
from model.domain.validation import DomainError, formatted, future, local_time, money, text
from .common import event_for
from .queries import QueryService


class PaymentService:
    """Registra comprobantes externos; nunca realiza cobros ni transferencias."""
    def __init__(self, unit_of_work: UnitOfWork, publisher: Publisher, events: EventSink, clock):
        self._uow, self._publisher, self._events, self._clock = unit_of_work, publisher, events, clock

    def record_payment(self, reservation_id, amount, reference):
        return self._record(reservation_id, amount, reference, refund=False)

    def record_refund(self, reservation_id, amount, reference):
        return self._record(reservation_id, amount, reference, refund=True)

    def _record(self, reservation_id, amount, reference, *, refund):
        now = self._clock()
        value = money(amount, positive=True)
        reference = text(reference, 'Referencia del comprobante externo', 120)
        kind, title = ('refund', 'Reembolso registrado') if refund else ('payment', 'Pago registrado')
        with self._uow.transaction() as repo:
            reservation = repo.get_reservation(reservation_id)
            if refund:
                reservation.refund()
                limit = reservation.refund_due
            else:
                future(repo.get_flight(reservation.flight_id).departure, now)
                reservation.pay()
                limit = reservation.balance
            if value > limit:
                raise DomainError('El importe supera el saldo disponible para esta operación.')
            item = {'id': uuid4().hex, 'kind': kind, 'amount': formatted(value), 'reference': reference,
                    'time': local_time(now).isoformat()}
            repo.record_ledger(reservation.id, item)
            reservation.payments.append(item)
            reservation.add_history(item['time'], kind, reservation.state.key,
                                    f'{title}: {formatted(value)} COP. Comprobante manual externo.')
            repo.save_reservation(reservation)
            result = QueryService.describe(repo, reservation)
        self._events.add('State', kind, f'{reservation.code}: {reservation.state.label} autorizó el registro contable.')
        self._events.add('Repository', 'ledger', f'{reservation.code}: comprobante externo registrado; no se transfirieron fondos.')
        self._publisher.publish(event_for(reservation, title,
                                          f'{formatted(value)} COP registrados desde un comprobante externo. Esta app no mueve fondos.', now))
        return result
