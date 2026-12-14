"""Hook Claude Code PreToolUse: AI nečíta surové dáta trhov priamo (§19 smernice, audit zadania výskumu, nález 4).

- Hook beží pre každú rolu klonu (`.claude/settings.json`, skript `tester/githooks/claude-pretooluse-data`).
- Chránené sú sklady sviečok: `data/archive`, `data/live`, `data/tester`, `data/quotemanager`, `data/ninjatrader`
  a `tester/live/data_live_hub`; cesta sa rozpozná aj v inom klone a vo worktree.
- Read, Grep a Glob s cestou v chránenom sklade sa zastavia; Read metadát `*.rolls.json` a `*.contracts.json` prejde.
- Príkaz PowerShell, ktorý chránený sklad spomenie, sa zastaví vždy.
- Príkaz Bash, ktorý chránený sklad spomenie, sa zastaví, okrem úzkeho zoznamu bezpečných príkazov.
  - `git` bez výpisu obsahu súborov (`log` bez `-p`, `diff` a `show` len so `--stat` alebo s metadátami rolovania).
  - `python -m tester.…` alebo `python -m tradebot.…` bez `-c`, `ls`, `du` a `grep` so skladom len vo vzore.
  - Za bezpečným príkazom smie byť rúra do `head`, `tail`, `wc`, `sort` alebo `grep`.
- Známe medzery (hook je pohodlie, nie strážca):
  - interpret s cestou poskladanou za behu;
  - cesta z premennej prostredia;
  - `find … | xargs …` bez mena skladu;
  - Grep bez cesty z koreňa repozitára prehľadá textové súbory v `data/live`.
- Exit 2 nástroj zastaví a text na stderr dostane AI ako dôvod; používateľ môže príkaz spustiť sám cez `!`.
- Chyba hooku nástroj nezastaví (exit 1 s krátkym textom).
- Modul importuje štandardnú knižnicu a `tradebot.core.paths`, teda balík `tradebot.core` bez pandas.
"""

from __future__ import annotations

import json
import re
import shlex
import sys
from pathlib import Path
from typing import Any

from tradebot.core.paths import (DATA_ARCHIVE, LIVE_DATA, LIVE_DATA_HUB, NINJATRADER_DATA, QUOTEMANAGER_DATA, REPO,
                                 TESTER_DATA)

#: sklady sviečok (obsahujú aj trezor B, rok A a C)
PROTECTED = (DATA_ARCHIVE, LIVE_DATA, TESTER_DATA, QUOTEMANAGER_DATA, NINJATRADER_DATA, LIVE_DATA_HUB)
_MENTION = re.compile(r"(^|[^\w.-])data[\\/]+(archive|live|tester|quotemanager|ninjatrader)(?![\w.-])"
                      r"|tester[\\/]+live[\\/]+data_live_hub", re.IGNORECASE)
#: metadáta rolovania pri archíve (bez sviečok)
_META = re.compile(r"\.(rolls|contracts)\.json$", re.IGNORECASE)
_FILTERS = {"head", "tail", "wc", "sort", "grep", "uniq"}
_GIT_SAFE = {"status", "ls-files", "add", "rm", "mv", "restore", "checkout", "fetch", "pull", "push", "rebase",
             "merge", "commit", "lfs", "log", "diff", "show", "branch", "switch", "worktree", "rev-parse"}
_GIT_CONTENT = {"-p", "-u", "--patch", "--text", "-a", "--binary", "-L", "--word-diff", "--color-words"}
_GIT_SUMMARY = {"--stat", "--name-only", "--name-status", "--numstat", "--shortstat", "--summary"}
_REASON = ("Surové dáta trhov (sklady `data/archive`, `data/live`, `data/tester`, `data/quotemanager`, "
           "`data/ninjatrader`) AI nečíta priamo: obsahujú trezor B, rok A a C (§19 smernice). Dáta načítaj cez kód "
           "výskumu alebo testera, ktorý ich oreže na L. Ak ich treba naozaj otvoriť, nech príkaz spustí používateľ "
           "sám s prefixom `!`.")


def _mentions(text: str) -> bool:
    return bool(_MENTION.search(str(text).replace("\\\\", "\\")))


def _inside(path: str, root: Path) -> bool:
    if _mentions(path):
        return True
    p = Path(path)
    if not p.is_absolute():
        p = root / p
    try:
        p = p.resolve()
    except OSError:
        return False
    return any(p == d.resolve() or d.resolve() in p.parents for d in PROTECTED)


def _segments(cmd: str) -> list[tuple[str, list[str]]] | None:
    """Príkaz rozdelený na časti `(operátor pred časťou, tokeny)`; None, keď sa nedá bezpečne rozložiť."""
    if "`" in cmd or "$(" in cmd or "<(" in cmd:
        return None
    # spätná lomka v ceste (Windows) by v shlex zmizla: pred rozkladom je lomka
    lex = shlex.shlex(cmd.replace("\\", "/").replace("\r", "").replace("\n", " ; "), posix=True,
                      punctuation_chars=";&|()<>")
    lex.whitespace_split = True
    out: list[tuple[str, list[str]]] = []
    op, cur = ";", []
    try:
        for tok in lex:
            if tok and set(tok) <= set(";&|()<>"):
                if cur:
                    out.append((op, cur))
                op, cur = tok, []
            else:
                cur.append(tok)
    except ValueError:
        return None
    if cur:
        out.append((op, cur))
    return out


def _strip_env(tokens: list[str]) -> list[str]:
    i = 0
    while i < len(tokens) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[i]):
        i += 1
    return tokens[i:]


def _safe_git(args: list[str]) -> bool:
    i = 0
    while i < len(args) and args[i].startswith("-"):
        if args[i] in ("-C", "-c"):
            i += 1
        i += 1
    if i >= len(args) or args[i] not in _GIT_SAFE:
        return False
    sub, rest = args[i], args[i + 1:]
    if any(a in _GIT_CONTENT or a.startswith(("--patch", "-L")) for a in rest):
        return False
    if sub in ("diff", "show"):
        paths = [a for a in rest if _mentions(a)]
        return bool(set(rest) & _GIT_SUMMARY) or all(_META.search(a) for a in paths)
    if sub == "stash":
        return False
    return True


def _safe_segment(op: str, tokens: list[str], root: Path) -> bool:
    t = _strip_env(tokens)
    if not t:
        return True
    name = Path(t[0]).name.lower()
    if name in ("git", "git.exe"):
        return _safe_git(t[1:])
    if re.match(r"^python(3(\.\d+)?)?(\.exe)?$", name) and len(t) >= 3 and t[1] == "-m" \
            and re.match(r"^(tester|tradebot)(\.|$)", t[2]):
        return True
    if name in ("ls", "du", "dir"):
        return True
    if name in ("grep", "rg", "egrep"):
        args = [a for a in t[1:] if not a.startswith("-")]
        return not any(_mentions(a) for a in args[1:])          # sklad smie byť len vo vzore
    if name in _FILTERS and op == "|":
        return not any(_mentions(a) for a in t[1:])
    if name == "cd":
        return not (len(t) > 1 and _inside(t[1], root) or len(t) > 1 and Path(t[1]).name.lower() == "data")
    return not any(_mentions(a) for a in t)


def _cd_into_data(segs: list[tuple[str, list[str]]], root: Path) -> bool:
    for _, toks in segs:
        t = _strip_env(toks)
        if t and t[0] == "cd" and len(t) > 1 and (Path(t[1]).name.lower() == "data" or _inside(t[1], root)):
            return True
    return False


def _shell_verdict(cmd: str, root: Path) -> str | None:
    segs = _segments(cmd)
    if segs is None:
        return _REASON if _mentions(cmd) else None
    if _cd_into_data(segs, root):
        return _REASON
    if not _mentions(cmd):
        return None
    for op, toks in segs:
        t = _strip_env(toks)
        if op == "|" and t and Path(t[0]).name.lower() not in _FILTERS:
            return _REASON                                      # rúra smie ísť len do filtra
        if not _safe_segment(op, toks, root):
            return _REASON
    return None


def verdict(payload: dict[str, Any], root: Path | None = None) -> str | None:
    """Dôvod zastavenia nástroja, alebo None, keď nástroj smie bežať."""
    root = Path(root or REPO)
    tool = str(payload.get("tool_name") or "")
    inp = payload.get("tool_input")
    inp = inp if isinstance(inp, dict) else {}
    if tool in ("Read", "Grep", "Glob"):
        paths = [str(inp.get(k)) for k in ("file_path", "path") if inp.get(k)]
        if tool == "Read" and paths and all(_META.search(p) for p in paths):
            return None
        if tool == "Glob" and inp.get("pattern"):
            paths.append(str(Path(inp.get("path") or root) / str(inp["pattern"]).split("*")[0]))
            paths.append(str(inp["pattern"]))
        if tool == "Grep" and inp.get("glob"):
            paths.append(str(inp["glob"]))
        return _REASON if any(_inside(p, root) for p in paths) else None
    if tool == "Bash":
        return _shell_verdict(str(inp.get("command") or ""), root)
    if tool == "PowerShell":                                   # bez zoznamu bezpečných príkazov
        return _REASON if _mentions(str(inp.get("command") or "")) else None
    return None


def main() -> int:
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
        try:
            payload = json.loads(raw)
        except ValueError:
            return 0
        why = verdict(payload if isinstance(payload, dict) else {})
    except Exception as x:                                    # chyba hooku nástroj nezastaví
        sys.stderr.write(f"datahook: {type(x).__name__}\n")
        return 1
    if why:
        sys.stderr.buffer.write((why + "\n").encode("utf-8"))      # Windows: konzola nie je UTF-8
        sys.stderr.flush()
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
