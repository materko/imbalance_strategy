"""Odolnosť (`tester.robust`) cez hub: meranie počíta agent, register zapisuje zadávateľ.

- Výpočet má druh `robust` (`protocol.KIND_ROBUST`); hub ho prideľuje len headless agentom, ktoré ho poznajú.
- Zadanie nesie profil (`params` = obsah JSON profilu), pár, TF, okná L, náklad, plnenie a skip-roll (`settings`).
- Hub stratégiu menom nepozná a okná overí sám (`server._period_check`): len L trhu §1.
- Agent spustí meranie (`tester.robust.measure`) v podprocese `python -m tester.hub.robustjob <adresár>`.
- Podproces zapíše `result.zip` (meranie a odtlačok 1m dát) alebo `error.txt`; agent zip odovzdá hubu.
- Agent nečíta ani nezapisuje register a profil nemení.
- Zadávateľ zip vyzdvihne (`tester/hub_robust/results/<id>.zip`) a overí odtlačok dát proti svojim 1m sviečkam.
- Zadávateľ potom spočíta `tester.robust.evaluate` a zapíše udalosť `robust` do registra ako pri lokálnom behu.
- Meranie sú len hodnoty JSON, preto je výsledok bit po bite rovnaký ako lokálny `robustness()`.
"""

from __future__ import annotations

import io
import json
import logging
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any, Callable

from tradebot.core.paths import HUB_ROBUST, REPO

from . import protocol as P

__all__ = ["build_payload", "compute", "pack", "unpack", "RobustRunner", "save_result", "load_result",
           "submit", "fetch", "hub_client", "Batch", "check_data", "main"]

log = logging.getLogger(__name__)

#: Súbor merania v zipe výsledku.
RESULT_NAME = "robust.json"
#: Strop na čas merania, keď zadávateľ nič neurčil: násobok odhadu, najmenej hodina.
MAX_RUNTIME_FACTOR = 3.0
MIN_MAX_SECONDS = 3600.0


def _json_default(x: Any) -> Any:
    """Číselné typy numpy do JSON (hodnota sa nemení)."""
    item = getattr(x, "item", None)
    if callable(item):
        return item()
    raise TypeError(f"{type(x).__name__} nie je JSON")


# --------------------------------------------------------------------------- #
# zadanie
# --------------------------------------------------------------------------- #


def profile_file(profile: str, strategy: str | None = None) -> tuple[Path, str | None]:
    """Cesta k JSON profilu a kľúč stratégie tak, ako ich hľadá `load_profile` (súbor, `stratégia/meno`, meno)."""
    from tradebot.core.config import DEFAULT_STRATEGY, profile_path

    name = str(profile)
    if Path(name).suffix == ".json":
        return Path(name), strategy
    if "/" in name.replace("\\", "/"):
        strat, _, base = name.replace("\\", "/").partition("/")
        return profile_path(strat, base), strat
    return profile_path(strategy or DEFAULT_STRATEGY, name), strategy


def build_payload(profile: str, pair: str, timeframe: str, fee: float, *, windows, fee_mult: float = 2.0,
                  delay: int = 1, wallet: float = 100_000.0, fill: str | None = None, skip_roll: str = "auto",
                  nulltest: int | None = None, strategy: str | None = None, note: str = "",
                  roll_adjust: str = "off") -> dict[str, Any]:
    """Zadanie merania pre hub: obsah profilu a nastavenia `tester.robust.measure`. Kľúč stratégie z `_strategy`
    profilu má prednosť, rovnako ako v `load_profile`."""
    path, strategy = profile_file(profile, strategy)
    params = json.loads(Path(path).read_text(encoding="utf-8"))
    windows = [str(w) for w in windows]
    settings = {
        "robust": True, "strategy": params.get("_strategy") or strategy, "pair": pair, "timeframe": timeframe,
        "windows": windows, "timerange": f"{windows[0].split('-')[0]}-{windows[-1].split('-')[1]}",
        "fee": float(fee), "fee_mult": float(fee_mult), "delay": int(delay), "wallet": float(wallet),
        "fill": fill, "skip_roll": skip_roll, "roll_adjust": roll_adjust, "nulltest": int(nulltest) if nulltest else None,
        "profile_name": Path(path).name,
    }
    return {"params": params, "settings": settings, "note": note}


# --------------------------------------------------------------------------- #
# agent: výpočet
# --------------------------------------------------------------------------- #


def compute(payload: dict[str, Any], workdir: Path, log_fn: Callable[[str], None] = print) -> dict[str, Any]:
    """Meranie zo zadania (`build_payload`) — beží na agentovi. Profil sa zapíše do `workdir` a načíta tak,
    ako ho načíta zadávateľ."""
    import pandas as pd

    from tradebot.core.types import INSTRUMENTS

    from .. import engines
    from ..robust import data_stamp, measure
    from ..webapp.market import instrument_for_pair

    s = payload["settings"]
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    prof = workdir / "profile.json"
    prof.write_text(json.dumps(payload["params"], ensure_ascii=False), encoding="utf-8")
    inst = INSTRUMENTS[instrument_for_pair(s["pair"])]
    m1 = pd.read_feather(engines.one_minute_file(inst))
    t0 = time.monotonic()
    m = measure(str(prof), s["pair"], s["timeframe"], float(s["fee"]), windows=list(s["windows"]),
                fee_mult=float(s["fee_mult"]), delay=int(s["delay"]), wallet=float(s["wallet"]), m1=m1, log=log_fn,
                fill=s.get("fill"), skip_roll=s.get("skip_roll") or "auto", roll_adjust=s.get("roll_adjust") or "off",
                nulltest_iterations=s.get("nulltest") or None, strategy=s.get("strategy"))
    return {"measurement": m, "data": data_stamp(m1, s["windows"]), "seconds": round(time.monotonic() - t0, 1)}


def pack(result: dict[str, Any]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(RESULT_NAME, json.dumps(result, ensure_ascii=False, default=_json_default))
    return buf.getvalue()


def unpack(data: bytes) -> dict[str, Any]:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        return json.loads(z.read(RESULT_NAME).decode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    """Podproces agenta: `python -m tester.hub.robustjob <adresár>` s `payload.json` → `result.zip` / `error.txt`."""
    from tradebot.core.atomic import write_bytes_atomic, write_text_atomic

    argv = sys.argv[1:] if argv is None else argv
    d = Path(argv[0])
    try:
        payload = json.loads((d / "payload.json").read_text(encoding="utf-8"))
        out = compute(payload, d, log_fn=lambda m: print(m, flush=True))
        write_bytes_atomic(d / "result.zip", pack(out))
        print(f"hotovo za {out['seconds']} s", flush=True)
        return 0
    except BaseException as exc:  # noqa: BLE001 - chyba merania ide zadávateľovi ako chyba výpočtu
        import traceback

        traceback.print_exc()
        write_text_atomic(d / "error.txt", f"{type(exc).__name__}: {exc}")
        return 1


class RobustRunner:
    """Merania hubu na agentovi, každé vo vlastnom podprocese (sloty agenta, zrušenie, strop na čas).

    - Stav je na disku (`HUB_ROBUST/jobs/<id>/`): `result.zip` = hotové, `error.txt` = zlyhané.
    - Po reštarte agenta proces nemá: bez výsledku je meranie stratené a hub ho zaradí znova.
    - `module` = podproces (`tester.hub.robustjob`, pre príkaz automatu smernice `tester.smernica.job`)."""

    def __init__(self, root: Path | None = None, *, python: str | None = None,
                 popen: Callable[..., Any] = subprocess.Popen, clock: Callable[[], float] = time.time,
                 module: str = "tester.hub.robustjob") -> None:
        self.root = Path(root or HUB_ROBUST / "jobs")
        self.module = module
        self.python = python or sys.executable
        self.popen = popen
        self.clock = clock
        self._procs: dict[str, Any] = {}
        self._started: dict[str, float] = {}

    def dir(self, job_id: str) -> Path:
        return self.root / job_id

    def start(self, job_id: str, payload: dict[str, Any], files: dict[str, bytes] | None = None) -> None:
        d = self.dir(job_id)
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True, exist_ok=True)
        (d / "payload.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        for name, data in (files or {}).items():
            (d / name).write_bytes(data)
        with open(d / "log.txt", "wb") as out:
            self._procs[job_id] = self.popen([self.python, "-m", self.module, str(d)], cwd=str(REPO),
                                             stdout=out, stderr=subprocess.STDOUT)
        self._started[job_id] = self.clock()

    def status(self, job_id: str) -> str:
        """`running`, `done`, `failed` alebo `lost` (proces po reštarte agenta chýba a výsledok nie je)."""
        d = self.dir(job_id)
        if (d / "result.zip").is_file():
            return "done"
        if (d / "error.txt").is_file():
            return "failed"
        proc = self._procs.get(job_id)
        if proc is None:
            return "lost"
        if proc.poll() is None:
            return "running"
        return "done" if (d / "result.zip").is_file() else "failed"

    def error(self, job_id: str) -> str:
        d = self.dir(job_id)
        try:
            return (d / "error.txt").read_text(encoding="utf-8")
        except OSError:
            try:
                tail = (d / "log.txt").read_text(encoding="utf-8", errors="replace")[-400:]
            except OSError:
                tail = ""
            return f"meranie skončilo bez výsledku: {tail}".strip()

    def result(self, job_id: str) -> bytes:
        return (self.dir(job_id) / "result.zip").read_bytes()

    def elapsed(self, job_id: str) -> float:
        start = self._started.get(job_id)
        return max(0.0, self.clock() - start) if start is not None else 0.0

    def cancel(self, job_id: str) -> None:
        proc = self._procs.get(job_id)
        if proc is not None and proc.poll() is None:
            proc.kill()

    def cleanup(self, job_id: str) -> None:
        self._procs.pop(job_id, None)
        self._started.pop(job_id, None)
        shutil.rmtree(self.dir(job_id), ignore_errors=True)


# --------------------------------------------------------------------------- #
# zadávateľ
# --------------------------------------------------------------------------- #


def _results(root: Path | None) -> Path:
    return Path(root or HUB_ROBUST) / "results"


def save_result(job_id: str, data: bytes, root: Path | None = None) -> Path:
    """Zip merania z hubu u zadávateľa (`HUB_ROBUST/results/<id>.zip`) — vyzdvihne ho CLI alebo agent webapp."""
    from tradebot.core.atomic import write_bytes_atomic

    p = _results(root) / f"{job_id}.zip"
    write_bytes_atomic(p, data)
    return p


def load_result(job_id: str, root: Path | None = None) -> dict[str, Any] | None:
    p = _results(root) / f"{job_id}.zip"
    return unpack(p.read_bytes()) if p.is_file() else None


def submit(client: Any, payload: dict[str, Any], *, version: str | None = None, max_wait_seconds: float | None = None,
           max_seconds: float | None = None, plan_total: int | None = None,
           plan_done: int | None = None) -> dict[str, Any]:
    """Zadá meranie na hub (vždy s frontou, ako bod mriežky). Strop na čas je násobok odhadu, najmenej hodina."""
    odhad = P.estimate_seconds(payload["settings"], [])
    limit = max_seconds or max(MAX_RUNTIME_FACTOR * odhad, MIN_MAX_SECONDS)
    return client.submit(P.KIND_ROBUST, payload, cores=1, queue=True, max_wait_seconds=max_wait_seconds,
                         estimate_seconds=odhad, note=payload.get("note") or "", version=version,
                         max_seconds=limit, plan_total=plan_total, plan_done=plan_done)


def fetch(client: Any, job_id: str, *, on_tick: Callable[[dict[str, Any]], None] | None = None,
          root: Path | None = None, poll: float = 5.0) -> dict[str, Any]:
    """Počká na meranie a vráti `{"measurement", "data", "seconds", "job"}`; zlyhané meranie = `RuntimeError`.
    Zip mohol vyzdvihnúť aj agent bežiacej webapp (heartbeat) — potom je už v `results/`."""
    from .client import HubError

    job = client.wait(job_id, on_tick=on_tick, poll=poll)
    if job.get("has_result") and not job.get("collected"):
        try:
            data = client.http.get_bytes(f"/api/jobs/{job_id}/result")
        except HubError as exc:
            if exc.status != 410:
                raise
            data = b""
        if data:
            save_result(job_id, data, root)
        client.http.post(f"/api/jobs/{job_id}/ack")
    elif not job.get("collected"):
        client.http.post(f"/api/jobs/{job_id}/ack")
    if job.get("status") != "done":
        raise RuntimeError(job.get("error") or f"meranie skončilo ako {job.get('status')}")
    out = load_result(job_id, root)
    if out is None:
        raise RuntimeError(f"meranie {job_id} je hotové, ale výsledok nie je na hube ani v {_results(root)}")
    out["job"] = {k: job.get(k) for k in ("id", "agent", "agent_version", "version")}
    return out


def hub_client() -> Any:
    """Klient hubu z `tester/agent.json` tohto klonu; `SystemExit`, keď agent nie je nastavený alebo nesmie posielať."""
    from . import config as hub_config
    from .client import HubClient

    cfg = hub_config.load()
    if cfg is None:
        raise SystemExit("agent nie je nastavený: python -m tester.hub setup --name … --hub-url … --token …")
    try:
        return HubClient.from_config(cfg)
    except PermissionError as exc:
        raise SystemExit(str(exc))


class Batch:
    """Dávka meraní na hube: všetko sa zadá hneď (`add`), výsledky sa vyberajú v poradí (`result`).

    - Plán (`plan_total`, `plan_done`) ide s každým zadaním, aby karta Hub ukázala, kedy dávka dobehne.
    - Necommitnuté zmeny kódu agent nevidí (počíta commit zadávateľa), preto ich dávka vypíše."""

    def __init__(self, client: Any = None, *, plan_total: int | None = None, plan_done: int | None = None,
                 max_wait_minutes: float | None = None, max_runtime_minutes: float | None = None,
                 log_fn: Callable[[str], None] = print, root: Path | None = None) -> None:
        from . import gitcode

        self.client = client or hub_client()
        self.plan_total, self.plan_done = plan_total, plan_done
        self.max_wait = max_wait_minutes * 60 if max_wait_minutes else None
        self.max_seconds = max_runtime_minutes * 60 if max_runtime_minutes else None
        self.log = log_fn
        self.root = root
        self.version = gitcode.version() or None
        self.jobs: dict[Any, str] = {}
        dirty = gitcode.dirty_code()
        if dirty:
            self.log(f"POZOR: necommitnuté zmeny kódu ({', '.join(dirty[:3])}{', …' if len(dirty) > 3 else ''}) — "
                     f"agent počíta commit {self.version or '?'}, nie tvoj pracovný strom")

    def add(self, key: Any, payload: dict[str, Any]) -> str:
        job = submit(self.client, payload, version=self.version, max_wait_seconds=self.max_wait,
                     max_seconds=self.max_seconds, plan_total=self.plan_total, plan_done=self.plan_done)
        self.jobs[key] = job["id"]
        self.log(f"  zadané na hub: {job['id']} ({payload.get('note') or key}) stav {job['status']}"
                 + (f", agent {job['agent']}" if job.get("agent") else ""))
        return job["id"]

    def result(self, key: Any) -> dict[str, Any]:
        job_id = self.jobs[key]
        videne: list[str] = []

        def tick(j: dict[str, Any]) -> None:
            stav = f"{j.get('status')} {j.get('agent') or ''}".strip()
            if not videne or videne[-1] != stav:
                videne.append(stav)
                self.log(f"  … {job_id}: {stav}")

        out = fetch(self.client, job_id, on_tick=tick, root=self.root)
        av = (out.get("job") or {}).get("agent_version")
        if av and self.version and av != self.version:
            self.log(f"  POZOR: agent {(out.get('job') or {}).get('agent')} počítal na commite {av}, zadaný bol "
                     f"{self.version}")
        return out


def check_data(result: dict[str, Any], m1: Any, windows) -> str | None:
    """Prečo meranie z hubu nesmie do registra (agent mal iné 1m dáta ako zadávateľ), inak None."""
    from ..robust import data_stamp

    mine = data_stamp(m1, windows)
    theirs = result.get("data") or {}
    if theirs.get("sha256") == mine["sha256"]:
        return None
    return (f"1m dáta agenta {((result.get('job') or {}).get('agent')) or '?'} sa líšia od dát zadávateľa "
            f"(agent {theirs.get('rows')} riadkov, zadávateľ {mine['rows']}) — meranie sa nezapíše")


if __name__ == "__main__":
    raise SystemExit(main())
