"""factory preview: an edition shown exactly as it will be published (spec 2027-01-01)."""

import json
import re

import pytest
from conftest import REPORT, copy_root

from factory.cli import main

EDITION = "202611"


def folder(root, edition=EDITION):
    return root / "build" / "preview" / REPORT / edition


def run(root, monkeypatch, *extra, edition=EDITION):
    monkeypatch.chdir(root)
    return main(["preview", "--report", REPORT, "--edition", edition, *extra])


@pytest.fixture(scope="module")
def previewed(tmp_path_factory):
    root = copy_root(tmp_path_factory.mktemp("preview") / "root")
    mp = pytest.MonkeyPatch()
    try:
        assert run(root, mp) == 0
    finally:
        mp.undo()
    return root


def snapshot(path):
    return {
        str(p.relative_to(path)): p.stat().st_mtime_ns
        for p in sorted(path.rglob("*"))
        if p.is_file()
    }


def test_preview_writes_commentary_and_fingerprint(previewed):
    out = folder(previewed)
    text = (out / "comentario.md").read_text(encoding="utf-8")
    assert "{{" not in text
    assert "La inflación de la zona euro bajó al **3,7" in text
    for title in (
        "Los precios",
        "Lo que viene",
        "España",
        "Cifras de fuentes oficiales",
        "Fuentes",
    ):
        assert title in text
    assert "17 de diciembre" in text and "https://www.bde.es/" in text
    huella = json.loads((out / "huella.json").read_text(encoding="utf-8"))
    assert huella["report"] == REPORT and huella["edition"] == EDITION
    assert re.fullmatch(r"[0-9a-f]{64}", huella["commentary"])
    assert re.fullmatch(r"[0-9a-f]{64}", huella["data"])


def test_preview_never_touches_site_or_data(tmp_path, monkeypatch):
    root = copy_root(tmp_path / "root")
    before = {d: snapshot(root / d) for d in ("site", "data") if (root / d).exists()}
    assert run(root, monkeypatch) == 0
    assert {d: snapshot(root / d) for d in before} == before


def _change_and_compare(root, monkeypatch, capsys, change):
    assert run(root, monkeypatch) == 0
    shown = root / "shown.json"
    shown.write_bytes((folder(root) / "huella.json").read_bytes())
    assert run(root, monkeypatch, "--compare", str(shown)) == 0
    capsys.readouterr()
    change(root)
    code = run(root, monkeypatch, "--compare", str(shown))
    return code, capsys.readouterr().err


def test_compare_detects_commentary_change(tmp_path, monkeypatch, capsys):
    def change(root):
        path = root / "reports" / REPORT / "commentary" / f"{EDITION}.yaml"
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("Lo que más\n", "Lo que sobre todo\n", 1), encoding="utf-8")

    code, err = _change_and_compare(copy_root(tmp_path / "root"), monkeypatch, capsys, change)
    assert code == 4 and "comentario" in err and "datos" not in err


def test_compare_detects_data_change(tmp_path, monkeypatch, capsys):
    def change_value(root):
        path = root / "data" / "curated" / REPORT / "mart_tipos.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        lines = [
            ",".join([line.split(",")[0], "3.0"] + line.split(",")[2:])
            if line.startswith("2026-05,")
            else line
            for line in lines
        ]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    code, err = _change_and_compare(copy_root(tmp_path / "root"), monkeypatch, capsys, change_value)
    assert code == 4 and "datos" in err


def test_compare_reads_before_overwriting(tmp_path, monkeypatch, capsys):
    root = copy_root(tmp_path / "root")
    assert run(root, monkeypatch) == 0
    path = root / "reports" / REPORT / "commentary" / f"{EDITION}.yaml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("Lo que más\n", "Lo que sobre todo\n", 1), encoding="utf-8")
    assert run(root, monkeypatch, "--compare", str(folder(root) / "huella.json")) == 4


def test_preview_without_commentary(tmp_path, monkeypatch):
    root = copy_root(tmp_path / "root")
    (root / "reports" / REPORT / "commentary" / f"{EDITION}.yaml").unlink()
    assert run(root, monkeypatch) == 0
    assert "Sin comentario todavía" in (folder(root) / "comentario.md").read_text("utf-8")


def test_preview_incomplete_month(tmp_path, monkeypatch, capsys):
    root = copy_root(tmp_path / "root")
    assert run(root, monkeypatch, edition="202612") == 1
    assert "estat_hicp" in capsys.readouterr().err
    assert not folder(root, "202612").exists()


def png_size(path):
    import struct

    return struct.unpack(">II", path.read_bytes()[16:24])


def test_preview_images(previewed):
    from factory.pdf import pdf_pages

    out = folder(previewed)
    assert png_size(out / "dashboard-ordenador.png")[0] == 1440
    assert png_size(out / "dashboard-ordenador.png")[1] > 1000
    assert png_size(out / "dashboard-movil.png")[0] == 390
    assert png_size(out / "imagen-movil.png") == (1080, 1350)
    assert png_size(out / "imagen-enlace.png") == (1200, 627)
    assert (out / "onepager.png").exists()
    pages = sorted(out.glob("informe-*.png"))
    assert len(pages) == pdf_pages(out / "informe.pdf") >= 1


def test_preview_clears_old_files(tmp_path, monkeypatch):
    root = copy_root(tmp_path / "root")
    out = folder(root)
    out.mkdir(parents=True)
    (out / "informe-9.png").write_bytes(b"old")
    (out / "viejo.txt").write_text("old")
    assert run(root, monkeypatch) == 0
    assert not (out / "informe-9.png").exists() and not (out / "viejo.txt").exists()


def test_compare_detects_dashboard_text_change(tmp_path, monkeypatch, capsys):
    """Review I1: a figure in the dashboard text that is not a chart (INE note) is fingerprinted."""

    def change(root):
        path = root / "data" / "curated" / REPORT / "mart_ine.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        head = lines[0].split(",")
        lines = [
            ",".join(v if i == 0 else "9.9" for i, v in enumerate(line.split(",")))
            if line.startswith("2026-11,")
            else line
            for line in lines
        ]
        assert head[0] == "date"
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    code, err = _change_and_compare(copy_root(tmp_path / "root"), monkeypatch, capsys, change)
    assert code == 4 and "datos" in err and "comentario" not in err


def test_preview_refuses_a_two_page_onepager(tmp_path, monkeypatch, capsys):
    """Marc, 1 Jan 2027: the one-pager takes one page, always; a longer one is never shown."""
    import factory.preview as preview

    root = copy_root(tmp_path / "root")
    monkeypatch.setattr(preview, "pdf_pages", lambda path: 2 if "onepager" in str(path) else 1)
    assert run(root, monkeypatch) == 1
    assert "one-pager" in capsys.readouterr().err
    assert not folder(root).exists()
