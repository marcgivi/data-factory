"""Calculations of the report "Tipos de interés e inflación en la zona euro".

Pure functions over the marts: no I/O, no formatting. Every figure that the page or the monthly
commentary may quote is computed here, so none is ever worked out by hand.
"""

from dataclasses import dataclass

import pandas as pd

from factory.fmt import rnd
from factory.page import PremiseBroken

MORTGAGE_CAPITAL = 150_000
MORTGAGE_PAYMENTS = 300  # 25 years
MORTGAGE_SPREAD = 1.0  # Euribor + 1 point
LABELS = ((0.90, "Muy alta"), (0.70, "Alta"), (0.40, "Moderada"))


@dataclass
class RankRow:
    position: int | None  # None for the euro area, which is shown but not numbered
    geo: str
    name: str
    value: float


@dataclass
class Cycle:
    decision_date: str
    inflation_month: str
    value: float
    source_url: str


def previous(month: str, n: int = 1) -> str:
    return str(pd.Period(month, freq="M") - n)


def ranking(paises: pd.DataFrame, month: str) -> list[RankRow]:
    """Highest first; ties by Spanish name; the euro area after the countries >= its value."""
    rows = paises[(paises["date"] == month) & paises["headline"].notna()]
    euro = rows[rows["in_euro"].astype(str).str.lower() == "true"]
    euro = euro.sort_values(["headline", "geo_name_es"], ascending=[False, True])
    ranked = [
        RankRow(i, r.geo, r.geo_name_es, float(r.headline))
        for i, r in enumerate(euro.itertuples(), 1)
    ]
    area = rows[rows["geo"] == "EA"]
    if not area.empty:
        value = float(area["headline"].iloc[0])
        at = sum(1 for r in ranked if r.value >= value)
        ranked.insert(at, RankRow(None, "EA", "Zona euro", value))
    return ranked


def correlation(a: pd.Series, b: pd.Series) -> float:
    """Pearson correlation of two monthly series, same month, months where both exist."""
    both = pd.concat([a, b], axis=1, join="inner").dropna()
    return float(both.iloc[:, 0].corr(both.iloc[:, 1]))


def correlation_label(r: float) -> str:
    return next((label for limit, label in LABELS if r >= limit), "Baja")


def _all_at(values: pd.Series, pick) -> list[str]:
    """Every label whose value equals the extreme (min or max) of the series."""
    values = values.dropna()
    return sorted(values[values == pick(values)].index) if not values.empty else []


def hike_cycles(dfr: pd.Series) -> list[str]:
    """Months of the first deposit-rate increase of each cycle (no cut in between)."""
    starts, rising = [], False
    values = dfr.sort_index()
    for month, change in values.diff().iloc[1:].items():
        if change > 0 and not rising:
            starts.append(month)
        if change != 0:
            rising = change > 0
    return starts


def cycle_table(dfr: pd.Series, inflation: pd.Series, reference: pd.DataFrame) -> list[Cycle]:
    """Each cycle with the last inflation figure published on the day the ECB decided."""
    detected = hike_cycles(dfr)
    last_month = dfr.dropna().index.max()
    # Only cycles that had started by the edition month: an old edition must still render.
    known = {
        str(row.effective_date)[:7]: row
        for row in reference.itertuples()
        if str(row.effective_date)[:7] <= last_month
    }
    missing = [m for m in detected if m not in known]
    if missing:
        raise PremiseBroken(
            f"Nuevo ciclo de subidas del BCE sin fila en ecb_hike_cycles.csv: {', '.join(missing)}"
        )
    unknown = [m for m in known if m not in detected]
    if unknown:
        raise PremiseBroken(
            f"ecb_hike_cycles.csv tiene ciclos que los datos no muestran: {unknown}"
        )
    return [
        Cycle(
            known[m].decision_date,
            known[m].inflation_month,
            float(inflation[known[m].inflation_month]),
            known[m].source_url,
        )
        for m in detected
    ]


def mortgage_payment(euribor: float) -> float:
    """Monthly payment, French amortisation, Euribor as published (3 decimals) + the spread."""
    r = (rnd(euribor, 3) + MORTGAGE_SPREAD) / 1200
    return MORTGAGE_CAPITAL * r / (1 - (1 + r) ** -MORTGAGE_PAYMENTS)


def _streak(condition: pd.Series) -> int:
    count = 0
    for ok in condition.sort_index()[::-1]:
        if not ok:
            break
        count += 1
    return count


def derive_facts(marts: dict[str, pd.DataFrame], month: str) -> dict[str, object]:
    """Figures the commentary may quote that are not a single mart value."""
    ea_es = marts["mart_inflacion_ea_es"]
    ea = ea_es[ea_es["geo"] == "EA"].set_index("date")["headline"].dropna()
    es = ea_es[ea_es["geo"] == "ES"].set_index("date")["headline"].dropna()
    euribor = marts["mart_tipos"].set_index("date")["euribor_12m"].dropna()

    before = ea[ea.index < month]
    rising = _streak(before.diff().dropna() > 0)

    now = euribor[month]
    higher = euribor[(euribor.index < month) & (euribor >= now)]
    pay_now, pay_ago = mortgage_payment(now), mortgage_payment(euribor[previous(month, 12)])

    both = pd.concat([es, ea], axis=1, join="inner").dropna()
    streak = _streak(both.iloc[:, 0] > both.iloc[:, 1])

    paises = marts["mart_inflacion_paises"]
    euro = paises[paises["in_euro"].astype(str).str.lower() == "true"]
    last = euro[euro["date"] == month].set_index("geo")["headline"]
    prev = paises[paises["date"] == previous(month)].set_index("geo")["headline"]
    change = (last - prev.reindex(last.index)).map(lambda v: rnd(v, 1))
    by_change = change.sort_values(kind="stable")

    comp = marts["mart_componentes"]
    comp = comp[(comp["date"] == month) & (comp["geo"].isin(last.index))].set_index("geo")
    return {
        "inflation_rising_months_before": rising,
        "euribor_highest_since": higher.index.max() if not higher.empty else None,
        "mortgage_payment_now": round(pay_now, 2),
        "mortgage_payment_year_ago": round(pay_ago, 2),
        "mortgage_difference_rounded": int(rnd(pay_now - pay_ago, -1)),
        "es_above_ea_streak": streak,
        "countries_fell": int((change < 0).sum()),
        "countries_rose": int((change > 0).sum()),
        "countries_unchanged": int((change == 0).sum()),
        # "bajó más / lo mismo que en España" only makes sense when Spain fell.
        "countries_fell_more_than_es": (
            list(by_change[by_change < change["ES"]].index) if change["ES"] < 0 else None
        ),
        "countries_fell_like_es": (
            sorted(g for g in change.index if g != "ES" and change[g] == change["ES"])
            if change["ES"] < 0
            else None
        ),
        # Ties are kept: every country with the extreme value is listed.
        "max_services_geos": _all_at(comp["services"], max),
        "max_energy_geos": _all_at(comp["energy"], max),
        "lowest_geos": _all_at(last, min),
        "highest_geos": sorted(last[last == last.max()].index),
    }
