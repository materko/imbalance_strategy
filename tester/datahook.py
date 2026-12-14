"""Hook Claude Code PreToolUse: AI nečíta surové dáta trhov priamo (§19 smernice, audit zadania výskumu, nález 4).

- Hook beží pre každú rolu klonu (`.claude/settings.json`, skript `tester/githooks/claude-pretooluse-data`).
- Chránené sú sklady sviečok: `data/archive`, `data/live`, `data/tester`, `data/quotemanager`, `data/ninjatrader`
  a `tester/live/data_live_hub`; cesta sa rozpozná aj v inom klone a vo worktree.
- Read, Grep a Glob s cestou v chránenom sklade sa zastavia; Read metadát `*.rolls.json` a `*.contracts.json` prejde.
- Príkaz PowerShell, ktorý chránený sklad spomenie, sa zastaví vždy.
- Príkaz Bash, ktorý chránený sklad spomenie, sa zastaví, okrem úzkeho zoznamu bezpečných príkazov.
  - `git` bez výpisu obsahu súborov: `log`, `diff` a `show` len s povolenými voľbami (`_GIT_READ_OPT`).
  - `diff` a `show` so skladom potrebujú súhrnnú voľbu (`--stat`, `--name-only` …) a cestu bez `rev:`.
  - `git -c` s pagerom, aliasom či editorom, `git -C` do skladu, `-p` a `--exec` sa zastavia.
  - `python -m tester.…` alebo `python -m tradebot.…` bez `-c`, `ls` a `du`.
  - `grep` a `rg` so skladom len vo vzore; po `-e` alebo `-f` je každý ďalší argument cesta.
  - Za bezpečným príkazom smie byť rúra do `head`, `tail`, `wc`, `sort`, `uniq` alebo `grep`.
- `cd`, `pushd` a `git -C` do adresára `data` alebo do skladu sa zastavia aj bez mena skladu.
- Známe medzery (hook je pohodlie):
  - interpret s cestou poskladanou za behu;
  - modul `python -m tester…`, ktorý číta všetky roky (napríklad štúdia pri stratégii);
  - cesta z premennej prostredia;
  - `find … | xargs …` bez mena skladu a zoznam súborov v súbore (`xargs cat < f`);
  - `cd tester` a potom relatívna cesta do `live/data_live_hub`;
  - Grep bez cesty alebo s cestou `data` prehľadá textové súbory v `data/live`;
  - `git commit -m "$(cat <<EOF …)"` s menom skladu sa zastaví; vtedy treba `git commit -F súbor`.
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
_GIT_SUMMARY = {"--stat", "--name-only", "--name-status", "--numstat", "--shortstat", "--summary"}
#: jediné voľby, ktoré `git log`, `diff` a `show` smú mať (iná voľba môže vypísať obsah súboru)
_GIT_READ_OPT = re.compile(
    r"^(--stat(=[\d,]+)?|--name-only|--name-status|--numstat|--shortstat|--summary|--oneline|--format=.*|"
    r"--pretty(=.*)?|-n\d*|-\d+|--max-count=\d+|--(since|until|after|before|author|committer|grep|date)=.*|"
    r"--follow|--graph|--decorate(=\w+)?|--all|--reverse|--abbrev-commit|--no-merges|--first-parent|"
    r"--diff-filter=\w+|--cached|--staged|--no-color|--no-pager|-s|--no-patch|--)$")
#: voľby git, ktoré vypíšu záplatu alebo spustia príkaz (pri každom podpríkaze)
_GIT_EXEC = re.compile(r"^(-p|--patch|-x|--exec(=.*)?|--interactive|-i)$")
#: kľúče `git -c`, ktoré spustia iný program
_GIT_CFG_EXEC = re.compile(r"pager|alias|editor|command|hook|exec|!", re.IGNORECASE)
#: voľby grep a rg s hodnotou v ďalšom argumente (hodnota nie je vzor ani cesta)
_GREP_VALUE = {"-m", "-A", "-B", "-C", "--max-count", "--context", "--after-context", "--before-context",
               "--include", "--exclude", "--exclude-dir", "-g", "--glob", "--iglob", "-t", "--type", "--type-not"}
_REASON = ("Surové dáta trhov (sklady `data/archive`, `data/live`, `data/tester`, `data/quotemanager`, "
           "`data/ninjatrader`) AI nečíta priamo: obsahujú trezor B, rok A a C (§19 smernice). Dáta načítaj cez kód "
           "výskumu alebo testera, ktorý ich oreže na L. Ak ich treba naozaj otvoriť, nech príkaz spustí používateľ "
           "sám s prefixom `!`.")


def _mentions(text: str) -> bool:
    text = re.sub(r"[\\/]\.(?=[\\/])", "/", str(text).replace("\\\\", "\\"))     # `data/./archive`
    return bool(_MENTION.search(text))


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
        if _mentions(args[i]):
            return False
        if args[i] in ("-C", "-c"):
            if i + 1 >= len(args) or _mentions(args[i + 1]) \
                    or args[i] == "-c" and _GIT_CFG_EXEC.search(args[i + 1]):
                return False
            i += 1
        i += 1
    if i >= len(args) or args[i] not in _GIT_SAFE:
        return False
    sub, rest = args[i], args[i + 1:]
    if any(_GIT_EXEC.match(a) for a in rest):
        return False
    if sub not in ("log", "diff", "show"):
        return True
    opts, paths = [], []
    for k, a in enumerate(rest):
        if a == "--":
            paths += rest[k + 1:]
            break
        (opts if a.startswith("-") else paths).append(a)
    if not all(_GIT_READ_OPT.match(a) for a in opts):
        return False
    data = [a for a in paths if _mentions(a) and not _META.search(a)]
    if sub == "log" or not data:
        return True
    # `rev:cesta` vypíše blob aj so `--stat`
    return bool(set(opts) & _GIT_SUMMARY or any(a.startswith("--stat=") for a in opts)) \
        and not any(":" in a for a in data)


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
        return _safe_grep(t[1:])
    if name in _FILTERS and op == "|":
        return not any(_mentions(a) for a in t[1:])
    if name in ("cd", "pushd"):
        return not (len(t) > 1 and _is_data_dir(t[1], root))
    return not any(_mentions(a) for a in t)


def _safe_grep(args: list[str]) -> bool:
    """Sklad smie byť len vo vzore; po `-e` alebo `-f` je každý ďalší argument cesta."""
    pos: list[str] = []
    pattern_opt = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            pos += args[i + 1:]
            break
        if not a.startswith("-") or a == "-":
            pos.append(a)
        elif a.startswith("--"):
            key, eq, val = a.partition("=")
            takes = key in ("--regexp", "--file") or key in _GREP_VALUE
            if takes and not eq and i + 1 < len(args):
                val, i = args[i + 1], i + 1
            if key == "--regexp":
                pattern_opt = True
            elif takes and _mentions(val):
                return False
        else:
            for j, ch in enumerate(a[1:], 1):
                if ch in "efmABCgt":
                    val = a[j + 1:]
                    if not val and i + 1 < len(args):
                        val, i = args[i + 1], i + 1
                    if ch == "e":
                        pattern_opt = True
                    elif _mentions(val):
                        return False
                    break
        i += 1
    return not any(_mentions(a) or Path(a).name.lower() == "data" for a in (pos if pattern_opt else pos[1:]))


def _is_data_dir(path: str, root: Path) -> bool:
    return Path(path).name.lower() == "data" or _inside(path, root)


def _cd_into_data(segs: list[tuple[str, list[str]]], root: Path) -> bool:
    """`cd`, `pushd` alebo `git -C` do adresára `data` alebo do chráneného skladu."""
    for _, toks in segs:
        t = _strip_env(toks)
        if t and t[0] in ("cd", "pushd") and len(t) > 1 and _is_data_dir(t[1], root):
            return True
        if t and Path(t[0]).name.lower() in ("git", "git.exe"):
            for k in range(1, len(t) - 1):
                if t[k] == "-C" and _is_data_dir(t[k + 1], root):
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
