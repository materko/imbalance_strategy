"""Automat smernice v procese hubu (§13 bod 6): hub riadi kroky a drží stav, počítajú agenti.

- Agent alebo webapp zadá hypotézu s hlavičkou (`POST /api/smernica`); úlohu drží `SmernicaBoard`.
- `SmernicaDriver` vezme úlohu, zapíše a commitne hlavičku a pustí `Pipeline` s registrom hubu.
- Kód krokov je ten istý `Pipeline`; každý príkaz kroku ide ako výpočet druhu `smernica` na headless agenta
  (`HubExecutor`). Hub sám nič nepočíta, číta len register.
- Výsledok príkazu (register, výstupy, behy) hub zlúči do svojho registra na disku (`regmerge`).
- Kroky gitu nevolajú. „Commit“ kroku je snímka registra na disku; do gitu register pošle jedno vlákno (`hubgit`).
- Viac hypotéz beží naraz; zápisy do registra hubu a git idú cez jeden zámok, jeden po druhom.
- Stav je na disku hubu: úlohy v `smernica.json`, kroky a čísla výpočtov v `smernica/work/<hypotéza>/state.json`,
  výpočty v `state.json` hubu. Po reštarte hubu automat pokračuje od prvého nehotového kroku a na výpočet, ktorý
  agent ešte počíta, počká.
- Chyba (žiadny headless agent, sieť, git) nechá úlohu bežať s chybou na karte; automat to skúsi znova.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable, Sequence

from tradebot.core.paths import REPO

from .job import _files, build_bundle, read_bundle, read_result
from .pipeline import Pipeline, StepError

__all__ = ["HubExecutor", "SmernicaDriver", "Cancelled", "SUBMITTER", "write_header"]

log = logging.getLogger(__name__)

#: Meno zadávateľa výpočtov automatu na hube.
SUBMITTER = "hub-smernica"
#: Strop na čas jedného príkazu (hyperopt na celom L trvá hodiny).
MAX_SECONDS = 48 * 3600.0
#: Je commit hubu na GitHube? (raz za commit; hub po novom kóde aj tak beží v novom procese)
_ON_REMOTE: dict[str, bool] = {}
_HEAVY = ("hyperopt", "tester.walkforward")


class Cancelled(Exception):
    """Úlohu zrušil zadávateľ alebo správca; automat ju nechá tak (zápisy v registri ostávajú)."""


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_header(task: dict[str, Any], root: Path, commit: Callable[[str], Any] | None) -> str | None:
    """Hlavička zo zadania v registri hubu; vráti dôvod, prečo sa úloha nespustí, inak None."""
    from .. import register as rg

    path = rg.header_path(task["hypothesis"], root)
    text = (task.get("header") or "").replace("\r\n", "\n")
    if path.exists():
        mine = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if _sha(mine.encode("utf-8")) != _sha(text.encode("utf-8")):
            return "hlavička v registri sa líši od zadania — zmena hlavičky po prvom behu = nová hypotéza"
        return None
    problems = rg.header_problems(text)
    if problems:
        return "hlavička neprešla: " + "; ".join(problems)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))
    if commit is not None:
        commit(f"Pridaj hlavičku hypotézy {task['hypothesis']} zo zadania {task.get('submitter')} cez hub, "
               "lebo automat smernice ladí len hypotézu s hlavičkou commitnutou pred prvým behom")
    return None


class HubExecutor:
    """`executor(argv, log)` pre `Pipeline`: príkaz ako výpočet `smernica` na hube, výsledok do registra hubu.

    - Cesta do `work/<hypotéza>/` = vstup (súbor existuje) alebo výstup (súbor ešte nie je); cesta v repozitári ide
      relatívne. Beh histórie, ktorého id je v príkaze, ide so zadaním.
    - Čísla výpočtov sú v stave hypotézy (`data.jobs`): po reštarte hubu sa automat pripojí na ten istý výpočet."""

    def __init__(self, hub: Any, pipeline_state: Any, register_root: Path, bundles: Path, *, repo: Any = None,
                 cancelled: Callable[[], bool] = lambda: False, on_job: Callable[[dict[str, Any]], None] | None = None,
                 poll: float = 5.0, sleep: Callable[[float], None] = time.sleep) -> None:
        self.hub = hub
        self.state = pipeline_state
        self.root = Path(register_root)
        self.bundles = Path(bundles)
        self.repo = repo
        self.cancelled = cancelled
        self.on_job = on_job
        self.poll = poll
        self.sleep = sleep

    @property
    def work(self) -> Path:
        return Path(self.state.dir)

    @property
    def runs_dir(self) -> Path:
        return self.work / "runs"

    # -- zadanie ------------------------------------------------------------- #

    def _map(self, argv: Sequence[str]) -> tuple[list[str], dict[str, bytes], dict[str, Path], dict[str, dict]]:
        work = self.work.resolve()
        repo = REPO.resolve()
        out: list[str] = []
        inputs: dict[str, bytes] = {}
        outputs: dict[str, Path] = {}
        runs: dict[str, dict[str, bytes]] = {}
        for a in argv:
            a = str(a)
            if os.path.isabs(a):
                p = Path(a).resolve()
                try:
                    name = p.relative_to(work).as_posix().replace("/", "__")
                except ValueError:
                    name = None
                if name is not None:
                    if p.is_file():
                        inputs[name] = p.read_bytes()
                        out.append("{in}/" + name)
                    else:
                        outputs[name] = p
                        out.append("{out}/" + name)
                    continue
                try:
                    out.append(p.relative_to(repo).as_posix())
                    continue
                except ValueError:
                    pass
            elif a and (self.runs_dir / a).is_dir():
                runs[a] = _files(self.runs_dir / a)
            out.append(a)
        if runs and (self.runs_dir / ".sweeps").is_dir():     # overenia hyperoptu (plató hľadá beh víťaza v nich)
            runs[".sweeps"] = _files(self.runs_dir / ".sweeps")
        return out, inputs, outputs, runs

    def _bundle(self, inputs: dict[str, bytes], runs: dict[str, dict]) -> tuple[str, bytes]:
        from tradebot.core.atomic import write_bytes_atomic

        with self._lock():
            register = _files(self.root)
            head = self.repo.head_files() if self.repo is not None else {k: v for k, v in register.items()
                                                                           if k != ".ledger.jsonl"}
        data = build_bundle(register, head, inputs, runs)
        sha = _sha(data)
        path = self.bundles / f"{sha}.zip"
        if not path.is_file():
            write_bytes_atomic(path, data)
        return sha, data

    @staticmethod
    def _cores(argv: Sequence[str]) -> Any:
        from tester.hub import protocol as P

        text = " ".join(argv[:2])
        return P.ALL if any(h in text for h in _HEAVY) else 1

    @staticmethod
    def _estimate(argv: Sequence[str]) -> float:
        text = " ".join(argv[:2])
        if any(h in text for h in _HEAVY):
            return 4 * 3600.0
        return 1800.0 if "robust" in text or "plateau" in text else 900.0

    # -- beh ----------------------------------------------------------------- #

    def _lock(self) -> Any:
        """Zámok registra hubu: zlúčenie a zadanie výpočtu sa nebijú s inou hypotézou ani s vláknom gitu."""
        import contextlib

        return getattr(self.repo, "lock", None) or contextlib.nullcontext()

    def _records(self) -> list[dict[str, Any]]:
        return self.state.data.setdefault("jobs", [])

    def __call__(self, argv: Sequence[str], log_path: Path) -> tuple[int, str]:
        from tester.hub import protocol as P

        if self.cancelled():
            raise Cancelled("úloha je zrušená")
        step = Path(log_path).stem
        mapped, inputs, outputs, runs = self._map(argv)
        key = _sha(json.dumps([step, mapped], ensure_ascii=False).encode("utf-8"))[:16]
        rec = next((r for r in self._records() if r.get("key") == key and r.get("status") == "submitted"), None)
        job = self.hub.job(rec["job"]) if rec else None
        if rec is not None and (job is None or job.get("status") in ("failed", "cancelled")):
            rec["status"] = "dropped"
            rec["error"] = (job or {}).get("error") or "výpočet na hube už nie je"
            self.state.save()
            rec, job = None, None
        if rec is None:
            sha, _ = self._bundle(inputs, runs)
            est = self._estimate(mapped)
            settings = {"smernica": True, "argv": mapped, "bundle": sha, "hypothesis": self.state.hypothesis,
                        "step": step, "estimate_seconds": est}
            version = self._code_version()
            try:
                job = self.hub.submit(kind=P.KIND_SMERNICA, payload={"params": {}, "settings": settings,
                                                                     "note": f"smernica {self.state.hypothesis} {step}"},
                                      submitter=SUBMITTER, cores=self._cores(mapped), queue=True,
                                      estimate_seconds=est, note=f"smernica {self.state.hypothesis} {step}",
                                      max_seconds=MAX_SECONDS, version=version)
            except Exception as exc:  # noqa: BLE001 - NoCapacity (žiadny headless agent) a podobne: krok počká
                raise StepError(f"{step}: výpočet sa nezadal: {exc}") from exc
            rec = {"key": key, "step": step, "job": job["id"], "bundle": sha, "status": "submitted",
                   "outputs": {k: str(v) for k, v in outputs.items()}}
            self._records().append(rec)
            self.state.save()
        return self._wait(rec, log_path)

    def _code_version(self) -> str | None:
        """Commit kódu hubu, ktorý výpočet nesie (`job.version`): agent, ktorý ho nemá, si pred výpočtom stiahne kód
        z GitHubu (`gitcode.has_version` → `git pull` a reštart), takže krok nepočíta starším kódom smernice, než
        podľa ktorého ho hub riadi. Commit, ktorý na GitHube nie je (hub z vývojárskeho klonu), sa nepripne — agent
        by si ho nestiahol a výpočet by zlyhal."""
        v = getattr(self.hub, "version", None) or None
        if not v:
            return None
        if v not in _ON_REMOTE:
            from tester.hub import gitcode

            _ON_REMOTE[v] = gitcode.on_remote(v, fetch=False) is True
        return v if _ON_REMOTE[v] else None

    def _wait(self, rec: dict[str, Any], log_path: Path) -> tuple[int, str]:
        job_id = rec["job"]
        while True:
            job = self.hub.job(job_id)
            if job is None:
                rec["status"] = "dropped"
                self.state.save()
                raise StepError(f"{rec['step']}: výpočet {job_id} na hube už nie je")
            if self.on_job is not None:
                self.on_job(job)
            if job["status"] == "done" and job.get("has_result"):
                break
            if job["status"] in ("done", "failed", "cancelled"):
                rec.update(status="dropped", error=job.get("error"))
                self.state.save()
                raise StepError(f"{rec['step']}: výpočet {job_id} skončil {job['status']}: {job.get('error') or ''}")
            if self.cancelled():
                self.hub.cancel(job_id, by="zrušená úloha smernice")
                rec["status"] = "dropped"
                self.state.save()
                raise Cancelled("úloha je zrušená")
            self.sleep(self.poll)
        return self._collect(rec, log_path)

    def _collect(self, rec: dict[str, Any], log_path: Path) -> tuple[int, str]:
        from tradebot.core.atomic import write_bytes_atomic

        from .regmerge import merge

        job_id = rec["job"]
        res = read_result(self.hub.result_path(job_id).read_bytes())
        base = read_bundle((self.bundles / f"{rec['bundle']}.zip").read_bytes()).get("register") or {}
        with self._lock():
            changed = merge(self.root, base, res["register"])
        for name, path in (rec.get("outputs") or {}).items():
            if name in res["out"]:
                write_bytes_atomic(Path(path), res["out"][name])
        for run_id, files in res["runs"].items():
            for rel, blob in files.items():
                write_bytes_atomic(self.runs_dir / run_id / rel, blob)
        log_path = Path(log_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\n[výpočet {job_id}, register: {', '.join(changed) or 'bez zmeny'}]\n{res['output']}\n"
                    f"[kód {res['code']}]\n")
        rec.update(status="merged", code=res["code"], changed=changed)
        self.state.save()
        try:
            self.hub.ack(job_id)
        except KeyError:
            pass
        return res["code"], res["output"]


class SmernicaDriver:
    """Úlohy z tabule smernice v hube: jedna hypotéza = jedno vlákno, ktoré čaká na výpočty agentov."""

    def __init__(self, board: Any, hub: Any, home: Path, *, repo_factory: Callable[[], Any] | None = None,
                 max_parallel: int = 3, retry_seconds: float = 600.0, tick_seconds: float = 15.0,
                 poll: float = 5.0, clock: Callable[[], float] = time.time,
                 pipeline_factory: Callable[..., Pipeline] = Pipeline) -> None:
        self.board = board
        self.hub = hub
        self.home = Path(home)
        self.repo_factory = repo_factory or self._default_repo
        self.max_parallel = max_parallel
        self.retry_seconds = retry_seconds
        self.tick_seconds = tick_seconds
        self.poll = poll
        self.clock = clock
        self.pipeline_factory = pipeline_factory
        self._threads: dict[str, threading.Thread] = {}
        self._retry_at: dict[str, float] = {}
        self._repo: Any = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._loop: threading.Thread | None = None

    def _default_repo(self) -> Any:
        from .hubgit import RegisterRepo, RegisterGitError, load_config

        cfg = load_config(self.home)
        if cfg is None:
            raise RegisterGitError("hub nemá nastavený git registra (hub_data/smernica/git.json alebo config "
                                   "pluginu livedata: remote a deploy kľúč)")
        return RegisterRepo(self.home / "repo", cfg["remote"], branch=cfg["branch"], ssh_key=cfg["ssh_key"],
                            head=self.home / "head",
                            author=cfg["author"], log=log.info)

    def repo(self) -> Any:
        with self._lock:
            if self._repo is None:
                self._repo = self.repo_factory()
            return self._repo

    # -- slučka -------------------------------------------------------------- #

    def start(self) -> None:
        self._loop = threading.Thread(target=self._run_loop, name="smernica-driver", daemon=True)
        self._loop.start()

    def stop(self) -> None:
        self._stop.set()
        if self._repo is not None and hasattr(self._repo, "stop"):
            self._repo.stop()

    def _run_loop(self) -> None:
        git = None
        while not self._stop.is_set():
            try:
                if git is None:
                    git = self.repo()
                    git.start()                         # jediné vlákno gitu registra hubu
            except Exception as exc:  # noqa: BLE001 - bez nastavenia gitu: úloha ukáže chybu, kolo to skúsi znova
                log.warning("smernica: register hubu: %s", exc)
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - slučka automatu nesmie spadnúť
                log.exception("smernica: kolo automatu zlyhalo")
            self._stop.wait(self.tick_seconds)

    def tick(self, *, wait: bool = False) -> list[str]:
        """Spustí vlákna pre bežiace úlohy bez vlákna (po reštarte hubu) a pre čakajúce, kým je voľno.
        `wait` = počkať na spustené vlákna (testy). Vráti id spustených úloh."""
        now = self.clock()
        started: list[str] = []
        with self._lock:
            self._threads = {k: t for k, t in self._threads.items() if t.is_alive()}
            tasks = self.board.active()
            running = [t for t in tasks if t["status"] == "running"]
            queued = sorted((t for t in tasks if t["status"] == "queued"), key=lambda t: t["submitted"])
            for t in running + queued:
                tid = t["id"]
                if tid in self._threads or self._retry_at.get(tid, 0) > now:
                    continue
                if t["status"] == "queued":
                    if len(self._threads) >= self.max_parallel:
                        continue
                    self.board.start(tid)
                th = threading.Thread(target=self._run_task, args=(tid,), name=f"smernica-{t['hypothesis']}",
                                      daemon=True)
                self._threads[tid] = th
                started.append(tid)
                th.start()
        if wait:
            for tid in started:
                self._threads[tid].join()
        return started

    def _error(self, tid: str, step: str | None, text: str) -> None:
        self._retry_at[tid] = self.clock() + self.retry_seconds
        log.warning("smernica %s: %s", tid, text)
        try:
            self.board.error(tid, step=step, error=text[:500])
        except Exception:  # noqa: BLE001 - zrušená úloha
            pass

    def _run_task(self, tid: str) -> None:
        from .hubgit import RegisterGitError

        task = self.board.get(tid, header=True)
        hyp = task["hypothesis"]
        cancelled = (lambda: self.board.get(tid).get("status") != "running")
        try:
            repo = self.repo()
            repo.ready()
            with repo.lock:
                why = write_header(task, repo.register_dir, repo.publish)
            if why:
                self.board.finish(tid, status="stop", step="hlavička", reason=why)
                return
            work = self.home / "work"

            def progress(step: str, done: int, total: int) -> None:
                if cancelled():
                    raise Cancelled("úloha je zrušená")
                self.board.progress(tid, step=step, done=done, total=total)

            try:
                from ..webapp.store import RunStore

                p = self.pipeline_factory(hyp, remote=False, committer=repo.publish, progress=progress,
                                          root=repo.register_dir, work=work,
                                          store=RunStore(work / hyp / "runs"))
            except ValueError as exc:
                self.board.finish(tid, status="stop", step="hlavička", reason=str(exc))
                return
            p.register_lock = repo.lock
            p.executor = HubExecutor(self.hub, p.state, repo.register_dir, self.home / "bundles", repo=repo,
                                     cancelled=cancelled, poll=self.poll,
                                     on_job=lambda j: self.board.job(tid, j))
            out = p.run()
            if out.status == "error":
                self._error(tid, out.step, out.reason)
                return
            self._retry_at.pop(tid, None)
            self.board.finish(tid, status=out.status, step=out.step, reason=out.reason, verdict=out.verdict)
        except Cancelled:
            log.info("smernica %s: úloha %s je zrušená", hyp, tid)
        except (RegisterGitError, StepError, OSError, ValueError) as exc:
            self._error(tid, None, f"{type(exc).__name__}: {exc}")
        except Exception as exc:  # noqa: BLE001 - chyba automatu nechá úlohu bežať, kolo ju skúsi znova
            log.exception("smernica %s: automat zlyhal", hyp)
            self._error(tid, None, f"{type(exc).__name__}: {exc}")
