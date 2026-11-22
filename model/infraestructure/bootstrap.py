"""Composition root: une dominio, puertos y adaptadores sin acoplar la UI."""
from datetime import datetime
from pathlib import Path
from threading import RLock
from model.domain.pricing import PricingCatalog
from model.domain.validation import LOCAL_TZ
from model.usecase.facade import ReservationFacade
from model.usecase.flights import FlightService
from model.usecase.payments import PaymentService
from model.usecase.queries import QueryService
from model.usecase.reservations import ReservationService
from .events import EventPublisher, EventStore
from .html_export import HTMLReservationExporter
from .notifiers import AppNotifier, EmailNotifier
from .sqlite_store import SQLiteStore


class Application:
    def __init__(self, facade, events, store, publisher):
        self.facade, self.events = facade, events
        self.store, self.publisher = store, publisher
        self._closed, self._lock = False, RLock()

    def close(self):
        with self._lock:
            if self._closed:
                return
            self.publisher.close()  # La cola se drena antes de cerrar la conexión.
            self.store.close()
            self._closed = True


def build_application(data_dir, *, enable_email=False, clock=None, catalog=None):
    clock = clock or (lambda: datetime.now(LOCAL_TZ))
    email_notifier = EmailNotifier.from_environment() if enable_email else None
    directory = Path(data_dir).expanduser().resolve()
    store = SQLiteStore(directory / 'reservas.sqlite3')
    events = EventStore(clock)
    publisher = EventPublisher(events)
    publisher.subscribe(AppNotifier(store))
    if email_notifier:
        publisher.subscribe(email_notifier)
    catalog = catalog or PricingCatalog()
    queries = QueryService(store)
    facade = ReservationFacade(FlightService(store, catalog, publisher, events, clock),
                               ReservationService(store, catalog, publisher, events, clock),
                               PaymentService(store, publisher, events, clock), queries, catalog, store,
                               HTMLReservationExporter(), events)
    events.add('Repository', 'open', 'SQLite abierto; datos locales recuperados y observadores listos.')
    return Application(facade, events, store, publisher)
