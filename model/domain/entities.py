from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from copy import deepcopy
from .states import Pending, ReservationState, restore_state
from .validation import ZERO, formatted, local_time


@dataclass
class Flight:
    id: str
    code: str
    origin: str
    destination: str
    departure: datetime
    base_price: Decimal

    def to_dict(self):
        return {'id': self.id, 'code': self.code, 'origin': self.origin, 'destination': self.destination,
                'departure': local_time(self.departure).isoformat(), 'base_price': formatted(self.base_price)}


@dataclass
class Reservation:
    id: str
    code: str
    passenger_name: str
    passenger_email: str
    agent_email: str
    flight_id: str
    cabin: str
    seat: str
    extras: list
    preferences: str
    quote: dict
    created_at: str
    state: ReservationState = field(default_factory=Pending)
    payments: list = field(default_factory=list)
    history: list = field(default_factory=list)

    @property
    def total(self): return Decimal(self.quote['total'])
    @property
    def paid(self): return sum((Decimal(p['amount']) for p in self.payments if p['kind'] == 'payment'), ZERO)
    @property
    def refunded(self): return sum((Decimal(p['amount']) for p in self.payments if p['kind'] == 'refund'), ZERO)
    @property
    def balance(self): return ZERO if self.state.is_cancelled else self.total - self.paid
    @property
    def refund_due(self): return self.paid - self.refunded if self.state.is_cancelled else ZERO

    def modify(self): self.state.modify(self)
    def pay(self): self.state.pay(self)
    def confirm(self): self.state.confirm(self)
    def cancel(self): self.state.cancel(self)
    def check_in(self): self.state.check_in(self)
    def board(self): self.state.board(self)
    def refund(self): self.state.refund(self)
    def actions(self): return self.state.actions(self)

    def add_history(self, time, action, before, detail):
        self.history.append({'time': time, 'action': action, 'from_state': before,
                             'to_state': self.state.key, 'detail': detail})

    def to_record(self):
        return deepcopy({key: getattr(self, key) for key in (
            'id', 'code', 'passenger_name', 'passenger_email', 'agent_email', 'flight_id',
            'cabin', 'seat', 'extras', 'preferences', 'quote', 'created_at', 'payments', 'history')}
            | {'status': self.state.key})

    @classmethod
    def from_record(cls, record):
        data = deepcopy(record)
        data['state'] = restore_state(data.pop('status'))
        return cls(**data)


@dataclass(frozen=True)
class ReservationEvent:
    reservation_id: str
    code: str
    recipients: tuple
    title: str
    message: str
    time: str
