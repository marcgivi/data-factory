"""The three GitHub workflows and the push helper (spec 2026-12-31-github-actions-design.md)."""

import os
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WF = ROOT / ".github" / "workflows"
PUSH = ROOT / "scripts" / "push.sh"


def load(name):
    data = yaml.safe_load((WF / name).read_text(encoding="utf-8"))
    data["on"] = data.pop(True, data.get("on"))  # YAML reads the key `on` as True
    return data


def steps(workflow, job):
    return workflow["jobs"][job]["steps"]


def test_workflows_lint():
    files = [str(WF / n) for n in ("data.yml", "publish.yml", "deploy.yml")]
    result = subprocess.run(["actionlint", *files], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_data_schedule_and_concurrency():
    wf = load("data.yml")
    assert wf["on"]["schedule"] == [{"cron": "17 6 20,27 * *"}]
    assert "workflow_dispatch" in wf["on"]
    assert wf["concurrency"] == {"group": "data", "cancel-in-progress": False}
    text = (WF / "data.yml").read_text(encoding="utf-8")
    assert "factory data" in text and "factory status" in text
    assert "scripts/push.sh" in text


def test_publish_is_manual_and_serialised():
    wf = load("publish.yml")
    assert list(wf["on"]) == ["workflow_dispatch"]
    assert set(wf["on"]["workflow_dispatch"]["inputs"]) == {"report", "edition"}
    assert wf["concurrency"] == {"group": "site", "cancel-in-progress": False}
    text = (WF / "publish.yml").read_text(encoding="utf-8")
    assert "TZ=Europe/Madrid date +%F" in text
    assert "actions/upload-pages-artifact@v5" in text and "actions/deploy-pages@v5" in text


def test_publish_commits_only_after_success():
    """Review Focus 4: a failed publication pushes nothing and deploys nothing."""
    job = next(iter(load("publish.yml")["jobs"].values()))
    for step in job["steps"]:
        text = f"{step.get('run', '')} {step.get('uses', '')}"
        condition = str(step.get("if", ""))
        if any(k in text for k in ("push.sh", "upload-pages-artifact", "deploy-pages")):
            assert "always()" not in condition and "failure()" not in condition, step
        if "factory.notices" in text:
            assert "failure()" in condition


def test_deploy_on_site_changes():
    wf = load("deploy.yml")
    assert wf["on"]["push"] == {"branches": ["main"], "paths": ["site/**"]}
    assert "workflow_dispatch" in wf["on"]
    assert wf["concurrency"] == {"group": "site", "cancel-in-progress": False}


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)


def _clone(tmp_path, remote, name):
    path = tmp_path / name
    _git(tmp_path, "clone", "-q", str(remote), str(path))
    _git(path, "config", "user.name", "t")
    _git(path, "config", "user.email", "t@example.org")
    return path


def _remote_with_main(tmp_path):
    remote = tmp_path / "remote.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(remote))
    seed = _clone(tmp_path, remote, "seed")
    (seed / "a.txt").write_text("a\n")
    _git(seed, "add", "a.txt")
    _git(seed, "commit", "-q", "-m", "seed")
    _git(seed, "push", "-q", "origin", "HEAD:main")
    return remote


def test_push_retries_with_rebase(tmp_path):
    """Review Focus 2: main moved during the run; the push rebases and both commits survive."""
    remote = _remote_with_main(tmp_path)
    a, b = _clone(tmp_path, remote, "a"), _clone(tmp_path, remote, "b")
    (b / "b.txt").write_text("b\n")
    _git(b, "add", "b.txt")
    _git(b, "commit", "-q", "-m", "from b")
    _git(b, "push", "-q", "origin", "HEAD:main")
    (a / "data").mkdir()
    (a / "data" / "x.txt").write_text("x\n")
    result = subprocess.run(
        ["bash", str(PUSH), "data: test", "data/"], cwd=a, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    log = _git(a, "log", "--format=%s %an", "origin/main").stdout
    assert "data: test Fábrica (GitHub Actions)" in log and "from b" in log


def test_data_commit_never_fails_when_empty(tmp_path):
    """Review Focus 5: nothing to commit is not an error."""
    remote = _remote_with_main(tmp_path)
    a = _clone(tmp_path, remote, "a")
    before = _git(a, "rev-parse", "HEAD").stdout
    env = {**os.environ}
    result = subprocess.run(
        ["bash", str(PUSH), "data: nothing", "."], cwd=a, capture_output=True, text=True, env=env
    )
    assert result.returncode == 0, result.stderr
    assert _git(a, "rev-parse", "HEAD").stdout == before


def test_publish_notice_says_when_saved_but_not_deployed():
    """Review I1: a deploy that fails after the push says so, and how to finish it."""
    job = next(iter(load("publish.yml")["jobs"].values()))
    push = next(s for s in job["steps"] if "push.sh" in s.get("run", ""))
    assert push["id"] == "push"
    notice = next(s for s in job["steps"] if "factory.notices" in s.get("run", ""))
    text = str(notice)
    assert "steps.push.outcome" in text and "--note" in text and "deploy.yml" in text


def test_data_loop_survives_a_failed_notice():
    """A notice that GitHub fails to open is logged and the loop goes on (Marc, 1 Jan 2027)."""
    text = (WF / "data.yml").read_text(encoding="utf-8")
    calls = [line for line in text.splitlines() if "factory.notices" in line]
    assert len(calls) == 4
    assert all("|| echo" in line for line in calls)


def test_publish_notice_on_timeout_and_deploy_retried():
    """A publication cut by the time limit raises a notice; the deployment is tried twice."""
    job = next(iter(load("publish.yml")["jobs"].values()))
    notice = next(s for s in job["steps"] if "factory.notices" in s.get("run", ""))
    assert "cancelled()" in notice["if"] and "failure()" in notice["if"]
    deploys = [s for s in job["steps"] if "deploy-pages" in s.get("uses", "")]
    assert len(deploys) == 2
    assert deploys[0]["continue-on-error"] is True
    assert deploys[1]["if"] == "steps.deploy.outcome == 'failure'"
