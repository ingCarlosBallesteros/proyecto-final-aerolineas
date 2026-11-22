from collections import deque
from copy import deepcopy
from threading import RLock, Thread
from queue import Queue
from model.domain.validation import local_time


class EventStore:
    """Trazas técnicas acotadas, sin datos de los pasajeros."""
    def __init__(self, clock):
        self._clock = clock
        self._items = deque(maxlen=3000)
        self._lock = RLock()
        self._next = 1

    def add(self, pattern, action, detail):
        with self._lock:
            self._items.append({'id': self._next, 'time': local_time(self._clock()).isoformat(),
                                'pattern': pattern, 'action': action, 'detail': detail})
            self._next += 1

    def snapshot(self, after=0):
        with self._lock:
            return deepcopy([event for event in self._items if event['id'] > after])


class EventPublisher:
    """Observer: publicación posterior al commit, entrega asíncrona independiente."""
    def __init__(self, events):
        self._events = events
        self._observers = []
        self._queue = Queue()
        self._lock = RLock()
        self._closed = False
        self._thread = Thread(target=self._run, name='reservation-observers', daemon=False)
        self._thread.start()

    def subscribe(self, observer):
        with self._lock:
            if observer not in self._observers:
                self._observers.append(observer)

    def unsubscribe(self, observer):
        with self._lock:
            if observer in self._observers:
                self._observers.remove(observer)

    def publish(self, event):
        with self._lock:
            if self._closed:
                raise RuntimeError('La cola de notificaciones ya está cerrada.')
            self._events.add('Observer', 'enqueue', f'Reserva {event.code}: evento encolado después de confirmar la transacción.')
            self._queue.put((event, tuple(self._observers)))

    def _run(self):
        while True:
            job = self._queue.get()
            try:
                if job is None:
                    return
                event, observers = job
                for observer in observers:
                    try:
                        observer.update(event)
                        self._events.add('Observer', 'deliver', f'{type(observer).__name__}: entrega completada para {event.code}.')
                    except Exception as error:
                        self._events.add('Observer', 'error', f'{type(observer).__name__}: entrega fallida ({type(error).__name__}).')
            finally:
                self._queue.task_done()

    def drain(self):
        self._queue.join()

    def close(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            self._queue.put(None)
        self._thread.join()
