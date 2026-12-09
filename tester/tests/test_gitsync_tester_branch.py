"""Push webapp z klonu testera do vetvy `tester/<meno>` (tester/zones.json `"webapp_push": "branch"`, docs/ZONY.md)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from tester import zones as zones_mod
from tester.webapp import gitsync

BRANCH_MODE = {"tester_branch_prefix": "tester/", "webapp_push": "branch"}


def _sh(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, text=True,
                          encoding="utf-8").stdout.strip()


def _write(repo: Path, name: str, text: str) -> None:
    p = repo / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


@pytest.fixture
def klon(tmp_path: Path, monkeypatch):
    origin = tmp_path / "origin.git"
    _sh(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    _sh(tmp_path, "clone", "-q", str(origin), "klon")
    repo = tmp_path / "klon"
    for k, v in (("user.name", "Peter Payerchin"), ("user.email", "p@example.invalid"), ("core.autocrlf", "false")):
        _sh(repo, "config", k, v)
    _write(repo, "tester/webapp/app.py", "a\n")
    _sh(repo, "add", "-A")
    _sh(repo, "commit", "-qm", "base")
    _sh(repo, "push", "-q", "origin", "HEAD:main")

    for name, d in (("RUNS_DIR", "runs"), ("SWEEPS_DIR", "sweeps"), ("ANALYTICS_DIR", "analytics"),
                    ("ARCHIVE_DIR", "archive")):
        monkeypatch.setattr(gitsync, name, repo / "tester" / d)
    monkeypatch.setattr(gitsync, "PROFILES_DIR", repo / "tester" / "profiles")
    monkeypatch.setattr(gitsync, "VAULTS_FILE", repo / "tester" / "register" / "vaults.json")
    monkeypatch.setattr(gitsync, "REPO", repo)
    monkeypatch.setattr(gitsync, "_zones", lambda: BRANCH_MODE)
    monkeypatch.setattr(zones_mod, "role", lambda: "tester")
    monkeypatch.delenv("IBS_GIT_BRANCH", raising=False)
    monkeypatch.delenv("TRADEBOT_GIT_BRANCH", raising=False)
    return repo, origin


def test_meno_testera_do_nazvu_vetvy():
    assert gitsync.tester_slug("Peter Payerchin") == "peter-payerchin"
    assert gitsync.tester_slug("Ľuboš Šťastný") == "lubos-stastny"
    assert gitsync.tester_slug("  ") == "tester"


def test_vetva_testera_len_ked_ju_zony_zapnu_a_klon_nie_je_developerov(klon, monkeypatch):
    assert gitsync.push_branch() == "tester/peter-payerchin"
    assert gitsync.push_branch("Martin") == "tester/martin"
    monkeypatch.setattr(zones_mod, "role", lambda: "developer")
    assert gitsync.push_branch() == "main"
    monkeypatch.setattr(zones_mod, "role", lambda: None)
    assert gitsync.push_branch() == "tester/peter-payerchin"
    monkeypatch.setattr(gitsync, "_zones", lambda: {"webapp_push": "main"})
    assert gitsync.push_branch() == "main"
    monkeypatch.setattr(gitsync, "_zones", lambda: BRANCH_MODE)
    monkeypatch.setenv("TRADEBOT_GIT_BRANCH", "test-vetva")
    assert gitsync.push_branch() == "test-vetva"


def test_push_testera_ide_do_jeho_vetvy_aj_so_strategiou_a_main_necha(klon):
    repo, origin = klon
    main_pred = _sh(origin, "rev-parse", "main")
    _write(repo, "tradebot/strategies/nova/engine.py", "n\n")      # stratégiu commitol tester (Claude)
    _sh(repo, "add", "-A")
    _sh(repo, "commit", "-qm", "nova stratégia")
    _write(repo, "tester/runs/r1/run.json", "{}\n")                 # beh commitne až Push

    r = gitsync.push(author="Peter Payerchin")
    assert r["ok"], r["output"]
    assert "tester/peter-payerchin" in r["output"] and "tester-merge" in r["output"]
    assert r["push_branch"] == "tester/peter-payerchin"
    assert _sh(origin, "rev-parse", "main") == main_pred
    subory = _sh(origin, "ls-tree", "-r", "--name-only", "tester/peter-payerchin").splitlines()
    assert {"tradebot/strategies/nova/engine.py", "tester/runs/r1/run.json"} <= set(subory)


def test_push_testera_so_zmenou_frameworku_odmietne(klon):
    repo, origin = klon
    _write(repo, "tester/webapp/app.py", "zasah\n")
    _sh(repo, "commit", "-qam", "zásah do webapp")
    r = gitsync.push(author="Peter Payerchin")
    assert not r["ok"]
    assert "tester/webapp/app.py" in r["output"] and "Push zrušený" in r["output"]
    assert _sh(origin, "branch", "--list", "tester/*") == ""


def test_druhy_push_po_rebase_prepise_vetvu_testera(klon):
    """Action vetvu ešte nezlúčila a main sa pohol: rebase zmení SHA, Push vetvu testera prepíše."""
    repo, origin = klon
    _write(repo, "tester/runs/r1/run.json", "{}\n")
    assert gitsync.push(author="Peter Payerchin")["ok"]
    dev = repo.parent / "dev"
    _sh(repo.parent, "clone", "-q", str(origin), "dev")
    for k, v in (("user.name", "materko"), ("user.email", "m@example.invalid"), ("core.autocrlf", "false")):
        _sh(dev, "config", k, v)
    _write(dev, "tester/webapp/app.py", "developer\n")
    _sh(dev, "commit", "-qam", "developer")
    _sh(dev, "push", "-q", "origin", "HEAD:main")

    _write(repo, "tester/runs/r2/run.json", "{}\n")
    r = gitsync.push(author="Peter Payerchin")
    assert r["ok"], r["output"]
    subory = _sh(origin, "ls-tree", "-r", "--name-only", "tester/peter-payerchin").splitlines()
    assert {"tester/runs/r1/run.json", "tester/runs/r2/run.json"} <= set(subory)
    assert _sh(origin, "merge-base", "--is-ancestor", "main", "tester/peter-payerchin") == ""
