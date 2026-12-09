"""Fronta a spúšťanie Freqtrade backtestu v podprocese.

Predvolene jeden beh naraz: Freqtrade s `--timeframe-detail 1m` vyťaží jedno jadro a na
notebooku testera by si dva behy len prekážali. Server s viac jadrami (agent v
`tester.hub`) si zapne `workers=N` — každý beh dostane vlastný adresár výsledkov
(`backtest_results/<run_id>/`), takže sa zipy nepomiešajú. Hyperopt je **exkluzívny**:
vyťaží všetky jadrá, preto sa nespustí, kým beží čokoľvek iné, a kým beží on, nezačne
nič ďalšie (`Job.exclusive`).

Parametre stratégie idú do Freqtradu cez dočasný JSON profil a premennú
`TRADEBOT_PROFILE` — presne tak, ako to robí stratégia pri ručnom spúšťaní. Nastavenia
behu (pár, obdobie, poplatok, peňaženka, 1m detail) idú cez CLI prepínače.

Cez `TRADEBOT_DRAW_OUT` si beh vypýta od stratégie aj kresby enginu (zóny, TP/SL boxy,
štítky…) — po dobehnutí idú do lokálnej cache grafov (`runs/.charts/`, nie do gitu) a detail
behu z nich kreslí graf páru. Keď cache nie je (beh z gitu od iného testera), graf sa
prepočíta z uloženého configu (`tester.webapp.replay`).

Bod mriežky, bunka matice, overenie víťaza hyperoptu a sused víťaza (`batches.KINDS`)
do histórie nejdú: uloží sa len riadok výsledku do `sweeps/` a kresby sa ani nežiadajú.
"""

from __future__ import annotations

import json
import os
import pickle
import queue
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

from tradebot.core.config import DEFAULT_STRATEGY
from tradebot.core.entry_sizing import with_test_risk
from tradebot.core.paths import REPO, BACKTEST_RESULTS as RESULTS_DIR, TMP_PROFILES
from tradebot.core.types import INSTRUMENTS
from tradebot.core.version import repo_version

from .. import engines
from .batches import batch_tag
from .command import build_command, effective_params, kill_tree, write_profile
from .hyperopt_job import HyperoptJobMixin
from .market import check_market_rules, instrument_for_pair
from .results import result_from_zip, run_multicharts, zero_trade_warning
from .store import RunStore, make_run_id

# Verejné mená z čias, keď bolo všetko v tomto module — importujú ich testy aj tester.*.
from .market import (  # noqa: F401
    BINANCE_FUTURES, BINANCE_SPOT, available_pairs, only_1m_on_disk, is_multicharts_pair,
)
from .command import tf_minutes  # noqa: F401
from .results import entry_signals, timerange_ms  # noqa: F401
from .repo_profiles import (  # noqa: F401
    default_params, list_profiles, profile_instruments, profile_titles, profile_info,
)


#: Koľko riadkov logu sa uloží k behu — celý log Freqtradu má stovky riadkov
#: o načítavaní dát, ktoré nikoho nezaujímajú.
LOG_KEEP_LINES = 400

#: Koľko dobehnutých behov si fronta drží v pamäti (stav pre CLI, agenta hubu a detail behu, kým sa
#: nepozrú do histórie). Staršie sa zahadzujú — bez toho `jobs` rástol až do reštartu webapp, každý Job
#: s tisíckami riadkov logu (audit N-WEB-14). Výsledok je aj tak na disku (`store.find`).
KEEP_FINISHED = 200


@dataclass
class Job:
    id: str
    params: dict[str, Any]
    settings: dict[str, Any]
    note: str = ""
    user: str = ""
    status: str = "queued"  # queued | running | done | failed
    created: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds"))
    started: str | None = None
    finished: str | None = None
    error: str | None = None
    log_lines: list[str] = field(default_factory=list)
    proc: subprocess.Popen | None = None
    #: ďalšie podprocesy behu (plateau / walk-forward body hyperoptu) - `cancel` a `shutdown` ich zabijú tiež
    extra_procs: list = field(default_factory=list)
    cancel_requested: bool = False
    #: Worker s behom skončil celkom — aj so zápisom do histórie (`_persist`). `status` sa prepne na `done`
    #: ešte pred zápisom, takže kto po ňom ide na disk (priame CLI, agent hubu), čaká na toto: CLI, ktoré
    #: skončilo hneď po `done`, zabilo démonové vlákno uprostred zápisu `trades.json` (ostal len `.tmp`,
    #: meranie skip-roll 30. 11. 2026). Zlyhaný zápis worker prepíše na `failed` ešte pred nastavením.
    settled: threading.Event = field(default_factory=threading.Event, repr=False, compare=False)

    @property
    def exclusive(self) -> bool:
        """Hyperopt vyťaží všetky jadrá — vedľa neho nemá bežať nič (`BacktestRunner.workers`)."""
        return bool((self.settings.get("hyperopt") or {}).get("knobs"))

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id, "status": self.status, "created": self.created, "started": self.started,
            "finished": self.finished, "error": self.error, "settings": self.settings,
            "note": self.note, "user": self.user, "log_tail": self.log_lines[-40:],
            "progress": getattr(self, "progress", None),
        }


#: Odvodené TF prerába naraz len jeden worker.
_DERIVED_LOCK = threading.Lock()


def _refresh_derived(log: list[str]) -> None:
    """Prerobí odvodené TF, ktorých 1m zdroj sa zmenil po štarte webapp (nový import, `data_archive
    merge`) — inak beh pobeží na starom 3m a novom 1m detaile (audit N-DATA-2). Bez zmeny sú to len `stat`."""
    from .. import timeframes

    with _DERIVED_LOCK:
        try:
            made = timeframes.ensure(verbose=False, only_stale=True)
        except Exception as exc:  # noqa: BLE001 - beh nech skúsi bežať; povie to log
            log.append(f"POZOR: odvodené timeframy sa nepodarilo obnoviť: {exc}")
            return
    if made:
        log.append("1m zdroj sa zmenil, prerobené odvodené TF: " + ", ".join(p.name for p in made))


@lru_cache(maxsize=1)
def _code_version() -> str:
    """Commit kódu, ktorý tento proces naozaj prehráva — zistený raz pri prvom behu, lebo po
    Pull bez reštartu má HEAD už iný commit, než aký je načítaný v pamäti."""
    return repo_version()


@lru_cache(maxsize=1)
def _framework_dirty() -> tuple[str, ...]:
    """Necommitnuté zmeny platformy a frameworku, s ktorými proces beží (docs/ZONY.md) — zistené raz ako
    `_code_version`. Beh ich nesie v `framework_dirty`; webapp ho označí ⚠, lebo sa nedá zopakovať z commitu."""
    try:
        from tester.zones import dirty_framework

        return tuple(dirty_framework())
    except Exception:  # noqa: BLE001 - bez gitu / zón beh pobeží, len bez značky
        return ()


class RunnerClosed(ValueError):
    """Webapp sa vypína alebo reštartuje — nové behy sa neprijímajú (API z `ValueError` spraví 422 s textom)."""


class PeriodRefused(ValueError):
    """Obdobie behu siaha na trezor B, rok A alebo C bez overiteľného zápisu v registri (SMERNICA V2 §1)."""


#: značky behu, ktoré sú **hľadanie** (mriežka, matica, plató, hyperopt a jeho overenie, analytika / checkup) —
#: smú len na L trhu; trezor ani rok A s nimi nikdy (ani s `--peek`)
SEARCH_TAGS = ("sweep", "matrix", "plateau", "hyperopt", "hyperopt_run", "checkup")


def period_guard(settings: dict[str, Any], *, params: dict[str, Any] | None = None, run_id: str | None = None,
                 trusted_hub: bool = False, stored_params: dict[str, Any] | None = None) -> None:
    """Jediné miesto zábrany obdobia pre **každý** beh webapp (`BacktestRunner.submit`, 41_C3 C3-17): hľadanie cez
    `hyperopt.search_problem` (obdobie aj okná hyperoptu len v L), ostatné behy cez `register.check_run_request`
    (trezor / rok A len s jednorazovým tokenom otvorenia viazaným na konfiguráciu, 8c / hypotéza / pozretie
    `peek_id` overené proti registru; token aj pozretie sa tu spotrebujú a beh trezoru / roka A sa zapíše ako
    `vault_run` / `year_a_run` pod `run_id`). `trusted_hub` = parameter volania z agenta hubu (C3-18), nie značka
    v `settings`. Endpointy môžu odmietnuť skôr (422), ale zabudnúť to nemôžu. `PeriodRefused` je `ValueError`.

    `params` = parametre, ako ich beh zadal (väzba na otvorenie trezoru / roka A a krok 10 sa porovnáva s nimi),
    `stored_params` = s ktorými pobeží a uloží sa (`run_params`: riziko testu §17) — ich odtlačok ide do udalosti behu."""
    from .. import hyperopt as ho, register as rg

    tr, pair = settings.get("timerange"), settings.get("pair")
    if not pair:
        return
    if any(settings.get(k) for k in SEARCH_TAGS):
        okna = list((settings.get("hyperopt") or {}).get("windows") or [])
        if (problem := ho.search_problem(tr, okna or None, pair)):
            raise PeriodRefused(problem)
        if okna and tr and (problem := ho.search_problem(tr, None, pair)):
            raise PeriodRefused(problem)
        return
    if trusted_hub:
        return
    try:
        info = settings.get("register_info") or {}
        home = info.get("other_market")
        rg.check_run_request(tr, pair, info, consume=True, run_id=run_id,
                             config=rg.config_of(settings.get("strategy"), pair, settings.get("timeframe"), params),
                             run_config=rg.config_of(settings.get("strategy"), pair, settings.get("timeframe"),
                                                     stored_params) if stored_params is not None else None,
                             home_config=rg.config_of(settings.get("strategy"), rg.norm_market(home),
                                                      settings.get("timeframe"), params) if home else None)
    except rg.RegisterError as exc:
        raise PeriodRefused(str(exc)) from exc


def run_params(params: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    """Parametre, s ktorými beh naozaj pobeží a zapíše sa (`params` už po `effective_params`): pri fill v2 riziko
    testu natvrdo (`TEST_RISK_DOLLAR`, §17 smernice), pri fill v1 bez zmeny. Jediné miesto pravidla pre webapp —
    `submit` aj hľadanie hotových behov (analytika) ho berú odtiaľto, aby sa uložený beh dal spoznať."""
    if str(settings.get("fill") or "v2") != "v1":
        return with_test_risk(params, params)
    return params


class BacktestRunner(HyperoptJobMixin):
    """Fronta jedného pracovného vlákna. `submit()` vráti Job, výsledok skončí v store."""

    def __init__(self, store: RunStore, python: str | None = None,
                 command_builder: Callable[[str, Path, dict[str, Any]], list[str]] = build_command,
                 workers: int = 1) -> None:
        self.store = store
        self.python = python or sys.executable
        self.build_command = command_builder
        #: Koľko behov naraz. 1 = správanie pre notebook testera; agent hubu si dá
        #: toľko, koľko má jadier na rozdanie (`tester.hub.agent`).
        self.workers = max(1, int(workers))
        self.jobs: dict[str, Job] = {}
        self.order: list[str] = []
        self._q: "queue.Queue[str]" = queue.Queue()
        self._lock = threading.Lock()
        #: Stráži exkluzivitu: hyperopt čaká, kým dobehne všetko ostatné, a ostatné
        #: čakajú, kým dobehne hyperopt. Worker s takým behom v ruke tu stojí.
        self._slot = threading.Condition(self._lock)
        self._threads: list[threading.Thread] = []
        #: Dôvod vypnutia (`shutdown`) — vlákno behu ho zapíše namiesto „zrušené používateľom".
        self._closing: str | None = None
        #: Nové behy sa neprijímajú (`close`): vypínanie alebo okno pred auto-reštartom (audit M-WEB-6).
        self._refuse: str | None = None
        #: Emulátor MultiCharts v podprocese (`mc_worker`), nie v procese webapp — inak by
        #: behy držali GIL a webapp by pri viacerých workeroch neodpovedala. False = tu
        #: (testy s podvrhnutým emulátorom).
        self.mc_isolated = True

    def start(self) -> None:
        zive = [t for t in self._threads if t.is_alive()]
        for i in range(len(zive), self.workers):
            t = threading.Thread(target=self._loop, name=f"ibs-backtest-worker-{i}", daemon=True)
            t.start()
            zive.append(t)
        self._threads = zive

    # -- vyťaženie (pre agenta hubu) ---------------------------------------- #

    def load(self) -> dict[str, Any]:
        """Čo práve beží: počet behov, či medzi nimi je exkluzívny, koľko čaká."""
        with self._lock:
            bezia = [self.jobs[i] for i in self.order if self.jobs[i].status == "running"]
            caka = sum(1 for i in self.order if self.jobs[i].status == "queued")
        return {"running": len(bezia), "exclusive": any(j.exclusive for j in bezia),
                "queued": caka, "workers": self.workers}

    def submit(self, params: dict[str, Any], settings: dict[str, Any], note: str = "", user: str = "", *,
               trusted_hub: bool = False) -> Job:
        """Zaradí beh. `trusted_hub=True` volá **len agent hubu** pre výpočet, ktorého obdobie overil hub pri zadaní
        (`hub/server._period_check`) — obyčajný beh sa vtedy neoveruje znova (klon agenta otvorenie mať nemusí),
        hľadanie áno. Žiadna značka v `settings` zábranu nevypne (41_C3 C3-18)."""
        # config sa validuje HNEĎ, aby tester dostal chybu do formulára a nie do logu behu,
        # a beh si zapíše celý efektívny config — nie len to, čo poslal formulár
        if self._refuse:
            raise RunnerClosed(f"{self._refuse} — beh zadaj o chvíľu znova")
        asked = effective_params(params, settings.get("strategy") or DEFAULT_STRATEGY)
        params = run_params(asked, settings)
        check_market_rules(settings["pair"], params)
        settings = {**settings, "instrument": instrument_for_pair(settings["pair"])}
        teraz = datetime.now(timezone.utc)
        with self._lock:
            # dvojklik alebo dvojitý replay v tej istej sekunde dá to isté id — druhý Job by prepísal
            # prvý v `self.jobs` a zbehol by len jeden (audit N-CORE-6)
            n = 0
            while ((run_id := make_run_id(params, settings, teraz, salt=n)) in self.jobs
                   or self.store.find(run_id) is not None):
                n += 1
            if self._refuse:   # `close` prišiel počas validácie — beh by po reštarte zanikol bez stopy
                raise RunnerClosed(f"{self._refuse} — beh zadaj o chvíľu znova")
            # zábrana obdobia až s id behu: beh trezoru / roka A sa pri prijatí zapíše do registra pod týmto id
            # väzba na otvorenie trezoru / roka A z parametrov, ako prišli (tak ju počíta otvorenie); do registra
            # ide odtlačok tých, s ktorými beh pobeží a uloží sa (riziko testu §17)
            period_guard(settings, params=asked, run_id=run_id, trusted_hub=trusted_hub, stored_params=params)
            job = Job(id=run_id, params=params, settings=settings, note=note, user=user)
            self.jobs[job.id] = job
            self.order.append(job.id)
        self._q.put(job.id)
        self.start()
        return job

    def cancel(self, job_id: str) -> bool:
        # Stav sa číta a mení pod tým istým zámkom, pod ktorým worker prepína `queued → running`
        # (`_loop_once`): inak sa beh zrušený práve vo chvíli štartu zapísal ako zrušený a aj tak zbehol
        # (audit M-WEB-9). Zápis do histórie a zabíjanie procesov sú už mimo zámku.
        with self._lock:
            job = self.jobs.get(job_id)
            if job is None:
                return False
            job.cancel_requested = True
            caka = job.status == "queued"
            if caka:
                job.status = "failed"
                job.error = "zrušené používateľom"
                job.finished = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if caka:
            try:
                self._persist(job, None)
            finally:
                job.settled.set()
            self._forget_old()
            return True
        if job.status == "running":
            # natívny beh (C# bod, hyperopt v procese) podproces nemá - dobehne a výsledok sa zahodí
            # (`cancel_requested`); API preto vráti úspech, nie 404 (audit N-WEB-3)
            self._kill_procs(job)
            return True
        return False

    @staticmethod
    def _kill_procs(job: Job) -> None:
        for p in [job.proc, *job.extra_procs]:
            if p is not None and p.poll() is None:
                kill_tree(p.pid)

    def close(self, reason: str) -> None:
        """Od teraz sa nové behy odmietajú (`RunnerClosed`); bežiace a čakajúce ostávajú. `reopen` to vráti."""
        with self._lock:
            self._refuse = reason

    def reopen(self) -> None:
        with self._lock:
            self._refuse = None

    def shutdown(self, reason: str = "webapp sa vypla počas behu") -> int:
        """Vypnutie webapp (Ctrl+C, reštart): bežiace behy zabiť aj s Freqtrade podprocesmi a zapísať ako
        `failed`, čakajúce tiež — inak by Freqtrade bežal ďalej ako sirota a beh by z histórie zmizol bez
        stopy (audit N-WEB-1). Vráti počet zapísaných behov."""
        self._closing = reason   # vlákno behu, ktoré po zabití podprocesu ešte zapíše, nech nepíše "zrušené používateľom"
        with self._lock:
            self._refuse = self._refuse or reason
            jobs = [self.jobs[i] for i in self.order if self.jobs[i].status in ("queued", "running")]
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for job in jobs:
            job.cancel_requested = True
            self._kill_procs(job)
            job.status = "failed"
            job.error = reason
            job.finished = now
            try:
                self._persist(job, None)
            except Exception:  # noqa: BLE001 - vypínanie nesmie spadnúť na jednom behu
                traceback.print_exc()
        return len(jobs)

    def snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self.jobs[i].public() for i in self.order if self.jobs[i].status in ("queued", "running")]

    def job(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)

    def _forget_old(self) -> None:
        """Nechá v pamäti len posledných `KEEP_FINISHED` dobehnutých behov; čakajúce a bežiace vždy."""
        with self._lock:
            hotove = [i for i in self.order if self.jobs[i].status not in ("queued", "running")]
            prec = set(hotove[:-KEEP_FINISHED]) if len(hotove) > KEEP_FINISHED else set()
            if not prec:
                return
            for i in prec:
                del self.jobs[i]
            self.order = [i for i in self.order if i not in prec]

    # -- vnútro ------------------------------------------------------------ #

    def _can_start(self, job: Job) -> bool:
        """Volať so zamknutým `_lock`: exkluzívny beh chce prázdny stroj, ostatné len
        stroj bez exkluzívneho behu."""
        bezia = [self.jobs[i] for i in self.order if self.jobs[i].status == "running"]
        if job.exclusive:
            return not bezia
        if any(j.exclusive for j in bezia):
            return False
        # `workers` sa dá znížiť za behu (nastavenie agenta hubu); vlákna navyše neumierajú, tak počet
        # behov naraz stráži táto podmienka, nie počet vlákien (audit N-WEB-15)
        if len(bezia) >= self.workers:
            return False
        # hyperopt zaradený skôr čaká na prázdny stroj — ostatní workeri ho nesmú predbiehať
        # ďalšími bodmi, inak pri 24 slotoch nezačne, kým fronta nevyschne (audit N-WEB-11)
        for i in self.order:
            if i == job.id:
                break
            skor = self.jobs[i]
            if skor.status == "queued" and skor.exclusive and not skor.cancel_requested:
                return False
        return True

    def _loop(self) -> None:
        while True:
            try:
                self._loop_once()
            except Exception:  # noqa: BLE001 - worker nesmie umrieť, inak fronta visí "queued" (N-WEB-2)
                traceback.print_exc()

    def _loop_once(self) -> None:
        job_id = self._q.get()
        job = self.jobs.get(job_id)
        if job is None or job.status != "queued":
            return
        with self._slot:
            while not self._can_start(job) and not job.cancel_requested:
                self._slot.wait(timeout=1.0)
            if job.status != "queued":  # zrušené počas čakania na slot (`cancel` nastavil `settled` sám)
                return
            job.status = "running"
        try:
            self._run(job)
        except Exception:  # noqa: BLE001 - chyba behu nesmie zabiť worker
            job.status = "failed"
            job.error = traceback.format_exc()[-2000:]
            job.finished = datetime.now(timezone.utc).isoformat(timespec="seconds")
            try:
                self._persist(job, None)
            except Exception:  # noqa: BLE001 - plný disk: beh ostane failed v pamäti, worker ide ďalej
                job.error += "\n(zápis do histórie zlyhal: " + traceback.format_exc(limit=1)[-300:] + ")"
        finally:
            job.settled.set()
            with self._slot:
                self._slot.notify_all()
            self._forget_old()

    def _run(self, job: Job) -> None:
        job.status = "running"
        job.started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        t0 = time.time()
        if job.cancel_requested:
            # zrušené medzi prepnutím na `running` a štartom podprocesu — `cancel` nemal čo zabiť (M-WEB-9)
            job.status = "failed"
            job.error = "zrušené používateľom"
            job.finished = job.started
            self._persist(job, None, 0.0)
            return
        _refresh_derived(job.log_lines)
        instrument = instrument_for_pair(job.settings["pair"])
        profile = write_profile(job.id, job.params, instrument, job.settings.get("strategy") or DEFAULT_STRATEGY)
        # Engine si volí tester; keď nepovie, rozhodne to, čo je na disku (tester.engines).
        # Hyperopt je iny druh behu: vysledkom nie su obchody, ale epochy - a po nich
        # overovacie behy na referencnych oknach. Ide tou istou frontou, lebo vytazi
        # vsetky jadra a beh vedla neho by mal cudzie casy.
        if (job.settings.get("hyperopt") or {}).get("knobs"):
            self._run_hyperopt(job, instrument, profile, t0)
            return
        engine = job.settings.get("engine") or engines.default_engine(
            INSTRUMENTS[instrument], job.settings.get("timeframe") or "3m")
        if engine == engines.MULTICHARTS:
            self._run_multicharts(job, instrument, profile, t0)
            return
        cmd = self.build_command(self.python, profile, job.settings)
        # Vlastný adresár výsledkov: pri viacerých workeroch by sa inak nedalo povedať,
        # ktorý zip v `backtest_results/` patrí ktorému behu.
        results_dir = RESULTS_DIR / job.id
        results_dir.mkdir(parents=True, exist_ok=True)
        if cmd and cmd[0] == self.python:
            cmd = cmd + ["--backtest-directory", str(results_dir)]
        job.log_lines.append("$ " + " ".join(cmd))

        chart_tmp = TMP_PROFILES / f"{job.id}.chart.json.gz"
        env = dict(os.environ, TRADEBOT_PROFILE=str(profile),
                   PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        env.pop("TRADEBOT_DRAW_OUT", None)
        # Bod mriežky kresby nepotrebuje — do histórie nejde a export stojí čas aj disk.
        if batch_tag(job.settings) is None:
            env["TRADEBOT_DRAW_OUT"] = str(chart_tmp)
        before = {p.name for p in results_dir.glob("*.zip")}

        job.proc = subprocess.Popen(
            cmd, cwd=str(REPO), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1,
        )
        assert job.proc.stdout is not None
        if job.cancel_requested:   # `cancel` prišiel, kým sa podproces spúšťal — vtedy ešte nebolo čo zabiť
            self._kill_procs(job)
        with job.proc.stdout:  # rúra sa zatvorí hneď — Job (a jeho Popen) ostáva v pamäti
            for line in job.proc.stdout:
                job.log_lines.append(line.rstrip("\n"))
                if len(job.log_lines) > 5000:
                    del job.log_lines[:1000]
        rc = job.proc.wait()
        job.finished = datetime.now(timezone.utc).isoformat(timespec="seconds")
        duration = round(time.time() - t0, 1)
        # Beh bez zipu (chyba, zrušenie, falošný príkaz v testoch) nech nenechá prázdny adresár.
        if not any(results_dir.iterdir()):
            results_dir.rmdir()

        if job.cancel_requested:
            job.status = "failed"
            job.error = "zrušené používateľom"
            self._persist(job, None, duration)
            chart_tmp.unlink(missing_ok=True)
            return
        if rc != 0:
            job.status = "failed"
            job.error = f"freqtrade skončil s kódom {rc}"
            self._persist(job, None, duration)
            chart_tmp.unlink(missing_ok=True)
            return

        new = sorted(
            (p for p in results_dir.glob("*.zip") if p.name not in before),
            key=lambda p: p.stat().st_mtime,
        )
        if not new:
            job.status = "failed"
            job.error = "freqtrade skončil, ale nevytvoril výsledkový zip"
            self._persist(job, None, duration)
            return

        summary, trades, series = result_from_zip(new[-1])
        summary["duration_s"] = duration
        summary["zip"] = new[-1].name
        warning = zero_trade_warning(summary, job.log_lines)
        if warning:
            summary["warning"] = warning
            job.log_lines.append("POZOR: " + warning)
        job.status = "done"
        self._persist(job, (summary, trades, series), duration, chart_path=chart_tmp)

    def _run_multicharts(self, job: Job, instrument: str, profile: Path, t0: float) -> None:
        """Beh na „burze" MultiCharts: emulátor MultiCharts v tomto procese, bez Freqtrade.

        Ten istý `MCRunner` ako študia v MultiCharts, 1m sviečky z `data/multicharts/`,
        výsledok v tvare Freqtrade behu — história webapp ich nerozlišuje.
        """
        chart_tmp = TMP_PROFILES / f"{job.id}.chart.json.gz"
        chart_out = chart_tmp if batch_tag(job.settings) is None else None
        from .. import native

        out = None
        if native.can_run(job.settings):
            # C# stratégia: spočíta ju pracovný proces C# - ~3x rýchlejšie, obchody aj súhrn sú tie isté
            # (test_native_modes.py). Kresby natívny emulátor nerobí: bod celku ich nepotrebuje, obyčajnému
            # behu ich dopočíta prepočet grafu (replay.py), keď ho niekto otvorí - ako behu z iného stroja.
            try:
                out = native.run_record(job.params, job.settings, profile, log=lambda s: job.log_lines.append(s))
                if out is not None and chart_out is not None:
                    job.log_lines.append("graf (kresby) sa dopočíta pri prvom otvorení behu")
            except Exception as exc:  # noqa: BLE001 - natívny beh nesmie zhodiť beh, Python emulátor ho dorobí
                job.log_lines.append(f"POZOR: natívny beh zlyhal ({exc}), počítam Python emulátorom")
                out = None
        if out is not None:
            pass
        elif self.mc_isolated:
            out = self._multicharts_subprocess(job, profile, chart_out)
        else:
            out = run_multicharts(
                job.params, job.settings, profile,
                log=lambda s: job.log_lines.append(s), should_stop=lambda: job.cancel_requested,
                chart_out=chart_out)
        duration = round(time.time() - t0, 1)
        job.finished = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if out is None or job.cancel_requested:
            job.status = "failed"
            job.error = "zrušené používateľom"
            self._persist(job, None, duration)
            chart_tmp.unlink(missing_ok=True)
            return
        summary, rows, series, _ = out
        summary["duration_s"] = duration
        job.status = "done"
        self._persist(job, (summary, rows, series), duration, chart_path=chart_tmp)

    def _multicharts_subprocess(self, job: Job, profile: Path, chart_out: Path | None):
        """`run_multicharts` v podprocese (`tester.webapp.mc_worker`): log zo stdout do logu
        behu, výsledok z pickle; `None`, keď sa beh zrušil (`cancel` proces zabije)."""
        TMP_PROFILES.mkdir(parents=True, exist_ok=True)
        task_path = TMP_PROFILES / f"{job.id}.mc.json"
        result_path = TMP_PROFILES / f"{job.id}.mc.pickle"
        task_path.write_text(json.dumps({
            "params": job.params, "settings": job.settings, "profile": str(profile),
            "result": str(result_path), "chart_out": str(chart_out) if chart_out else None,
        }, ensure_ascii=False, default=str), encoding="utf-8")
        cmd = [self.python, "-m", "tester.webapp.mc_worker", str(task_path)]
        try:
            job.proc = subprocess.Popen(
                cmd, cwd=str(REPO), env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1"),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", bufsize=1,
            )
            assert job.proc.stdout is not None
            with job.proc.stdout:  # rúra sa zatvorí hneď — Job (a jeho Popen) ostáva v pamäti
                for line in job.proc.stdout:
                    job.log_lines.append(line.rstrip("\n"))
                    if len(job.log_lines) > 5000:
                        del job.log_lines[:1000]
            rc = job.proc.wait()
            if job.cancel_requested:
                return None
            if rc != 0 or not result_path.exists():
                chvost = "\n".join(job.log_lines[-15:])
                raise RuntimeError(f"emulátor MultiCharts skončil s kódom {rc}\n{chvost}")
            with open(result_path, "rb") as fh:
                return pickle.load(fh)
        finally:
            task_path.unlink(missing_ok=True)
            result_path.unlink(missing_ok=True)

    def _persist(self, job: Job, result, duration: float | None = None,
                 chart_path: Path | None = None) -> None:
        closing = getattr(self, "_closing", None)   # `_persist` volajú aj náhradné runnery testov bez `__init__`
        if closing and job.status == "failed":
            job.error = closing
        record = {
            "id": job.id,
            "status": job.status,
            "created": job.created,
            "started": job.started,
            "finished": job.finished,
            "user": job.user,
            "note": job.note,
            "settings": job.settings,
            "params": job.params,
            "repo_version": _code_version() or None,
            "framework_dirty": list(_framework_dirty()[:20]) or None,
            "error": job.error,
            "result": None,
            "series": None,
        }
        trades = None
        if result is not None:
            summary, trades, series = result
            record["result"] = summary
            record["series"] = series
        elif duration is not None:
            record["result"] = {"duration_s": duration}
        tag = batch_tag(job.settings)
        if tag is not None:
            # Bod celku: len riadok výsledku do `sweeps/`, do histórie nič.
            if chart_path is not None:
                Path(chart_path).unlink(missing_ok=True)
            record.pop("series", None)
            extra = {}
            if tag[0] == "hyperopt_run" and trades:
                from .. import plateau as pl

                # Test okolia víťaza meria susedov intervalom víťaza z Monte Carla — a na to
                # treba obchody, ktoré bod neukladá. Interval sa preto spočíta teraz.
                lo, hi = pl.winner_ci(record, trades)
                if lo is not None:
                    extra["break_even_ci"] = {"lo": lo, "hi": hi, "trades": len(trades),
                                              "iterations": pl.MC_ITERATIONS, "seed": pl.MC_SEED}
            if job.status == "failed" and job.log_lines:
                # Log bodu sa neukladá; pri chybe aspoň jeho koniec, inak nie je z čoho zistiť prečo.
                extra["log_tail"] = [line[-300:] for line in job.log_lines[-15:]]
            self.store.batches.add_point(record, extra)
            return
        log = "\n".join(_trim_log(job.log_lines))
        self.store.save(record, trades, log, chart_path=chart_path)


def _trim_log(lines: list[str]) -> list[str]:
    """Nechá hlavičku, varovania a záver — načítavanie dát nikoho nezaujíma."""
    if len(lines) <= LOG_KEEP_LINES:
        return lines
    keep_head = lines[:5]
    interesting = [l for l in lines[5:] if any(k in l for k in ("WARNING", "ERROR", "IBS", "Traceback"))]
    tail = lines[-(LOG_KEEP_LINES - len(keep_head) - len(interesting)):] if LOG_KEEP_LINES > len(keep_head) + len(interesting) else lines[-100:]
    return keep_head + ["… (skrátené) …"] + interesting + ["…"] + tail
