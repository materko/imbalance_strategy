"""Hub: zoznam agentov, fronta výpočtov, odovzdané výsledky — a REST API nad tým.

    python -m tester.hub serve --host 0.0.0.0 --port 8790      # TRADEBOT_HUB_TOKEN=…

Stav (`HubState`) je jeden slovník agentov a jeden slovník výpočtov, po každej zmene
zapísaný do `tester/hub_data/state.json` — keď hub spadne s piatimi výpočtami vo fronte,
po štarte tam stále sú. Zipy výsledkov ležia vedľa (`results/<id>.zip`), kým si ich
zadávateľ nevyzdvihne a nepotvrdí (`ack`).

Životný cyklus výpočtu:

```
queued ──► assigned ──► running ──► done / failed
   │            │           │
   └────────────┴───────────┴──► cancelling ──► cancelled
```

- `queued`     čaká na voľného agenta (len keď zadávateľ súhlasil s frontou)
- `assigned`   hub ho pridelil agentovi, agent si ho vezme pri najbližšom heartbeate
- `running`    agent hlási postup a odhad zvyšku
- `cancelling` niekto (zadávateľ, alebo správca hubu) výpočet zrušil; hub to povie
               počítajúcemu agentovi v heartbeate a čaká, kým beh zabije
- hotový výpočet dostane zadávateľ v **svojom** heartbeate (`finished`) — hub vie, komu
  patrí, lebo výpočet nesie meno zadávateľa; po `ack` sa zip zmaže

Agent, ktorý sa prestane hlásiť (`agent_timeout`), je offline: čo mu bolo pridelené a
ešte nebežalo, ide späť do fronty; čo bežalo, sa raz skúsi znova (ak výpočet frontu
dovolil), inak zlyhá s chybou „agent sa odmlčal".

**Agent medzitým počíta ďalej** — hub potrebuje len na odovzdanie. Keď sa vráti, hub mu
výpočet vráti (`_readopt`, ak naň ešte nikto iný nesadol) a **neskorý výsledok prijme aj
vtedy, keď ho už odpísal**: hotový beh prepíše „agent sa odmlčal" a zadávateľ ho dostane
v svojom heartbeate. Keď to medzitým dopočítal niekto iný, platí prvý hotový a druhý sa
zahodí; agentovi, ktorý hlási už zbytočný výpočet, hub pošle `cancel`. To isté platí, keď
spadne hub: agenti dopočítajú, čo majú, a odovzdajú to po jeho návrate (stav je na disku).
Kto sa do `agent_timeout` od štartu hubu neohlási, je odmlčaný ako každý iný. Pred ručným
reštartom ho vyprázdni `POST /api/hub/drain` (`python -m tester.hub drain`).

Tokeny: hlavný token (`TRADEBOT_HUB_TOKEN`) je správcovský — smie všetko. Každý agent má
vlastný token (`tokens.json`, `python -m tester.hub token add <meno>`), ktorý ho zároveň
**identifikuje**: s ním sa hlási len pod svojím menom, zadáva výpočty len ako on a
výsledky číta len k svojim. Hub bez jediného tokenu (vývoj na localhoste) je otvorený.

Log udalostí (`events.jsonl`, riadok na udalosť): kto sa prihlásil a odhlásil, kto čo
zadal, komu to hub pridelil, kedy beh začal a ako skončil, kto čo zrušil. Číta sa cez
`GET /api/events` a `python -m tester.hub events`.

Live telemetria (`/api/live/*`, `tester/hub/live.py`, docs/LIVE.md): agenti na obchodných
PC posielajú udalosti bežiacich stratégií zo spoolu platforiem; hub ich ukladá do
`live.sqlite` vedľa stavu (`LiveStore`, idempotentne) a webapp si ich odtiaľ zrkadlí.
Opačným smerom nesie hub **požadovaný stav** live nasadení (účty, nasadenia — `DeployStore`
v tom istom súbore): mutácie len s hlavným tokenom, agent si svoj diel berie v heartbeate
(`live` v odpovedi) a hlási späť, čo aplikoval (`live` v tele).
"""

from __future__ import annotations

import json
import os
import re
import zlib
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from tradebot.core.env import getenv
from tradebot.core.paths import HUB_DIR, HUB_LIVE_DB, HUB_SMERNICA
from tradebot.live.deploy import DeployStore
from tradebot.live.store import LiveStore

from . import protocol as P
from .events import EVENTS_KEEP
from .live import add_deploy_routes, add_live_routes
from .state import (  # noqa: F401 — verejné mená z čias pred rozdelením
    DEFAULT_AGENT_TIMEOUT, KEEP_FINISHED, MAX_ATTEMPTS, HubState, JobGone, NameTaken, NoCapacity,
)
from .smernica import SmernicaBoard, TaskError
from .tokens import ADMIN  # noqa: F401


__all__ = ["HubState", "NoCapacity", "NameTaken", "create_hub_app", "DEFAULT_PORT"]

DEFAULT_PORT = 8790


# --------------------------------------------------------------------------- #
# FastAPI
# --------------------------------------------------------------------------- #


class RegisterRequest(BaseModel):
    name: str
    instance: str
    cores: int = 1
    slots: int = 1
    accept: bool = True
    send: bool = True
    version: str = ""
    #: `compute` / `live` (docs/HUB.md „Druhy agentov“) a `webapp` / `headless`; starý agent neposiela.
    role: str = ""
    kind: str = ""
    #: Druhy výpočtov, ktoré agent vie počítať (`protocol.KINDS` jeho kódu); starý agent neposiela.
    kinds: list[str] | None = None


class HeartbeatRequest(BaseModel):
    instance: str | None = None
    accept: bool | None = None
    send: bool | None = None
    role: str | None = None
    kind: str | None = None
    kinds: list[str] | None = None
    cores: int | None = None
    slots: int | None = None
    version: str | None = None
    needs_restart: bool | None = None
    #: Agent práve ťahá kód (`git pull` + dáta) — nič nové mu neposielaj.
    updating: bool | None = None
    load: dict[str, Any] = Field(default_factory=dict)
    jobs: list[dict[str, Any]] = Field(default_factory=list)
    #: Live nasadenia (docs/LIVE.md, fáza 2b): `instances`, `applied`, `drivers`, `secret_ack`, `exec_symbols`;
    #: starý agent to neposiela.
    live: dict[str, Any] | None = None
    #: Vybavený pokyn „aktualizuj sa" (`request` = čas pokynu, `ok`, `version`, `output`, `at`).
    pull_done: dict[str, Any] | None = None
    #: Pluginy agenta: `version` = commit, z ktorého sú načítané, `items` = meno → `{title, running, error}`;
    #: starý agent to neposiela (karta Hub, „Sú pluginy najnovšie?“).
    plugins: dict[str, Any] | None = None


class SmernicaSubmit(BaseModel):
    hypothesis: str
    header: str
    submitter: str
    note: str = ""


class SubmitRequest(BaseModel):
    kind: str
    payload: dict[str, Any]
    submitter: str
    cores: int | str | None = None
    queue: bool = False
    max_wait_seconds: float | None = None
    estimate_seconds: float | None = None
    note: str = ""
    version: str | None = None
    max_seconds: float | None = None
    #: Voliteľný plán zadávateľa (`plans.py`): `plan_total` = koľko výpočtov ide dať spolu,
    #: `plan_done` = koľko už má hotových (aj mimo hubu). Kto dáva pár behov, neposiela nič.
    plan_total: int | None = None
    plan_done: int | None = None
    #: Jednoznačné id zadania od klienta: opakovaný POST s tým istým id vráti už založený výpočet (M-HUB-5).
    request_id: str | None = None


#: Najviac toľko bajtov smie mať rozbalené telo POST-u (dávka spoolu 2000 udalostí má ~1 MB) — proti zip bombe.
GZIP_REQUEST_MAX = 64 * 1024 * 1024

#: Strop na zip výsledku od agenta v MB (`TRADEBOT_HUB_RESULT_MAX_MB`, 0 = bez stropu). Bežný beh má jednotky MB,
#: hyperopt s overeniami desiatky; telo sa drží v pamäti hubu, takže bez stropu ju jeden POST zaplní (N-HUB-15).
DEFAULT_RESULT_MAX_MB = 1024.0


def result_max_bytes() -> int:
    try:
        mb = float(getenv("HUB_RESULT_MAX_MB") or DEFAULT_RESULT_MAX_MB)
    except ValueError:
        mb = DEFAULT_RESULT_MAX_MB
    return int(max(0.0, mb) * 1024 * 1024)


class GzipRequests:
    """ASGI middleware: telo s `Content-Encoding: gzip` rozbalí a aplikácii ho podá ako obyčajné (bez tej hlavičky,
    so správnym `Content-Length`). Agent tak posiela dávky spoolu ~14× menšie; ostatné požiadavky idú bez zmeny."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http" or not any(
                k == b"content-encoding" and v.strip().lower() == b"gzip" for k, v in scope.get("headers") or []):
            await self.app(scope, receive, send)
            return
        kusy = []
        while True:
            msg = await receive()
            if msg["type"] != "http.request":
                return   # klient odišiel
            kusy.append(msg.get("body", b""))
            if not msg.get("more_body"):
                break
        try:
            d = zlib.decompressobj(16 + zlib.MAX_WBITS)
            telo = d.decompress(b"".join(kusy), GZIP_REQUEST_MAX)
            chyba = "rozbalené telo je väčšie než povolené" if d.unconsumed_tail else ""
        except zlib.error as exc:
            telo, chyba = b"", f"zlý gzip: {exc}"
        if chyba:
            data = json.dumps({"detail": chyba}).encode()
            await send({"type": "http.response.start", "status": 413 if "väčšie" in chyba else 400,
                        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(data)).encode())]})
            await send({"type": "http.response.body", "body": data})
            return
        hlavicky = [(k, v) for k, v in scope["headers"] if k not in (b"content-encoding", b"content-length")]
        hlavicky.append((b"content-length", str(len(telo)).encode()))
        podane = False

        async def receive_rozbalene() -> dict:
            nonlocal podane
            if not podane:
                podane = True
                return {"type": "http.request", "body": telo, "more_body": False}
            return await receive()

        await self.app({**scope, "headers": hlavicky}, receive_rozbalene, send)


def _period_check(kind: str, payload: dict[str, Any], submitter: str, root) -> None:
    """Hub obdobie výpočtu overí **sám** (41_C3 C3-6) — nespolieha sa na klienta (`cli run --remote`, webapp):
    backtest na trezor B, rok A alebo C len s `register_info` (otvorenie trezoru / hlavička hypotézy v registri
    tohto klonu = commit a pull) alebo so zapísaným pozretím `peek_id`, ktoré si hub zaznamená do `peeks.jsonl`;
    hyperopt (hľadanie) len na L trhu.

    `peek_id` hub **neoveruje** (pozretie je vo `vaults.json` klonu zadávateľa, na hub príde až cez `cli push` a pull)
    a `peeks.jsonl` sa **do k trezoru nezapočítava** — je to len záznam, kto a kedy cez hub pozeral. Spálenie (k + 1)
    ráta `vaults.json` zadávateľa, ktorý nesie Push (docs/HUB.md, 41_C3 kolo 3)."""
    from tester import hyperopt as ho, register as rg

    s = (payload or {}).get("settings") or {}
    tr, pair = s.get("timerange"), s.get("pair")
    if kind == P.KIND_ROBUST:
        _robust_check(s)
        return
    if kind == P.KIND_SMERNICA:
        # príkazy automatu smernice zadáva len hub sám (`tester.smernica.driver`); agent zadá hypotézu, nie príkaz
        raise HTTPException(403, "výpočet smernica zadáva len automat v hube (POST /api/smernica)")
    if not pair:
        return
    if kind == P.KIND_HYPEROPT:
        okna = list((s.get("hyperopt") or {}).get("windows") or []) or ([tr] if tr else [])
        if (problem := ho.search_problem(None, okna, pair)):
            raise HTTPException(422, problem)
        z = s.get("hyperopt") or {}
        if z.get("hypothesis"):
            # 83_B: hyperopt hypotézy len na oknách L trhu §1 po rokoch, bez seedov a WF; register zapisuje zadávateľ
            trh = rg.market_of(pair)
            if trh is None or sorted(z.get("windows") or []) != sorted(rg.l_windows(trh)):
                raise HTTPException(422, f"hyperopt hypotézy {z['hypothesis']} len na oknách L trhu po rokoch (--windows ref)")
            if z.get("mode") == "walkforward" or int(z.get("epochs") or 0) > rg.BUDGET:
                raise HTTPException(422, f"hyperopt hypotézy {z['hypothesis']}: walk-forward ani nad {rg.BUDGET} epoch nie")
        return
    if not tr:
        return
    info = s.get("register_info") or {}
    if info.get("vault") or info.get("year_a"):
        # trezor a rok A len lokálne: jednorazový token otvorenia je v registri klonu zadávateľa a spotrebuje ho
        # prijatie behu tam (`BacktestRunner.submit`); hub by token nevedel spotrebovať (41_C3 C3-19)
        raise HTTPException(422, "trezor a rok A sa cez hub nepúšťajú — len lokálne `cli run --hypothesis … --vault/--year-a`")
    try:
        params = (payload or {}).get("params")
        home = info.get("other_market")
        # 49_A F5: aj beh cez hub nesie konfiguráciu, aby publikovaná hypotéza odmietla inú konfiguráciu pred behom
        peek = rg.check_run_request(tr, pair, info, local_peeks=False,
                                    config=rg.config_of(s.get("strategy"), pair, s.get("timeframe"), params),
                                    home_config=rg.config_of(s.get("strategy"), rg.norm_market(home), s.get("timeframe"),
                                                             params) if home else None)
    except rg.RegisterError as exc:
        raise HTTPException(422, str(exc))
    if peek:
        from datetime import datetime, timezone
        from pathlib import Path

        p = Path(root) / "peeks.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps({**peek, "submitter": submitter, "strategy": s.get("strategy"),
                                "time": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                               ensure_ascii=False) + "\n")


def _robust_check(s: dict[str, Any]) -> None:
    """Meranie odolnosti cez hub (`tester.hub.robustjob`) len na oknách L trhu §1: trezor B, rok A ani C nikdy.
    Hub to overí sám z okien zadania; `register_info`, pozretie ani otvorenie trezoru meranie nenesie."""
    from tester import register as rg

    pair = s.get("pair")
    market = rg.market_of(pair)
    okna = [str(w) for w in (s.get("windows") or [])]
    if market is None or not okna:
        raise HTTPException(422, f"odolnosť cez hub len na oknách L trhu §1 (pár {pair!r}, okná {okna})")
    if any(s.get(k) for k in ("register_info", "peek_id", "peek", "vault", "year_a")):
        raise HTTPException(422, "odolnosť cez hub nenesie trezor, rok A ani pozretie — len okná L")
    try:
        rg.check_windows(okna, market, "odolnosť cez hub")
        if s.get("timerange"):
            rg.check_windows([str(s["timerange"])], market, "odolnosť cez hub")
    except rg.RegisterError as exc:
        raise HTTPException(422, str(exc))
    except ValueError:
        raise HTTPException(422, f"okná {okna} musia byť YYYYMMDD-YYYYMMDD")


def create_hub_app(state: HubState | None = None, live_store: LiveStore | None = None,
                   deploy_store: DeployStore | None = None) -> FastAPI:
    """`live_store` a `deploy_store` sa dajú podstrčiť (testy); inak je `live.sqlite` vedľa
    stavu hubu (`HUB_LIVE_DB`, alebo v koreni stavu, keď hub nebeží v `tester/hub_data`) a
    požadovaný stav nasadení je v tom istom súbore (`DeployStore`, vlastné tabuľky)."""
    state = state or HubState()
    if live_store is None:
        live_store = LiveStore(HUB_LIVE_DB if state.root == HUB_DIR else state.root / HUB_LIVE_DB.name)
    if deploy_store is None:
        deploy_store = DeployStore(live_store.path, clock=state.clock, version=lambda: state.version)
    state.deploy = deploy_store
    app = FastAPI(title="TradeBot hub", version="0.2")
    # Odpovede s JSON-om udalostí (zrkadlo webapp ťahá po 5000 = ~1,3 MB) sa gzipujú ~10×, keď o to klient
    # požiada (`Accept-Encoding: gzip`, HubHttp to robí) — inak by päť webapp počas backlogu po reštarte
    # platforiem zahltilo upload a CPU hubu a agentove POSTy by čakali. Starí klienti dostanú to isté ako doteraz.
    app.add_middleware(GZipMiddleware, minimum_size=4096, compresslevel=5)
    # a naopak: dávky spoolu od agenta prídu zbalené (`Content-Encoding: gzip`), linka zo stroja je pomalá
    app.add_middleware(GzipRequests)
    app.router.on_shutdown.append(state.flush)   # odložený zápis z heartbeatov (N-HUB-7)
    app.state.hub = state

    def auth(request: Request) -> str:
        """Identita volajúceho podľa tokenu: `ADMIN`, alebo meno agenta."""
        hlavicka = request.headers.get("authorization") or ""
        token = hlavicka[7:] if hlavicka.lower().startswith("bearer ") else request.headers.get("x-hub-token", "")
        who = state.identity(token or None)
        if who is None:
            raise HTTPException(401, "neplatný token hubu (TRADEBOT_HUB_TOKEN, alebo token agenta)")
        return who

    def own(who: str, name: str) -> None:
        """Agent s vlastným tokenom koná len pod svojím menom; správca pod hocijakým."""
        if who != ADMIN and who != name:
            raise HTTPException(403, f"token patrí agentovi {who!r}, nie {name!r}")

    def admin(who: str) -> None:
        if who != ADMIN:
            raise HTTPException(403, "len správca hubu (hlavný token)")

    def _job_or_404(job_id: str, with_payload: bool = False) -> dict[str, Any]:
        j = state.job(job_id, with_payload=with_payload)
        if j is None:
            raise HTTPException(404, "výpočet neexistuje")
        return j

    def party(who: str, j: dict[str, Any]) -> None:
        """Zadávateľ alebo počítajúci agent (alebo správca)."""
        if who != ADMIN and who not in (j.get("submitter"), j.get("agent")):
            raise HTTPException(403, f"výpočet {j['id']} nepatrí agentovi {who!r}")

    @app.get("/api/health")
    def health():
        # `persist_error` / `events_error` / `live_error`: hub odpovedá, ale beží z pamäti alebo bez live DB —
        # monitoring to vidí aj bez tokenu (audit N-HUB-3, N-HUB-12); `ok` ostáva „proces žije"
        return {"ok": True, "hub": True, **state.health()}

    @app.get("/api/status")
    def status(who: str = Depends(auth)):
        return state.overview()

    @app.post("/api/hub/drain")
    def drain(stop: bool = False, by: str = "", who: str = Depends(auth)):
        """Pred ručným reštartom hubu: nové výpočty len do fronty, bežiace dobehnú (`stop` =
        hub potom skončí sám) — správca hubu."""
        admin(who)
        return state.start_drain(by=by, stop=stop)

    @app.delete("/api/hub/drain")
    def undrain(by: str = "", who: str = Depends(auth)):
        admin(who)
        return {"drain": state.stop_drain(by=by)}

    @app.post("/api/agents/register")
    def register(req: RegisterRequest, who: str = Depends(auth)):
        own(who, req.name)
        try:
            return state.register(req.name, instance=req.instance, cores=req.cores, slots=req.slots,
                                  accept=req.accept, send=req.send, version=req.version,
                                  role=req.role, kind=req.kind, kinds=req.kinds)
        except NameTaken as exc:
            raise HTTPException(409, str(exc))
        except ValueError as exc:
            raise HTTPException(422, str(exc))

    @app.get("/api/agents")
    def agents(who: str = Depends(auth)):
        return state.overview()["agents"]

    @app.post("/api/agents/{name}/accept")
    def accept(name: str, value: bool = True, who: str = Depends(auth)):
        admin(who)
        try:
            return state.request_accept(name, value)
        except KeyError:
            raise HTTPException(404, f"agent {name!r} nie je zaregistrovaný")
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    @app.post("/api/agents/{name}/update")
    def update_agent(name: str, who: str = Depends(auth)):
        admin(who)
        try:
            return state.request_update(name)
        except KeyError:
            raise HTTPException(404, f"agent {name!r} nie je zaregistrovaný")
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    @app.delete("/api/agents/{name}")
    def forget_agent(name: str, force: bool = False, token: bool = False, who: str = Depends(auth)):
        """Vyhodiť agenta zo zoznamu (premenovaný stroj, zrušený agent) — správca hubu."""
        admin(who)
        try:
            return state.forget(name, force=force, with_token=token, by="hub")
        except KeyError:
            raise HTTPException(404, f"agent {name!r} nie je zaregistrovaný")
        except ValueError as exc:
            raise HTTPException(409, str(exc))

    @app.post("/api/agents/{name}/bye")
    def bye(name: str, who: str = Depends(auth)):
        own(who, name)
        try:
            return state.bye(name)
        except KeyError:
            raise HTTPException(404, f"agent {name!r} nie je zaregistrovaný")

    @app.post("/api/agents/{name}/heartbeat")
    def heartbeat(name: str, req: HeartbeatRequest, who: str = Depends(auth)):
        own(who, name)
        try:
            return state.heartbeat(name, req.model_dump())
        except NameTaken as exc:
            raise HTTPException(409, str(exc))
        except KeyError:
            raise HTTPException(404, f"agent {name!r} nie je zaregistrovaný — najprv /api/agents/register")

    @app.get("/api/capacity")
    def capacity(cores: str = Query("1"), who: str = Depends(auth)):
        demand: int | str = P.ALL if cores == P.ALL else max(1, int(cores))
        return state.capacity(demand)

    @app.post("/api/jobs")
    def submit(req: SubmitRequest, who: str = Depends(auth)):
        own(who, req.submitter)
        _period_check(req.kind, req.payload, req.submitter, state.root)
        try:
            return state.submit(kind=req.kind, payload=req.payload, submitter=req.submitter,
                                cores=req.cores, queue=req.queue, max_wait_seconds=req.max_wait_seconds,
                                estimate_seconds=req.estimate_seconds, note=req.note,
                                version=req.version, max_seconds=req.max_seconds,
                                plan_total=req.plan_total, plan_done=req.plan_done,
                                request_id=req.request_id)
        except NoCapacity as exc:
            raise HTTPException(409, exc.detail())
        except ValueError as exc:
            raise HTTPException(422, str(exc))

    @app.get("/api/plans")
    def plans(who: str = Depends(auth)):
        return state.list_plans()

    @app.get("/api/jobs")
    def jobs(live: bool = False, submitter: str | None = None, who: str = Depends(auth)):
        return state.list_jobs(live_only=live, submitter=submitter)

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str, payload: bool = False, who: str = Depends(auth)):
        j = _job_or_404(job_id, with_payload=payload)
        if payload:
            party(who, j)  # parametre behu vidí len ten, koho sa týkajú
        return j

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel(job_id: str, by: str = "", who: str = Depends(auth)):
        j = _job_or_404(job_id)
        party(who, j)
        return state.cancel(job_id, by=(by or who) if who != ADMIN else (by or "hub"))

    @app.post("/api/jobs/{job_id}/result")
    async def result(job_id: str, request: Request, status: str = "done", error: str | None = None,
                     run_ids: str = "", agent: str | None = None, version: str | None = None,
                     who: str = Depends(auth)):
        if who != ADMIN:
            if agent and agent != who:
                raise HTTPException(403, f"token patrí agentovi {who!r}, nie {agent!r}")
            agent = who
        # Telo sa číta po kusoch so stropom (`result_max_bytes`): kompromitovaný alebo pokazený agent nesmie hubu
        # zaplniť pamäť jedným POST-om (audit N-HUB-15). Zápis zipu a zmena stavu idú do vlákna, nech neblokujú
        # event loop a s ním heartbeaty ostatných (audit N-HUB-8).
        limit = result_max_bytes()
        try:
            dlzka = int(request.headers.get("content-length") or 0)
        except ValueError:
            dlzka = 0
        kusy: list[bytes] = []
        spolu = 0
        if not (limit and dlzka > limit):
            async for kus in request.stream():
                spolu += len(kus)
                if limit and spolu > limit:
                    break
                kusy.append(kus)
        if limit and max(dlzka, spolu) > limit:
            state.log("job_result_too_big", job=job_id, agent=agent, bytes=max(dlzka, spolu), limit=limit)
            raise HTTPException(413, f"výsledok je väčší než {limit // (1024 * 1024)} MB (TRADEBOT_HUB_RESULT_MAX_MB)")
        data = b"".join(kusy)
        try:
            return await run_in_threadpool(
                state.result, job_id, data, status=status, error=error,
                run_ids=[r for r in run_ids.split(",") if r], agent=agent, version=version or None)
        except JobGone:
            raise HTTPException(410, "výpočet je už vybavený (výsledok má zadávateľ) — tento netreba")
        except KeyError:
            raise HTTPException(404, "výpočet neexistuje")
        except PermissionError as exc:
            raise HTTPException(403, str(exc))
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        except OSError as exc:   # zip sa nedal zapísať (plný disk) — výpočet ostal nezmenený, agent to skúsi znova
            raise HTTPException(507, f"výsledok sa nedal uložiť: {type(exc).__name__}: {exc}")

    @app.get("/api/jobs/{job_id}/result")
    def result_download(job_id: str, who: str = Depends(auth)):
        j = _job_or_404(job_id)
        if who != ADMIN and who != j.get("submitter"):
            raise HTTPException(403, f"výsledok patrí zadávateľovi {j.get('submitter')!r}")
        p = state.result_path(job_id)
        if not p.exists():
            raise HTTPException(410, "výsledok už nie je na hube (vyzdvihnutý, alebo beh nemal výsledok)")
        return FileResponse(p, media_type="application/zip", filename=p.name)

    @app.post("/api/jobs/{job_id}/ack")
    def ack(job_id: str, who: str = Depends(auth)):
        j = _job_or_404(job_id)
        if who != ADMIN and who != j.get("submitter"):
            raise HTTPException(403, f"výsledok patrí zadávateľovi {j.get('submitter')!r}")
        return state.ack(job_id)

    @app.delete("/api/jobs/{job_id}")
    def delete(job_id: str, who: str = Depends(auth)):
        j = _job_or_404(job_id)
        if who != ADMIN and who != j.get("submitter"):
            raise HTTPException(403, f"výpočet patrí zadávateľovi {j.get('submitter')!r}")
        if not state.delete(job_id):
            raise HTTPException(409, "výpočet ešte žije")
        return {"ok": True}

    # -- tokeny a log udalostí ------------------------------------------------ #

    @app.get("/api/tokens")
    def tokens(who: str = Depends(auth)):
        admin(who)
        return state.token_names()

    @app.post("/api/tokens/{name}")
    def token_add(name: str, who: str = Depends(auth)):
        admin(who)
        try:
            return {"name": name, "token": state.add_token(name)}
        except ValueError as exc:
            raise HTTPException(422, str(exc))

    @app.delete("/api/tokens/{name}")
    def token_remove(name: str, who: str = Depends(auth)):
        admin(who)
        if not state.remove_token(name):
            raise HTTPException(404, f"agent {name!r} token nemá")
        return {"ok": True}

    @app.get("/api/events")
    def events(limit: int = Query(100, ge=1, le=EVENTS_KEEP), job: str | None = None,
               agent: str | None = None, event: str | None = None, who: str = Depends(auth)):
        return state.events(limit=limit, job=job, agent=agent, event=event)

    # -- automat smernice (§13 bod 6, tester.hub.smernica) ------------------- #

    def _notify(text: str) -> None:
        # Správy automatu smernice do Telegramu sú predvolene vypnuté (používateľ 7. 12. 2026); stav úloh ukáže
        # karta Hub a `python -m tester.smernica tasks`. Zapnúť: TRADEBOT_HUB_SMERNICA_TELEGRAM=1.
        if os.environ.get("TRADEBOT_HUB_SMERNICA_TELEGRAM", "0").strip().lower() not in ("1", "true", "yes", "on"):
            return
        host = getattr(state, "plugins", None)
        notifier = getattr(host, "notifier", None)
        if notifier is not None and notifier.enabled:
            notifier.send(text)

    board = SmernicaBoard(state.root / "smernica.json", clock=state.clock, log=state.log, notify=_notify)
    app.state.smernica = board

    def _board(fn, *a, **kw):
        try:
            return fn(*a, **kw)
        except TaskError as exc:
            raise HTTPException(exc.status, str(exc))

    @app.post("/api/smernica")
    def smernica_submit(req: SmernicaSubmit, who: str = Depends(auth)):
        own(who, req.submitter)
        return _board(board.submit, hypothesis=req.hypothesis, header=req.header, submitter=req.submitter,
                      note=req.note)

    @app.get("/api/smernica")
    def smernica_list(who: str = Depends(auth)):
        return board.list()

    @app.get("/api/smernica/{task_id}")
    def smernica_get(task_id: str, header: bool = False, who: str = Depends(auth)):
        return _board(board.get, task_id, header=header)

    @app.get("/api/smernica/bundles/{sha}")
    def smernica_bundle(sha: str, who: str = Depends(auth)):
        """Zadanie príkazu automatu smernice (register, vstupy, behy) pre agenta, ktorý výpočet dostal."""
        if not re.fullmatch(r"[0-9a-f]{64}", sha):
            raise HTTPException(422, "zlý odtlačok zadania")
        path = state.root / HUB_SMERNICA.name / "bundles" / f"{sha}.zip"
        if not path.is_file():
            raise HTTPException(404, "zadanie nie je")
        return FileResponse(path, media_type="application/zip")

    @app.post("/api/smernica/{task_id}/cancel")
    def smernica_cancel(task_id: str, by: str = "", who: str = Depends(auth)):
        # agent ruší len pod svojím menom; `by` je meno človeka do záznamu, len pre správcu
        return _board(board.cancel, task_id, by=(by or who) if who == ADMIN else who, admin=who == ADMIN)

    @app.get("/api/plugins")
    def plugins(who: str = Depends(auth)):
        """Pluginy bežiaceho hubu a ich stav (docs/HUB.md, „Pluginy“)."""
        host = state.plugins
        return host.status() if host is not None else []

    @app.get("/api/plugins/views")
    def plugin_views(who: str = Depends(auth)):
        """Pohľady pluginov pre Telegram agenta (`[{plugin, view, label}]`)."""
        host = state.plugins
        return host.views() if host is not None else []

    @app.get("/api/plugins/{name}/views/{view}")
    def plugin_view(name: str, view: str, who: str = Depends(auth)):
        host = state.plugins
        if host is None:
            raise HTTPException(404, "hub nemá pluginy")
        try:
            return {"text": host.view(name, view)}
        except KeyError:
            raise HTTPException(404, f"pohľad {name}/{view} nepoznám") from None

    @app.get("/api/plugins/{name}/files")
    def plugin_files(name: str, who: str = Depends(auth)):
        """Súbory, ktoré plugin ponúka (napr. `livedata`: živé dáta, ktoré ešte nie sú v gite)."""
        host = state.plugins
        if host is None:
            raise HTTPException(404, "hub nemá pluginy")
        try:
            return {"files": host.files(name)}
        except KeyError:
            raise HTTPException(404, f"plugin {name} súbory neponúka") from None

    @app.get("/api/plugins/{name}/files/{rel:path}")
    def plugin_file(name: str, rel: str, who: str = Depends(auth)):
        host = state.plugins
        if host is None:
            raise HTTPException(404, "hub nemá pluginy")
        try:
            path = host.file_path(name, rel)
        except KeyError:
            raise HTTPException(404, f"{name}: súbor {rel} hub neponúka") from None
        return FileResponse(path, media_type="application/octet-stream")

    # -- live telemetria (docs/LIVE.md) --------------------------------------- #

    add_live_routes(app, state, live_store, auth, own)
    add_deploy_routes(app, state, deploy_store, live_store, auth, admin)

    return app
