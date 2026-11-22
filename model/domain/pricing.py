"""Strategy: cada cabina encapsula su cálculo; el catálogo compone factores."""
from abc import ABC, abstractmethod
from decimal import Decimal, ROUND_HALF_UP
import re
from .validation import CENT, DomainError, formatted, future, local_time, money


class PricingStrategy(ABC):
    key: str
    name: str
    multiplier: Decimal
    rank: int
    seat_prefix: str

    @abstractmethod
    def fare(self, base, season, advance):
        """Devuelve una tarifa exacta con redondeo comercial a dos decimales."""


class EconomyPricing(PricingStrategy):
    key, name, multiplier, rank = 'economy', 'Económica', Decimal('1'), 0
    seat_prefix = 'E'

    def fare(self, base, season, advance):
        return (base * self.multiplier * season * advance).quantize(CENT, rounding=ROUND_HALF_UP)


class PremiumPricing(PricingStrategy):
    key, name, multiplier, rank = 'premium', 'Premium', Decimal('1.6'), 1
    seat_prefix = 'P'

    def fare(self, base, season, advance):
        return (base * self.multiplier * season * advance).quantize(CENT, rounding=ROUND_HALF_UP)


class FirstClassPricing(PricingStrategy):
    key, name, multiplier, rank = 'first', 'Primera clase', Decimal('2.5'), 2
    seat_prefix = 'F'

    def fare(self, base, season, advance):
        return (base * self.multiplier * season * advance).quantize(CENT, rounding=ROUND_HALF_UP)


class PricingCatalog:
    def __init__(self, strategies=None):
        self._strategies = {}
        for strategy in strategies if strategies is not None else (EconomyPricing(), PremiumPricing(), FirstClassPricing()):
            self.register_strategy(strategy)
        self._extras = {
            'baggage': ('Equipaje adicional', Decimal('60000.00')),
            'meal': ('Comida', Decimal('25000.00')),
            'priority': ('Prioridad', Decimal('15000.00')),
        }

    def register_strategy(self, strategy, *, replace=False):
        if not isinstance(strategy, PricingStrategy):
            raise DomainError('La tarifa debe implementar PricingStrategy.')
        if not isinstance(strategy.key, str) or not re.fullmatch(r'[a-z][a-z_]{0,29}', strategy.key):
            raise DomainError('La estrategia necesita una clave válida.')
        if not isinstance(strategy.name, str) or not strategy.name.strip():
            raise DomainError('La estrategia necesita un nombre.')
        if type(strategy.rank) is not int or strategy.rank < 0:
            raise DomainError('El rango de cabina debe ser un entero no negativo.')
        if not re.fullmatch(r'[A-Z]{1,3}', getattr(strategy, 'seat_prefix', '')):
            raise DomainError('La estrategia necesita un prefijo de asiento de 1 a 3 letras.')
        others = [item for key, item in self._strategies.items() if key != strategy.key]
        if any(item.seat_prefix == strategy.seat_prefix or item.rank == strategy.rank for item in others):
            raise DomainError('Cada cabina requiere un prefijo y un rango únicos.')
        if not isinstance(strategy.multiplier, Decimal) or not strategy.multiplier.is_finite() or strategy.multiplier <= 0:
            raise DomainError('El multiplicador debe ser un Decimal positivo finito.')
        if strategy.key in self._strategies and not replace:
            raise DomainError('La estrategia ya existe; usa replace=True para sustituirla explícitamente.')
        self._strategies[strategy.key] = strategy

    def strategy(self, key):
        try:
            return self._strategies[key]
        except (KeyError, TypeError) as error:
            raise DomainError('Cabina desconocida.') from error

    def cabins(self):
        return [{'key': s.key, 'name': s.name, 'multiplier': str(s.multiplier), 'rank': s.rank,
                 'seat_prefix': s.seat_prefix}
                for s in sorted(self._strategies.values(), key=lambda item: item.rank)]

    def extras(self):
        return [{'key': k, 'name': v[0], 'price': formatted(v[1])} for k, v in self._extras.items()]

    def validate_extras(self, extras):
        if not isinstance(extras, (list, tuple)) or not all(isinstance(x, str) for x in extras):
            raise DomainError('Los servicios adicionales deben ser una lista.')
        if len(set(extras)) != len(extras):
            raise DomainError('No se permiten servicios adicionales duplicados.')
        if any(x not in self._extras for x in extras):
            raise DomainError('Servicio adicional desconocido.')
        return list(extras)

    def quote(self, flight, cabin, extras, now):
        departure = future(flight.departure, now)
        days = (departure.date() - local_time(now).date()).days
        season = Decimal('1.2') if departure.month in (6, 7, 12) else Decimal('1')
        advance = Decimal('0.9') if days >= 30 else Decimal('1') if days >= 7 else Decimal('1.15')
        return self._compose(flight.base_price, cabin, extras, season, advance, days)

    def upgrade_quote(self, old_quote, current_cabin, new_cabin, extras):
        if self.strategy(new_cabin).rank <= self.strategy(current_cabin).rank:
            raise DomainError('El upgrade requiere una cabina de categoría superior.')
        return self._compose(money(old_quote['base_price'], positive=True), new_cabin, extras,
                             Decimal(old_quote['season_multiplier']), Decimal(old_quote['advance_multiplier']),
                             old_quote['advance_days'])

    def validate_quote(self, quote, cabin, extras):
        try:
            days = quote['advance_days']
            if type(days) is not int or days < 0:
                raise DomainError('Anticipación inválida.')
            season = Decimal(quote['season_multiplier'])
            advance = Decimal(quote['advance_multiplier'])
            expected_advance = Decimal('0.9') if days >= 30 else Decimal('1') if days >= 7 else Decimal('1.15')
            if season not in (Decimal('1'), Decimal('1.2')) or advance != expected_advance:
                raise DomainError('Factores de cotización inválidos.')
            expected = self._compose(money(quote['base_price'], positive=True), cabin, extras, season, advance, days)
            if quote != expected:
                raise DomainError('La cotización no coincide con la cabina, servicios o tarifa.')
        except (KeyError, TypeError, ArithmeticError) as error:
            raise DomainError('Cotización incompleta o inválida.') from error

    def _compose(self, base, cabin, extras, season, advance, days):
        selected = self.validate_extras(extras)
        strategy = self.strategy(cabin)
        fare = strategy.fare(base, season, advance)
        extra_total = sum((self._extras[x][1] for x in selected), Decimal('0.00'))
        lines = [{'label': f'Tarifa {strategy.name} (base × cabina × temporada × anticipación)', 'amount': formatted(fare)}]
        lines.extend({'label': self._extras[x][0], 'amount': formatted(self._extras[x][1])} for x in selected)
        return {'base_price': formatted(base), 'cabin_multiplier': str(strategy.multiplier),
                'season_multiplier': str(season), 'advance_multiplier': str(advance), 'advance_days': days,
                'fare': formatted(fare), 'extras_total': formatted(extra_total), 'total': formatted(fare + extra_total),
                'lines': lines, 'currency': 'COP'}
