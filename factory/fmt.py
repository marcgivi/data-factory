"""Numbers and dates as a Spanish reader expects them: 3,7 %, −1,9, 150.000, noviembre de 2026."""

from decimal import ROUND_HALF_UP, Decimal

MONTHS = (
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre"
).split()
NBSP = "\u00a0"
MINUS = "\u2212"


def rnd(value: float, decimals: int) -> float:
    """Round half away from zero, as people (and statistical offices) do: 0,05 -> 0,1."""
    step = Decimal(1).scaleb(-decimals)
    return float(Decimal(str(value)).quantize(step, rounding=ROUND_HALF_UP))


def es(value: float, decimals: int = 1) -> str:
    """Decimal comma, dot for thousands, a true minus sign; −0,0 is shown as 0,0."""
    rounded = rnd(value, decimals)
    text = f"{abs(rounded):,.{decimals}f}".replace(",", " ").replace(".", ",").replace(" ", ".")
    return MINUS + text if rounded < 0 else text


def pct(value: float, decimals: int = 1) -> str:
    return f"{es(value, decimals)}{NBSP}%"


def points(delta: float, decimals: int) -> str:
    """Change between two figures, computed unrounded and rounded only here."""
    rounded = rnd(delta, decimals)
    if rounded == 0:
        return "sin cambios"
    return f"{'▲' if rounded > 0 else '▼'} {es(abs(rounded), decimals)} puntos"


def month_name(ym: str) -> str:
    return f"{MONTHS[int(ym[5:7]) - 1]} de {ym[:4]}"


def month_short(ym: str) -> str:
    return f"{MONTHS[int(ym[5:7]) - 1][:3]} {ym[:4]}"


def month_abbr(ym: str) -> str:
    return MONTHS[int(ym[5:7]) - 1][:3] + "."


def month_word(ym: str) -> str:
    """'2026-06' or '2026-06-11' -> 'junio'."""
    return MONTHS[int(ym[5:7]) - 1]
