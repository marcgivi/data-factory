"""factory edition and factory pages (spec 2026-12-30)."""

import shutil

from conftest import REPORT, copy_root

from factory.cli import main


def test_edition_command_refuses_existing(site_root, tmp_path, monkeypatch, capsys):
    root = tmp_path / "root"
    shutil.copytree(site_root, root)
    monkeypatch.chdir(root)
    code = main(["edition", "--report", REPORT, "--edition", "202611", "--published", "2027-01-09"])
    assert code == 1
    assert "ya existe" in capsys.readouterr().err


def test_edition_command_premise_broken_exit_3(tmp_path, monkeypatch, capsys):
    root = copy_root(tmp_path / "root")
    ref = root / "reports" / REPORT / "reference" / "ecb_hike_cycles.csv"
    lines = ref.read_text(encoding="utf-8").splitlines()
    ref.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    monkeypatch.chdir(root)
    code = main(["edition", "--report", REPORT, "--edition", "202611", "--published", "2027-01-08"])
    assert code == 3
    assert "2026-06" in capsys.readouterr().err
    assert not (root / "site" / REPORT / "ediciones" / "202611").exists()


def test_edition_command_bad_date(tmp_path, monkeypatch, capsys):
    root = copy_root(tmp_path / "root")
    monkeypatch.chdir(root)
    code = main(["edition", "--report", REPORT, "--edition", "202611", "--published", "8/1/27"])
    assert code == 1


def test_pages_command(site_root, tmp_path, monkeypatch, capsys):
    root = tmp_path / "root"
    shutil.copytree(site_root, root)
    (root / "site" / "index.html").unlink()
    monkeypatch.chdir(root)
    assert main(["pages"]) == 0
    assert (root / "site" / "index.html").exists()
    assert "site/index.html" in capsys.readouterr().out


def test_edition_command_without_commentary(tmp_path, monkeypatch, capsys):
    root = copy_root(tmp_path / "root")
    monkeypatch.chdir(root)
    args = ["edition", "--report", REPORT, "--edition", "202610", "--published", "2026-12-08"]
    assert main(args) == 1
    assert "comentario" in capsys.readouterr().err
    assert not (root / "site" / REPORT / "ediciones" / "202610").exists()
