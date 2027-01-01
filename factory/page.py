"""What a report page contains, independent of how it is drawn (HTML, PDF, one-pager).

A report module builds a Page from its data; the shared templates render it.
"""

from dataclasses import dataclass, field
from datetime import date

from factory.commentary import Commentary


class PremiseBroken(Exception):
    """A fixed sentence or a reference table no longer matches the data: do not publish."""


@dataclass
class Kpi:
    label: str
    value: str
    delta: str
    note: str
    color: str


@dataclass
class Series:
    name: str
    color: str
    dates: list[str]
    values: list[float | None]
    shape: str = "linear"
    visible: bool = True
    label: str = ""  # short name for end labels and phone chips
    decimals: int = 1


@dataclass
class LineChart:
    id: str
    title: str
    subtitle: str
    series: list[Series]
    toggles: list[str] = field(default_factory=list)
    target: float | None = None
    target_label: str | None = None


@dataclass
class BarChart:
    id: str
    title: str
    subtitle: str
    labels: list[str]
    values: list[float]
    texts: list[str]
    colors: list[str]
    short_labels: list[str] | None = None  # phones
    short_texts: list[str] | None = None
    split: int | None = None  # desktop: two columns, the first with this many bars


@dataclass
class Cards:
    items: list[tuple[str, str, str]]  # title, value, label


@dataclass
class TextColumns:
    title: str
    columns: list[tuple[str, str]]  # heading, html text
    note: str = ""


@dataclass
class CountryCompare:
    id: str
    title: str
    subtitle: str
    countries: dict[str, str]  # geo -> Spanish name
    headline: dict[str, Series]
    core: dict[str, Series]
    default: list[str]


@dataclass
class Section:
    title: str
    subtitle: str
    blocks: list
    id: str = ""


@dataclass
class Page:
    report_id: str
    title: str
    subtitle: str
    edition: str
    edition_label: str
    editions: list[tuple[str, str]]
    kpis: list[Kpi]
    sections: list[Section]
    sources: str
    cutoff_label: str
    published: date
    disclaimer_html: str
    # Notices that do not block the edition (spec §11.5); written to avisos.json.
    warnings: list[str] = field(default_factory=list)
    # Headline plus two or three sentences (spec §11.3): phone image and one-pager fallback.
    short_text: str = ""
    # Sources in a few words, for the phone image footer.
    sources_short: str = ""
    # Figures of the commentary that are not in our data: (marker key, text, official url).
    external_figures: list[tuple[str, str, str]] = field(default_factory=list)
    # The commentary with every marker filled in (set by each report's build_page): shown to Marc
    # by `factory preview` before he approves it (spec 2027-01-01).
    commentary: Commentary | None = None
