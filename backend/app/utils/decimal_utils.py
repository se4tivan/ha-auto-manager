"""Decimal helpers for money and quantities."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

MONEY_QUANT = Decimal("0.01")
PRICE_QUANT = Decimal("0.0001")
QTY_QUANT = Decimal("0.001")
ODO_QUANT = Decimal("0.1")


def dec(value: object | None, default: Decimal = Decimal("0")) -> Decimal:
    if value is None or value == "":
        return default
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:  # pragma: no cover - defensive
        raise ValueError(f"Некорректное числовое значение: {value!r}") from exc


def money(value: object | None, default: Decimal = Decimal("0")) -> Decimal:
    return dec(value, default).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def price(value: object | None, default: Decimal = Decimal("0")) -> Decimal:
    return dec(value, default).quantize(PRICE_QUANT, rounding=ROUND_HALF_UP)


def qty(value: object | None, default: Decimal = Decimal("0")) -> Decimal:
    return dec(value, default).quantize(QTY_QUANT, rounding=ROUND_HALF_UP)


def odo(value: object | None, default: Decimal = Decimal("0")) -> Decimal:
    return dec(value, default).quantize(ODO_QUANT, rounding=ROUND_HALF_UP)


def div(numerator: Decimal, denominator: Decimal) -> Decimal | None:
    if denominator == 0:
        return None
    return numerator / denominator


def cost_per_100km(total_cost: Decimal, distance: Decimal) -> Decimal | None:
    if distance <= 0:
        return None
    return money(total_cost / distance * 100)


def cost_per_km(total_cost: Decimal, distance: Decimal) -> Decimal | None:
    if distance <= 0:
        return None
    return price(total_cost / distance)


def consumption(liters: Decimal, distance: Decimal) -> Decimal | None:
    if distance <= 0 or liters <= 0:
        return None
    return qty(liters / distance * 100)


def fmt_decimal(value: Decimal | None, places: int = 2) -> str:
    if value is None:
        return "—"
    quant = Decimal(1).scaleb(-places)
    return f"{value.quantize(quant, rounding=ROUND_HALF_UP):,.{places}f}".replace(",", " ")
