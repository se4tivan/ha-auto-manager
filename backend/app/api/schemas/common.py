"""Shared Pydantic helpers and API envelope schemas."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer


def _decimal_to_float(value: Decimal) -> float:
    """Serialize Decimal as a JSON number while keeping Decimal in Python mode."""

    return float(value)


JSON_DECIMAL = PlainSerializer(_decimal_to_float, return_type=float, when_used="json")

Money = Annotated[Decimal, JSON_DECIMAL]
Price = Annotated[Decimal, JSON_DECIMAL]
Quantity = Annotated[Decimal, JSON_DECIMAL]
Odometer = Annotated[Decimal, JSON_DECIMAL]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class Message(BaseModel):
    message: str
    details: dict = Field(default_factory=dict)
