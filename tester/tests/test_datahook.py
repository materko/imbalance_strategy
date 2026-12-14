"""Hook Claude Code, ktorý AI nedovolí čítať surové dáta trhov (`tester.datahook`, §19 smernice).

- Read, Grep a Glob v `data/archive/` a `data/live/` sa zastavia, iné cesty nie.
- Bash, ktorý tieto adresáre spomenie, sa zastaví; `git status` a podobné príkazy bez obsahu súborov prejdú.
- Skript hooku vráti exit 2 a dôvod na stderr v UTF-8.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from tester import datahook
from tradebot.core.paths import DATA_ARCHIVE, REPO

_A = "data" + "/archive"            # text cesty poskladaný, aby príkazy s týmto súborom hook nezastavil
_L = "data" + "\\live"


@pytest.mark.parametrize("tool,inp", [
    ("Read", {"file_path": str(DATA_ARCHIVE / "tester" / "databento" / "futures" / "ES_USD-1m-2012.feather")}),
    ("Read", {"file_path": f"{_A}/tester/x.feather"}),
    ("Read", {"file_path": f"{_L}\\candles\\x.feather"}),
    ("Grep", {"pattern": "close", "path": _A}),
    ("Glob", {"pattern": f"{_A}/**/*.feather"}),
    ("Glob", {"pattern": "*.feather", "path": str(DATA_ARCHIVE)}),
    ("Bash", {"command": f"python -c \"import pandas as pd; pd.read_feather('{_A}/tester/x.feather')\""}),
    ("Bash", {"command": f"xxd {_A}/tester/x.feather | head"}),
    ("Bash", {"command": f"git show HEAD:{_A}/tester/x.feather"}),
    ("Bash", {"command": f"git status --short {_A} | head"}),
])
def test_raw_market_data_is_blocked(tool, inp):
    assert datahook.verdict({"tool_name": tool, "tool_input": inp}, REPO)


@pytest.mark.parametrize("tool,inp", [
    ("Read", {"file_path": str(REPO / "tester" / "research" / "engine.py")}),
    ("Read", {"file_path": "docs/DATA.md"}),
    ("Grep", {"pattern": _A, "path": "docs"}),
    ("Glob", {"pattern": "tester/research/*.py"}),
    ("Bash", {"command": f"git status --short {_A}"}),
    ("Bash", {"command": f"git add {_A}/tester/x.rolls.json && git commit -m x"}),
    ("Bash", {"command": "python -m tester.research run tester/research/hypotheses/rs-x.json"}),
    ("Bash", {"command": "ls tester/research"}),
    ("Edit", {"file_path": f"{_A}/tester/x.json"}),
])
def test_other_tools_and_paths_pass(tool, inp):
    assert datahook.verdict({"tool_name": tool, "tool_input": inp}, REPO) is None


def _hook(payload: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-m", "tester.datahook"], input=payload.encode("utf-8"),
                          capture_output=True, cwd=REPO)


def test_hook_script_exit_code_and_reason():
    p = _hook(json.dumps({"tool_name": "Read", "tool_input": {"file_path": f"{_A}/tester/x.feather"}}))
    assert p.returncode == 2 and "§19 smernice" in p.stderr.decode("utf-8")
    assert _hook(json.dumps({"tool_name": "Read", "tool_input": {"file_path": "README.md"}})).returncode == 0
    assert _hook("nie json").returncode == 0
