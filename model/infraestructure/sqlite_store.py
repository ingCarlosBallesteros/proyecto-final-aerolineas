"""Persistencia y transacciones: una escritura atómica protege reserva y asiento."""
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
import json
import sqlite3
from model.domain.entities import Flight, Reservation
from model.domain.validation import DomainError, local_time, money


class SQLiteStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self._closed = False
        self._connection = sqlite3.connect(self.path, timeout=10, check_same_thread=False, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute('PRAGMA foreign_keys=ON')
        self._connection.execute('PRAGMA journal_mode=WAL')
        self._connection.executescript('''
            CREATE TABLE IF NOT EXISTS flights (
                id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE COLLATE NOCASE,
                origin TEXT NOT NULL, destination TEXT NOT NULL, departure TEXT NOT NULL, base_price TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS seats (
                flight_id TEXT NOT NULL REFERENCES flights(id), label TEXT NOT NULL, cabin TEXT NOT NULL,
                PRIMARY KEY (flight_id, label)
            );
            CREATE TABLE IF NOT EXISTS reservations (
                id TEXT PRIMARY KEY, code TEXT NOT NULL UNIQUE, flight_id TEXT NOT NULL REFERENCES flights(id),
                passenger_email TEXT NOT NULL, status TEXT NOT NULL, data TEXT NOT NULL
            );
            CREATE UNIQUE INDEX IF NOT EXISTS one_active_passenger
                ON reservations (flight_id, passenger_email) WHERE status <> 'cancelled';
            CREATE TABLE IF NOT EXISTS allocations (
                flight_id TEXT NOT NULL, seat TEXT NOT NULL, reservation_id TEXT NOT NULL UNIQUE REFERENCES reservations(id),
                PRIMARY KEY (flight_id, seat), FOREIGN KEY(flight_id,seat) REFERENCES seats(flight_id,label)
            );
            CREATE TABLE IF NOT EXISTS ledger (
                id TEXT PRIMARY KEY, reservation_id TEXT NOT NULL REFERENCES reservations(id),
                kind TEXT NOT NULL, amount TEXT NOT NULL, reference TEXT NOT NULL UNIQUE, time TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT NOT NULL, recipient TEXT NOT NULL,
                title TEXT NOT NULL, message TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0
            );
            PRAGMA user_version=1;
        ''')

    @contextmanager
    def transaction(self):
        with self._scope('BEGIN IMMEDIATE') as repository:
            yield repository

    @contextmanager
    def read(self):
        with self._scope('BEGIN') as repository:
            yield repository

    @contextmanager
    def _scope(self, begin):
        with self._lock:
            try:
                self._connection.execute(begin)
                yield self
                self._connection.execute('COMMIT')
            except Exception as error:
                if self._connection.in_transaction:
                    self._connection.execute('ROLLBACK')
                if isinstance(error, sqlite3.IntegrityError):
                    raise DomainError('Conflicto: asiento ocupado, pasajero ya reservado, código o comprobante duplicado.') from error
                raise

    def get_flight(self, flight_id):
        with self._lock:
            row = self._connection.execute('SELECT * FROM flights WHERE id=?', (flight_id,)).fetchone()
        if row is None:
            raise DomainError('Vuelo no encontrado.')
        return self._flight(row)

    @staticmethod
    def _flight(row):
        return Flight(row['id'], row['code'], row['origin'], row['destination'], local_time(row['departure']), money(row['base_price']))

    def save_flight(self, flight):
        data = flight.to_dict()
        with self._lock:
            self._connection.execute('''INSERT INTO flights (id,code,origin,destination,departure,base_price)
                VALUES (:id,:code,:origin,:destination,:departure,:base_price)
                ON CONFLICT(id) DO UPDATE SET departure=excluded.departure''', data)

    def list_flights(self):
        with self._lock:
            return [self._flight(row) for row in self._connection.execute('SELECT * FROM flights ORDER BY departure,code').fetchall()]

    def add_seats(self, flight_id, seats):
        with self._lock:
            self._connection.executemany('INSERT INTO seats (flight_id,label,cabin) VALUES (?,?,?)',
                                         [(flight_id, s['label'], s['cabin']) for s in seats])

    def list_seats(self, flight_id):
        self.get_flight(flight_id)
        with self._lock:
            rows = self._connection.execute('''SELECT s.label,s.cabin,a.reservation_id FROM seats s
                LEFT JOIN allocations a ON a.flight_id=s.flight_id AND a.seat=s.label
                WHERE s.flight_id=? ORDER BY s.cabin,s.label''',
                (flight_id,)).fetchall()
        return [{'label': r['label'], 'cabin': r['cabin'], 'available': r['reservation_id'] is None,
                 'reservation_id': r['reservation_id']} for r in rows]

    def get_reservation(self, reservation_id):
        with self._lock:
            row = self._connection.execute('SELECT data FROM reservations WHERE id=?', (reservation_id,)).fetchone()
        if row is None:
            raise DomainError('Reserva no encontrada.')
        return Reservation.from_record(json.loads(row['data']))

    def save_reservation(self, reservation):
        with self._lock:
            self._connection.execute('''INSERT INTO reservations (id,code,flight_id,passenger_email,status,data)
                VALUES (?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status,data=excluded.data''',
                (reservation.id, reservation.code, reservation.flight_id, reservation.passenger_email,
                 reservation.state.key, json.dumps(reservation.to_record(), ensure_ascii=False)))

    def list_reservations(self):
        with self._lock:
            rows = self._connection.execute('SELECT data FROM reservations ORDER BY rowid DESC').fetchall()
        return [Reservation.from_record(json.loads(row['data'])) for row in rows]

    def allocate(self, reservation):
        with self._lock:
            row = self._connection.execute('SELECT cabin FROM seats WHERE flight_id=? AND label=?',
                                            (reservation.flight_id, reservation.seat)).fetchone()
            if row is None or row['cabin'] != reservation.cabin:
                raise DomainError('El asiento no pertenece a la cabina seleccionada.')
            self._connection.execute('INSERT INTO allocations (flight_id,seat,reservation_id) VALUES (?,?,?)',
                                     (reservation.flight_id, reservation.seat, reservation.id))

    def release(self, reservation_id):
        with self._lock:
            self._connection.execute('DELETE FROM allocations WHERE reservation_id=?', (reservation_id,))

    def record_ledger(self, reservation_id, item):
        with self._lock:
            self._connection.execute('INSERT INTO ledger (id,reservation_id,kind,amount,reference,time) VALUES (?,?,?,?,?,?)',
                (item['id'], reservation_id, item['kind'], item['amount'], item['reference'], item['time']))

    def add_notification(self, event, recipient):
        with self._lock:
            self._connection.execute('INSERT INTO notifications (time,recipient,title,message) VALUES (?,?,?,?)',
                                     (event.time, recipient, event.title, event.message))

    def notifications(self):
        with self._lock:
            rows = self._connection.execute('SELECT * FROM notifications ORDER BY id DESC').fetchall()
        return [dict(row) | {'read': bool(row['read'])} for row in rows]

    def mark_notifications_read(self):
        with self._lock:
            self._connection.execute('UPDATE notifications SET read=1 WHERE read=0')

    def close(self):
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True
