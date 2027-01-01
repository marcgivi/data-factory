"""Notices as GitHub issues: one open issue per kind and report (spec 2026-12-31)."""

from factory.notices import KINDS, body, decide, notice_title


def test_notice_title():
    assert notice_title("texto-fijo", "tipos-inflacion-europa") == (
        "[Fábrica] texto-fijo · tipos-inflacion-europa"
    )
    assert set(KINDS) == {
        "datos-bloqueados",
        "fuente-no-disponible",
        "texto-fijo",
        "render-fallido",
        "publicacion-fallida",
    }


def test_notice_comments_on_open_issue():
    """Review Focus 3: the same failure on day 20 and day 27 gives one issue with a comment."""
    title = notice_title("texto-fijo", "r")
    assert decide([{"number": 7, "title": title}], title) == ("comment", 7)
    assert decide([{"number": 7, "title": title}], notice_title("render-fallido", "r")) == (
        "create",
        None,
    )


def test_body_has_run_link_and_log_tail():
    log = "\n".join(f"line {i}" for i in range(100))
    text = body("texto-fijo", log, "https://github.com/x/y/actions/runs/1")
    assert "https://github.com/x/y/actions/runs/1" in text
    assert "line 99" in text and "line 39" not in text and "line 40" in text
    assert "```" in text


def test_body_carries_note():
    text = body("publicacion-fallida", "ok", "https://x/runs/1", note="Guardada en main")
    assert "Guardada en main" in text
