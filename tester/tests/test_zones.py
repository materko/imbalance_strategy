"""Zóny repozitára (tester/zones.json, tester.zones): čo smie tester meniť a kto to stráži."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from tester import zones
from tradebot.core.paths import REPO

ZONES = zones.load()


@pytest.mark.parametrize("pattern,path,ok", [
    ("tradebot/strategies/*/**", "tradebot/strategies/nova/engine.py", True),
    ("tradebot/strategies/*/**", "tradebot/strategies/nova/docs/ZADANIE.md", True),
    ("tradebot/strategies/*/**", "tradebot/strategies/__init__.py", False),
    ("tradebot/strategies/*/**", "tradebot/strategies/nova", False),
    ("docs/SMERNICA_TESTOVANIA.md", "docs/SMERNICA_TESTOVANIA.md", True),
    ("docs/SMERNICA_TESTOVANIA.md", "docs/SMERNICA_TESTOVANIA.md.bak", False),
    ("tester/runs/**", "tester/runsx/a.json", False),
])
def test_vzor_cesty(pattern, path, ok):
    assert zones._match(pattern, path) is ok


@pytest.mark.parametrize("path,zone", [
    ("tradebot/strategies/nova/engine.py", "tester"),
    ("tradebot/strategies/nova/platforms/ninjatrader/Nova.cs", "tester"),
    ("tradebot/strategies/nova/tests/test_engine.py", "tester"),
    ("tester/runs/20261209-120000-abcdef/run.json", "tester"),
    ("tester/profiles/moj.json", "tester"),
    ("tester/register/hypoteza.md", "tester"),
    ("docs/SMERNICA_TESTOVANIA.md", "tester"),
    ("docs/merania/2026-12-09-nova.md", "tester"),
    ("tradebot\\strategies\\nova\\config.py", "tester"),
    ("tradebot/strategies/ibs/engine.py", "tester"),         # aj stratégia, ktorá ide naživo
    ("tradebot/strategies/ibs/ports/csharp/IbsEngine.cs", "tester"),   # C# port stratégie
    ("tradebot/strategies/ibsnet/__init__.py", "tester"),
    ("tradebot/strategies/ibs/configs/golden_binance_btcusdt_3m.json", "tester"),
    ("docs/profily_archiv/ibs/nas100_dukas_3m.json", "tester"),
    ("tradebot/core/ports/csharp/TradeBot.Core/Engine.cs", "app"),    # C# runtime
    ("tradebot/live/drivers/mt5.py", "app"),
    ("deploy/mt5/TradeBotExecutor.mq5", "app"),
    ("tester/hub/server.py", "app"),
    ("tester/smernica/driver.py", "app"),                    # automat smernice je framework
    ("tradebot/strategies/__init__.py", "app"),
    ("tradebot/strategies/base.py", "app"),
    ("tradebot/core/engine.py", "app"),
    ("tradebot/adapters/mt5/TradeBotEA.mqh", "app"),
    ("tester/webapp/runner.py", "app"),
    ("tester/zones.json", "app"),
    ("tester/zones.py", "app"),
    ("tester/githooks/pre-push", "app"),
    (".github/workflows/tester-merge.yml", "app"),
    (".claude/settings.json", "app"),
    ("CLAUDE.md", "app"),
    ("README.md", "app"),
    ("docs/STRATEGIE.md", "app"),
])
def test_zona_cesty(path, zone):
    assert zones.zone_of(path, ZONES) == zone


def test_readme_smie_tester_menit_len_v_tabulke_strategii():
    start, end = ZONES["generated_blocks"]["README.md"]
    old = f"# TradeBot\n\nÚvod.\n\n{start}\n159 stratégií\n{end}\n\nKoniec.\n"
    in_block = old.replace("159 stratégií", "160 stratégií")
    outside = in_block.replace("Úvod.", "Iný úvod.")
    read = {"old": old}

    def check(new):
        return zones.violations(["README.md"], lambda p: read["old"], lambda p: new, ZONES)

    assert check(in_block) == []
    assert [v.path for v in check(outside)] == ["README.md"]
    assert [v.path for v in check(old.replace(end, ""))] == ["README.md"]   # zmazaná značka


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True,
                          encoding="utf-8").stdout.strip()


def _commit(repo: Path, files: dict[str, str], msg: str) -> str:
    for name, text in files.items():
        p = repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", msg)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path):
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "t@example.invalid")
    _git(tmp_path, "config", "user.name", "t")
    _commit(tmp_path, {"tester/webapp/app.py": "a\n", "tradebot/strategies/ibs/engine.py": "e\n"}, "base")
    return tmp_path


def test_vetva_testera_len_s_vlastnou_strategiou_a_behmi_prejde(repo):
    _git(repo, "switch", "-q", "-c", "tester/peter")
    _commit(repo, {"tradebot/strategies/nova/engine.py": "n\n", "tester/runs/r1/run.json": "{}\n"}, "nova")
    assert zones.check_range("main", "HEAD", repo, ZONES) == []


def test_vetva_testera_so_zmenou_aplikacie_neprejde(repo):
    _git(repo, "switch", "-q", "-c", "tester/peter")
    _commit(repo, {"tradebot/strategies/nova/engine.py": "n\n", "tester/webapp/app.py": "b\n",
                   "tradebot/strategies/ibs/engine.py": "f\n", "tradebot/core/engine.py": "c\n"}, "zasah")
    found = zones.check_range("main", "HEAD", repo, ZONES)
    assert sorted(v.path for v in found) == ["tester/webapp/app.py", "tradebot/core/engine.py"]
    assert all("developer" in v.reason for v in found)


def test_zmeny_aplikacie_z_main_zlucene_do_vetvy_testera_sa_nepocitaju(repo):
    _git(repo, "switch", "-q", "-c", "tester/peter")
    _commit(repo, {"tradebot/strategies/nova/engine.py": "n\n"}, "nova")
    _git(repo, "switch", "-q", "main")
    _commit(repo, {"tester/webapp/app.py": "developer\n"}, "developer")
    _git(repo, "switch", "-q", "tester/peter")
    _git(repo, "merge", "-q", "--no-edit", "main")
    _commit(repo, {"tester/runs/r2/run.json": "{}\n"}, "beh")
    assert zones.check_range("main", "HEAD", repo, ZONES) == []


def test_pre_push_developer_nekontroluje_tester_ano(repo, monkeypatch, capsys):
    _git(repo, "switch", "-q", "-c", "tester/peter")
    head = _commit(repo, {"tester/webapp/app.py": "b\n"}, "zasah")
    base = _git(repo, "rev-parse", "main")
    line = f"refs/heads/tester/peter {head} refs/heads/tester/peter {base}\n"
    real = zones.check_range
    monkeypatch.setattr(zones, "check_range", lambda b, h: real(b, h, repo, ZONES))
    monkeypatch.setattr(zones, "role", lambda: "developer")
    assert zones._pre_push(line) == 0
    monkeypatch.setattr(zones, "role", lambda: "tester")
    assert zones._pre_push(line) == 1
    assert "tester/webapp/app.py" in capsys.readouterr().err
    assert zones._pre_push(f"(delete) {'0' * 40} refs/heads/tester/peter {base}\n") == 0


@pytest.mark.parametrize("role,path,code", [
    ("tester", REPO / "tester/webapp/runner.py", 2),
    ("tester", REPO / "tradebot/core/engine.py", 2),
    ("tester", REPO / "tradebot/strategies/ibs/engine.py", 0),
    ("tester", REPO / "tradebot/strategies/nova_strategia/engine.py", 0),
    ("tester", REPO / "docs/SMERNICA_TESTOVANIA.md", 0),
    ("tester", Path(tempfile.gettempdir()) / "mimo_repa.txt", 0),
    ("developer", REPO / "tester/webapp/runner.py", 0),
    (None, REPO / "tester/webapp/runner.py", 0),
])
def test_claude_hook_zastavi_testerovi_zapis_do_aplikacie(monkeypatch, capsys, role, path, code):
    monkeypatch.setattr(zones, "role", lambda: role)
    stdin = json.dumps({"tool_name": "Edit", "tool_input": {"file_path": str(path)}})
    assert zones._claude_hook(stdin) == code
    if code:
        assert "Režim TESTER" in capsys.readouterr().err


def test_rola_berie_prvy_existujuci_subor(tmp_path):
    a, b = tmp_path / ".ibs-role", tmp_path / ".tradebot-role"
    assert zones.role((a, b)) is None
    b.write_text("tester\n", encoding="utf-8")
    assert zones.role((a, b)) == "tester"
    a.write_text("Developer\n", encoding="utf-8")
    assert zones.role((a, b)) == "developer"


def test_kontrola_zon_ide_bez_zavislosti():
    """Action tester-merge púšťa `python -m tester.zones` bez inštalácie balíkov."""
    code = ("import sys, tester.zones; "
            "print(sorted({m.split('.')[0] for m in sys.modules} & {'numpy', 'pandas', 'freqtrade', 'talib'}))")
    out = subprocess.run([sys.executable, "-c", code], cwd=REPO, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


def test_hooky_su_spustitelne_v_gite():
    out = _git(REPO, "ls-files", "-s", "tester/githooks")
    modes = dict(line.split()[0::3] for line in out.splitlines())
    assert modes and all(m == "100755" for m in modes), modes


def test_zmeneny_framework_v_klone_najde_upravene_aj_nove_subory_mimo_zon(repo):
    """Beh z takého klonu webapp označí ⚠ (`framework_dirty`): nedá sa zopakovať z commitu, ktorý nesie."""
    assert zones.dirty_framework(repo, ZONES) == []
    (repo / "tester/webapp/app.py").write_text("zmena\n", encoding="utf-8")
    (repo / "tradebot/core").mkdir(parents=True)
    (repo / "tradebot/core/novy.py").write_text("x\n", encoding="utf-8")
    (repo / "tradebot/strategies/nova").mkdir(parents=True)
    (repo / "tradebot/strategies/nova/engine.py").write_text("n\n", encoding="utf-8")   # zóna testera
    (repo / "tester/runs/r1").mkdir(parents=True)
    (repo / "tester/runs/r1/run.json").write_text("{}\n", encoding="utf-8")
    assert zones.dirty_framework(repo, ZONES) == ["tester/webapp/app.py", "tradebot/core/novy.py"]
