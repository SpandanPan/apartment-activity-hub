from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel, ConfigDict


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def to_paise(amount: Decimal | float | int | str) -> int:
    return int((Decimal(str(amount)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def to_rupees(paise: int | None) -> Decimal:
    return (Decimal(paise or 0) / 100).quantize(Decimal("0.01"))


class Message(BaseModel):
    detail: str
