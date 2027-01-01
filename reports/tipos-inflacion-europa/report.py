"""Page of the report "Tipos de interés e inflación en la zona euro".

Builds a factory.page.Page from the marts, the monthly commentary and the hike-cycle reference.
Every figure is computed here or in analysis.py; the template only draws what it receives.
"""

from datetime import date
from pathlib import Path

import pandas as pd
from markupsafe import escape

from factory.commentary import Commentary, filled, to_html
from factory.fmt import (
    es,
    month_abbr,
    month_name,
    month_word,
    number_word,
    pct,
    points,
    rnd,
)
from factory.page import (
    BarChart,
    Cards,
    CountryCompare,
    Kpi,
    LineChart,
    Page,
    PremiseBroken,
    Section,
    Series,
    TextColumns,
)
from factory.reports import load_report_module

an = load_report_module("tipos-inflacion-europa", "analysis", Path(__file__).resolve().parents[2])

BLUE, RED, OCHRE, INK, GREY = "#0f5c86", "#b31b28", "#c07d18", "#14171a", "#a9c3d2"
EXTRA = {
    "euribor_3m": ("Euribor 3 meses", "#6b7280"),
    "mro": ("Tipo principal (MRO)", "#8a5a12"),
    "mlf": ("Facilidad marginal (MLF)", "#d9a441"),
}
NUMBERS = {2: "dos", 3: "tres", 4: "cuatro", 5: "cinco", 6: "seis", 7: "siete", 8: "ocho"}
TITLE = "Tipos de interés e inflación en la zona euro"
SOURCES = (
    "BCE: tipos oficiales; Euribor (administrado por EMMI y difundido por el BCE); inflación de "
    "la zona euro y España (IPCA, elaborado por Eurostat). Eurostat: inflación por país, "
    "componentes y contribuciones. INE: IPC de España."
)
MONTH_NOTE = (
    "El objetivo actual, desde julio de 2021, es una inflación del 2 % a medio plazo. Antes era "
    "una inflación inferior al 2 % (1999-2003) e inferior, pero próxima, al 2 % (2003-2021). "
    "Hipoteca: "
    "ejemplo orientativo, calculado sobre el capital y el plazo completos; no es asesoramiento "
    "financiero."
)
CYCLE_NOTE = (
    "Ciclo: subidas del tipo de depósito sin ninguna bajada entre medias; la subida de julio de "
    "2008 queda dentro del ciclo de 2005. No se cuentan los ajustes técnicos de enero de 1999 y "
    "octubre de 2008. Inflación: último mes publicado el día de la decisión (en 1999 aún no había "
    "dato adelantado), con los valores actuales de la serie."
)


def _series(s: pd.Series, name: str, color: str, **kw) -> Series:
    s = s.dropna().sort_index()
    return Series(name, color, list(s.index), [float(v) for v in s.values], **kw)


def _geo(df: pd.DataFrame, geo: str, column: str) -> pd.Series:
    return df[df["geo"] == geo].set_index("date")[column]


def _kpis(tipos: pd.DataFrame, ea: pd.Series, es_: pd.Series, month: str, notes: dict) -> list[Kpi]:
    prev = an.previous(month)
    against = f"frente a {month_name(prev).split(' de ')[0]}"
    which = month_name(month).split(" de ")[0]

    def kpi(label, s, decimals, note, color, key):
        extra = notes.get(key)
        return Kpi(
            label,
            pct(s[month], decimals),
            f"{points(s[month] - s[prev], decimals)} {against}",
            note + (f" · {extra}" if extra else ""),
            color,
        )

    return [
        kpi("Euribor a 12 meses", tipos["euribor_12m"], 3, f"media de {which}", INK, "euribor_12m"),
        kpi("Tipo de depósito del BCE", tipos["dfr"], 2, f"a cierre de {which}", OCHRE, "dfr"),
        kpi("Inflación zona euro", ea, 1, "armonizada (IPCA), interanual", BLUE, "ea_headline"),
        kpi("Inflación España", es_, 1, "armonizada (IPCA), interanual", RED, "es_headline"),
    ]


def fixed_texts(inflation: pd.Series, dfr: pd.Series, cycles: list, corr: dict) -> TextColumns:
    """'¿Van de la mano?': the approved wording, every figure computed from the data."""
    r_inf = corr["inf_dfr"]
    # Each approved claim is checked; a claim that no longer holds stops the edition (exit 3)
    # until Marc approves new wording in the monthly commentary pull request.
    if an.correlation_label(r_inf) != "Baja":
        raise PremiseBroken(
            f"'los dos datos se muevan poco a la vez' ya no se cumple: inflación y tipo del BCE "
            f"{es(r_inf, 2)} ({an.correlation_label(r_inf)})"
        )
    if corr["eur_dfr"] < max(corr.values()):
        raise PremiseBroken(
            f"'Es la relación más clara' (Euribor y BCE, {es(corr['eur_dfr'], 2)}) ya no se cumple"
        )
    period = inflation["2001-01":"2004-12"]
    above = int((period > 2).sum())
    exception = max(cycles, key=lambda c: c.value)
    if exception.decision_date[:4] != "2022":
        raise PremiseBroken(
            f"'2022 fue la excepción' ya no se cumple: el ciclo de {exception.decision_date[:4]} "
            f"empezó con la inflación en el {es(exception.value)} %"
        )
    others = [c.value for c in cycles if c is not exception]
    if len(others) not in NUMBERS:
        raise PremiseBroken(f"'En los otros N ciclos': no hay palabra para {len(others)} ciclos")
    if not dfr["2004-12"] < dfr["2000-12"]:
        raise PremiseBroken("'el BCE bajó el tipo de depósito' entre 2001 y 2004 ya no se cumple")
    last = cycles[-1]
    streak = 0
    for v in inflation[: exception.inflation_month][::-1]:
        if v <= 2:
            break
        streak += 1
    decided = date.fromisoformat(last.decision_date)
    col1 = (
        "El BCE sube los tipos para frenar la inflación, pero mira a medio plazo y el efecto tarda "
        "en llegar. Eso ayuda a entender que los dos datos se muevan poco a la vez "
        f"({es(r_inf, 2)}). Y no es automático: entre 2001 y 2004 la inflación superó el 2 % en "
        f"{above} de los {len(period)} meses y el BCE bajó el tipo de depósito del "
        f"{es(dfr['2000-12'], 2)} al {es(dfr['2004-12'], 2)} %."
    )
    col2 = (
        f"En los otros {NUMBERS[len(others)]} ciclos, el BCE decidió la primera subida con la "
        f"inflación entre el {es(min(others))} y el {es(max(others))} %. En "
        f"{exception.decision_date[:4]} esperó hasta el **{es(exception.value)} %**"
        + (", tras un año entero por encima del 2 %." if 12 <= streak < 24 else ".")
        + f" En {decided.year} decidió el {decided.day} de {month_word(last.decision_date)}, "
        f"con la inflación de {month_word(last.inflation_month)} en el "
        f"{es(last.value)} %"
        + (
            f": la cifra más alta de todos los ciclos después de {exception.decision_date[:4]}."
            if last is not exception and last.value == max(others)
            else "."
        )
    )
    col3 = (
        f"Es la relación más clara ({es(corr['eur_dfr'], 2)}): cuando el BCE mueve los tipos, o "
        "se espera que lo haga, el Euribor suele moverse en la misma dirección. Por eso las "
        "decisiones del BCE importan a quien tiene una hipoteca variable. Que dos datos vayan "
        "juntos no demuestra que uno cause el otro."
    )
    return TextColumns(
        "El Euribor y el BCE van de la mano; la inflación, a su ritmo",
        [
            (f"Por qué la relación es {an.correlation_label(r_inf).lower()}", to_html(col1)),
            (f"{exception.decision_date[:4]} fue la excepción", to_html(col2)),
            ("El Euribor va con el BCE", to_html(col3)),
        ],
        CYCLE_NOTE,
    )


def _geo_names(paises: pd.DataFrame) -> dict[str, str]:
    return dict(zip(paises["geo"], paises["geo_name_es"], strict=True))


def build_page(
    marts: dict[str, pd.DataFrame],
    edition: str,
    commentary: Commentary | None,
    reference_dir: Path,
    published: date,
    editions: list[tuple[str, str]],
) -> tuple[Page, dict]:
    month = f"{edition[:4]}-{edition[4:]}"
    tipos = marts["mart_tipos"].set_index("date")
    ea_es, paises = marts["mart_inflacion_ea_es"], marts["mart_inflacion_paises"]
    ea, es_ = _geo(ea_es, "EA", "headline").dropna(), _geo(ea_es, "ES", "headline").dropna()
    facts = an.derive_facts(marts, month)
    if commentary:
        commentary = filled(commentary, text_values(marts, facts, month, commentary.figures))
    notes = commentary.kpi_notes if commentary else {}

    # 1. Rates and inflation
    rates = LineChart(
        "rates",
        "Los tipos de interés y la inflación",
        "Inflación armonizada interanual de la zona euro; Euribor a 12 meses, media mensual; tipo "
        "de depósito del BCE, a cierre de mes.",
        [
            _series(ea, "Inflación zona euro", BLUE, label="Inflación z. euro"),
            _series(
                tipos["euribor_12m"], "Euribor 12 meses", INK, label="Euribor 12 m", decimals=3
            ),
            _series(
                tipos["dfr"],
                "Tipo de depósito del BCE",
                OCHRE,
                shape="hv",
                label="Depósito BCE",
                decimals=2,
            ),
            *[
                _series(
                    tipos[c],
                    name,
                    color,
                    visible=False,
                    label=name,
                    decimals=3 if c == "euribor_3m" else 2,
                    shape="linear" if c == "euribor_3m" else "hv",
                )
                for c, (name, color) in EXTRA.items()
            ],
        ],
        toggles=["Euribor 3 meses", "Otros tipos del BCE"],
        target=2.0,
        target_label="Objetivo actual del BCE: 2 %",
    )
    if commentary:
        month_text = TextColumns(
            commentary.month_headline,
            [(b.title, to_html(b.text)) for b in commentary.month_blocks],
            "Fuentes: "
            + "; ".join(
                [f'<a href="{escape(s.url)}">{escape(s.name)}</a>' for s in commentary.sources]
                + ["Eurostat"]
            )
            + ". "
            + MONTH_NOTE,
        )
    else:
        month_text = TextColumns("Comentario pendiente", [], MONTH_NOTE)

    # 2. Do they move together?
    inf, dfr, eur = ea, tipos["dfr"].dropna(), tipos["euribor_12m"].dropna()
    corr = {
        "inf_dfr": an.correlation(inf, dfr),
        "inf_eur": an.correlation(inf, eur),
        "eur_dfr": an.correlation(eur, dfr),
    }
    cards = Cards(
        [
            (
                "Inflación y tipo del BCE",
                es(corr["inf_dfr"], 2),
                f"{an.correlation_label(corr['inf_dfr'])} en el mismo mes",
            ),
            (
                "Inflación y Euribor",
                es(corr["inf_eur"], 2),
                f"{an.correlation_label(corr['inf_eur'])} en el mismo mes",
            ),
            (
                "Euribor y tipo del BCE",
                es(corr["eur_dfr"], 2),
                an.correlation_label(corr["eur_dfr"]),
            ),
        ]
    )
    reference = pd.read_csv(reference_dir / "ecb_hike_cycles.csv", dtype=str)
    cycles = an.cycle_table(dfr, inf, reference)
    top = max(c.value for c in cycles)
    cycle_chart = BarChart(
        "cycles",
        "¿Con qué inflación empezó el BCE a subir los tipos?",
        "Último dato de inflación de la zona euro publicado el día en que el BCE decidió la "
        "primera subida de cada ciclo.",
        labels=[month_name(c.decision_date[:7]).capitalize() for c in cycles],
        values=[c.value for c in cycles],
        texts=[
            f"{pct(c.value)}  (dato de {month_name(c.inflation_month).split(' de ')[0]})"
            for c in cycles
        ],
        colors=[BLUE if c.value == top else GREY for c in cycles],
        short_labels=[
            f"{month_abbr(c.decision_date[:7])[:-1]} {c.decision_date[:4]}" for c in cycles
        ],
        short_texts=[f"{pct(c.value)} ({month_abbr(c.inflation_month)})" for c in cycles],
    )
    together = fixed_texts(inf, dfr, cycles, corr)

    # 3. Ranking
    rows = an.ranking(paises, month)
    ranking = BarChart(
        "ranking",
        "",
        "",
        labels=[r.name if r.position is None else f"{r.position}. {r.name}" for r in rows],
        values=[r.value for r in rows],
        texts=[es(r.value) for r in rows],
        colors=[RED if r.geo == "ES" else BLUE if r.geo == "EA" else GREY for r in rows],
        split=11,
    )

    # 4. Compare
    euro_geos = [r.geo for r in rows if r.position is not None]
    names = {r.geo: r.name for r in rows}
    headline, core = {}, {}
    for geo in ["EA", *euro_geos]:
        source = ea_es if geo in ("EA", "ES") else paises
        headline[geo] = _series(_geo(source, geo, "headline"), names[geo], BLUE)
        core[geo] = _series(_geo(source, geo, "core"), names[geo], BLUE)
    compare = CountryCompare(
        "compare",
        "Comparar la zona euro con",
        "Inflación armonizada (IPCA), interanual. La subyacente excluye energía, alimentos, "
        "alcohol y tabaco.",
        {g: names[g] for g in ["EA", *sorted(euro_geos, key=lambda g: names[g])]},
        headline,
        core,
        ["ES"],
    )
    ine = marts.get("mart_ine")
    ine_now = ine[ine["date"] == month] if ine is not None else pd.DataFrame()
    ine_text = ""
    if not ine_now.empty and pd.notna(ine_now["ipc"].iloc[0]):
        ipc, ipc_core = ine_now["ipc"].iloc[0], ine_now["ipc_core"].iloc[0]
        ine_text = (
            f" El IPC del INE, con otra metodología, fue en España del {pct(ipc)} en "
            f"{month_name(month).split(' de ')[0]}"
            + (
                f", y su subyacente, que excluye los alimentos no elaborados y la energía, del "
                f"{pct(ipc_core)}."
                if pd.notna(ipc_core)
                else "."
            )
        )
    country_note = (
        "Fuentes: Eurostat, desglose por componentes"
        + ("; INE" if ine_text else "")
        + ". Para comparar países se usa el índice armonizado (IPCA)."
        + ine_text
        + f" La inflación bajó en {facts['countries_fell']} de los {len(euro_geos)} países del "
        f"euro, subió en {facts['countries_rose']} y se mantuvo en {facts['countries_unchanged']}."
    )
    if commentary:
        country_text = TextColumns(
            commentary.countries_headline,
            [(b.title, to_html(b.text)) for b in commentary.country_blocks],
            to_html(country_note),
        )
    else:
        country_text = TextColumns("Comentario pendiente", [], to_html(country_note))

    # Figures of the fixed texts, so the audit can trace every number on the page.
    period = inf["2001-01":"2004-12"]
    facts |= {
        "corr_inf_dfr": round(corr["inf_dfr"], 4),
        "corr_inf_eur": round(corr["inf_eur"], 4),
        "corr_eur_dfr": round(corr["eur_dfr"], 4),
        "cycle_values": [c.value for c in cycles],
        "months_above_2_2001_2004": int((period > 2).sum()),
        "months_2001_2004": len(period),
        "dfr_2000_12": float(dfr["2000-12"]),
        "dfr_2004_12": float(dfr["2004-12"]),
        "euro_countries": len(euro_geos),
        "geo_names": names,
    }
    sources = SOURCES
    if commentary and commentary.sources:
        sources += " " + " ".join(f"{s.name}." for s in commentary.sources)
    disclaimer = (Path(__file__).parents[1] / "_shared" / "disclaimer.md").read_text(
        encoding="utf-8"
    )
    page = Page(
        report_id="tipos-inflacion-europa",
        title=TITLE,
        subtitle="Zona euro y España · datos oficiales mes a mes, desde enero de 1999",
        edition=edition,
        edition_label=month_name(month).capitalize(),
        editions=editions,
        kpis=_kpis(tipos, ea, es_, month, notes),
        sections=[
            Section(
                "Los tipos de interés y la inflación",
                rates.subtitle,
                [rates, month_text],
                "s-rates",
            ),
            Section(
                "¿Van de la mano?",
                "Correlación entre las tres series en un mismo mes, desde enero de 1999. Cerca de "
                "1, suben y bajan a la vez; cerca de 0, apenas hay relación.",
                [cards, cycle_chart, together],
                "s-together",
            ),
            Section(
                "Inflación por país",
                f"Los {len(euro_geos)} países del euro y la media de la zona, de mayor a menor. "
                f"{month_name(month).capitalize()}, en %. A igual inflación, orden alfabético.",
                [ranking],
                "s-ranking",
            ),
            Section(compare.title, compare.subtitle, [compare, country_text], "s-compare"),
        ],
        sources=sources,
        sources_short="BCE, Eurostat",
        cutoff_label=f"Datos hasta {month_name(month)}",
        published=published,
        disclaimer_html=disclaimer,
    )
    page.warnings += correlation_warnings(corr)
    page.commentary = commentary
    if commentary:
        page.external_figures = [(f.key, f.text, f.url) for f in commentary.figures]
    if commentary and commentary.short_text:
        page.short_text = to_html(commentary.short_text)
    return page, facts


FACT_LABELS = {
    "inflation_rising_months_before": "Meses seguidos de subida de la inflación antes de este mes",
    "euribor_highest_since": "Último mes con un Euribor a 12 meses igual o mayor",
    "mortgage_payment_now": "Cuota de la hipoteca de ejemplo con el Euribor del mes (€)",
    "mortgage_payment_year_ago": "Cuota con el Euribor de doce meses antes (€)",
    "mortgage_difference_rounded": "Diferencia de cuota, redondeada a 10 € (€)",
    "es_above_ea_streak": "Meses seguidos con España por encima de la zona euro",
    "countries_fell": "Países del euro en los que bajó la inflación",
    "countries_rose": "Países del euro en los que subió",
    "countries_unchanged": "Países del euro en los que no cambió",
    "countries_fell_more_than_es": "Países en los que bajó más que en España",
    "countries_fell_like_es": "Países en los que bajó lo mismo que en España",
    "max_services_geos": "Países con la mayor subida de los servicios",
    "max_energy_geos": "Países con la mayor subida de la energía",
    "lowest_geos": "Países con la inflación más baja",
    "highest_geos": "Países con la inflación más alta",
    "corr_inf_dfr": "Correlación inflación y tipo de depósito",
    "corr_inf_eur": "Correlación inflación y Euribor",
    "corr_eur_dfr": "Correlación Euribor y tipo de depósito",
    "months_above_2_2001_2004": "Meses de 2001 a 2004 con la inflación por encima del 2 %",
    "euro_countries": "Países que usan el euro",
}


# What a fact line says when the fact does not apply this month (it is None).
FACT_NONE = {
    "countries_fell_more_than_es": "en España no bajó este mes",
    "countries_fell_like_es": "en España no bajó este mes",
    "euribor_highest_since": "es el más alto de la serie",
}


def correlation_warnings(corr: dict[str, float]) -> list[str]:
    """Spec §11.5: a negative correlation is unexpected here; Marc decides how to show it."""
    pairs = {
        "inf_dfr": "inflación y tipo de depósito",
        "inf_eur": "inflación y Euribor",
        "eur_dfr": "Euribor y tipo de depósito",
    }
    return [
        f"Correlación negativa entre {pairs[key]} ({es(r, 2)}): revisar cómo se presenta"
        for key, r in corr.items()
        if r < 0
    ]


def _fact_value(value: object, names: dict) -> str:
    if isinstance(value, list):
        return ", ".join(_fact_value(v, names) for v in value) or "ninguno"
    if isinstance(value, str) and value in names:
        return names[value]
    if isinstance(value, float):
        return es(value, 4 if abs(value) < 1 else 2)
    if isinstance(value, str) and len(value) == 7 and value[4] == "-":
        return month_name(value)
    return str(value)


def fact_lines(facts: dict) -> list[tuple[str, str, str]]:
    """The derived figures of an edition for the Methodology page: label, value, marker key."""
    names = facts.get("geo_names", {})
    marker = {fact: key for key, fact in FACT_KEYS.items()}
    return [
        (
            label,
            FACT_NONE.get(key, "—") if facts[key] is None else _fact_value(facts[key], names),
            marker.get(key, ""),
        )
        for key, label in FACT_LABELS.items()
        if key in facts
    ]


def methodology_cycles(reference_dir: Path, facts: dict) -> list[dict]:
    reference = pd.read_csv(reference_dir / "ecb_hike_cycles.csv", dtype=str)
    values = facts.get("cycle_values", [])
    rows = []
    for row, value in zip(reference.itertuples(), values, strict=False):
        decided = date.fromisoformat(row.decision_date)
        rows.append(
            {
                "decision": f"{decided.day} de {month_name(row.decision_date[:7])}",
                "value": pct(value),
                "month": month_name(row.inflation_month),
                "url": row.source_url,
            }
        )
    return rows


# ---- markers of the monthly commentary (spec §11.1) -------------------------------------------

# Spanish key -> derived fact, and how it reads.
FACT_KEYS = {
    "meses_subiendo": "inflation_rising_months_before",
    "euribor_maximo_desde": "euribor_highest_since",
    "cuota_ahora": "mortgage_payment_now",
    "cuota_hace_un_año": "mortgage_payment_year_ago",
    "diferencia_cuota": "mortgage_difference_rounded",
    "racha_espana": "es_above_ea_streak",
    "paises_bajan": "countries_fell",
    "paises_suben": "countries_rose",
    "paises_sin_cambio": "countries_unchanged",
    "bajan_mas_que_espana": "countries_fell_more_than_es",
    "bajan_igual_que_espana": "countries_fell_like_es",
    "mayor_subida_servicios": "max_services_geos",
    "mayor_subida_energia": "max_energy_geos",
    "inflacion_mas_baja": "lowest_geos",
    "inflacion_mas_alta": "highest_geos",
    "paises_euro": "euro_countries",
}
EUROS = {"cuota_ahora", "cuota_hace_un_año", "diferencia_cuota"}
MEASURES = {
    "inflacion": "headline",
    "subyacente": "core",
    "energia": "energy",
    "alimentos": "food",
    "servicios": "services",
}
CONTRIBUTIONS = {
    "energia": "energy",
    "alimentos": "food",
    "servicios": "services",
    "bienes": "goods",
}
SERIES_MODS = {"anterior", "hace_un_año", "abs", "cambio", "numero"}
TEXT_MODS = {"palabra", "mayuscula"}


def _names(geos: list[str], names: dict) -> str:
    words = [names.get(g, g) for g in geos]
    return " y ".join([", ".join(words[:-1]), words[-1]]) if len(words) > 1 else "".join(words)


def text_values(marts: dict[str, pd.DataFrame], facts: dict, month: str, figures: list):
    """A resolver for the markers of the commentary: resolve(kind, key, modifiers) -> text.

    Unknown keys and modifiers raise ValueError naming them, so a typo never reaches the page.
    """
    declared = {f.key: f.text for f in figures}
    ea_es = marts["mart_inflacion_ea_es"]
    paises = marts["mart_inflacion_paises"]
    comp = marts["mart_componentes"]
    tipos = marts["mart_tipos"].set_index("date")
    contrib = marts["mart_contribuciones"].set_index("date")
    names = facts.get("geo_names") or _geo_names(paises)

    def series(key: str) -> tuple[pd.Series, int, str]:
        """The monthly series behind a key, its decimals and its unit."""
        if key == "euribor_12m":
            return tipos["euribor_12m"].dropna(), 3, " %"
        if key == "tipo_deposito":
            return tipos["dfr"].dropna(), 2, " %"
        head, _, tail = key.partition(".")
        if head == "contribucion" and tail in CONTRIBUTIONS:
            return contrib[CONTRIBUTIONS[tail]].dropna(), 1, ""
        if head in MEASURES and tail:
            geo, column = tail.upper(), MEASURES[head]
            if column in ("energy", "food", "services"):
                values = comp[comp["geo"] == geo].set_index("date")[column]
            elif geo in ("EA", "ES"):
                values = ea_es[ea_es["geo"] == geo].set_index("date")[column]
            else:
                values = paises[paises["geo"] == geo].set_index("date")[column]
            if values.dropna().empty:
                raise ValueError(f"marcador desconocido: {key}")
            return values.dropna(), 1, " %"
        raise ValueError(f"marcador desconocido: {key}")

    def from_series(key: str, mods: list[str]) -> str:
        values, decimals, unit = series(key)
        when = {"anterior": an.previous(month), "hace_un_año": an.previous(month, 12)}
        at = next((when[m] for m in mods if m in when), month)
        if at not in values.index:
            raise ValueError(f"{key}: no hay dato de {at}")
        if "cambio" in mods:
            change = rnd(values[month] - values[an.previous(month)], decimals)
            return f"{es(abs(change), decimals)} puntos"
        value = abs(values[at]) if "abs" in mods else values[at]
        if "numero" in mods:
            unit = ""
        return es(value, decimals) + ("\u00a0%" if unit else "")

    def resolve(kind: str, key: str, mods: list[str]) -> str:
        unknown = [m for m in mods if m not in SERIES_MODS | TEXT_MODS]
        if unknown:
            raise ValueError(f"modificador desconocido en {key}: {', '.join(unknown)}")
        if kind == "fuente":
            if key not in declared:
                raise ValueError(f"cifra externa no declarada en 'figures': {key}")
            text = declared[key]
        elif key in FACT_KEYS:
            value = facts[FACT_KEYS[key]]
            if value is None:
                raise ValueError(f"{key} no aplica este mes")
            if isinstance(value, list):
                text = _names(value, names)
            elif isinstance(value, str) and len(value) == 7:
                text = month_name(value)
            elif key in EUROS:
                text = f"{es(value, 0)}\u00a0€"
            else:
                text = number_word(value) if "palabra" in mods else str(value)
        elif key == "hipoteca.importe":
            text = f"{es(an.MORTGAGE_CAPITAL, 0)}\u00a0€"
        elif key == "hipoteca.años":
            text = str(an.MORTGAGE_PAYMENTS // 12)
        elif key == "hipoteca.diferencial":
            text = es(an.MORTGAGE_SPREAD, 0)
        elif key in ("mes.edicion", "mes.anterior", "mes.hace_un_año"):
            back = {"mes.edicion": 0, "mes.anterior": 1, "mes.hace_un_año": 12}[key]
            text = month_name(an.previous(month, back) if back else month)
        else:
            text = from_series(key, mods)
        return text[:1].upper() + text[1:] if "mayuscula" in mods else text

    return resolve
