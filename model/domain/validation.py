"""Validaciones del dominio, independientes de Tk, SQLite y canales de aviso."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

LOCAL_TZ = timezone(timedelta(hours=-5))
CENT = Decimal('0.01')
ZERO = Decimal('0.00')


class DomainError(ValueError):
    pass


def text(value, label, maximum=120, *, optional=False):
    if not isinstance(value, str):
        raise DomainError(f'{label}: se necesita texto.')
    value = value.strip()
    if (not value and not optional) or len(value) > maximum or any(ord(c) < 32 for c in value):
        raise DomainError(f'{label}: longitud válida de {0 if optional else 1} a {maximum} caracteres, sin controles.')
    return value


def email(value, *, optional=False):
    value = text(value, 'Correo', 254, optional=optional).lower()
    if not value and optional:
        return value
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
        raise DomainError('Introduce un correo válido.')
    return value


def money(value, *, positive=False):
    if isinstance(value, (bool, float)):
        raise DomainError('El importe debe ser un decimal exacto (por ejemplo, 150000.00).')
    try:
        amount = Decimal(value)
        if not amount.is_finite() or amount < 0 or amount > Decimal('1000000000000'):
            raise DomainError('El importe debe ser finito y estar entre 0 y 1000000000000 COP.')
        if amount != amount.quantize(CENT, rounding=ROUND_HALF_UP):
            raise DomainError('El importe admite como máximo dos decimales.')
        if positive and amount <= 0:
            raise DomainError('El importe debe ser mayor que cero.')
        return amount.quantize(CENT)
    except (InvalidOperation, TypeError, ValueError) as error:
        if isinstance(error, DomainError):
            raise
        raise DomainError('Importe decimal inválido.') from error


def formatted(amount):
    return str(Decimal(amount).quantize(CENT, rounding=ROUND_HALF_UP))


def local_time(value):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.strip())
        except ValueError as error:
            raise DomainError('Fecha inválida: usa YYYY-MM-DD HH:MM.') from error
        if value.tzinfo is None:
            value = value.replace(tzinfo=LOCAL_TZ)
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise DomainError('Se requiere una fecha con zona horaria.')
    return value.astimezone(LOCAL_TZ)


def future(departure, now):
    value = local_time(departure)
    if value <= local_time(now):
        raise DomainError('La salida del vuelo debe estar en el futuro.')
    return value
