"""Zóny repozitára — čo smie meniť tester a čo je aplikácia (docs/ZONY.md).

Tester mení stratégie (`tradebot/strategies/<key>/`, aj ich C# porty), smernicu, profily a púšťa behy; platformu
a framework (jadro, C# runtime, adaptéry, webapp, hub, deploy) mení developer. Ktoré cesty patria testerovi, hovorí jediný súbor `tester/zones.json`
(`ZONES_FILE`) — ten je sám aplikácia, takže si ho tester nerozšíri.

Kontrolu volá:

- Action `tester-merge` na GitHube pri pushi do vetvy `tester/<meno>` (`check --base origin/main`):
  zmena len v zónach testera sa zlúči do `main`, inak sa zastaví a vypíše súbory mimo nich;
- git hook `pre-push` klonu testera (`install-hook`, `tester/githooks/pre-push`): odmietne push skôr,
  než ho odmietne GitHub;
- hook Claude Code `PreToolUse` (`claude-hook`, `.claude/settings.json`): v klone s rolou `tester`
  nedovolí nástrojom Edit/Write zapísať súbor platformy alebo frameworku.

Lokálne hooky sú len pohodlie — rolu klonu (`.ibs-role`) si tester vie prepísať. Strážcom je GitHub:
do `main` pushuje len developer a deploy kľúč hubu, testeri cez svoju vetvu a Action.

Modul smie importovať len štandardnú knižnicu a `tradebot.core.paths` — Action ho púšťa bez závislostí.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from tradebot.core.paths import REPO, ROLE_FILES, TESTER_GITHOOKS, ZONES_FILE

TESTER = "tester"
APP = "app"

#: SHA, ktorým git v `pre-push` označí neexistujúcu stranu (nová vetva, zmazanie vetvy).
_ZERO = "0" * 40


@dataclass(frozen=True)
class Violation:
    path: str
    reason: str

    def __str__(self) -> str:
        return f"{self.path} — {self.reason}"


def load(path: Path | None = None) -> dict[str, Any]:
    return json.loads(Path(path or ZONES_FILE).read_text(encoding="utf-8"))


def _norm(path: str) -> str:
    return PurePosixPath(path.replace("\\", "/")).as_posix().lstrip("/")


def _match(pattern: str, path: str) -> bool:
    """`*` je jeden segment cesty (ako `fnmatch` na segmente), `**` na konci je všetko pod ním."""
    pat, parts = pattern.split("/"), path.split("/")
    for i, seg in enumerate(pat):
        if seg == "**":
            return i < len(parts)            # pod adresárom musí niečo byť
        if i >= len(parts) or not fnmatch.fnmatchcase(parts[i], seg):
            return False
    return len(pat) == len(parts)


def zone_of(path: str, zones: dict[str, Any] | None = None) -> str:
    """`tester` alebo `app` pre cestu relatívnu ku koreňu repozitára."""
    zones = zones or load()
    p = _norm(path)
    return TESTER if any(_match(pat, p) for pat in zones.get(TESTER, ())) else APP


def _reason(path: str, zones: dict[str, Any]) -> str:
    if path in zones.get("generated_blocks", {}):
        return "súbor aplikácie; tester v ňom smie meniť len vygenerovaný blok"
    return "platforma / framework — mení ju developer"


def _without_block(text: str, start: str, end: str) -> str:
    """Text bez obsahu medzi značkami (značky ostanú). Bez značiek sa nič nevynechá."""
    i = text.find(start)
    j = text.find(end, i + len(start)) if i >= 0 else -1
    if i < 0 or j < 0:
        return text
    return text[:i + len(start)] + text[j:]


def violations(paths: list[str], read_old: Callable[[str], str | None],
               read_new: Callable[[str], str | None], zones: dict[str, Any] | None = None) -> list[Violation]:
    """Zmenené cesty, ktoré tester meniť nesmie. `read_old/new` dajú obsah súboru pred a po zmene
    (None = súbor neexistuje); treba ich len pre súbory s `generated_blocks`."""
    zones = zones or load()
    out = []
    for raw in paths:
        p = _norm(raw)
        if zone_of(p, zones) == TESTER:
            continue
        block = zones.get("generated_blocks", {}).get(p)
        if block:
            old, new = read_old(p), read_new(p)
            if old is not None and new is not None and _without_block(old, *block) == _without_block(new, *block):
                continue
        out.append(Violation(p, _reason(p, zones)))
    return out


def _git(*args: str, repo: Path = REPO) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _show(rev: str, path: str, repo: Path = REPO) -> str | None:
    r = _git("show", f"{rev}:{path}", repo=repo)
    return r.stdout if r.returncode == 0 else None


def check_range(base: str, head: str = "HEAD", repo: Path = REPO,
                zones: dict[str, Any] | None = None) -> list[Violation]:
    """Porušenia v tom, čo `head` pridáva k `base` (od ich spoločného predka — commity z `main`,
    ktoré si tester do vetvy zlúčil, sa nepočítajú)."""
    mb = _git("merge-base", base, head, repo=repo)
    if mb.returncode != 0:
        raise RuntimeError(f"git merge-base {base} {head}: {mb.stderr.strip()}")
    old = mb.stdout.strip()
    diff = _git("diff", "--name-only", "--no-renames", "-z", old, head, repo=repo)
    if diff.returncode != 0:
        raise RuntimeError(f"git diff {old} {head}: {diff.stderr.strip()}")
    paths = [p for p in diff.stdout.split("\0") if p]
    return violations(paths, lambda p: _show(old, p, repo), lambda p: _show(head, p, repo), zones)


#: Adresáre so stovkami tisíc súborov dát — `git status` cez ne by trval, a sú to aj tak zóny testera.
_DATA_DIRS = ("data", "tester/runs", "tester/archive", "tester/sweeps")


def dirty_framework(repo: Path = REPO, zones: dict[str, Any] | None = None) -> list[str]:
    """Necommitnuté zmeny platformy a frameworku v klone (upravené aj nové súbory mimo zón testera).
    Beh z takého klonu sa nedá zopakovať z commitu, ktorý nesie (`repo_version`) — webapp ho označí ⚠."""
    zones = zones or load()
    excl = [f":(exclude){d}" for d in _DATA_DIRS]
    r = _git("status", "--porcelain", "-z", "--untracked-files=all", "--", ".", *excl, repo=repo)
    if r.returncode != 0:
        return []
    out, items = [], r.stdout.split("\0")
    i = 0
    while i < len(items):
        entry = items[i]
        i += 1
        if len(entry) < 4:
            continue
        code, path = entry[:2], entry[3:]
        if "R" in code or "C" in code:         # premenovanie: za ním ide pôvodná cesta
            i += 1
        if zone_of(path, zones) != TESTER:
            out.append(_norm(path))
    return sorted(out)


def role(files: tuple[Path, ...] = ROLE_FILES) -> str | None:
    for f in files:
        if f.exists():
            return f.read_text(encoding="utf-8").strip().lower() or None
    return None


def _report(found: list[Violation], what: str) -> str:
    lines = [f"{what}: {len(found)} súborov mimo zón testera (tester/zones.json, docs/ZONY.md):"]
    lines += [f"  {v}" for v in found[:50]]
    if len(found) > 50:
        lines.append(f"  … a ďalších {len(found) - 50}")
    lines.append("Tester smie meniť stratégie v tradebot/strategies/<key>/, smernicu, register, profily "
                 "a behy. Zmenu platformy alebo frameworku pošli developerovi.")
    return "\n".join(lines)


def _pre_push(stdin: str) -> int:
    if role() == "developer":
        return 0
    found: list[Violation] = []
    for line in stdin.splitlines():
        parts = line.split()
        if len(parts) != 4 or parts[1] == _ZERO:          # zmazanie vetvy
            continue
        base = parts[3] if parts[3] != _ZERO else "refs/remotes/origin/main"
        try:
            found += check_range(base, parts[1])
        except RuntimeError as exc:
            print(f"tester.zones: kontrolu zón nebolo možné spraviť ({exc}) — push pokračuje", file=sys.stderr)
    if found:
        print(_report(sorted(set(found), key=lambda v: v.path), "Push zastavený"), file=sys.stderr)
        return 1
    return 0


def _claude_hook(stdin: str) -> int:
    """PreToolUse hook Claude Code: exit 2 zastaví nástroj a text zo stderr dostane Claude."""
    if role() != TESTER:
        return 0
    try:
        data = json.loads(stdin or "{}")
    except json.JSONDecodeError:
        return 0
    inp = data.get("tool_input") or {}
    target = inp.get("file_path") or inp.get("notebook_path")
    if not target:
        return 0
    try:
        rel = Path(target).resolve().relative_to(REPO.resolve()).as_posix()
    except ValueError:
        return 0                                          # mimo repozitára (scratchpad a pod.)
    found = violations([rel], lambda p: _show("HEAD", p), lambda p: None)
    if not found:
        return 0
    print(f"Režim TESTER (CLAUDE.md): {found[0]}. Tester smie meniť len stratégie "
          "v tradebot/strategies/<key>/, smernicu, register, profily a behy (tester/zones.json). "
          "Zmenu platformy alebo frameworku navrhni používateľovi pre developera, nezapisuj ju.", file=sys.stderr)
    return 2


def _install_hook(force: bool) -> int:
    rel = TESTER_GITHOOKS.relative_to(REPO).as_posix()
    cur = _git("config", "--get", "core.hooksPath").stdout.strip()
    if cur and cur != rel and not force:
        print(f"core.hooksPath je už `{cur}` — prepíš ho s --force", file=sys.stderr)
        return 1
    r = _git("config", "core.hooksPath", rel)
    print(f"core.hooksPath = {rel}" if r.returncode == 0 else r.stderr.strip())
    return r.returncode


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tester.zones", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="porušenia zón v tom, čo HEAD pridáva k --base")
    c.add_argument("--base", default="origin/main")
    c.add_argument("--head", default="HEAD")
    c.add_argument("--github", action="store_true", help="výstup aj ako anotácie GitHub Actions")
    z = sub.add_parser("zone", help="zóna ciest (tester / app)")
    z.add_argument("paths", nargs="+")
    sub.add_parser("pre-push", help="git hook pre-push (číta stdin gitu)")
    sub.add_parser("claude-hook", help="hook Claude Code PreToolUse (číta JSON zo stdin)")
    i = sub.add_parser("install-hook", help="git config core.hooksPath tester/githooks")
    i.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "check":
        found = check_range(a.base, a.head)
        if not found:
            print("zóny: zmena je len v zónach testera")
            return 0
        if a.github:
            for v in found:
                print(f"::error file={v.path}::{v.reason}")
        print(_report(found, "Zmena siaha mimo zón testera"))
        return 1
    if a.cmd == "zone":
        zones = load()
        for p in a.paths:
            print(f"{zone_of(p, zones)}\t{p}")
        return 0
    if a.cmd == "pre-push":
        return _pre_push(sys.stdin.read())
    if a.cmd == "claude-hook":
        return _claude_hook(sys.stdin.read())
    return _install_hook(a.force)


if __name__ == "__main__":
    sys.exit(main())
