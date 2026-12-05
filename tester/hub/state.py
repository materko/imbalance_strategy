"""Stav hubu: agenti, fronta výpočtov a odovzdané výsledky (`state.json`, `results/`)."""

from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from tradebot.core.atomic import read_json, write_bytes_atomic, write_text_atomic
from tradebot.core.env import getenv
from tradebot.core.paths import HUB_DIR
from tradebot.live.deploy import code_state

from . import gitcode
from . import protocol as P
from .config import DEFAULT_HEARTBEAT, ROLE_COMPUTE, ROLE_LIVE
from .config import normalize_role as _role
from .events import EVENTS_KEEP, EventsMixin, _iso
from .plans import PlansMixin
from .stats import StatsMixin, _ts
from .tokens import ADMIN, TokensMixin

log = logging.getLogger(__name__)


#: Po koľkých sekundách bez heartbeatu je agent offline (heartbeat je ~10 s).
DEFAULT_AGENT_TIMEOUT = 45.0
#: Koľko hotových výpočtov sa drží v zozname — staršie vyzdvihnuté sa zahodia.
KEEP_FINISHED = 300
#: Koľko ID zahodených (vybavených) výpočtov si hub pamätá — neskorý výsledok na také dostane
#: 410 „už vybavený" namiesto 404, aby ho agent potichu odložil a nehlásil ako nedoručený.
KEEP_FORGOTTEN = 20000
#: Po koľkých sekundách sa zahodí aj nevyzdvihnutý výpočet bez výsledku (zlyhaný, zrušený) —
#: zadávateľ z CLI ho nepotvrdil a tisíce takých by hub spomalili (každý heartbeat ukladá stav).
STALE_UNCOLLECTED = 24 * 3600
#: Koľkokrát sa výpočet skúsi znova, keď agent zmizne uprostred behu.
MAX_ATTEMPTS = 2
#: Ako dlho platí zoznam strojov s live nasadením (dotaz do live DB pri každom pridelení netreba).
LIVE_CACHE_SECONDS = 5.0
#: Heartbeat, ktorý nezmenil stav výpočtov (len `last_seen`, záťaž, postup), zapíše `state.json` najviac
#: raz za toľko sekúnd — pri 2 000 bodoch fronty to bolo ~3 MB každé 3 s na agenta (audit N-HUB-7).
LAZY_SAVE_SECONDS = 5.0
#: Po koľkých dňoch sa zahodí aj nevyzdvihnutý výpočet **s výsledkom** (zip v `results/`) — zadávateľ, ktorý sa
#: už nevráti, by ich inak nechal na hube navždy (audit N-HUB-11). Štedré: zadávateľ si výsledok berie sám
#: v prvom heartbeate. `TRADEBOT_HUB_RESULT_TTL_DAYS` (0 = nikdy); každé zahodenie ide do logu udalostí.
DEFAULT_RESULT_TTL_DAYS = 30.0


def _result_ttl_seconds() -> float:
    try:
        dni = float(getenv("HUB_RESULT_TTL_DAYS") or DEFAULT_RESULT_TTL_DAYS)
    except ValueError:
        dni = DEFAULT_RESULT_TTL_DAYS
    return max(0.0, dni) * 86400.0


class _StateLock:
    """Zámok stavu hubu (re-entrantný). Po uvoľnení **najvrchnejšej** úrovne zavolá `after` už mimo zámku —
    `HubState` tak zapíše `state.json` zo snímky, ktorú si pod zámkom len pripravil, a pomalý disk nedrží
    heartbeaty ostatných strojov (audit N-HUB-7). Kto metódu hubu zavolal, má po jej návrate stav na disku
    ako doteraz."""

    def __init__(self, after: Callable[[], None]) -> None:
        self._lock = threading.RLock()
        self._depth = 0          # mení sa len pod zámkom
        self._after = after

    def __enter__(self) -> "_StateLock":
        self._lock.acquire()
        self._depth += 1
        return self

    def __exit__(self, *exc: Any) -> bool:
        self._depth -= 1
        vonku = self._depth == 0
        self._lock.release()
        if vonku:
            self._after()
        return False


class NoCapacity(Exception):
    """Nikto voľný a zadávateľ nechcel frontu (alebo by čakal dlhšie, než dovolil)."""

    def __init__(self, message: str, eta_start: float | None, agents: list[dict[str, Any]]) -> None:
        super().__init__(message)
        self.eta_start = eta_start
        self.agents = agents

    def detail(self) -> dict[str, Any]:
        return {"message": str(self), "eta_start_seconds": self.eta_start, "agents": self.agents}


class NameTaken(Exception):
    """Agent s tým istým menom už žije z iného procesu."""


class JobGone(Exception):
    """Výpočet hub vybavil a zo zoznamu už zahodil (`KEEP_FINISHED`) — zadávateľ výsledok má."""


class HubState(TokensMixin, EventsMixin, StatsMixin, PlansMixin):
    def __init__(self, root: Path | None = None, token: str | None = None, *,
                 heartbeat_seconds: int = DEFAULT_HEARTBEAT, agent_timeout: float = DEFAULT_AGENT_TIMEOUT,
                 clock: Callable[[], float] = time.time, version: str | None = None,
                 ancestor: Callable[[str, str], bool] | None = None,
                 result_ttl_seconds: float | None = None) -> None:
        self.root = Path(root or HUB_DIR)
        #: po koľkých sekundách sa zahodí nevyzdvihnutý výsledok (0 = nikdy) — `DEFAULT_RESULT_TTL_DAYS`
        self.result_ttl_seconds = float(_result_ttl_seconds() if result_ttl_seconds is None else result_ttl_seconds)
        self.token = token or None
        #: Commit, na ktorom hub beží — predvolená verzia nasadenia a cieľ „Aktualizovať kód“ (fáza 2c).
        self.version = version if version is not None else gitcode.version()
        #: Je commit A v histórii B? (stav kódu stroja `ok`, aj keď je novší než nasadenie)
        self._ancestor = ancestor if ancestor is not None else gitcode.has_platform_code
        self._code_cache: dict[tuple[str, str], str] = {}
        self.heartbeat_seconds = int(heartbeat_seconds)
        self.agent_timeout = float(agent_timeout)
        self.clock = clock
        #: Kedy tento proces hubu naštartoval — agent, ktorý sa odvtedy neohlásil do
        #: `agent_timeout`, sa nevráti a jeho výpočty idú späť do fronty (`_sweep`).
        self.started = clock()
        #: Ručný drain (`start_drain`): nové výpočty sa neprideľujú, bežiace dobehnú. Na disk
        #: nejde — hub po reštarte (to je jeho účel) zas prideľuje.
        self.drain: dict[str, Any] | None = None
        self.agents: dict[str, dict[str, Any]] = {}
        self.jobs: dict[str, dict[str, Any]] = {}
        self.order: list[str] = []
        #: ID vybavených výpočtov, ktoré už zo zoznamu vypadli (najstaršie prvé, `KEEP_FORGOTTEN`)
        self.forgotten: list[str] = []
        #: Plány zadávateľov („idem dať N výpočtov", `plans.PlansMixin`)
        self.plans: dict[str, dict[str, Any]] = {}
        #: posledné zlyhanie zápisu `state.json` (`_save`), None = zapisuje sa
        self.persist_error: dict[str, str] | None = None
        #: posledné zlyhanie zápisu `events.jsonl` (`log`) a live DB v heartbeate (`_live_guard`), None = v poriadku
        self.events_error: dict[str, str] | None = None
        self.live_error: dict[str, str] | None = None
        self._live_failed = False
        #: odložený zápis z heartbeatu (`_save(lazy=True)`): kedy sa naposledy zapisovalo a či niečo čaká
        self._saved_at = 0.0
        self._dirty = False
        #: snímka stavu (JSON text) pripravená pod zámkom, ktorú `_write_pending` zapíše mimo neho
        self._pending: str | None = None
        self._pending_lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._lock = _StateLock(self._write_pending)
        self.root.mkdir(parents=True, exist_ok=True)
        (self.root / "results").mkdir(exist_ok=True)
        #: meno agenta -> jeho token (`tokens.json`); číta sa znova, keď sa súbor zmení,
        #: takže `token add --local` platí aj pre bežiaci hub.
        self.tokens: dict[str, str] = {}
        self._tokens_stamp: tuple[int, int] | None = None
        self._events: deque[dict[str, Any]] = deque(maxlen=EVENTS_KEEP)
        #: Požadovaný stav live nasadení (`tradebot.live.deploy.DeployStore`) — nastaví
        #: `create_hub_app`; bez neho heartbeat `live` len uloží, čo agent hlási.
        self.deploy: Any = None
        #: `tester.hub.plugins.PluginHost` bežiaceho hubu (nastaví `serve`)
        self.plugins: Any = None
        #: `tester.hub.update.Updater` samoaktualizácie (nastaví `serve`, keď je zapnutá)
        self.updater: Any = None
        self._live_cache: tuple[float, set[str]] | None = None
        self._load()
        self._load_tokens()
        self._load_events()

    # -- perzistencia ------------------------------------------------------- #

    @property
    def state_file(self) -> Path:
        return self.root / "state.json"

    def _load(self) -> None:
        # pokazený stav sa odloží ako `state.json.corrupt-<čas>` a zaloguje — hub nabehne prázdny, ale nie potichu
        # a súbor sa dá ručne obnoviť (audit N-HUB-9)
        data = read_json(self.state_file, None, what="stav hubu")
        if not isinstance(data, dict):
            return
        self.agents = dict(data.get("agents") or {})
        self.jobs = dict(data.get("jobs") or {})
        self.order = [i for i in (data.get("order") or []) if i in self.jobs]
        self.forgotten = [str(i) for i in (data.get("forgotten") or [])][-KEEP_FORGOTTEN:]
        self.plans = dict(data.get("plans") or {})
        for name in self.agents:
            self.agents[name]["online"] = False  # kým sa znova neohlási
        self._seed_stats()

    def flush(self) -> None:
        """Odložený zápis z heartbeatov na disk (vypnutie hubu)."""
        with self._lock:
            if self._dirty:
                self._save()

    def _jobs_fingerprint(self, agent: dict[str, Any] | None = None) -> tuple:
        """Čo heartbeat musí zapísať hneď: stav a agent výpočtov a údaje agenta (accept, verzia, cieľ kódu...).
        Mimo ostáva, čo sa mení s každým heartbeatom a po reštarte hubu príde znova samo: `last_seen`, záťaž
        a z `live` čas hlásenia, inštancie zo spoolu (časy posledných udalostí) a odosielanie — s nimi
        v odtlačku sa lenivý zápis neuplatnil nikdy a `state.json` sa prepisoval pri každom heartbeate každého
        stroja (audit M-HUB-1). Drivery, nainštalovaný kód a výsledok aktualizácie z `live` v odtlačku ostávajú."""
        pevne = {k: v for k, v in (agent or {}).items() if k not in ("last_seen", "load", "live")}
        zive = (agent or {}).get("live")
        if isinstance(zive, dict):
            pevne["live"] = {k: v for k, v in zive.items() if k not in ("reported", "instances", "ship")}
        return tuple((i, j.get("status"), j.get("agent")) for i, j in self.jobs.items()), repr(pevne)

    def _save(self, lazy: bool = False) -> None:
        """Stav na disk. `lazy` (heartbeat bez zmeny stavu výpočtov): najviac raz za `LAZY_SAVE_SECONDS`.

        Pod zámkom sa stav len zoserializuje do textu (snímka; kompaktný JSON ide cez C enkodér, s odsadením by
        to bolo rádovo pomalšie) a na disk ho zapíše `_write_pending`, keď volajúci zámok pustí — pomalý disk
        tak nedrží heartbeaty ostatných strojov (audit N-HUB-7). Zlyhanie zápisu (plný disk, práva) hub nezhodí —
        beží ďalej z pamäti, ale chyba je v `overview()["persist_error"]`, v `/api/health` a v udalostiach (raz),
        aby si ju niekto všimol skôr než po reštarte, ktorý by vrátil stav spred zlyhania (audit N-HUB-3)."""
        with self._lock:
            now = time.monotonic()
            if lazy and now - self._saved_at < LAZY_SAVE_SECONDS:
                self._dirty = True
                return
            self._saved_at = now
            self._dirty = False
            text = json.dumps({"agents": self.agents, "jobs": self.jobs, "order": self.order,
                               "forgotten": self.forgotten, "plans": self.plans},
                              ensure_ascii=False, default=str)
            with self._pending_lock:
                self._pending = text

    def _write_pending(self) -> None:
        """Zapíše pripravenú snímku stavu — volá sa **mimo** zámku stavu (`_StateLock`). Zapisuje vždy len jeden
        a vždy najnovšiu snímku, takže starší stav nikdy neprepíše novší."""
        if self._pending is None:
            return
        chyba: str | None = None
        zapisane = False
        with self._write_lock:
            with self._pending_lock:
                text, self._pending = self._pending, None
            if text is not None:
                try:
                    write_text_atomic(self.state_file, text)
                    zapisane = True
                except OSError as exc:
                    chyba = f"{type(exc).__name__}: {exc}"
        if chyba is not None:
            prva = self.persist_error is None
            self.persist_error = {"at": _iso(self.clock()), "error": chyba}
            if prva:
                log.error("hub: stav sa nedá zapísať (%s) — bežím z pamäti, po reštarte by sa vrátil starý stav", chyba)
                self.log("state_save_failed", error=chyba)
        elif zapisane and self.persist_error is not None:
            bola, self.persist_error = self.persist_error, None
            self.log("state_save_ok", was=bola.get("error"))

    def agents_snapshot(self) -> dict[str, dict[str, Any]]:
        """Kópia záznamov agentov (meno → záznam) — pre pluginy cez `PluginContext.agents()`, nech nesiahajú
        na zámok a slovníky hubu (audit M-HUB-11)."""
        with self._lock:
            return {n: dict(a) for n, a in self.agents.items()}

    def health(self) -> dict[str, Any]:
        """Krátky stav pre `/api/health` (bez tokenu, preto len druh chyby a čas, nie cesty): beží hub z pamäti,
        lebo sa nedá zapisovať stav alebo log udalostí, alebo padá live DB v heartbeate?"""
        def kratko(e: dict[str, str] | None) -> dict[str, str] | None:
            return {"at": str(e.get("at") or ""), "error": str(e.get("error") or "").split(":")[0]} if e else None

        with self._lock:
            self._sweep()
            online = sum(1 for a in self.agents.values() if a.get("online"))
        return {"online": online, "persist_error": kratko(self.persist_error),
                "events_error": kratko(self.events_error), "live_error": kratko(self.live_error)}

    def result_path(self, job_id: str) -> Path:
        return self.root / "results" / f"{job_id}.zip"

    # -- agenti ------------------------------------------------------------- #

    def register(self, name: str, *, instance: str, cores: int, slots: int, accept: bool,
                 send: bool = True, version: str = "", role: str = "", kind: str = "",
                 kinds: list[str] | None = None) -> dict[str, Any]:
        name = (name or "").strip()
        if not name:
            raise ValueError("agent musí mať meno")
        with self._lock:
            self._sweep()
            stary = self.agents.get(name)
            if stary and stary.get("online") and stary.get("instance") not in (None, instance):
                raise NameTaken(f"agent {name!r} už beží z iného procesu — mená musia byť jednoznačné")
            now = self.clock()
            agent = {
                **(stary or {}),
                "name": name, "instance": instance, "cores": int(cores), "slots": int(slots),
                "accept": bool(accept), "send": bool(send), "version": version,
                "role": _role(role), "kind": str(kind or ""), "kinds": [str(k) for k in (kinds or [])],
                "registered": _iso(now), "last_seen": now, "online": True,
                "load": (stary or {}).get("load") or {},
            }
            self.agents[name] = agent
            self._enforce_role(agent)
            self.log("agent_online", agent=name, version=version, cores=int(cores), slots=int(slots),
                     accept=bool(agent["accept"]), role=self._role_of(agent), kind=agent["kind"] or None,
                     how="register")
            self._dispatch()
            self._save()
            return self._agent_public(agent)

    def heartbeat(self, name: str, body: dict[str, Any]) -> dict[str, Any]:
        """Agent hlási, že žije a čo počíta; odpoveď nesie pridelené výpočty, rušenia a
        hotové výsledky pre výpočty, ktoré tento agent zadal."""
        with self._lock:
            agent = self.agents.get(name)
            if agent is None:
                raise KeyError(name)
            pred = self._jobs_fingerprint(agent)
            self._live_failed = False   # zlyhalo v tomto heartbeate niektoré volanie do live DB? (`_live_guard`)
            inst = body.get("instance")
            if inst and agent.get("online") and agent.get("instance") not in (None, inst):
                # Dva procesy s jedným menom (webapp agent + headless z toho istého agent.json, alebo
                # proces, ktorý „visel" počas výpadku) by dostali ten istý výpočet (audit N-HUB-2).
                raise NameTaken(f"agent {name!r} už beží z iného procesu ({agent.get('instance')}) — "
                                f"tento ({inst}) sa musí ukončiť alebo dostať iné meno")
            now = self.clock()
            if not agent.get("online"):
                self.log("agent_online", agent=name, version=body.get("version"), how="heartbeat")
            agent["last_seen"] = now
            agent["online"] = True
            agent.pop("bye_at", None)
            for k in ("accept", "send", "cores", "slots", "version", "needs_restart", "updating", "kind", "kinds"):
                if k in body and body[k] is not None:
                    agent[k] = body[k]
            if body.get("role") is not None:
                agent["role"] = _role(body["role"])
            # Pokyn „aktualizuj sa" platí, kým agent nenahlási, že ho vybavil.
            hotovy = body.get("pull_done")
            if isinstance(hotovy, dict) and hotovy.get("request") == agent.get("update_request"):
                agent.pop("update_request", None)
                agent["pull_result"] = {k: hotovy.get(k) for k in ("ok", "at", "version", "output")}
            # Zlyhaný pull prestane platiť, keď agent medzitým beží na inom kóde (pull ručne,
            # reštart z nového klonu) — inak by čip „pull zlyhal" visel navždy.
            zly = agent.get("pull_result")
            if (isinstance(zly, dict) and not zly.get("ok") and body.get("version")
                    and body["version"] != zly.get("version")):
                agent.pop("pull_result", None)
            agent["load"] = dict(body.get("load") or {})
            # pluginy agenta: commit, z ktorého sú načítané, a či bežia (starý agent ich neposiela)
            if isinstance(body.get("plugins"), dict):
                agent["plugins"] = body["plugins"]
            elif "plugins" in body:
                agent.pop("plugins", None)
            if body.get("instance"):
                agent["instance"] = body["instance"]
            # Live nasadenia (docs/LIVE.md, fáza 2b): čo agent hlási o inštanciách a čo k
            # nasadeniam spravil; starý agent `live` neposiela a nič sa nedeje.
            zive = body.get("live")
            if isinstance(zive, dict):
                self._live_report(name, agent, zive)
            # Obchodný stroj nepočíta: keď hlási `accept` (starý agent, rola bez configu),
            # hub ho vypne u seba aj na stroji (`set_accept: false` sa zapíše do jeho configu).
            vypnut = self._enforce_role(agent)
            # Prepnutie `accept` z hubu: agent dostane pokyn, kým nehlási to isté.
            ziadane = agent.get("accept_request")
            if ziadane is not None and bool(agent.get("accept")) == bool(ziadane):
                agent.pop("accept_request", None)
                ziadane = None
            if vypnut:
                agent.pop("accept_request", None)
                ziadane = False

            hlasene = {j.get("id"): j for j in (body.get("jobs") or []) if j.get("id")}
            self._readopt(name, hlasene, now)
            if not agent.get("accept"):
                # Pridelený a nevzatý výpočet agenta, ktorý neprijíma (vypnul to, alebo je
                # obchodný), by čakal navždy — späť do fronty, nech ho vezme iný.
                for job in self._agent_jobs(name):
                    if job["status"] == "assigned" and job["id"] not in hlasene:
                        # agent ho mohol medzitým vziať - jeho neskorý výsledok prijmeme (N-HUB-4)
                        if name not in job.setdefault("lost_agents", []):
                            job["lost_agents"].append(name)
                        job.update({"status": "queued", "agent": None, "missed": 0})
                        self.log("job_requeued", job=job["id"], agent=name,
                                 reason=f"agent {name} výpočty neprijíma")
            for job in self._agent_jobs(name):
                r = hlasene.get(job["id"])
                if r is None:
                    # pridelený a ešte nevzatý je v poriadku; bežiaci, ktorý zmizol, nie
                    if job["status"] in ("running", "cancelling"):
                        job["missed"] = int(job.get("missed") or 0) + 1
                        if job["missed"] >= 3:
                            self._lost(job, "agent beh stratil (reštart?)")
                    continue
                job["missed"] = 0
                if job["status"] == "assigned":
                    job["status"] = "running"
                    job["started_at"] = job.get("started_at") or _iso(now)
                    self.log("job_started", job=job["id"], agent=name, run_id=r.get("run_id"))
                for k in ("progress", "eta_seconds", "elapsed_seconds", "run_id"):
                    if r.get(k) is not None:
                        job[k] = r[k]
            self._sweep()
            self._dispatch()
            assign = [dict(j) for j in self._agent_jobs(name) if j["status"] == "assigned"]
            cancel = [j["id"] for j in self._agent_jobs(name) if j["status"] == "cancelling"]
            cancel += [i for i in hlasene if i not in cancel and self._pointless(self.jobs.get(i))]
            finished = [self._job_public(j) for j in self.jobs.values()
                        if j.get("submitter") == name and j["status"] in P.FINAL_STATES
                        and not j.get("collected")]
            # zmena stavu výpočtu (pridelenie, štart, strata) ide na disk hneď, inak stačí občas
            self._save(lazy=self._jobs_fingerprint(agent) == pred)
            out = {"assign": assign, "cancel": cancel, "finished": finished,
                   "set_accept": ziadane, "pull": agent.get("update_request"),
                   "heartbeat_seconds": self.heartbeat_seconds, "now": _iso(now)}
            if self.deploy is not None:
                # vždy celý požadovaný stav tohto agenta (malý) — agent ho zosúlaďuje pri každom heartbeate.
                # Keď live DB padne, odpoveď ide bez `live`: agent si nechá posledný známy stav (nič nezloží)
                # a heartbeat s výpočtami beží ďalej (audit N-HUB-12).
                ok, ziadane_live = self._live_guard("desired", lambda: self.deploy.desired_for_agent(name))
                if ok and not self._live_failed and self.live_error is not None:
                    self.log("live_db_ok", was=str(self.live_error.get("error"))[:500])
                    self.live_error = None
                if ok and isinstance(ziadane_live, dict):
                    out["live"] = ziadane_live
                    # nový kód na stroji (fáza 2c): cieľ sa posiela, kým ho agent nepotvrdí ako `ok`
                    if agent.get("code_target"):
                        out["live"]["code_target"] = dict(agent["code_target"])
            return out

    def _live_guard(self, what: str, fn: Callable[[], Any]) -> tuple[bool, Any]:
        """Volanie do live DB (`DeployStore`) z heartbeatu: chyba sqlite (zamknutá, plný disk, pokazený súbor)
        nesmie dať 500 všetkým heartbeatom — hub by odpísal všetkých agentov aj s ich výpočtami. Chyba je
        v `overview()["live_error"]`, v `/api/health` a raz v udalostiach; vráti `(prešlo, výsledok)` (audit N-HUB-12)."""
        try:
            return True, fn()
        except Exception as exc:  # noqa: BLE001 - sqlite3.Error aj čokoľvek z DeployStore
            chyba = f"{type(exc).__name__}: {exc} ({what})"
            if self.live_error is None:
                log.error("hub: live DB v heartbeate zlyhala (%s) — heartbeaty idú ďalej bez live", chyba)
                self.log("live_db_error", error=chyba[:500])
            self.live_error = {"at": _iso(self.clock()), "error": chyba[:500]}
            self._live_failed = True
            return False, None

    def _live_report(self, name: str, agent: dict[str, Any], zive: dict[str, Any]) -> None:
        """`live` z heartbeatu: inštancie a drivery si hub pamätá pri agentovi (prehľad),
        `applied`, `secret_ack` a `exec_symbols` (symboly MT5 účtov z heartbeatu exekútorov) idú do `DeployStore`."""
        inst = [dict(i) for i in (zive.get("instances") or []) if isinstance(i, dict)][:200]
        installed = zive.get("installed")
        code_update = zive.get("code_update")
        agent["live"] = {
            "drivers": [str(d) for d in (zive.get("drivers") or [])],
            "instances": inst,
            "reported": self.clock(),
            # fáza 2c: z akého commitu je kód každej platformy a ako dopadla posledná aktualizácia
            "installed": {str(k): (str(v) if v else None) for k, v in installed.items()} if isinstance(installed, dict) else {},
            "code_update": dict(code_update) if isinstance(code_update, dict) else None,
            # odosielanie spoolu (čakajúce bajty, dávka, chyba) — backlog po reštarte platforiem
            "ship": dict(zive["ship"]) if isinstance(zive.get("ship"), dict) else None,
        }
        # stroj požadovaný stav neberie (iný sklad / staršia revízia, audit M-HUB-2) — raz do logu udalostí
        refused = zive.get("store_refused") if isinstance(zive.get("store_refused"), dict) else None
        if refused:
            agent["live"]["store_refused"] = dict(refused)
        if (refused or {}).get("error") != agent.get("store_refused_logged"):
            agent["store_refused_logged"] = (refused or {}).get("error")
            if refused:
                self.log("live_store_refused", agent=name, error=str(refused.get("error"))[:500])
        if self.deploy is not None:
            ex = zive.get("exec_symbols")
            self._live_guard("report_applied", lambda: self.deploy.report_applied(
                name, zive.get("applied") or [], zive.get("secret_ack") or [],
                exec_symbols=ex if isinstance(ex, dict) else None))
            # režimy prepnuté na stroji (Telegram) — do nasadenia, aby webapp ukazovala skutočnosť
            ov = zive.get("overrides")
            if isinstance(ov, list) and ov:
                self._live_guard("apply_overrides", lambda: self.deploy.apply_overrides(
                    name, [o for o in ov if isinstance(o, dict)]))
        target = agent.get("code_target")
        if target and isinstance(code_update, dict) and code_update.get("status") == "ok" \
                and code_state(target.get("version"), code_update.get("version")) == "ok":
            agent.pop("code_target", None)
            self.log("code_update_done", agent=name, version=target.get("version"),
                     requested_by=target.get("requested_by"), noop=bool(code_update.get("noop")))

    def live_state(self, name: str) -> dict[str, Any] | None:
        """Čo agent naposledy hlásil o live inštanciách (heartbeat `live`), alebo None."""
        with self._lock:
            agent = self.agents.get(name)
            return dict(agent.get("live") or {}) if agent and agent.get("live") else None

    def code_state_for(self, wanted: str | None, installed: str | None) -> str:
        """`ok`/`outdated`/`unknown` s cache — porovnanie cez git (`has_platform_code`) je subprocess."""
        key = (str(wanted or ""), str(installed or ""))
        if key not in self._code_cache:
            self._code_cache[key] = code_state(wanted, installed, self._ancestor)
            if len(self._code_cache) > 2000:
                self._code_cache.clear()
        return self._code_cache[key]

    def request_code_update(self, name: str, *, version: str | None = None, force: bool = False,
                            by: str = "") -> dict[str, Any]:
        """Správca chce na stroji agenta nový kód (fáza 2c): cieľ ide agentovi v každom heartbeate
        (`live.code_target`), kým ho nehlási ako hotový; bez `version` je cieľom commit hubu."""
        with self._lock:
            agent = self.agents.get(name)
            if agent is None:
                raise KeyError(name)
            cielova = str(version or self.version or "").strip()
            if not cielova:
                raise ValueError("neznáma verzia: hub nebeží z gitu a version nebola zadaná")
            agent["code_target"] = {"version": cielova, "force": bool(force), "requested_by": by or "hub",
                                    "ts": self.clock()}
            self.log("code_update_request", agent=name, version=cielova, force=bool(force), by=by or None)
            self._save()
            return self._agent_public(agent)

    def cancel_code_update(self, name: str, by: str = "") -> dict[str, Any]:
        with self._lock:
            agent = self.agents.get(name)
            if agent is None:
                raise KeyError(name)
            if agent.pop("code_target", None) is not None:
                self.log("code_update_cancel", agent=name, by=by or None)
                self._save()
            return self._agent_public(agent)

    def request_accept(self, name: str, value: bool) -> dict[str, Any]:
        """Správca hubu zapne alebo vypne prijímanie výpočtov na agentovi — agent si to
        prevezme v najbližšom heartbeate a zapíše do svojho configu. Obchodnému stroju
        (rola `live`) sa zapnúť nedá (`ValueError`)."""
        with self._lock:
            agent = self.agents.get(name)
            if agent is None:
                raise KeyError(name)
            if value and self._role_of(agent) == ROLE_LIVE:
                raise ValueError(f"agent {name!r} je obchodný stroj ({self._live_reason(agent)}) "
                                 "a výpočty neprijíma — počíta webapp alebo headless agent s rolou compute")
            agent["accept_request"] = bool(value)
            self.log("accept_request", agent=name, accept=bool(value))
            self._save()
            return self._agent_public(agent)

    def request_update(self, name: str) -> dict[str, Any]:
        """Správca hubu povie agentovi „aktualizuj sa": agent prestane brať nové výpočty,
        dopočíta bežiace, spraví `git pull` a reštartuje sa (webapp sama, keď sa kód zmenil).
        Obchodný stroj (rola `live`) nie — ten má nasadenie kódu na platformy (`code_target`)."""
        with self._lock:
            agent = self.agents.get(name)
            if agent is None:
                raise KeyError(name)
            if self._role_of(agent) == ROLE_LIVE:
                raise ValueError(f"agent {name!r} je obchodný stroj — kód mu nasaď cez Live (nový kód na platformy)")
            agent["update_request"] = _iso(self.clock())
            agent.pop("pull_result", None)
            self.log("update_request", agent=name)
            self._save()
            return self._agent_public(agent)

    def bye(self, name: str) -> dict[str, Any]:
        """Agent sa odhlási (reštart po pulle): meno je hneď voľné, pridelené výpočty
        ostávajú jeho — nový proces si ich vezme; keď sa nevráti do `agent_timeout`, stratia sa."""
        with self._lock:
            agent = self.agents.get(name)
            if agent is None:
                raise KeyError(name)
            agent["online"] = False
            agent["bye_at"] = self.clock()
            self.log("agent_bye", agent=name)
            self._save()
            return self._agent_public(agent)

    def forget(self, name: str, *, force: bool = False, with_token: bool = False,
               by: str = "") -> dict[str, Any]:
        """Vyhodiť agenta zo zoznamu — premenovaný stroj, zrušený agent, preklep v mene.

        Online agenta nie (o desať sekúnd by sa prihlásil späť) — iba s `force`. Čo ešte
        počítal, ide späť do fronty alebo zlyhá ako pri odmlčaní; jeho token ostáva, pokiaľ
        sa nepýta aj oň (`with_token`).
        """
        with self._lock:
            self._sweep()
            agent = self.agents.get(name)
            if agent is None:
                raise KeyError(name)
            if agent.get("online") and not force:
                raise ValueError(f"agent {name!r} je online — vypni ho (alebo to vynúť, "
                                 f"kým beží, prihlási sa späť)")
            zive = self._agent_jobs(name)
            dotknute = [j["id"] for j in zive]
            for job in zive:
                self._lost(job, f"agent {name} bol odstránený z hubu")
            self.agents.pop(name, None)
            self.log("agent_removed", agent=name, by=by or None, jobs=dotknute or None)
            self._load_tokens()
            mal_token = name in self.tokens
            if with_token and mal_token:
                self.remove_token(name, by=by or ADMIN)
            self._dispatch()
            self._save()
            return {"name": name, "jobs": dotknute, "token": mal_token,
                    "token_removed": bool(with_token and mal_token)}

    def _readopt(self, name: str, hlasene: dict[str, Any], now: float) -> None:
        """Agent sa vrátil a stále počíta, čo mu hub medzitým vzal (odmlčal sa) — vrátime
        mu to. Bez toho by sa to počítalo dvakrát alebo by jeho výsledok nemal kam prísť."""
        for job_id, r in hlasene.items():
            job = self.jobs.get(job_id)
            if job is None or job.get("agent") == name or name not in (job.get("lost_agents") or []):
                continue
            if job["status"] != "queued":
                continue  # už ho počíta niekto iný — nech dobehnú obaja, platí prvý hotový
            job.update({"status": "running", "agent": name, "missed": 0,
                        "run_id": r.get("run_id") or job.get("run_id"),
                        "started_at": job.get("started_at") or _iso(now)})
            self.log("job_readopted", job=job_id, agent=name)

    def _pointless(self, job: dict[str, Any] | None) -> bool:
        """Výpočet, ktorý agent hlási, ale počítať ho už nemá zmysel: hub má jeho výsledok
        od niekoho iného, alebo ho niekto zrušil. Stratený výpočet bez výsledku sa nezastavuje
        — práve ten sa oplatí dopočítať a odovzdať neskoro."""
        if job is None or job["status"] not in P.FINAL_STATES:
            return False
        return bool(job.get("has_result")) or job["status"] == "cancelled"

    def _agent_jobs(self, name: str) -> list[dict[str, Any]]:
        return [self.jobs[i] for i in self.order
                if self.jobs[i].get("agent") == name and self.jobs[i]["status"] in P.LIVE_STATES
                and self.jobs[i]["status"] != "queued"]

    def _agent_public(self, agent: dict[str, Any]) -> dict[str, Any]:
        moje = self._agent_jobs(agent["name"])
        b = P.busy(agent, moje)
        return {
            "name": agent["name"], "cores": agent.get("cores"), "slots": b["slots"],
            "accept": bool(agent.get("accept")), "send": bool(agent.get("send")),
            "role": self._role_of(agent), "kind": agent.get("kind") or None, "kinds": list(agent.get("kinds") or []),
            "online": bool(agent.get("online")), "last_seen": _iso(float(agent.get("last_seen") or 0)),
            "version": agent.get("version"), "needs_restart": bool(agent.get("needs_restart")),
            "updating": bool(agent.get("updating")),
            "accept_request": agent.get("accept_request"),
            "update_request": agent.get("update_request"), "pull_result": agent.get("pull_result"),
            "load": agent.get("load") or {},
            "plugins": agent.get("plugins"),
            "used": b["used"], "exclusive": b["exclusive"],
            "jobs": [{"id": j["id"], "kind": j["kind"], "status": j["status"],
                      "progress": j.get("progress"), "eta_seconds": j.get("eta_seconds")} for j in moje],
            "eta_free_1": P.eta_free(agent, 1, moje), "eta_free_all": P.eta_free(agent, P.ALL, moje),
            # live nasadenia: ktoré platformy agent vie obsluhovať a koľko inštancií hlási; fáza 2c: kód
            # každej platformy voči kódu hubu, posledná aktualizácia a či na stroj ešte niečo čaká
            "live": self._agent_live_public(agent),
            "code_target": dict(agent["code_target"]) if agent.get("code_target") else None,
            # koľko výpočtov z hubu spravil a ako dlho trvali (celkovo a za posledných 24 h)
            "stats": self._agent_stats(agent),
        }

    def _agent_live_public(self, agent: dict[str, Any]) -> dict[str, Any] | None:
        zive = agent.get("live")
        if not zive:
            return None
        installed = dict(zive.get("installed") or {})
        drivers = list(zive.get("drivers") or [])
        stav = {p: {"installed": installed.get(p), "state": self.code_state_for(self.version, installed.get(p))}
                for p in sorted(set(drivers) | set(installed))}
        return {"drivers": drivers, "instances": len(zive.get("instances") or []),
                "installed": installed, "code_state": stav, "code_update": zive.get("code_update"),
                "ship": zive.get("ship")}

    def _sweep(self) -> None:
        """Agenti bez heartbeatu sú offline a ich výpočty sa vrátia do fronty alebo zlyhajú."""
        now = self.clock()
        for agent in self.agents.values():
            if agent.get("online") and now - float(agent.get("last_seen") or 0) > self.agent_timeout:
                agent["online"] = False
                self.log("agent_offline", agent=agent["name"])
                for job in self._agent_jobs(agent["name"]):
                    self._lost(job, f"agent {agent['name']} sa odmlčal")
            elif agent.get("bye_at") and now - float(agent["bye_at"]) > self.agent_timeout:
                agent.pop("bye_at", None)
                for job in self._agent_jobs(agent["name"]):
                    self._lost(job, f"agent {agent['name']} sa po reštarte nevrátil")
            elif (not agent.get("online") and not agent.get("bye_at")
                  and float(agent.get("last_seen") or 0) < self.started
                  and now - self.started > self.agent_timeout):
                # Hub sa reštartoval (stav z `state.json` má všetkých offline) a tento agent
                # sa odvtedy neohlásil — bez toho by jeho výpočty ostali `running` navždy.
                for job in self._agent_jobs(agent["name"]):
                    self._lost(job, f"agent {agent['name']} sa po reštarte hubu nevrátil")
        # Strop na čas behu stráži agent (beh zabije sám); hub je poistka, keby agent
        # bežal na starom kóde alebo strop nevymáhal — dá mu ešte dva intervaly navyše.
        for job in self.jobs.values():
            limit = job.get("max_seconds")
            if job["status"] != "running" or not limit or not job.get("started_at"):
                continue
            try:
                zacal = datetime.fromisoformat(job["started_at"]).timestamp()
            except ValueError:
                continue
            if now - zacal > float(limit) + 2 * self.agent_timeout:
                job["cancelled_by"] = "strop casu"
                job["status"] = "cancelling"
                self.log("job_timeout", job=job["id"], agent=job.get("agent"), max_seconds=limit)
        if self._prune():
            self._save()

    def _lost(self, job: dict[str, Any], reason: str) -> None:
        """Agent, ktorý to počítal, sa odmlčal. Výpočet ide späť do fronty alebo zlyhá —
        ale kto ho počítal, si pamätáme: on medzitým počíta ďalej (hub nepotrebuje) a keď
        sa vráti, výsledok od neho prijmeme (`result`), hoci ho už vlastní niekto iný."""
        if job.get("agent") and job["agent"] not in job.setdefault("lost_agents", []):
            job["lost_agents"].append(job["agent"])
        if job["status"] == "cancelling":
            self._finish(job, "cancelled", error=reason)
            return
        attempts = int(job.get("attempts") or 0)
        if job["status"] == "assigned" or (job.get("queue") and attempts < MAX_ATTEMPTS):
            job.update({"status": "queued", "agent": None, "progress": None, "eta_seconds": None,
                        "elapsed_seconds": None, "missed": 0, "run_id": None})
            job.setdefault("notes", []).append(reason)
            self.log("job_requeued", job=job["id"], reason=reason)
        else:
            self._finish(job, "failed", error=reason)
            job["lost"] = True  # nepočítal sa dokonca — neskorý výsledok ho ešte oživí

    # -- výpočty ------------------------------------------------------------ #

    # -- rola stroja (compute / live) -------------------------------------- #

    def _live_agents(self) -> set[str]:
        """Stroje s live nasadením (aj pozastaveným) — tie sú obchodné bez ohľadu na config."""
        if self.deploy is None:
            return set()
        now = self.clock()
        cache = self._live_cache
        if cache is not None and now - cache[0] < LIVE_CACHE_SECONDS:
            return cache[1]
        try:
            mena = set(self.deploy.agents())
        except Exception:  # noqa: BLE001 - bez live DB sa rola berie len z configu agenta
            mena = set()
        self._live_cache = (now, mena)
        return mena

    def _live_reason(self, agent: dict[str, Any]) -> str:
        if agent.get("role") == ROLE_LIVE:
            return "rola live v agent.json"
        return "má live nasadenie"

    def _role_of(self, agent: dict[str, Any]) -> str:
        """Skutočná rola: `live`, keď to stroj hlási, alebo keď má na hube live nasadenie."""
        if agent.get("role") == ROLE_LIVE or agent.get("name") in self._live_agents():
            return ROLE_LIVE
        return ROLE_COMPUTE

    def _enforce_role(self, agent: dict[str, Any]) -> bool:
        """Obchodnému stroju vypne `accept`; `True`, keď ho mal zapnutý (treba to povedať agentovi)."""
        if self._role_of(agent) != ROLE_LIVE or not agent.get("accept"):
            return False
        agent["accept"] = False
        self.log("accept_forced_off", agent=agent["name"], reason=self._live_reason(agent))
        return True

    def _online_accepting(self) -> list[dict[str, Any]]:
        # Agent, ktorý práve ťahá kód (`git pull` + dáta), nič nevezme — kód sa mu mení
        # pod rukami a trvá to aj minúty. Hlási to v heartbeate.
        return [a for a in self.agents.values()
                if a.get("online") and a.get("accept") and not a.get("updating")
                and not a.get("update_request")]

    def capacity(self, demand: int | str = 1) -> dict[str, Any]:
        """Kto by výpočet s takou požiadavkou zobral hneď a kedy najskôr inak."""
        with self._lock:
            self._sweep()
            agenti = [self._agent_public(a) for a in self.agents.values()]
            volni = [a["name"] for a in self.agents.values()
                     if P.fits(a, demand, self._agent_jobs(a["name"]))]
            eta = self._eta_start(demand)
            cakaju = [j for j in self.jobs.values() if j["status"] == "queued"]
            return {"demand": demand, "free": volni, "eta_start_seconds": eta,
                    "queued": len(cakaju), "agents": agenti,
                    "online": sum(1 for a in self.agents.values() if a.get("online"))}

    def _eta_start(self, demand: int | str, kind: str | None = None) -> float | None:
        """Najskorší štart nového výpočtu: najbližšie uvoľnenie + čo je vo fronte pred ním. `kind` obmedzí agentov
        na tých, ktorí výpočet toho druhu smú dostať (`protocol.can_take`)."""
        prijimaju = [a for a in self._online_accepting() if P.can_take(a, kind)]
        if not prijimaju:
            return None
        etas = [e for e in (P.eta_free(a, demand, self._agent_jobs(a["name"])) for a in prijimaju)
                if e is not None]
        if not etas:
            return None
        cakaju = [j for j in self.jobs.values() if j["status"] == "queued"]
        pred = sum(float(j.get("estimate_seconds") or P.DEFAULT_ETA_SECONDS) for j in cakaju)
        return min(etas) + pred / max(1, len(prijimaju))

    def submit(self, *, kind: str, payload: dict[str, Any], submitter: str, cores: int | str | None = None,
               queue: bool = False, max_wait_seconds: float | None = None,
               estimate_seconds: float | None = None, note: str = "",
               version: str | None = None, max_seconds: float | None = None,
               plan_total: int | None = None, plan_done: int | None = None,
               request_id: str | None = None) -> dict[str, Any]:
        if kind not in P.KINDS:
            raise ValueError(f"neznámy druh výpočtu {kind!r}; známe: {', '.join(P.KINDS)}")
        if not isinstance(payload, dict) or "params" not in payload or "settings" not in payload:
            raise ValueError("payload musí mať params a settings")
        demand: int | str = cores if cores is not None else P.cores_for(payload["settings"], kind)
        if demand != P.ALL:
            demand = max(1, int(demand))
        with self._lock:
            if request_id:
                # to isté zadanie druhýkrát (klient po timeoute alebo resete spojenia skúša znova): vrátiť výpočet,
                # ktorý už existuje, nie založiť duplicitný (audit M-HUB-5)
                for stary in reversed(list(self.jobs.values())):
                    if stary.get("request_id") == request_id and stary.get("submitter") == submitter:
                        return self._job_public(stary)
            self._sweep()
            volny = self._pick_agent(demand, version, kind=kind)
            eta = self._eta_start(demand, kind)
            if volny is None:
                agenti = [self._agent_public(a) for a in self.agents.values()]
                if not queue and self.drain is not None:
                    raise NoCapacity("hub čaká na ručný reštart (drain) — bežiace výpočty dobehnú, "
                                     "zadaj výpočet s frontou (--queue)", eta, agenti)
                if not queue and self.draining:
                    raise NoCapacity("hub sa po dobehnutí bežiacich výpočtov reštartuje na nový kód — "
                                     "zadaj výpočet s frontou (--queue)", eta, agenti)
                if not queue:
                    raise NoCapacity("nikto nie je voľný a fronta nebola povolená", eta, agenti)
                if eta is None and kind in P.HEADLESS_ONLY:
                    raise NoCapacity(f"žiadny headless agent online neprijíma výpočty druhu {kind} "
                                     f"(starý kód: python -m tester.hub update <agent>)", eta, agenti)
                if eta is None:
                    raise NoCapacity("žiadny agent online neprijíma výpočty", eta, agenti)
                if max_wait_seconds is not None and eta > float(max_wait_seconds):
                    raise NoCapacity(f"odhadované čakanie {eta / 60:.0f} min presahuje povolených "
                                     f"{float(max_wait_seconds) / 60:.0f} min", eta, agenti)
            now = self.clock()
            job = {
                "id": uuid.uuid4().hex[:12], "kind": kind, "payload": payload, "cores": demand,
                "queue": bool(queue), "max_wait_seconds": max_wait_seconds,
                "estimate_seconds": estimate_seconds, "submitter": submitter, "note": note,
                "version": version or None, "agent_version": None,
                "max_seconds": float(max_seconds) if max_seconds else None,
                "status": "queued", "created": _iso(now), "assigned_at": None, "started_at": None,
                "finished_at": None, "agent": None, "progress": None, "eta_seconds": None,
                "elapsed_seconds": None, "run_id": None, "run_ids": [], "error": None,
                "attempts": 0, "missed": 0, "has_result": False, "collected": False,
                "cancelled_by": None, "plan": False, "request_id": str(request_id)[:64] if request_id else None,
            }
            if plan_total is not None or plan_done is not None:
                self._set_plan(submitter, kind, plan_total, plan_done)
            self.jobs[job["id"]] = job
            self._plan_submitted(job)
            self.order.append(job["id"])
            self.log("job_submitted", job=job["id"], kind=kind, submitter=submitter, cores=demand,
                     queue=bool(queue), version=version, note=note[:120] if note else None)
            if volny is not None:
                self._assign(job, volny)
            self._prune()
            self._save()
            return self._job_public(job)

    @property
    def draining(self) -> bool:
        """Hub čaká na reštart (nový kód zo samoaktualizácie alebo ručný drain): bežiace
        výpočty dobehnú, nové sa neprideľujú a čakajú vo fronte (`state.json`), kým ich
        nerozdelí hub po reštarte."""
        return self.drain is not None or (
            self.updater is not None and getattr(self.updater, "pending", None) is not None)

    def busy(self) -> list[str]:
        """Výpočty, ktoré by reštart hubu prerušil (fronta ho prežije v `state.json`). Príkaz automatu smernice reštart
        nepreruší: trvá hodiny, agent ho dopočíta a výsledok odovzdá hubu po reštarte, automat v hube na neho čaká."""
        with self._lock:
            return [j["id"] for j in self.jobs.values()
                    if j["status"] in P.BUSY_STATES and j.get("kind") != P.KIND_SMERNICA]

    def start_drain(self, *, by: str = "", stop: bool = False) -> dict[str, Any]:
        """Ručný drain pred reštartom hubu: z fronty sa už nič nepridelí, bežiace dobehnú.
        So `stop` hub skončí sám, keď nič nepočíta (`update.DrainWatch`)."""
        with self._lock:
            if self.drain is None:
                self.drain = {"since": _iso(self.clock()), "by": by or None, "stop": bool(stop)}
                self.log("hub_drain", by=by or None, stop=bool(stop), busy=len(self.busy()))
            elif stop and not self.drain.get("stop"):
                self.drain["stop"] = True
                self.log("hub_drain", by=by or None, stop=True, busy=len(self.busy()))
            return self.drain_public()

    def stop_drain(self, *, by: str = "") -> dict[str, Any] | None:
        """Zruší ručný drain — hub zas prideľuje z fronty."""
        with self._lock:
            if self.drain is not None:
                self.drain = None
                self.log("hub_drain_off", by=by or None)
                self._dispatch()
                self._save()
            return self.drain_public()

    def drain_public(self) -> dict[str, Any] | None:
        if self.drain is None:
            return None
        return {**self.drain, "waiting_for": len(self.busy())}

    def _pick_agent(self, demand: int | str, version: str | None = None, *,
                    agents: list[dict[str, Any]] | None = None,
                    jobs_of: dict[str, list[dict[str, Any]]] | None = None,
                    kind: str | None = None) -> dict[str, Any] | None:
        """Voľný agent — najradšej ten, čo už má commit zadávateľa (bez pullu), a z nich
        ten s najväčšou rezervou, nech sa záťaž rozloží a nie nakopí. `agents` a `jobs_of` podá
        `_dispatch`, aby sa nepočítali znova pre každý výpočet vo fronte. `kind` vylúči agentov, ktorí výpočet
        toho druhu dostať nesmú (meranie odolnosti len headless, `protocol.can_take`)."""
        if self.draining:
            return None
        if agents is None:
            agents = self._online_accepting()
        def joby(a: dict[str, Any]) -> list[dict[str, Any]]:
            return jobs_of[a["name"]] if jobs_of is not None else self._agent_jobs(a["name"])
        kandidati = [a for a in agents if P.can_take(a, kind) and P.fits(a, demand, joby(a))]
        if not kandidati:
            return None
        def kluc(a: dict[str, Any]) -> tuple[bool, int, str]:
            b = P.busy(a, joby(a))
            ma_verziu = not version or (a.get("version") or "") == version
            return (ma_verziu, b["slots"] - b["used"], a["name"])
        return max(kandidati, key=kluc)

    def _assign(self, job: dict[str, Any], agent: dict[str, Any]) -> None:
        job.update({"status": "assigned", "agent": agent["name"], "assigned_at": _iso(self.clock()),
                    "attempts": int(job.get("attempts") or 0) + 1, "missed": 0})
        self.log("job_assigned", job=job["id"], agent=agent["name"], attempt=job["attempts"])

    def _dispatch(self) -> None:
        """Fronta v poradí zadania: čo sa zmestí na niektorého agenta, sa pridelí. Agenti a ich výpočty
        sa zistia raz za volanie, nie pre každý výpočet vo fronte (bolo O(fronta × agenti × výpočty) pod
        zámkom pri každom heartbeate - audit N-HUB-7)."""
        if self.draining:
            return
        fronta = [j for j in (self.jobs.get(i) for i in self.order) if j is not None and j["status"] == "queued"]
        if not fronta:
            return
        agents = self._online_accepting()
        if not agents:
            return
        jobs_of: dict[str, list[dict[str, Any]]] = {a["name"]: [] for a in agents}
        for i in self.order:
            j = self.jobs[i]
            if j.get("agent") in jobs_of and j["status"] in P.LIVE_STATES and j["status"] != "queued":
                jobs_of[j["agent"]].append(j)
        for job in fronta:
            agent = self._pick_agent(job["cores"], job.get("version"), agents=agents, jobs_of=jobs_of,
                                     kind=job.get("kind"))
            if agent is not None:
                self._assign(job, agent)
                jobs_of[agent["name"]].append(job)

    def _finish(self, job: dict[str, Any], status: str, *, error: str | None = None,
                run_ids: list[str] | None = None, has_result: bool = False) -> None:
        job.update({"status": status, "error": error, "finished_at": _iso(self.clock()),
                    "has_result": has_result, "progress": 1.0 if status == "done" else job.get("progress"),
                    "eta_seconds": 0.0 if status == "done" else None})
        if run_ids:
            job["run_ids"] = list(run_ids)
        self._count_stats(job)
        self._plan_finished(job, status)
        self.log("job_finished", job=job["id"], status=status, agent=job.get("agent"),
                 submitter=job.get("submitter"), error=error, run_ids=list(run_ids or []) or None)

    def cancel(self, job_id: str, by: str = "") -> dict[str, Any]:
        """Zrušenie: vo fronte hneď; pridelené alebo bežiace cez heartbeat počítajúceho agenta."""
        with self._lock:
            job = self.jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            if job["status"] in P.FINAL_STATES:
                return self._job_public(job)
            job["cancelled_by"] = by or "hub"
            self.log("job_cancel", job=job["id"], by=job["cancelled_by"], was=job["status"],
                     agent=job.get("agent"))
            if job["status"] == "queued":
                self._finish(job, "cancelled", error=f"zrušené ({job['cancelled_by']})")
            elif job["status"] != "cancelling":
                job["status"] = "cancelling"
            self._save()
            return self._job_public(job)

    def result(self, job_id: str, data: bytes, *, status: str, error: str | None = None,
               run_ids: list[str] | None = None, agent: str | None = None,
               version: str | None = None) -> dict[str, Any]:
        """Agent odovzdal výsledok (zip histórie, alebo prázdno pri chybe).

        Prijíma aj **neskorý** výsledok od agenta, ktorý sa hubu odmlčal a dopočítal to sám
        (výpadok hubu alebo siete): hotový výpočet prepíše „agent sa odmlčal" a zadávateľ
        ho dostane v svojom heartbeate. Čo už má skutočný výsledok, sa neprepisuje — platí
        prvý hotový, druhý sa zahodí.
        """
        if status not in P.FINAL_STATES:
            raise ValueError(f"stav výsledku musí byť jeden z {P.FINAL_STATES}")
        # Poradie (audit N-HUB-8): 1. pod zámkom len overiť, či výsledok berieme; 2. zip zapísať **mimo zámku**
        # do dočasného súboru (pomalý disk nedrží heartbeaty); 3. pod zámkom overiť znova (medzitým mohol prísť
        # iný výsledok), zip presunúť na miesto a **až potom** zmeniť výpočet. Zlyhaný zápis tak nenechá výpočet
        # zmenený (neskorý výsledok: `late`, iný agent) bez zipu na disku.
        with self._lock:
            hned = self._result_verdict(job_id, data, status, agent)[1]
        if hned is not None:
            return hned
        cast: Path | None = None
        if data:
            cast = self.result_path(job_id).with_name(f"{job_id}.{uuid.uuid4().hex[:8]}.part")
            try:
                write_bytes_atomic(cast, data)
            except OSError as exc:
                self.log("job_result_write_failed", job=job_id, agent=agent, error=f"{type(exc).__name__}: {exc}")
                raise
        try:
            with self._lock:
                job, hned = self._result_verdict(job_id, data, status, agent)
                if hned is not None:
                    return hned
                if cast is not None:
                    os.replace(cast, self.result_path(job_id))   # nikdy napoly zapísaný zip
                    cast = None
                cudzi = bool(agent) and job.get("agent") not in (None, agent)
                if cudzi and job["status"] in P.LIVE_STATES and job["agent"] not in job.setdefault("lost_agents", []):
                    # Výpočet práve počíta (alebo má pridelený) iný agent a vyhrá ten neskorý: aj ten iný
                    # ho potom odovzdá (dopočítal, alebo ho zastavíme ako zbytočný) — nesmie dostať 403
                    # „počíta X, nie Y" a odložiť si ho ako nedoručený (srvnas 5.–22. 11. 2026: 39 takých).
                    job["lost_agents"].append(job["agent"])
                if job["status"] in P.FINAL_STATES:
                    job.update({"agent": agent or job.get("agent"), "collected": False, "late": True})
                    self.log("job_late_result", job=job_id, agent=agent, was=job["status"])
                elif cudzi:
                    job["agent"] = agent
                    job["late"] = True
                    self.log("job_late_result", job=job_id, agent=agent, was=job["status"])
                if version:
                    job["agent_version"] = version
                if job["status"] == "cancelling" and status != "done":
                    status = "cancelled"
                    error = f"zrušené ({job.get('cancelled_by') or 'hub'})" + (f": {error}" if error else "")
                self._finish(job, status, error=error, run_ids=run_ids, has_result=bool(data))
                self._dispatch()
                self._save()
                return self._job_public(job)
        finally:
            if cast is not None:
                cast.unlink(missing_ok=True)

    def _result_verdict(self, job_id: str, data: bytes, status: str,
                        agent: str | None) -> tuple[dict[str, Any], dict[str, Any] | None]:
        """Berieme tento výsledok? `(výpočet, None)` = áno; `(výpočet, verejný záznam)` = nie, vrátiť ho tak, ako
        je (platí prvý hotový). Nič nemení. Neznámy výpočet = `KeyError` / `JobGone`, cudzí agent = `PermissionError`."""
        job = self.jobs.get(job_id)
        if job is None:
            if job_id in self.forgotten:
                raise JobGone(job_id)
            raise KeyError(job_id)
        cudzi = bool(agent) and job.get("agent") not in (None, agent)
        if cudzi and agent not in (job.get("lost_agents") or []):
            raise PermissionError(f"výpočet {job_id} počíta {job['agent']}, nie {agent}")
        if job["status"] in P.FINAL_STATES:
            # Hotový výsledok oživí aj výpočet, ktorý už hub odpísal (agent sa odmlčal,
            # alebo ho inde zlyhal) — pokiaľ naň nemá skutočný výsledok a nebol zrušený.
            if not (status == "done" and data and not job.get("has_result")
                    and job["status"] != "cancelled"):
                return job, self._job_public(job)
        elif cudzi and (status != "done" or not data):
            # Beží u niekoho iného (hub ho po výpadku pridelil znova): hotový výsledok
            # vezmeme a prvý vyhráva, chybu nie — druhý agent ešte môže uspieť.
            return job, self._job_public(job)
        return job, None

    def ack(self, job_id: str) -> dict[str, Any]:
        """Zadávateľ si výsledok vzal — zip už netreba."""
        with self._lock:
            job = self.jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            job["collected"] = True
            self.result_path(job_id).unlink(missing_ok=True)
            self.log("job_collected", job=job_id, submitter=job.get("submitter"))
            self._prune()
            self._save()
            return self._job_public(job)

    def delete(self, job_id: str) -> bool:
        with self._lock:
            job = self.jobs.get(job_id)
            if job is None or job["status"] in P.LIVE_STATES:
                return False
            self.jobs.pop(job_id, None)
            self.order = [i for i in self.order if i != job_id]
            self.result_path(job_id).unlink(missing_ok=True)
            self._forget(job_id)
            self._save()
            return True

    def _prune(self) -> bool:
        """Zahodí staršie vyzdvihnuté výpočty nad `KEEP_FINISHED`, nevyzdvihnuté bez výsledku staršie než
        `STALE_UNCOLLECTED` a nevyzdvihnuté **s výsledkom** staršie než `result_ttl_seconds` (tie s udalosťou
        `job_result_expired`, audit N-HUB-11). Vráti, či niečo zahodil."""
        hotove = [i for i in self.order if self.jobs[i]["status"] in P.FINAL_STATES and self.jobs[i].get("collected")]
        von = set(hotove[:-KEEP_FINISHED] if len(hotove) > KEEP_FINISHED else [])
        hranica = self.clock() - STALE_UNCOLLECTED
        for i in self.order:
            j = self.jobs[i]
            if (j["status"] in P.FINAL_STATES and not j.get("collected") and not j.get("has_result")
                    and (_ts(j.get("finished_at")) or hranica) < hranica):
                von.add(i)
        if self.result_ttl_seconds > 0:
            # nevyzdvihnutý výsledok so zipom: zadávateľ si ho ešte mohol vziať — zahodenie nikdy nie potichu
            stare = self.clock() - self.result_ttl_seconds
            for i in self.order:
                j = self.jobs[i]
                if (i not in von and j["status"] in P.FINAL_STATES and not j.get("collected") and j.get("has_result")
                        and (_ts(j.get("finished_at")) or stare) < stare):
                    von.add(i)
                    log.warning("hub: výsledok výpočtu %s (zadal %s, hotový %s) si nikto nevyzdvihol %.0f dní — zahadzujem",
                                i, j.get("submitter"), j.get("finished_at"), self.result_ttl_seconds / 86400.0)
                    self.log("job_result_expired", job=i, submitter=j.get("submitter"), agent=j.get("agent"),
                             status=j["status"], finished_at=j.get("finished_at"),
                             run_ids=list(j.get("run_ids") or []) or None,
                             ttl_days=round(self.result_ttl_seconds / 86400.0, 2))
        if not von:
            return False
        self.order = [i for i in self.order if i not in von]
        for job_id in [i for i in list(self.jobs) if i in von]:
            self.jobs.pop(job_id, None)
            self.result_path(job_id).unlink(missing_ok=True)
            self._forget(job_id)
        return True

    def _forget(self, job_id: str) -> None:
        self.forgotten.append(job_id)
        if len(self.forgotten) > KEEP_FORGOTTEN:
            del self.forgotten[:-KEEP_FORGOTTEN]

    # -- čítanie ------------------------------------------------------------ #

    def _job_public(self, job: dict[str, Any], with_payload: bool = False) -> dict[str, Any]:
        out = {k: v for k, v in job.items() if k != "payload"}
        s = (job.get("payload") or {}).get("settings") or {}
        out["summary"] = {k: s.get(k) for k in ("strategy", "pair", "timeframe", "timerange", "engine")}
        if with_payload:
            out["payload"] = job.get("payload")
        return out

    def job(self, job_id: str, with_payload: bool = False) -> dict[str, Any] | None:
        with self._lock:
            job = self.jobs.get(job_id)
            return self._job_public(job, with_payload) if job else None

    def list_jobs(self, live_only: bool = False, submitter: str | None = None) -> list[dict[str, Any]]:
        with self._lock:
            self._sweep()
            out = []
            for job_id in reversed(self.order):
                job = self.jobs[job_id]
                if live_only and job["status"] not in P.LIVE_STATES:
                    continue
                if submitter and job.get("submitter") != submitter:
                    continue
                out.append(self._job_public(job))
            return out

    def _plugins_public(self) -> dict[str, Any] | None:
        host = self.plugins
        if host is None:
            return None
        verzia = getattr(self.updater, "start_version", None) or self.version
        try:
            items = host.brief()
        except Exception as exc:  # noqa: BLE001 - stav nesmie zhodiť prehľad
            return {"version": verzia, "items": {}, "error": f"{type(exc).__name__}: {exc}"}
        return {"version": verzia, "items": items,
                "reloaded": getattr(self.updater, "reloaded", None) if self.updater is not None else None}

    def overview(self) -> dict[str, Any]:
        pluginy = self._plugins_public()   # mimo zámku — host číta config pluginov z disku
        with self._lock:
            self._sweep()
            self._prune_plans()
            zive = [j for j in self.jobs.values() if j["status"] in P.LIVE_STATES]
            return {
                "agents": [self._agent_public(a) for a in self.agents.values()],
                # stav sa nedá zapísať na disk (plný disk) - po reštarte by hub zabudol, čo odvtedy pridelil
                "persist_error": self.persist_error,
                # log udalostí sa nedá zapisovať / live DB v heartbeate padá (heartbeaty idú ďalej bez `live`)
                "events_error": self.events_error,
                "live_error": self.live_error,
                "online": sum(1 for a in self.agents.values() if a.get("online")),
                "queued": sum(1 for j in zive if j["status"] == "queued"),
                "running": sum(1 for j in zive if j["status"] in ("assigned", "running", "cancelling")),
                "jobs": [self._job_public(j) for j in zive],
                # rýchlosť za poslednú hodinu a kedy pri nej dobehne všetko živé
                "throughput": self._queue_eta(len(zive)),
                # plány zadávateľov: koľko ešte zostáva a kedy to pri rýchlosti dobehne
                "plans": [self._plan_public(p) for p in self.plans.values()],
                "heartbeat_seconds": self.heartbeat_seconds,
                # commit, na ktorom hub beží, a či čaká na reštart na novší (samoaktualizácia)
                "version": self.version or None,
                "update": self.updater.public() if self.updater is not None else None,
                # pluginy hubu: z ktorého commitu sú načítané (po reloade bez reštartu novší než `version`)
                "plugins": pluginy,
                # ručný drain pred reštartom hubu (`python -m tester.hub drain`)
                "drain": self.drain_public(),
                # inštancie live stratégií, ktoré online agenti hlásia v heartbeate
                "live_instances": sum(len((a.get("live") or {}).get("instances") or [])
                                      for a in self.agents.values() if a.get("online")),
            }
