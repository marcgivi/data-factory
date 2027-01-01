"""The instructions the monthly commentary chat follows (spec 2027-01-01)."""

from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"


def test_commentary_docs_cover_the_rules():
    run = (DOCS / "comentario-mensual.md").read_text(encoding="utf-8")
    for needed in (
        "pending_edition.json",
        "aviso-fabrica",
        "nada pendiente este mes",
        "factory preview",
        "--compare",
        "comentario-revisor.md",
        "«aprobado»",
        "comentario/",
        "publish.yml",
        "deploy.yml",
        "/ultima/",
        "--sin-comentario",
        "report-style-guide.md",
    ):
        assert needed in run, needed
    reviewer = (DOCS / "comentario-revisor.md").read_text(encoding="utf-8")
    for needed in ("comentario.md", "facts", "fuente", "enlace"):
        assert needed in reviewer, needed
