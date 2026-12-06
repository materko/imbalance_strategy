"""Jeden príkaz automatu smernice na počítacom agentovi (`python -m tester.smernica.job <adresár>`).

- Hub zadá príkaz ako výpočet druhu `smernica` (`protocol.KIND_SMERNICA`); dostanú ho len headless agenti.
- Zadanie je `payload.json` (príkaz `argv`) a `bundle.zip` z hubu: register, jeho commitnutá podoba, vstupy a behy.
- Príkaz beží v klone agenta s registrom úlohy (`TRADEBOT_REGISTER`, `TRADEBOT_REGISTER_HEAD`) a s históriou úlohy
  (`TRADEBOT_RUNS`). Register ani história agenta sa nezmenia.
- `{in}` a `{out}` v príkaze sú adresáre vstupov a výstupov úlohy.
- Výsledok je `result.zip`: register po príkaze, výstupy, nové behy a `result.json` (kód a výpis príkazu).
- Kód príkazu iný ako 0 je tiež výsledok; o ňom rozhoduje automat v hube. `error.txt` znamená chybu úlohy samej.
- Funkcie `build_bundle` a `read_result` používa hub; tvar zipu je len v tomto súbore.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

from tradebot.core.paths import REPO

__all__ = ["build_bundle", "read_bundle", "read_result", "run", "main", "RESULT", "BUNDLE"]

#: Súbory úlohy v adresári agenta.
BUNDLE = "bundle.zip"
RESULT = "result.zip"
#: Koľko znakov výpisu príkazu ide späť hubu (koniec výpisu).
MAX_OUTPUT = 200_000
_PARTS = ("register", "head", "in", "runs")


def _files(root: Path) -> dict[str, bytes]:
    """Súbory adresára (`rel` → obsah) bez `.git` a bez skrytých adresárov histórie (`.index`, `.charts`)."""
    out: dict[str, bytes] = {}
    root = Path(root)
    if not root.is_dir():
        return out
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if rel.startswith(".git/") or any(part.startswith(".") and part != ".ledger.jsonl"
                                          for part in rel.split("/")):
            continue
        out[rel] = p.read_bytes()
    return out


def build_bundle(register: dict[str, bytes], head: dict[str, bytes], inputs: dict[str, bytes],
                 runs: dict[str, dict[str, bytes]]) -> bytes:
    """Zip zadania: `register/`, `head/`, `in/` a `runs/<id>/`. Poradie súborov je pevné (rovnaký obsah = rovnaký
    zip = rovnaký odtlačok)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        def put(name: str, data: bytes) -> None:
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)

        for rel, data in sorted(register.items()):
            put(f"register/{rel}", data)
        for rel, data in sorted(head.items()):
            put(f"head/{rel}", data)
        for name, data in sorted(inputs.items()):
            put(f"in/{name}", data)
        for run_id, files in sorted(runs.items()):
            for rel, data in sorted(files.items()):
                put(f"runs/{run_id}/{rel}", data)
    return buf.getvalue()


def read_bundle(data: bytes) -> dict[str, dict[str, bytes]]:
    """Zip zadania alebo výsledku po častiach: {"register": {rel: obsah}, "head": …, "in": …, "runs": …, "out": …}."""
    out: dict[str, dict[str, bytes]] = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            if name.endswith("/"):
                continue
            part, _, rel = name.partition("/")
            out.setdefault(part, {})[rel] = z.read(name)
    return out


def read_result(data: bytes) -> dict[str, Any]:
    """Výsledok úlohy: `code`, `output`, `register` {rel: obsah}, `out` {meno: obsah}, `runs` {id: {rel: obsah}}."""
    parts = read_bundle(data)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        meta = json.loads(z.read("result.json").decode("utf-8"))
    runs: dict[str, dict[str, bytes]] = {}
    for rel, blob in (parts.get("runs") or {}).items():
        run_id, _, inner = rel.partition("/")
        runs.setdefault(run_id, {})[inner] = blob
    return {"code": int(meta.get("code", 1)), "output": str(meta.get("output") or ""),
            "seconds": meta.get("seconds"), "register": parts.get("register") or {}, "out": parts.get("out") or {},
            "runs": runs}


def _extract(bundle: bytes, work: Path) -> set[str]:
    """Zadanie do `work/<časť>/`; vráti id behov, ktoré prišli so zadaním."""
    parts = read_bundle(bundle)
    for part in (*_PARTS, "out"):
        (work / part).mkdir(parents=True, exist_ok=True)
    for part in _PARTS:
        for rel, blob in (parts.get(part) or {}).items():
            dst = work / part / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(blob)
    return {rel.split("/", 1)[0] for rel in (parts.get("runs") or {})}


def run(job_dir: Path, *, python: str | None = None) -> dict[str, Any]:
    """Príkaz zo zadania v adresári úlohy; zapíše `result.zip`. Vráti `{"code", "seconds"}`."""
    from tradebot.core.atomic import write_bytes_atomic

    d = Path(job_dir)
    payload = json.loads((d / "payload.json").read_text(encoding="utf-8"))
    s = payload.get("settings") or {}
    argv = [str(a) for a in s.get("argv") or []]
    if not argv:
        raise ValueError("zadanie nemá príkaz (settings.argv)")
    work = d / "w"
    given = _extract((d / BUNDLE).read_bytes(), work)
    argv = [a.replace("{in}", str(work / "in")).replace("{out}", str(work / "out")) for a in argv]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "TRADEBOT_REGISTER": str(work / "register"),
           "TRADEBOT_REGISTER_HEAD": str(work / "head"), "TRADEBOT_RUNS": str(work / "runs")}
    print(f"$ python -m {' '.join(argv)}", flush=True)
    t0 = time.monotonic()
    p = subprocess.Popen([python or sys.executable, "-m", *argv], cwd=str(REPO), env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    lines: list[str] = []
    assert p.stdout is not None
    for line in p.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        lines.append(line)
    code = p.wait()
    seconds = round(time.monotonic() - t0, 1)
    output = "".join(lines)[-MAX_OUTPUT:]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("result.json", json.dumps({"code": code, "seconds": seconds, "output": output},
                                             ensure_ascii=False))
        for rel, blob in _files(work / "register").items():
            z.writestr(f"register/{rel}", blob)
        for rel, blob in _files(work / "out").items():
            z.writestr(f"out/{rel}", blob)
        runs = work / "runs"
        for run_dir in sorted(x for x in runs.iterdir()
                              if x.is_dir() and (not x.name.startswith(".") or x.name == ".sweeps")):
            if run_dir.name in given and run_dir.name != ".sweeps":   # celky (overenia hyperoptu) sa menia
                continue
            for rel, blob in _files(run_dir).items():
                z.writestr(f"runs/{run_dir.name}/{rel}", blob)
    write_bytes_atomic(d / RESULT, buf.getvalue())
    print(f"[kód {code}, {seconds} s]", flush=True)
    return {"code": code, "seconds": seconds}


def main(argv: list[str] | None = None) -> int:
    """Podproces agenta: `payload.json` a `bundle.zip` → `result.zip`, chyba úlohy → `error.txt`."""
    from tradebot.core.atomic import write_text_atomic

    argv = sys.argv[1:] if argv is None else argv
    d = Path(argv[0])
    try:
        run(d)
        return 0
    except BaseException as exc:  # noqa: BLE001 - chyba úlohy ide hubu ako chyba výpočtu
        import traceback

        traceback.print_exc()
        write_text_atomic(d / "error.txt", f"{type(exc).__name__}: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
