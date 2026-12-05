"""Distribuované počítanie cez tester.hub (`/api/hub*`)."""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, HTTPException

from tradebot.core.config import ConfigError, DEFAULT_STRATEGY
from tradebot.strategies import get_spec

from .common import clean_user, hyperopt_settings
from .context import AppContext

#: Ako často sa `git fetch` pre stav kódu agentov (karta Hub) obnovuje.
CODE_STATUS_SECONDS = 120.0
from .models import (
    HubJobRequest, HubOptions, HubRunRequest, HubHyperoptRequest, HubAcceptRequest,
    HubConfigRequest, HubTokenRequest,
)
from .settings import run_settings


def build(ctx: AppContext) -> APIRouter:
    router = APIRouter()
    store = ctx.store
    runner = ctx.runner
    app = ctx.app
    DEFAULTS = ctx.defaults

    # -- distribuované počítanie (tester.hub) --------------------------------- #
    # Webapp je agent hubu, keď má klon tester/agent.json (agenta štartuje __main__).
    # Zadanie ide cez webapp preto, aby si jej agent zapísal, čo poslal, a výsledok
    # po dobehnutí vyzdvihol sám — aj keď CLI, ktoré ho zadalo, už nebeží.

    def _hub_client():
        from ...hub import config as hub_config
        from ...hub.client import HubClient

        cfg = hub_config.load()
        if cfg is None:
            raise HTTPException(404, "hub nie je nastavený (python -m tester.hub setup …)")
        try:
            return cfg, HubClient.from_config(cfg)
        except PermissionError as exc:
            raise HTTPException(403, str(exc))

    def start_hub_agent(cfg) -> Any:
        """(Re)štart agenta hubu v tomto procese — pri štarte webapp aj po uložení nastavení."""
        from ...hub.agent import HubAgent

        stary = getattr(app.state, "hub_agent", None)
        if stary is not None:
            stary.stop()
            try:
                stary.bye()
            except Exception:  # noqa: BLE001 - starý hub nemusí byť dostupný
                pass
        agent = HubAgent(cfg, runner, store, kind="webapp")
        if cfg.accept:
            runner.workers = agent.slots
        agent.start()
        app.state.hub_agent = agent
        return agent

    app.state.start_hub_agent = start_hub_agent

    @router.post("/api/hub/config")
    def hub_config_save(req: HubConfigRequest):
        """Uloží `tester/agent.json` a agenta hneď (re)štartuje — bez reštartu webapp."""
        from ...hub import config as hub_config

        url = req.hub_url.strip().rstrip("/")
        if not url.startswith(("http://", "https://")):
            raise HTTPException(422, "adresa hubu musí začínať http:// alebo https://")
        stary = hub_config.load()
        token = req.token.strip() or (stary.token if stary else "")
        cfg = hub_config.AgentConfig(name=req.name.strip(), hub_url=url, token=token,
                                     accept=req.accept, send=req.send, max_parallel=req.max_parallel,
                                     role=stary.role if stary else hub_config.ROLE_COMPUTE,
                                     admin_token=stary.admin_token if stary else "")
        hub_config.save(cfg)
        start_hub_agent(hub_config.load() or cfg)
        return hub_status()

    @router.post("/api/hub/token")
    def hub_token_issue(req: HubTokenRequest):
        """Token agenta pre túto webapp z hlavného tokenu servera. Hlavný token ide len na hub
        (`POST /api/tokens/<meno>`) a nikde sa neukladá; vydaný token si stránka vloží do
        formulára a uloží cez `/api/hub/config`."""
        from ...hub.client import HubError, HubHttp

        name = req.name.strip()
        url = req.hub_url.strip().rstrip("/")
        if not url.startswith(("http://", "https://")):
            raise HTTPException(422, "adresa hubu musí začínať http:// alebo https://")
        http = HubHttp(url, req.admin_token.strip(), timeout=15.0)
        try:
            if not req.replace:
                # Prepísaný token odpojí stroj, ktorý ho používa — to nech je vedomé rozhodnutie.
                if any(t.get("name") == name for t in http.get("/api/tokens") or []):
                    raise HTTPException(409, f"agent {name!r} už token má — nový ho prepíše a stroj, "
                                             "ktorý ho používa, sa od hubu odpojí")
            return http.post(f"/api/tokens/{quote(name, safe='')}")
        except HubError as exc:
            if exc.status in (401, 403):
                raise HTTPException(403, "hub tento token neprijal ako hlavný (správcovský) — "
                                         "treba TRADEBOT_HUB_TOKEN zo servera, nie token agenta")
            raise HTTPException(502, str(exc))
        except (OSError, ValueError) as exc:
            raise HTTPException(502, f"hub {url} neodpovedá: {exc}")

    @router.delete("/api/hub/config")
    def hub_config_delete():
        """Odpojiť: agent sa odhlási a config sa zmaže."""
        from ...hub import config as hub_config

        agent = getattr(app.state, "hub_agent", None)
        if agent is not None:
            agent.stop()
            try:
                agent.bye()
            except Exception:  # noqa: BLE001
                pass
            app.state.hub_agent = None
        hub_config.AGENT_CONFIG.unlink(missing_ok=True)
        return hub_status()

    # Ako sú agenti na tom voči origin/main — `git fetch` trvá, preto na pozadí a z cache:
    # prvé načítanie karty Hub nečaká, čipy pribudnú pri ďalšom obnovení (každých 10 s).
    kod: dict[str, Any] = {"at": 0.0, "data": None, "busy": False}
    kod_lock = threading.Lock()

    def _code_status(versions: list[str]) -> dict[str, Any] | None:
        from ...hub import gitcode

        now = time.monotonic()
        with kod_lock:
            data = kod["data"]
            nove = data is None or any(v not in data["versions"] for v in versions if v)
            stare = now - kod["at"] > CODE_STATUS_SECONDS
            if (nove or stare) and not kod["busy"]:
                kod["busy"] = True

                def obnov() -> None:
                    try:
                        d = gitcode.versus_main(versions, fetch=stare)
                    finally:
                        with kod_lock:
                            kod["busy"] = False
                    with kod_lock:
                        kod["data"] = d
                        if stare:
                            kod["at"] = time.monotonic()

                threading.Thread(target=obnov, name="hub-code-status", daemon=True).start()
        return data

    @router.get("/api/hub")
    def hub_status():
        """Konfigurácia agenta, jeho stav a (keď smie posielať) prehľad hubu."""
        from ...hub import config as hub_config
        from ...hub.client import HubClient

        cfg = hub_config.load()
        agent = getattr(app.state, "hub_agent", None)
        out: dict[str, Any] = {"configured": cfg is not None, "config": cfg.public() if cfg else None,
                               "agent": agent.public() if agent else None, "hub": None, "error": None}
        if cfg and cfg.send:
            try:
                out["hub"] = HubClient.from_config(cfg).status()
            except Exception as exc:  # noqa: BLE001 - hub mimo nesmie zhodiť stav webapp
                out["error"] = f"{type(exc).__name__}: {exc}"
            else:
                h = out["hub"]
                # verzie kódu agentov, a z ktorých commitov majú pluginy načítané agenti aj hub (čipy pluginov)
                verzie = [a.get("version") or "" for a in h["agents"]]
                verzie += [(a.get("plugins") or {}).get("version") or "" for a in h["agents"]]
                verzie.append((h.get("plugins") or {}).get("version") or "")
                h["code"] = _code_status(verzie)
        return out

    def _hub_send(kind: str, payload: dict[str, Any], *, cores, queue, max_wait_seconds,
                  estimate_seconds, note, version, max_seconds, plan_total=None, plan_done=None) -> dict[str, Any]:
        from ...hub import gitcode
        from ...hub.client import HubError, NoCapacityError

        cfg, client = _hub_client()
        try:
            job = client.submit(kind, payload, cores=cores, queue=queue,
                                max_wait_seconds=max_wait_seconds, estimate_seconds=estimate_seconds,
                                note=note, version=version or gitcode.version() or None,
                                max_seconds=max_seconds, plan_total=plan_total, plan_done=plan_done)
        except NoCapacityError as exc:
            raise HTTPException(409, exc.detail)
        except HubError as exc:
            raise HTTPException(502, str(exc))
        except (ValueError, OSError) as exc:
            raise HTTPException(502, f"hub nedostupný: {exc}")
        agent = getattr(app.state, "hub_agent", None)
        if agent is not None:
            agent.note_sent(job, note)
        return job

    @router.post("/api/hub/jobs")
    def hub_submit(req: HubJobRequest):
        """Hotový payload (CLI): pošle sa tak, ako prišiel."""
        return _hub_send(req.kind, req.payload, cores=req.cores, queue=req.queue,
                         max_wait_seconds=req.max_wait_seconds, estimate_seconds=req.estimate_seconds,
                         note=req.note, version=req.version, max_seconds=req.max_seconds,
                         plan_total=req.plan_total, plan_done=req.plan_done)

    def _hub_form(req: HubOptions, kind: str, params: dict[str, Any], settings: dict[str, Any],
                  note: str, user: str) -> dict[str, Any]:
        """Zadanie z formulára: settings overené ako pri lokálnom behu, odhad z tejto histórie."""
        from ...hub import protocol as P

        payload = {"params": params, "settings": settings, "note": note, "user": user or None}
        # len hotové behy s trvaním z indexu, nie celá história na každé zadanie (audit N-WEB-8)
        odhad = P.estimate_seconds(settings, store.timing_history(), cores=os.cpu_count() or 1)
        return _hub_send(kind, payload, cores=req.cores, queue=req.queue,
                         max_wait_seconds=req.max_wait_minutes * 60 if req.max_wait_minutes else None,
                         estimate_seconds=odhad, note=note, version=None,
                         max_seconds=req.max_runtime_minutes * 60 if req.max_runtime_minutes else None,
                         plan_total=req.plan_total, plan_done=req.plan_done)

    @router.post("/api/hub/runs")
    def hub_run(req: HubRunRequest):
        """Beh z formulára na hub — rovnaká validácia ako `/api/runs`, len ho spočíta agent."""
        from .runs import guard_period

        settings = run_settings(req)
        guard_period(req, settings)
        try:
            get_spec(req.strategy).config_cls.from_dict(
                {k: v for k, v in req.params.items() if not k.startswith("_")})
        except ConfigError as exc:
            raise HTTPException(422, str(exc))
        return _hub_form(req, "backtest", req.params, settings, req.note, clean_user(req.user))

    @router.post("/api/hub/hyperopts")
    def hub_hyperopt(req: HubHyperoptRequest):
        """Hyperopt z formulára na hub — rovnaké zadanie ako `/api/hyperopts`."""
        from ... import hyperopt as ho

        if not req.space:
            raise HTTPException(422, "hyperopt potrebuje aspoň jeden parameter")
        defaults = DEFAULTS.get(req.strategy) or DEFAULTS[DEFAULT_STRATEGY]
        for name in req.space:
            if name not in defaults:
                raise HTTPException(422, f"neznámy parameter {name!r}")
        try:
            ho.build_plan(req.space, strategy=req.strategy, goal=req.goal,
                          max_dd=req.max_dd, min_trades=req.min_trades, note=req.note)
        except ValueError as exc:
            raise HTTPException(422, str(exc))
        base = run_settings(req)
        settings = {**base, "hyperopt": hyperopt_settings(req, base)}
        if settings["hyperopt"].get("continue_from"):
            # agent pôvodný záznam v histórii nemá - epochy idú so zadaním
            settings["hyperopt"]["warm"] = store.extra(settings["hyperopt"]["continue_from"], "epochs.json") or []
        popis = ", ".join(f"{k}={v}" for k, v in req.space.items())
        note = f"hyperopt {popis}" + (f" — {req.note}" if req.note else "")
        return _hub_form(req, "hyperopt", req.params, settings, note, clean_user(req.user))

    @router.post("/api/hub/accept")
    def hub_accept(req: HubAcceptRequest):
        """Prepnúť prijímanie výpočtov na tejto webapp — bez reštartu, zapíše sa do configu."""
        agent = getattr(app.state, "hub_agent", None)
        if agent is None:
            raise HTTPException(404, "táto webapp nebeží ako agent hubu (tester/agent.json + reštart)")
        if agent.set_accept(req.accept) is False:
            raise HTTPException(409, "tento stroj má rolu live (len NinjaTrader/MT5) a výpočty neprijíma")
        return agent.public()

    @router.delete("/api/hub/undelivered")
    def hub_clear_undelivered():
        """Zabudnúť hlásenie „hub neprijal …" — behy ostávajú v histórii."""
        agent = getattr(app.state, "hub_agent", None)
        if agent is None:
            raise HTTPException(404, "táto webapp nebeží ako agent hubu (tester/agent.json + reštart)")
        agent.clear_undelivered()
        return agent.public()

    @router.post("/api/hub/agents/{name}/update")
    def hub_update_agent(name: str):
        """Povedať agentovi (alebo `*` = všetkým online počítajúcim) „dopočítaj, git pull a
        reštart". Hub to dovolí len správcovskému tokenu (`admin_token` v tester/agent.json)."""
        from ...hub.client import HubClient, HubError, HubHttp

        cfg, _ = _hub_client()
        client = HubClient(HubHttp(cfg.hub_url, cfg.admin_token or cfg.token, timeout=15.0), cfg.name)
        try:
            if name != "*":
                return {"updated": [client.request_update(name)["name"]]}
            mena = [a["name"] for a in client.status()["agents"]
                    if a.get("online") and a.get("role") != "live"]
            return {"updated": [client.request_update(m)["name"] for m in mena]}
        except HubError as exc:
            if exc.status == 404 and str(exc.detail).strip().lower() == "not found":
                raise HTTPException(409, "hub beží na staršom kóde a aktualizáciu agentov ešte nepozná — "
                                         "počkaj, kým sa hub sám aktualizuje")
            raise HTTPException(exc.status if exc.status in (401, 403, 404, 409) else 502, str(exc))

    @router.delete("/api/hub/agents/{name}")
    def hub_forget_agent(name: str, force: bool = False, token: bool = False):
        """Vyhodiť agenta z hubu — premenovaný stroj, ktorý tam visí ako offline.
        Hub to dovolí len správcovskému tokenu."""
        from ...hub.client import HubError

        _, client = _hub_client()
        try:
            return client.forget_agent(name, force=force, with_token=token)
        except HubError as exc:
            if exc.status == 404 and str(exc.detail).strip().lower() == "not found":
                # Nie „agenta nepoznám", ale „takú cestu nepoznám": hub stojí na starom kóde.
                raise HTTPException(409, "hub beží na staršom kóde a vyhadzovanie agentov ešte "
                                         "nepozná — aktualizuj a reštartuj hub (git pull + reštart "
                                         "služby/kontajnera), alebo to sprav na jeho stroji: "
                                         f"python -m tester.hub forget \"{name}\" --local")
            raise HTTPException(exc.status if exc.status in (401, 403, 404, 409) else 502, str(exc))

    @router.get("/api/hub/jobs")
    def hub_jobs(live: bool = True):
        from ...hub.client import HubError

        _, client = _hub_client()
        try:
            return client.jobs(live=live)
        except HubError as exc:
            raise HTTPException(exc.status if exc.status in (404, 401) else 502, str(exc))

    @router.get("/api/hub/smernica")
    def hub_smernica():
        """Úlohy automatu smernice na hube (docs/HUB.md, „Automat smernice“); starší hub bez nich = prázdny zoznam."""
        from ...hub.client import HubError

        from ...smernica.pipeline import spec_of

        _, client = _hub_client()
        try:
            tasks = client.http.get("/api/smernica")
        except HubError as exc:
            if exc.status == 404:
                return []
            raise HTTPException(exc.status if exc.status == 401 else 502, str(exc))
        for t in tasks:
            try:
                t["key"] = spec_of(t["hypothesis"]).key
            except Exception:  # noqa: BLE001 - hlavička ešte nie je v klone (pull) alebo je zlá
                t["key"] = None
        return tasks

    @router.get("/api/hub/smernica/hypotheses")
    def hub_smernica_hypotheses():
        """Hypotézy z registra tohto klonu, ktoré automat vie spustiť (hlavička s mriežkou, `spec_of`)."""
        from ... import register as rg
        from ...smernica.pipeline import spec_of
        from tradebot.core.paths import REGISTER_DIR

        out = []
        for p in sorted(Path(REGISTER_DIR).glob("*.md")):
            try:
                s = spec_of(p.stem)
            except Exception:  # noqa: BLE001 - legacy hlavička bez mriežky, šablóna, chyba v hlavičke
                continue
            try:
                rg.require_header(p.stem)
                problem = None
            except rg.RegisterError as exc:
                problem = str(exc)
            out.append({"hypothesis": p.stem, "key": s.key, "market": s.market, "timeframe": s.timeframe,
                        "problem": problem})
        return out

    @router.post("/api/hub/smernica")
    def hub_smernica_submit(req: dict[str, Any]):
        """Zadá hypotézu automatu na hube: hlavička musí byť hotová a commitnutá (schválená pred prvým behom)."""
        from ... import register as rg
        from ...hub.client import HubError
        from ...smernica.pipeline import spec_of

        hyp = str(req.get("hypothesis") or "")
        try:
            path = rg.require_header(hyp)
            spec_of(hyp)
        except (rg.RegisterError, ValueError, KeyError) as exc:
            raise HTTPException(422, str(exc))
        cfg, client = _hub_client()
        try:
            return client.http.post("/api/smernica", {"hypothesis": hyp, "submitter": cfg.name,
                                                      "header": path.read_text(encoding="utf-8"),
                                                      "note": str(req.get("note") or "")})
        except HubError as exc:
            raise HTTPException(exc.status if exc.status in (401, 403, 409, 413, 422) else 502, str(exc))

    @router.post("/api/hub/smernica/{task_id}/cancel")
    def hub_smernica_cancel(task_id: str):
        from ...hub.client import HubError

        _, client = _hub_client()
        try:
            return client.http.post(f"/api/smernica/{task_id}/cancel", {})
        except HubError as exc:
            raise HTTPException(exc.status if exc.status in (401, 403, 404) else 502, str(exc))

    @router.get("/api/hub/jobs/{job_id}")
    def hub_job(job_id: str):
        from ...hub.client import HubError

        _, client = _hub_client()
        try:
            return client.job(job_id)
        except HubError as exc:
            raise HTTPException(exc.status if exc.status in (404, 401) else 502, str(exc))

    @router.post("/api/hub/jobs/{job_id}/cancel")
    def hub_cancel(job_id: str):
        from ...hub.client import HubError

        _, client = _hub_client()
        try:
            return client.cancel(job_id)
        except HubError as exc:
            raise HTTPException(exc.status if exc.status in (404, 401) else 502, str(exc))

    return router
