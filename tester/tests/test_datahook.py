"""Hook Claude Code, ktorý AI nedovolí čítať surové dáta trhov (`tester.datahook`, §19 smernice).

- Read, Grep a Glob v chránených skladoch sa zastavia, aj v inom klone a vo worktree; iné cesty nie.
- Bash a PowerShell, ktoré sklad spomenú, sa zastavia; úzky zoznam bezpečných príkazov prejde.
- Skript hooku vráti exit 2 a dôvod na stderr v UTF-8; chyba hooku nástroj nezastaví.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from tester import datahook
from tradebot.core.paths import DATA_ARCHIVE, REPO

_A = "data" + "/archive"            # text cesty poskladaný, aby príkazy s týmto súborom hook nezastavil
_T = "data" + "/tester"
_L = "data" + "\\live"


@pytest.mark.parametrize("tool,inp", [
    ("Read", {"file_path": str(DATA_ARCHIVE / "tester" / "databento" / "futures" / "ES_USD-1m-2012.feather")}),
    ("Read", {"file_path": f"{_A}/tester/x.feather"}),
    ("Read", {"file_path": f"{_L}\\candles\\x.feather"}),
    ("Read", {"file_path": f"{_T}/binance/futures/BTC_USDT_USDT-1m-futures.feather"}),
    ("Read", {"file_path": "data/quotemanager/es/x.csv".replace("data/", "data" + "/")}),
    ("Read", {"file_path": f"C:/iny/klon/.claude/worktrees/w1/{_A}/tester/x.feather"}),
    ("Read", {"file_path": f"/Users/x/repo/{_A.upper()}/tester/x.feather"}),
    ("Grep", {"pattern": "close", "path": _A}),
    ("Glob", {"pattern": f"{_A}/**/*.feather"}),
    ("Glob", {"pattern": "*.feather", "path": str(DATA_ARCHIVE)}),
    ("Bash", {"command": f"python -c \"import pandas as pd; pd.read_feather('{_A}/tester/x.feather')\""}),
    ("Bash", {"command": f"python -c \"import pandas as pd; pd.read_feather('{_T}/x.feather')\""}),
    ("Bash", {"command": f"xxd {_A}/tester/x.feather | head"}),
    ("Bash", {"command": f"git show HEAD:{_A}/tester/x.feather"}),
    ("Bash", {"command": f"git log -p --text -- {_A}/tester/x.feather"}),
    ("Bash", {"command": f"git stash show -p -- {_A}"}),
    ("Bash", {"command": f"git status {_A}\ncat {_A}/x.csv"}),
    ("Bash", {"command": f"git status $(cat {_A}/x)"}),
    ("Bash", {"command": f"git status {_A} & cat {_A}/x"}),
    ("Bash", {"command": "cd data && cat archive/x.csv"}),
    ("Bash", {"command": f"head \"{_A}/x.csv\""}),
    ("Bash", {"command": f"git log --oneline -- {_A} | cat {_A}/x"}),
    ("PowerShell", {"command": f"Get-Content {_L}\\x.csv"}),
    ("Bash", {"command": f"cat {_L}\\candles\\x.csv"}),
])
def test_raw_market_data_is_blocked(tool, inp):
    assert datahook.verdict({"tool_name": tool, "tool_input": inp}, REPO)


@pytest.mark.parametrize("tool,inp", [
    ("Read", {"file_path": str(REPO / "tester" / "research" / "engine.py")}),
    ("Read", {"file_path": "docs/DATA.md"}),
    ("Read", {"file_path": f"{_A}/tester/databento/futures/ES_USD-1m.rolls.json"}),
    ("Grep", {"pattern": _A, "path": "docs"}),
    ("Glob", {"pattern": "tester/research/*.py"}),
    ("Bash", {"command": f"git status --short {_A}"}),
    ("Bash", {"command": f"git add {_A}/tester/x.rolls.json && git commit -m \"x; {_A} y\""}),
    ("Bash", {"command": f"git diff -- {_A}/tester/databento/futures/ES_USD-1m.rolls.json"}),
    ("Bash", {"command": f"git diff --stat -- {_A}"}),
    ("Bash", {"command": f"git -C . --no-pager log --oneline -- {_A} | head -5"}),
    ("Bash", {"command": f"GIT_PAGER=cat git log --oneline -- {_A}"}),
    ("Bash", {"command": f"python -m tester.rolls_check --out {_A}/tester/x"}),
    ("Bash", {"command": f".venv/Scripts/python.exe -m tester.bento_import x --archive {_A}"}),
    ("Bash", {"command": f"ls -la {_A}/tester"}),
    ("Bash", {"command": f"grep -rn \"{_A}\" tradebot | head"}),
    ("Bash", {"command": "python -m tester.research run tester/research/hypotheses/rs-x.json"}),
    ("Bash", {"command": "ls tester/research"}),
    ("Edit", {"file_path": f"{_A}/tester/x.json"}),
    ("Read", {"file_path": "tester/data_tester_notes.md"}),
])
def test_other_tools_and_paths_pass(tool, inp):
    assert datahook.verdict({"tool_name": tool, "tool_input": inp}, REPO) is None


@pytest.mark.parametrize("cmd", [
    f"git show --stat HEAD:{_A}/tester/x.csv",                  # blob sa vypíše aj so --stat
    f"git diff --stat -U3 -- {_A}",
    f"git log -U3 -- {_A}",
    f"git log --cc -- {_A}",
    f"git show -m --stat -W -- {_A}",
    f"git log --ext-diff -- {_A}",
    f"git -c core.pager=cat log --oneline -- {_A}",
    f"git rebase --exec 'cat {_A}/x' HEAD~1",
    f"grep -e. {_A}/x.csv",
    f"grep --regexp=. {_A}/x.csv",
    f"grep -f {_A}/x.csv tradebot",
    f"rg -e close {_A}",
    "git -C data log -p",
    "pushd data && cat archive/x.csv",
    "cat ./data" + "/./archive/x.csv",
    f"grep -rn \"{_A}\" data",
])
def test_bash_bypasses_found_by_review_are_blocked(cmd):
    assert datahook.verdict({"tool_name": "Bash", "tool_input": {"command": cmd}}, REPO)


@pytest.mark.parametrize("cmd", [
    f"git log --stat --format=%h -n 5 -- {_A}",
    f"git show --name-only HEAD -- {_A}",
    f"git add -u {_A} && git commit -a -m x && git push -u origin HEAD",
    f"grep --include \"*.py\" -rn \"{_A}\" tradebot",
    f"rg -g \"*.md\" \"{_A}\" docs",
    f"grep -rn -e \"{_A}\" -e x tradebot",
])
def test_safe_git_and_grep_forms_pass(cmd):
    assert datahook.verdict({"tool_name": "Bash", "tool_input": {"command": cmd}}, REPO) is None


def test_bad_tool_input_does_not_crash():
    assert datahook.verdict({"tool_name": "Read", "tool_input": "retazec"}, REPO) is None


def _hook(payload: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "tester.datahook"], input=payload.encode("utf-8"),
                          capture_output=True, cwd=REPO)


def test_hook_script_exit_code_and_reason():
    p = _hook(json.dumps({"tool_name": "Read", "tool_input": {"file_path": f"{_A}/tester/x.feather"}}))
    assert p.returncode == 2 and "§19 smernice" in p.stderr.decode("utf-8")
    assert _hook(json.dumps({"tool_name": "Read", "tool_input": {"file_path": "README.md"}})).returncode == 0
    assert _hook("nie json").returncode == 0
    assert _hook(json.dumps({"tool_name": "Read", "tool_input": "retazec"})).returncode == 0
