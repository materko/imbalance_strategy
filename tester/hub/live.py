"""Live telemetria na hube: `/api/live/*` nad `tradebot.live.store.LiveStore` (docs/LIVE.md).

Agent na obchodnom PC posiela dávky zo spoolu (`POST /api/live/events`, idempotentne —
opakovaná dávka nič nezdvojí), webapp si udalosti zrkadlí (`GET /api/live/export?after=`)
a na jednotlivé inštancie sa dá pozrieť aj priamo (`instances`, `events`, `snapshot`).
Hub nepozná stratégiu ani platformu menom — inštancia je len kľúč a `hello` riadok.

Fáza 2b (`add_deploy_routes`): účty a nasadenia ako **požadovaný stav** (`DeployStore`);
mutácie len s hlavným tokenom (`?by=` nesie meno človeka do auditu), čítanie s hocijakým.
Agent si svoj diel berie v heartbeate — sem chodí len webapp.

Fáza 2c: nasadenie nesie `version` (commit zadávateľa; bez neho commit hubu) a v odpovedi `code_state`
= porovnanie s kódom, ktorý agent hlási ako nainštalovaný na tej platforme (`live.installed` v heartbeate).
`POST /api/live/agents/{name}/update {version?, force?}` (správca) uloží agentovi `code_target`, ktorý mu
hub posiela v heartbeate, kým ho nepotvrdí; `DELETE` ho stiahne.
"""

from __future__ import annotations

import json
import time
from typing import Any, Callable

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from pydantic import BaseModel, Field

from tradebot.live.deploy import DEFAULT_MODE, Conflict, DeployError, DeployStore, NotFound
from tradebot.live.store import LiveStore, liveness

__all__ = ["add_live_routes", "add_deploy_routes", "LiveBatch", "LiveEventsRequest"]


#: Ako často ide do logu udalostí hubu, že inštancia posiela udalosti, ktoré schéma hubu nepozná.
REJECT_LOG_SECONDS = 600.0


class LiveBatch(BaseModel):
    instance: str
    session: str
    events: list[dict[str, Any]] = Field(default_factory=list)


class LiveEventsRequest(BaseModel):
    agent: str
    batches: list[LiveBatch] = Field(default_factory=list)


def add_live_routes(app: FastAPI, state: Any, store: LiveStore, auth: Callable[..., str],
                    own: Callable[[str, str], None]) -> None:
    """Pripojí `/api/live/*`. `auth` a `own` sú tie isté závislosti ako pre ostatné cesty hubu:
    agent s vlastným tokenom posiela len pod svojím menom, správca pod hocijakým."""
    app.state.live = store
    rejected_logged: dict[tuple[str, str], float] = {}

    @app.post("/api/live/events")
    def live_events(req: LiveEventsRequest, who: str = Depends(auth)):
        own(who, req.agent)
        if not req.agent.strip():
            raise HTTPException(422, "agent nesmie byť prázdny")
        accepted = rejected = 0
        for b in req.batches:
            if not b.instance or not b.session:
                raise HTTPException(422, "dávka potrebuje instance aj session")
            nova = store.instance(b.instance) is None
            n, zle, dovod = store.ingest_counts(req.agent, b.instance, b.session, b.events)
            accepted += n
            rejected += zle
            if zle and hasattr(state, "log"):
                # udalosti, ktoré hub nepozná (starší hub než platforma): do logu raz za čas na inštanciu a dôvod,
                # nie pri každej dávke (audit M-HUB-4)
                kluc = (b.instance, dovod)
                teraz = time.monotonic()
                if teraz - rejected_logged.get(kluc, -1e9) >= REJECT_LOG_SECONDS:
                    rejected_logged[kluc] = teraz
                    state.log("live_events_rejected", agent=req.agent, instance=b.instance, count=zle, reason=dovod)
            if nova and n and hasattr(state, "log"):
                # prvýkrát videná inštancia — do logu udalostí hubu, nech je to v `events`
                state.log("live_instance", agent=req.agent, instance=b.instance, session=b.session)
        # `rejected` len keď je čo hlásiť — odpoveď bez odmietnutých ostáva v doterajšom tvare
        return {"accepted": accepted, "rejected": rejected} if rejected else {"accepted": accepted}

    @app.get("/api/live/instances")
    def live_instances(who: str = Depends(auth)):
        return store.instances()

    @app.get("/api/live/instances/{instance}")
    def live_instance(instance: str, who: str = Depends(auth)):
        inst = store.instance(instance)
        if inst is None:
            raise HTTPException(404, "inštancia neexistuje")
        return inst

    @app.get("/api/live/instances/{instance}/sessions")
    def live_instance_sessions(instance: str, who: str = Depends(auth)):
        """Behy (sessions) inštancie, najnovší prvý — každý štart stratégie je jeden."""
        if store.instance(instance) is None:
            raise HTTPException(404, "inštancia neexistuje")
        return store.sessions(instance)

    @app.get("/api/live/instances/{instance}/events")
    def live_instance_events(instance: str, after: int = Query(0, ge=0), kinds: str | None = None,
                             limit: int = Query(1000, ge=1, le=20000), session: str | None = None,
                             who: str = Depends(auth)):
        druhy = [k for k in (kinds or "").split(",") if k] or None
        return store.events(instance, after=after, kinds=druhy, limit=limit, session=session or None)

    @app.get("/api/live/instances/{instance}/snapshot")
    def live_instance_snapshot(instance: str, bars: int | None = Query(None, ge=1, le=20000),
                               session: str | None = None, who: str = Depends(auth)):
        return store.snapshot(instance, bars=bars, session=session or None)

    @app.get("/api/live/stats")
    def live_stats(who: str = Depends(auth)):
        """Diagnostika príjmu: koľko dávok a udalostí hub zapísal, koľko čakal na zámok a koľko trval zápis."""
        return store.stats()

    @app.get("/api/live/export")
    def live_export(after: int = Query(0, ge=0), limit: int = Query(5000, ge=1, le=50000),
                    who: str = Depends(auth)):
        # rovno `json.dumps`: `jsonable_encoder` FastAPI prechádza 5000 vnorených udalostí ~8× pomalšie
        return Response(json.dumps(store.export(after=after, limit=limit), separators=(",", ":"), ensure_ascii=False),
                        media_type="application/json")

    @app.get("/api/live/gaps")
    def live_gaps(instance: str | None = None, who: str = Depends(auth)):
        """Diery v `seq` na hube (diagnostika: chýbajúce udalosti sa stratili cestou z platformy —
        spool, agent). Koniec behu sa z čísiel poznať nedá."""
        return store.gaps(instance or None)

    @app.get("/api/live/range")
    def live_range(instance: str, session: str, first: int = Query(..., ge=1), last: int = Query(..., ge=1),
                   limit: int = Query(5000, ge=1, le=50000), who: str = Depends(auth)):
        """Udalosti jedného behu so `seq` v `first..last` v tvare `export` — doplnenie diery v zrkadle."""
        return store.events_range(instance, session, first, last, limit=limit)


# --------------------------------------------------------------------------- #
# fáza 2b: účty a nasadenia (požadovaný stav) — docs/LIVE.md
# --------------------------------------------------------------------------- #


class AccountRequest(BaseModel):
    """POST/PATCH účtu (prihlásenie do platformy, bez stroja); `password` sa uloží šifrované a odíde
    strojom, ktoré účet používajú. `terminal`/`portable` posiela starý klient — ignorujú sa (stroj
    a terminál sú v nasadení); jeho `agent` je len predvolený stroj pre nasadenie bez stroja."""
    id: str | None = None
    agent: str | None = None
    platform: str | None = None
    label: str | None = None
    login: str | None = None
    server: str | None = None
    terminal: str | None = None
    portable: bool | None = None
    password: str | None = None
    #: MT5: aliasy symbolov brokera pre route nasadení NinjaTradera (`{"NAS100": "US100.cash"}`, docs/ROUTING.md).
    symbols: dict[str, str] | None = None
    #: Denný stop účtu (docs/DAILY_STOP.md): `{"pct": 4, "zone": "America/New_York", "time": "18:00"}`;
    #: vypnúť `{"on": false}` (None = nemeniť).
    daily_stop: dict[str, Any] | None = None
    #: Skupina účtov, ktoré sa sčítavajú (SMERNICA V2 U1.4): tá istá stratégia s tým istým profilom len na jednom
    #: z nich; "" = bez skupiny (None = nemeniť).
    sum_group: str | None = None

    def fields(self) -> dict[str, Any]:
        return {k: v for k, v in self.model_dump().items()
                if k not in ("password", "terminal", "portable") and v is not None}


class DeploymentRequest(BaseModel):
    id: str | None = None
    account: str
    #: Stroj (agent hubu), na ktorom nasadenie beží; starý klient ho neposiela — vtedy stroj, na ktorý
    #: bol účet kedysi viazaný.
    agent: str | None = None
    #: MT5: terminál na tom stroji (cesta k `terminal64.exe` / adresár) a či je portable; NT ignoruje.
    terminal: str | None = None
    portable: bool = False
    strategy: str
    symbol: str
    tf: int
    profile: str = ""
    config: dict[str, Any] | None = None
    #: Nové nasadenie štartuje pauznuté (`DEFAULT_MODE`); zapne sa až ručne.
    mode: str = DEFAULT_MODE
    #: Commit, na ktorom zadávateľ (webapp) stojí — bez neho commit hubu (fáza 2c).
    version: str | None = None
    #: MT5: rozlišovač v id inštancie — viac nasadení tej istej stratégie na účte, symbole a TF (iné profily).
    slot: str = ""
    #: MT5: nasadenie beží vo vlastnom (portable) termináli namiesto spoločného terminálu účtu na stroji.
    own_terminal: bool = False
    #: NinjaTrader: ordery do MT5 exekútora `{"via": "mt5", "account": <MT5 účet>, "symbol": …}` (docs/ROUTING.md).
    route: dict[str, Any] | None = None


class DeploymentPatch(BaseModel):
    mode: str | None = None
    profile: str | None = None
    config: dict[str, Any] | None = None
    active: bool | None = None
    version: str | None = None


class CodeUpdateRequest(BaseModel):
    """`POST /api/live/agents/{name}/update`: cieľový commit (bez neho commit hubu) a `force` = aj keď
    nasadenia obchodujú alebo majú pozíciu (brána agenta sa preskočí)."""
    version: str | None = None
    force: bool = False


def add_deploy_routes(app: FastAPI, state: Any, deploy: DeployStore, store: LiveStore,
                      auth: Callable[..., str], admin: Callable[[str], None]) -> None:
    """`/api/live/accounts*`, `/api/live/deployments*`, `/api/live/audit`: čítanie s hocijakým
    tokenom, mutácie len správca (`admin`). Nasadenie v odpovedi nesie `applied` (čo agent
    naposledy potvrdil) a `live` (či inštancia v spoole žije)."""
    app.state.deploy = deploy

    def _err(exc: Exception) -> HTTPException:
        if isinstance(exc, NotFound):
            return HTTPException(404, str(exc.args[0]) if exc.args else "neexistuje")
        return HTTPException(409 if isinstance(exc, Conflict) else 422, str(exc))

    def _with_code(dep: dict[str, Any]) -> dict[str, Any]:
        """`code_state` nasadenia: jeho `version` proti kódu, ktorý agent hlási pre platformu účtu."""
        zive = state.live_state(dep.get("agent") or "") if hasattr(state, "live_state") else None
        installed = ((zive or {}).get("installed") or {}).get(dep.get("platform") or "")
        stav = state.code_state_for(dep.get("version"), installed) if hasattr(state, "code_state_for")             else ("unknown" if not installed else ("ok" if installed == dep.get("version") else "outdated"))
        dep["code_state"] = {"installed": installed, "state": stav}
        return dep

    def _reported(dep: dict[str, Any]) -> dict[str, Any] | None:
        """Inštancia nasadenia, ako ju agent naposledy hlásil v heartbeate (`live.instances`), alebo None."""
        if not dep.get("instance") or not dep.get("agent") or not hasattr(state, "live_state"):
            return None
        hlasene = state.live_state(dep["agent"]) or {}
        return next((i for i in hlasene.get("instances") or [] if i.get("instance") == dep["instance"]), None)

    def _with_live(dep: dict[str, Any]) -> dict[str, Any]:
        """K nasadeniu inštancia zo spoolu: videná? živá (`liveness`: ping alebo udalosť nedávno)? `state`
        `live` / `closed` (pinguje, trh stojí) / `silent`."""
        _with_code(dep)
        inst = store.instance(dep["instance"]) if dep.get("instance") else None
        # Stav spoolu z heartbeatu agenta (koniec posledného súboru na stroji) je čerstvý hneď — udalosti
        # po reštarte dobiehajú za ním aj 10 min (prehratá história desiatok tisíc udalostí), a dovtedy by
        # nasadenie ukazovalo „ok“ namiesto „živá“.
        hlasene = _reported(dep)
        if hlasene is not None and int(hlasene.get("last_t") or 0) > int((inst or {}).get("last_t") or 0):
            inst = {**(inst or {"host": None}), "last_t": hlasene.get("last_t"),
                    "last_session": hlasene.get("session") or (inst or {}).get("last_session"),
                    "profile": hlasene.get("profile") or (inst or {}).get("profile"),
                    "tf": (inst or {}).get("tf") or dep.get("tf"),
                    **{k: max(int(hlasene.get(k) or 0), int((inst or {}).get(k) or 0)) or None
                       for k in ("last_bar_ms", "last_hb")}}
        if inst is None:
            dep["live"] = {"seen": False, "alive": False, "state": "silent", "last_t": None, "last_bar_ms": None, "last_hb": None,
                           "session": None, "profile": None, "host": None}
            return dep
        now_ms = store.clock() * 1000.0
        stav = liveness({**inst, "tf": dep.get("tf") or inst["tf"]}, now_ms)
        dep["live"] = {"seen": True, "alive": stav != "silent", "state": stav,
                       "last_t": inst["last_t"], "last_bar_ms": inst["last_bar_ms"], "last_hb": inst["last_hb"] or None,
                       "session": inst["last_session"], "profile": inst["profile"], "host": inst["host"]}
        return dep

    # -- účty ------------------------------------------------------------------ #

    @app.get("/api/live/accounts")
    def accounts(agent: str | None = None, who: str = Depends(auth)):
        return deploy.accounts(agent=agent or None)

    @app.post("/api/live/accounts")
    def account_create(req: AccountRequest, by: str = "", who: str = Depends(auth)):
        admin(who)
        try:
            acc = deploy.upsert_account(req.fields(), by=by or who, password=req.password or None)
        except (DeployError, NotFound) as exc:
            raise _err(exc)
        state.log("live_account", account=acc["id"], platform=acc["platform"], action="create")
        return acc

    @app.get("/api/live/accounts/{account_id}")
    def account_get(account_id: str, who: str = Depends(auth)):
        acc = deploy.account(account_id)
        if acc is None:
            raise HTTPException(404, "účet neexistuje")
        return acc

    @app.patch("/api/live/accounts/{account_id}")
    def account_patch(account_id: str, req: AccountRequest, by: str = "", who: str = Depends(auth)):
        admin(who)
        if deploy.account(account_id) is None:
            raise HTTPException(404, "účet neexistuje")
        try:
            acc = deploy.upsert_account({**req.fields(), "id": account_id}, by=by or who,
                                        password=req.password or None)
        except (DeployError, NotFound) as exc:
            raise _err(exc)
        state.log("live_account", account=account_id, platform=acc["platform"], action="update")
        return acc

    @app.delete("/api/live/accounts/{account_id}")
    def account_delete(account_id: str, force: bool = False, by: str = "", who: str = Depends(auth)):
        admin(who)
        try:
            out = deploy.delete_account(account_id, by=by or who, force=force)
        except (DeployError, NotFound) as exc:
            raise _err(exc)
        state.log("live_account", account=account_id, action="delete", deployments=out["deployments"] or None)
        return out

    # -- nasadenia ------------------------------------------------------------- #

    @app.get("/api/live/deployments")
    def deployments(agent: str | None = None, account: str | None = None, who: str = Depends(auth)):
        return [_with_live(d) for d in deploy.deployments(agent=agent or None, account=account or None)]

    @app.post("/api/live/deployments")
    def deployment_create(req: DeploymentRequest, by: str = "", who: str = Depends(auth)):
        admin(who)
        try:
            dep = deploy.create_deployment(req.model_dump(), by=by or who)
        except (DeployError, NotFound) as exc:
            raise _err(exc)
        state.log("live_deployment", deployment=dep["id"], account=dep["account"], agent=dep["agent"],
                  instance=dep["instance"], action="create")
        return _with_live(dep)

    @app.get("/api/live/deployments/{dep_id}")
    def deployment_get(dep_id: str, who: str = Depends(auth)):
        dep = deploy.deployment(dep_id)
        if dep is None:
            raise HTTPException(404, "nasadenie neexistuje")
        return _with_live(dep)

    @app.patch("/api/live/deployments/{dep_id}")
    def deployment_patch(dep_id: str, req: DeploymentPatch, by: str = "", who: str = Depends(auth)):
        admin(who)
        try:
            dep = deploy.update_deployment(dep_id, req.model_dump(), by=by or who)
        except (DeployError, NotFound) as exc:
            raise _err(exc)
        state.log("live_deployment", deployment=dep_id, account=dep["account"], agent=dep["agent"],
                  action="update", mode=dep["mode"], profile=dep["profile"], active=dep["active"])
        return _with_live(dep)

    @app.delete("/api/live/deployments/{dep_id}")
    def deployment_delete(dep_id: str, force: bool = False, by: str = "", who: str = Depends(auth)):
        admin(who)
        try:
            out = deploy.delete_deployment(dep_id, by=by or who, force=force)
        except (DeployError, NotFound) as exc:
            raise _err(exc)
        state.log("live_deployment", deployment=dep_id, action="delete" if out["deleted"] else "deactivate")
        return out

    @app.get("/api/live/audit")
    def audit(limit: int = Query(100, ge=1, le=2000), who: str = Depends(auth)):
        return deploy.audit(limit=limit)

    # -- fáza 2c: nový kód na stroji ------------------------------------------- #

    @app.post("/api/live/agents/{name}/update")
    def agent_code_update(name: str, req: CodeUpdateRequest, by: str = "", who: str = Depends(auth)):
        """Správca: agent má nasadiť `version` (bez nej commit hubu) na svoje platformy; cieľ ide v heartbeate,
        kým ho agent nepotvrdí. Audit aj log udalostí hubu."""
        admin(who)
        try:
            out = state.request_code_update(name, version=req.version, force=req.force, by=by or who)
        except KeyError:
            raise HTTPException(404, f"agent {name!r} nie je zaregistrovaný")
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        deploy.note(by or who, "code_update_request", new={"agent": name, "version": out["code_target"]["version"],
                                                            "force": bool(req.force)})
        return out

    @app.delete("/api/live/agents/{name}/update")
    def agent_code_update_cancel(name: str, by: str = "", who: str = Depends(auth)):
        admin(who)
        try:
            return state.cancel_code_update(name, by=by or who)
        except KeyError:
            raise HTTPException(404, f"agent {name!r} nie je zaregistrovaný")
