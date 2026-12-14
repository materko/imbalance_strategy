"""Hook Claude Code PreToolUse: AI nečíta surové dáta trhov priamo (§19 smernice, audit zadania výskumu, nález 4).

- Hook beží pre každú rolu klonu (`.claude/settings.json`, skript `tester/githooks/claude-pretooluse-data`).
- Read, Grep a Glob s cestou v `data/archive/` alebo `data/live/` sa zastavia.
- Príkaz Bash, ktorý tieto adresáre spomenie, sa zastaví; výnimkou sú `git` príkazy bez obsahu súborov.
- Dáta číta len kód (`python -m tester.…`), ktorý ich oreže na L trhu (`tester.research.guard`, `tester.register`).
- Hook je pohodlie, nie strážca: interpret s cestou poskladanou za behu ho obíde; to je známa medzera.
- Exit 2 nástroj zastaví a text na stderr dostane AI ako dôvod; používateľ môže príkaz spustiť sám cez `!`.
- Modul smie importovať len štandardnú knižnicu a `tradebot.core.paths` (hook beží pri každom nástroji).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from tradebot.core.paths import DATA_ARCHIVE, LIVE_DATA, REPO

#: adresáre so surovými dátami trhov (obsahujú aj trezor B, rok A a C)
PROTECTED = (DATA_ARCHIVE, LIVE_DATA)
_MENTION = re.compile(r"data[\\/]+(archive|live)(?![\w-])", re.IGNORECASE)
#: git príkazy, ktoré obsah súboru nevypíšu
_GIT_OK = re.compile(r"^\s*git\s+(status|log|add|commit|ls-files|rm|mv|restore|checkout|stash|fetch|pull|push|"
                     r"rebase|merge|lfs)\b")
_REASON = ("Surové dáta trhov (`data/archive/`, `data/live/`) AI nečíta priamo: obsahujú trezor B, rok A a C "
           "(§19 smernice). Dáta načítaj cez kód výskumu alebo testera, ktorý ich oreže na L. Ak ich treba "
           "naozaj otvoriť, nech príkaz spustí používateľ sám s prefixom `!`.")


def _inside(path: str, root: Path) -> bool:
    p = Path(path)
    if not p.is_absolute():
        p = root / p
    try:
        p = p.resolve()
    except OSError:
        return False
    return any(p == d.resolve() or d.resolve() in p.parents for d in PROTECTED)


def verdict(payload: dict[str, Any], root: Path | None = None) -> str | None:
    """Dôvod zastavenia nástroja, alebo None, keď nástroj smie bežať."""
    root = Path(root or REPO)
    tool = str(payload.get("tool_name") or "")
    inp = payload.get("tool_input") or {}
    if tool in ("Read", "Grep", "Glob"):
        paths = [inp.get(k) for k in ("file_path", "path") if inp.get(k)]
        if tool == "Glob" and inp.get("pattern"):
            paths.append(str(Path(inp.get("path") or root) / str(inp["pattern"]).split("*")[0]))
        # pri Grep je `pattern` hľadaný text, pri Glob cesta
        keys = ("pattern", "glob") if tool == "Glob" else ("glob",)
        if any(_inside(str(p), root) for p in paths) or any(_MENTION.search(str(inp.get(k) or "")) for k in keys):
            return _REASON
        return None
    if tool == "Bash":
        cmd = str(inp.get("command") or "")
        if _MENTION.search(cmd) and not all(_GIT_OK.match(part) for part in re.split(r"&&|\|\||;|\|", cmd)
                                             if part.strip()):
            return _REASON
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except (ValueError, OSError):
        return 0
    why = verdict(payload if isinstance(payload, dict) else {})
    if why:
        sys.stderr.buffer.write((why + "\n").encode("utf-8"))      # Windows: konzola nie je UTF-8
        sys.stderr.flush()
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
