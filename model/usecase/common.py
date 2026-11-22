from model.domain.entities import ReservationEvent
from model.domain.validation import local_time


def event_for(reservation, title, message, now):
    recipients = tuple(dict.fromkeys(x for x in (reservation.passenger_email, reservation.agent_email) if x))
    return ReservationEvent(reservation.id, reservation.code, recipients, title,
                            f'{reservation.code}: {message}', local_time(now).isoformat())
