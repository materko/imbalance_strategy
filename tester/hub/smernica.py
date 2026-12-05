"""Úlohy automatu smernice na hube (§13 bod 6): zadanie, postup, výsledok.

- Agent zadá hypotézu: meno a text hlavičky (`POST /api/smernica`). Hub stratégiu menom nepozná, text nečíta.
- Automat (`python -m tester.smernica serve`) si úlohu vezme (`claim`), hlási krok a postup a na konci výsledok.
- Úlohy sú na disku (`hub_data/smernica.json`). Po reštarte hubu ostávajú; `claim` vráti automatu najprv jeho
  rozpracovanú úlohu, takže pokračuje tam, kde skončil.
- Zadávateľ vidí stav v `GET /api/smernica` (karta Smernica vo webapp) a dostane správu do Telegramu hubu.
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from tradebot.core.atomic import write_json_atomic

__all__ = ["SmernicaBoard", "TaskError", "ACTIVE", "FINAL", "MAX_HEADER"]

#: Stavy úlohy: čaká, beží (automat ju má), hotová (všetky kroky), ❌, ⏳ (nič ďalej), zrušená.
ACTIVE = ("queued", "running")
FINAL = ("done", "fail", "stop", "cancelled")
#: Najväčšia hlavička, ktorú hub prijme (bajty UTF-8).
MAX_HEADER = 64 * 1024
_NAME = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")


class TaskError(ValueError):
    """Zlé zadanie alebo krok mimo poradia; `status` = HTTP kód pre server."""

    def __init__(self, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.status = status


def _iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")


class SmernicaBoard:
    def __init__(self, path: Path, *, clock: Callable[[], float] = time.time,
                 log: Callable[..., None] | None = None, notify: Callable[[str], None] | None = None) -> None:
        self.path = Path(path)
        self.clock = clock
        self._log = log
        self._notify = notify
        self._lock = threading.Lock()
        self.tasks: dict[str, dict[str, Any]] = {}
        try:
            import json

            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self.tasks = {t["id"]: t for t in raw.get("tasks") or []}
        except (OSError, ValueError, KeyError, TypeError):
            self.tasks = {}

    # -- pomocné -------------------------------------------------------------- #

    def _save(self) -> None:
        write_json_atomic(self.path, {"version": 1, "tasks": sorted(self.tasks.values(), key=lambda t: t["submitted"])})

    def _event(self, event: str, **fields: Any) -> None:
        if self._log is not None:
            try:
                self._log(f"smernica_{event}", **fields)
            except Exception:  # noqa: BLE001 - log udalostí úlohu nezastaví
                pass

    def _send(self, text: str) -> None:
        if self._notify is not None:
            try:
                self._notify(text)
            except Exception:  # noqa: BLE001 - Telegram dole = správa sa stratí, úloha nie
                pass

    @staticmethod
    def public(t: dict[str, Any], *, header: bool = False) -> dict[str, Any]:
        out = {k: v for k, v in t.items() if k != "header"}
        if header:
            out["header"] = t.get("header")
        return out

    def _get(self, task_id: str) -> dict[str, Any]:
        t = self.tasks.get(task_id)
        if t is None:
            raise TaskError(f"úloha {task_id} neexistuje", 404)
        return t

    def _worker(self, t: dict[str, Any], worker: str) -> None:
        if t.get("status") != "running" or t.get("worker") != worker:
            raise TaskError(f"úloha {t['id']} nebeží u {worker!r} (stav {t.get('status')}, {t.get('worker')})", 409)

    # -- zadávateľ ------------------------------------------------------------ #

    def submit(self, *, hypothesis: str, header: str, submitter: str, note: str = "") -> dict[str, Any]:
        if not _NAME.match(hypothesis or ""):
            raise TaskError("meno hypotézy: malé písmená, číslice a pomlčka, 3–64 znakov")
        data = (header or "").encode("utf-8")
        if not data.strip():
            raise TaskError("hlavička je prázdna")
        if len(data) > MAX_HEADER:
            raise TaskError(f"hlavička má {len(data)} B, najviac {MAX_HEADER}", 413)
        with self._lock:
            for t in self.tasks.values():
                if t["hypothesis"] == hypothesis and t["status"] in ACTIVE:
                    raise TaskError(f"hypotéza {hypothesis} už je v automate (úloha {t['id']}, {t['status']})", 409)
            now = self.clock()
            t = {"id": uuid.uuid4().hex[:12], "hypothesis": hypothesis, "submitter": submitter, "note": note,
                 "header": header, "header_sha": hashlib.sha256(data).hexdigest(), "status": "queued",
                 "submitted": _iso(now), "submitted_ts": now, "worker": None, "step": None, "done": 0, "total": None,
                 "eta_seconds": None, "reason": "", "verdict": None, "error": None, "history": [],
                 "updated": _iso(now)}
            self.tasks[t["id"]] = t
            self._save()
        self._event("submitted", task=t["id"], hypothesis=hypothesis, submitter=submitter)
        return self.public(t)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self.public(t) for t in sorted(self.tasks.values(), key=lambda t: t["submitted"], reverse=True)]

    def get(self, task_id: str, *, header: bool = False) -> dict[str, Any]:
        with self._lock:
            return self.public(self._get(task_id), header=header)

    def cancel(self, task_id: str, *, by: str, admin: bool = False) -> dict[str, Any]:
        with self._lock:
            t = self._get(task_id)
            if t["status"] in FINAL:
                return self.public(t)
            if not admin and by != t.get("submitter"):
                raise TaskError(f"úlohu {task_id} zruší len zadávateľ alebo správca", 403)
            t.update(status="cancelled", updated=_iso(self.clock()), reason=f"zrušil {by}")
            self._save()
        self._event("cancelled", task=task_id, by=by)
        return self.public(t)

    # -- automat -------------------------------------------------------------- #

    def claim(self, worker: str) -> dict[str, Any] | None:
        """Rozpracovaná úloha tohto automatu (po reštarte), inak najstaršia čakajúca. Vráti aj hlavičku."""
        with self._lock:
            mine = [t for t in self.tasks.values() if t["status"] == "running" and t.get("worker") == worker]
            if not mine:
                mine = [t for t in self.tasks.values() if t["status"] == "queued"]
                mine.sort(key=lambda t: t["submitted"])
                if not mine:
                    return None
                t = mine[0]
                now = self.clock()
                t.update(status="running", worker=worker, started=_iso(now), started_ts=now, updated=_iso(now))
                self._save()
                self._event("claimed", task=t["id"], hypothesis=t["hypothesis"], worker=worker)
            else:
                t = mine[0]
            return self.public(t, header=True)

    def progress(self, task_id: str, *, worker: str, step: str, done: int, total: int,
                 error: str | None = None) -> dict[str, Any]:
        with self._lock:
            t = self._get(task_id)
            self._worker(t, worker)
            now = self.clock()
            if step != t.get("step"):
                t["history"] = [*(t.get("history") or []), {"step": step, "start": _iso(now), "start_ts": now}][-40:]
            t.update(step=step, done=int(done), total=int(total), error=error, updated=_iso(now))
            t["eta_seconds"] = self._eta(t, now)
            self._save()
            return self.public(t)

    @staticmethod
    def _eta(t: dict[str, Any], now: float) -> float | None:
        """Odhad zvyšku: priemerný čas hotového kroku × zostávajúce kroky (bez hotového kroku žiadny odhad)."""
        done, total = int(t.get("done") or 0), int(t.get("total") or 0)
        start = t.get("started_ts")
        if not done or not total or start is None:
            return None
        return round((now - float(start)) / done * max(0, total - done), 0)

    def finish(self, task_id: str, *, worker: str, status: str, step: str, reason: str,
               verdict: str | None = None) -> dict[str, Any]:
        if status not in ("done", "fail", "stop"):
            raise TaskError(f"koniec úlohy je done, fail alebo stop, nie {status!r}")
        with self._lock:
            t = self._get(task_id)
            self._worker(t, worker)
            now = self.clock()
            t.update(status=status, step=step, reason=reason, verdict=verdict, error=None, finished=_iso(now),
                     updated=_iso(now), eta_seconds=0)
            if status == "done":
                t["done"] = t.get("total") or t.get("done")
            self._save()
        self._event("finished", task=task_id, hypothesis=t["hypothesis"], status=status, verdict=verdict)
        znak = {"done": "✔", "fail": "❌", "stop": "⏳"}[status]
        self._send(f"{znak} Smernica <b>{t['hypothesis']}</b> ({t['submitter']}): {status} pri {step} — {reason}"
                   + (f" — stav {verdict}" if verdict else ""))
        return self.public(t)
