"""Jeden beh: poskladanie parametrov a `settings`, spustenie cez webapp, priamo alebo na hube."""

from __future__ import annotations

import argparse
import sys
import time
import urllib.error
import urllib.request

from tradebot.core.env import getenv

from .common import api, fmt_summary, parse_set, server_alive
from .remote import _remote_execute


#: trh smernice (`StrategySpec.market`) → nástroje, na ktorých ho stratégia smie bežať (futures aj CFD toho trhu)
_MARKET_OF = {"MNQ": {"mnq", "mnq_databento", "nas100_dukascopy", "synth_mnq_usd", "synth_nas100_usd"},
              "ES": {"es_databento", "us500_dukascopy"}, "MYM": {"mym_databento", "dj30_dukascopy"},
              "MGC": {"mgc_databento", "xau_dukascopy"}, "6E": {"6e_databento", "eurusd_dukascopy"},
              "BTC": {"btcusdt_binance", "btcusdt_binance_spot", "btcusd_coinbase", "btc_dukascopy"}}


def _prepare(args: argparse.Namespace, *, check_engine: bool = True) -> tuple[dict, dict]:
    """(parametre, nastavenia behu) z argumentov — spoločné pre `run` aj `sweep`.

    `check_engine=False` preskočí kontrolu, či sa dá engine na páre a TF spustiť —
    pre príkazy, ktoré nič nespúšťajú (`checkup --runs`), by inak klon bez dát padol
    skôr, než sa dostane k hotovým behom.
    """
    from tradebot.core.rolls import DEFAULT_ADJUST
    from tradebot.core.types import INSTRUMENTS
    from tradebot.strategies import STRATEGIES

    from ... import engines
    from ..runner import default_params, instrument_for_pair

    if args.strategy not in STRATEGIES:
        raise SystemExit(f"neznáma stratégia {args.strategy!r}; známe: {', '.join(sorted(STRATEGIES))}")
    # TF grafu bez prepínača je TF, na ktorom stratégia bežala v TradingView — nie 3m
    # pre všetky. `checkup --strategy structure` by inak ticho meral 5m stratégiu na 3m.
    if not getattr(args, "timeframe", None):
        args.timeframe = STRATEGIES[args.strategy].default_timeframe
    params, instrument = default_params(args.profile, args.strategy)
    for item in args.set or []:
        k, v = parse_set(item)
        if k not in params:
            raise SystemExit(f"neznámy parameter {k!r} (pozri `python -m tester.webapp.cli params`)")
        params[k] = v

    pair = args.pair
    if pair is None:
        pair = INSTRUMENTS[instrument].symbol if instrument else "BTC/USDT:USDT"
    pair_instrument = instrument_for_pair(pair)
    # Syntetický trh dedí mierku zo zdroja, takže prahy v bodoch na ňom platia —
    # varovanie by tam bolo falošné.
    mierka = INSTRUMENTS[pair_instrument].scale_of or pair_instrument
    if instrument and mierka != instrument:
        print(f"POZOR: profil {args.profile} je pre {instrument}, ale pár {pair} je {pair_instrument}. "
              "Prahy v bodoch/tickoch nesedia - použi profil pre tento nástroj.",
              file=sys.stderr)
    # stratégia pre jeden trh (SMERNICA V2, krok 3a bod 8): iný trh ide cez predlohu; CFD toho istého trhu je v poriadku
    market = STRATEGIES[args.strategy].market
    pair_market = next((m for m, ids in _MARKET_OF.items() if mierka in ids), None)
    if market and pair_market != market:
        print(f"POZOR: {args.strategy} je stratégia len pre trh {market}, pár {pair} je {pair_instrument}. "
              "Na inom trhu testuj predlohu.", file=sys.stderr)

    inst = INSTRUMENTS[pair_instrument]
    engine = args.engine or engines.default_engine(inst, args.timeframe)
    exchange = args.exchange or engines.DEFAULT_EXCHANGE
    possible = engines.available(inst, args.timeframe, exchange) if check_engine else [engine]
    if engine not in possible:
        preco = (engines.freqtrade_blocker(inst, args.timeframe, exchange)
                 if engine == engines.FREQTRADE else "chýbajú 1m sviečky")
        raise SystemExit(
            f"engine {engines.ENGINE_TITLES[engine]} sa na {pair} {args.timeframe} spustiť nedá "
            f"({preco}); dostupné: "
            f"{', '.join(engines.ENGINE_TITLES[e] for e in possible) or 'žiadne'}")

    settings = {
        "strategy": args.strategy, "pair": pair, "engine": engine, "timeframe": args.timeframe,
        "exchange": exchange if engine == engines.FREQTRADE else None,
        "timerange": args.timerange, **_fee_for(args, pair), "ai": _ai_for(args),
        "wallet": args.wallet, "timeframe_detail": None if args.no_detail else "1m",
        "profile": args.profile,
    }
    if getattr(args, "skip_roll", "auto") != "auto":
        settings["skip_roll"] = args.skip_roll
    from ... import register as rg

    roll = explicit = getattr(args, "roll_adjust", None)
    hyp = getattr(args, "hypothesis", None)
    # back-adjust mení beh len stratégii s `roll_adjusted` na nástroji s rollmi (U5.2 bod 6)
    capable = rg.roll_capable(args.strategy, pair)
    regime = None
    if hyp and capable:
        # hypotéza drží režim back-adjustu svojho prvého pokusu (rozhodnutie 16. 12. 2026)
        try:
            regime = rg.roll_regime(hyp)
            roll = rg.roll_adjust_for(hyp, explicit)
        except rg.RegisterError as e:
            raise SystemExit(str(e))
    if engine != engines.MULTICHARTS and (explicit == "on" or regime == "on"):
        raise SystemExit("--roll-adjust on je len pre emulátor MultiCharts (--engine multicharts)"
                         + (f"; hypotéza {hyp} ide v režime on" if regime == "on" else ""))
    if engine == engines.MULTICHARTS and (roll or DEFAULT_ADJUST) == "on":
        # do nastavení ide efektívny stav: bez príznaku alebo bez rollov beh ide ako off a kľúč sa nezapíše
        if capable:
            settings["roll_adjust"] = "on"
        elif explicit == "on" and not STRATEGIES[args.strategy].roll_adjusted:
            print(f"POZOR: --roll-adjust on, ale {args.strategy} nemá roll_adjusted (SMERNICA V2 U5.2) - "
                  "beh ide bez back-adjustu a zapíše sa ako off", file=sys.stderr)
    fill = getattr(args, "fill", None)
    if fill == "v2" and engine != engines.MULTICHARTS:
        raise SystemExit("--fill v2 je len pre emulátor MultiCharts (--engine multicharts); Freqtrade sa nemení")
    if engine == engines.MULTICHARTS:
        # fill v2 je predvolený (29. 11. 2026); efektívny režim ide do nastavení behu, aby história vedela, čím sa plnilo
        from tradebot.core.fill import resolve as fill_resolve

        try:
            _model, settings["fill"] = fill_resolve(fill, instrument_for_pair(pair), news=(),
                                                    log=lambda m: print(f"varovanie: {m}"))
        except ValueError as exc:
            raise SystemExit(str(exc))
    return params, settings


def _ai_for(args: argparse.Namespace) -> dict | None:
    """Nastavenie AI vrstvy z prepínačov, alebo `None`, keď je vypnutá."""
    from tradebot.strategies import get_spec
    from tradebot.strategies.hyperopt import StrategyHyperopt

    zapnute = {k: v for k, v in (
        ("min_probability", args.ai_min_prob), ("train_period_days", args.ai_train_days),
        ("backtest_period_days", args.ai_backtest_days), ("model", args.ai_model),
    ) if v is not None}

    # Ktore kluce ta strategia dovoli menit, vie len ona sama - generická vrstva ich
    # menom nepozna.
    povolene = (get_spec(args.strategy).hyperopt_cls or StrategyHyperopt).ai_adjustable()
    adjust: dict[str, list[float]] = {}
    for polozka in args.ai_adjust or []:
        kluc, _, rozsah = polozka.partition("=")
        kluc = kluc.strip()
        if kluc not in povolene:
            zoznam = "\n  ".join(\
                f"{k:<6} {v[1]}" + (f"  (staticky: {v[0]})" if v[0] else "")
                for k, v in povolene.items())
            raise SystemExit(
                f"{kluc!r} sa modelom menit neda. Strategia {args.strategy} dovoli:\n  {zoznam}\n"
                f"Ostatne parametre rozhoduju, ci signal VOBEC vznikne - v case, ked model "
                f"predpoveda, engine uz dobehol. Tam je jedina odpoved 'ber / neber' a to "
                f"robi filter (--ai-min-prob).")
        try:
            a, b = (float(x) for x in rozsah.split(":"))
        except ValueError:
            raise SystemExit(f"--ai-adjust {kluc} chce tvar {kluc}=OD:DO, napr. {kluc}=0.5:1.5")
        if a <= 0 or b <= 0:
            raise SystemExit(f"--ai-adjust {kluc}: nasobok musi byt kladny")
        adjust[kluc] = [a, b]

    if not (args.ai or zapnute or adjust):
        return None
    return {"enabled": True, **zapnute, **({"adjust": adjust} if adjust else {})}


def _fee_for(args: argparse.Namespace, pair: str, timeframe: str | None = None) -> dict:
    """`{"fee": …, "fee_note": …}` — zadané číslo, alebo náklad toho trhu.

    Jeden default pre všetky trhy nefunguje: 0,05 % je Binance taker, kým na CFD je
    provízia drobná a náklad je spread. Preto sa default berie z inštrumentu a do behu
    sa uloží aj to, odkiaľ číslo je — bez toho sa o mesiac nedá zistiť, či bolo zmerané.
    """
    from ... import fees as fees_mod

    if args.fee is not None:
        return {"fee": args.fee, "fee_note": "zadané cez --fee"}
    fee, note = fees_mod.for_pair(pair, timeframe or args.timeframe, args.timerange)
    if fee is None:
        print(f"POZOR: naklad na {pair} nepozname ({note}); bezi sa s nulou, "
              f"break-even sa proti nicomu neposudzuje", file=sys.stderr)
        return {"fee": 0.0, "fee_note": f"neznámy: {note}"}
    return {"fee": fee, "fee_note": note}


def _execute(args: argparse.Namespace, params: dict, settings: dict, note: str,
             quiet: bool = False) -> dict:
    """Spustí jeden beh (cez frontu webapp, alebo priamo) a vráti jeho záznam."""
    user = args.user or getenv("USER") or ""

    if getattr(args, "remote", False):
        return _remote_execute(args, params, settings, note, quiet)

    if server_alive(args.url):
        # off výslovne: webapp by beh bez kľúča pustila s predvoleným on (U5.2 bod 6)
        body = {"params": params, "note": note, "user": user or None, **settings,
                "roll_adjust": settings.get("roll_adjust") or "off"}
        try:
            job = api(args.url, "/api/runs", body)
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"webapp odmietla beh: {exc.read().decode('utf-8', 'replace')}")
        if not quiet:
            print(f"zaradené do fronty webapp: {job['id']}  ({args.url})")
        if getattr(args, "no_wait", False):
            return {"id": job["id"], "status": "queued", "settings": settings}
        vypadok = 0.0
        while True:
            time.sleep(3)
            try:
                det = api(args.url, f"/api/runs/{job['id']}")
                vypadok = 0.0
            except urllib.error.HTTPError as exc:
                # `HTTPError` je podtrieda `URLError`, ale nie je to výpadok: webapp odpovedala. 404 = beh
                # nepozná (po reštarte zanikol), 500 = chyba — čakať na to 5 minút nemá zmysel (audit M-WEB-8).
                # Len 502/503/504 (proxy pred reštartujúcou sa webapp) sa berú ako výpadok.
                if exc.code not in (502, 503, 504):
                    raise SystemExit(f"webapp na beh {job['id']} odpovedala chybou {exc.code}: "
                                     f"{exc.read().decode('utf-8', 'replace')[:300]}")
                vypadok += 3
                if vypadok > 300:
                    raise SystemExit(f"webapp neodpovedá 5 min ({exc}) - beh {job['id']} pozri v histórii")
                continue
            except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
                # webapp sa práve reštartuje (auto-reštart po pulle, Ctrl+C): čakať, nie traceback (N-WEB-1)
                vypadok += 3
                if vypadok > 300:
                    raise SystemExit(f"webapp neodpovedá 5 min ({exc}) - beh {job['id']} pozri v histórii")
                if not quiet:
                    print(f"  … webapp neodpovedá ({exc}), čakám", flush=True)
                continue
            rec = det["record"]
            if not det.get("live") and rec.get("status") in ("done", "failed"):
                return rec
            if not quiet:
                tail = (rec.get("log_tail") or [""])[-1]
                print(f"  … {rec.get('status')}  {tail[:100]}", flush=True)

    # webapp nebeží → priamo, do toho istého adresára runs/
    from ..runner import BacktestRunner
    from ..store import RunStore

    store = RunStore()
    runner = BacktestRunner(store)
    job = runner.submit(params, settings, note=note, user=user)
    if not quiet:
        print(f"webapp nebeží, spúšťam priamo: {job.id}")
    try:
        # Čaká sa na `settled`, nie na `status`: runner prepne na `done` ešte pred zápisom do histórie a CLI,
        # ktoré by vtedy skončilo, zabije démonové vlákno uprostred zápisu `trades.json` — beh by ostal bez
        # obchodov a logu, hoci súhrn vyšiel (meranie skip-roll 30. 11. 2026). Zlyhaný zápis je `failed`.
        while not job.settled.wait(2):
            if not quiet and job.log_lines:
                print(f"  … {job.log_lines[-1][:100]}", flush=True)
    except KeyboardInterrupt:
        # Ctrl+C ukončí CLI, ale Freqtrade by bežal ďalej ako sirota a beh by ostal bez `run.json` (audit M-WEB-2)
        runner.shutdown("CLI prerušené (Ctrl+C)")
        raise
    # Bod mriežky/matice nie je v histórii, ale v `sweeps/` — `find` nájde oboje. Keď sa nezapísal ani
    # záznam o chybe (disk), ostáva stav z pamäte.
    rec = store.find(job.id)
    if rec is None or job.status == "failed":
        return {**(rec or {}), "id": job.id, "status": job.status, "error": job.error, "settings": settings}
    return rec


def cmd_run(args: argparse.Namespace) -> int:
    from ... import register as rg

    vault = getattr(args, "vault", None)
    hyp = getattr(args, "hypothesis", None)
    year_a = getattr(args, "year_a", False)
    other = getattr(args, "other_market", None)
    peek = getattr(args, "peek", False)
    published = getattr(args, "published", False)
    if (vault or year_a or other or published) and not hyp:
        raise SystemExit("--vault / --year-a / --other-market / --published potrebujú --hypothesis (zapisujú sa do registra)")
    if sum(bool(x) for x in (vault, year_a, other, published)) > 1:
        raise SystemExit("--vault, --year-a, --other-market a --published sa nekombinujú")
    if published:
        # publikovaná hypotéza (§7 T6): okno z hlavičky, nie z prepínača
        try:
            pub = rg.header_published(hyp)
        except rg.RegisterError as e:
            raise SystemExit(str(e))
        if pub is None:
            raise SystemExit(f"hypotéza {hyp}: hlavička nemá „## {rg.PUBLISHED_SECTION}“")
        if args.timerange and args.timerange != pub["timerange"]:
            raise SystemExit(f"publikovaný test {hyp} je na {pub['timerange']} (z hlavičky), nie {args.timerange}")
        args.timerange = pub["timerange"]
    if vault:
        # obdobie trezoru dosadí register; pár sa pozná až z profilu, preto najprv provizórne
        args.timerange = "20220101-20220102"
    if year_a:
        args.timerange = rg.year_a_timerange()
    params, settings = _prepare(args)
    pair = settings.get("pair")
    market = rg.market_of(pair)
    keys = [x.strip() for x in (getattr(args, "keys", None) or args.strategy).split(",") if x.strip()]
    otvorene: dict = {}
    peek_id = None
    run_token = None
    if (vault or year_a or published) and getattr(args, "remote", False):
        raise SystemExit("trezor, rok A a publikovaný test sa púšťajú len lokálne (token otvorenia je v registri tohto "
                         "klonu), nie --remote")
    konfig = rg.config_of(args.strategy, pair, settings.get("timeframe"), params)
    try:   # 68_C C2: legacy krok 10 — hľadanie, 8c a iná konfigurácia sa odmietnu pred behom (aj trezor, rok A)
        rg.check_krok10(hyp, config=konfig, source=getattr(args, "source", "manual") if hyp else None,
                        other_market=bool(other), what="cli run", need_config=True)
    except rg.RegisterError as e:
        raise SystemExit(str(e))
    if vault:
        if market is None or rg.is_proxy(pair):
            raise SystemExit(f"pár {pair} nemá v SMERNICI V2 §1 trezor (náhradný nástroj nie je trezor)")
        if settings.get("fill") != "v2":
            raise SystemExit("trezor ide len s fill v2 (§3) — nespúšťaj ho s --fill v1")
        if settings.get("skip_roll") == "off":
            raise SystemExit("trezor ide s predvoleným rolovaním (--skip-roll auto)")
        try:
            otvorene = rg.open_vault(hyp, market, vault, keys, config_id=konfig, run_mode=rg.run_roll_mode(settings))
        except rg.RegisterError as e:
            raise SystemExit(str(e))
        run_token = otvorene["run_token"]
        settings["timerange"] = otvorene["timerange"]
        print(f"trezor {market} {vault} otvorený pre {hyp}: {settings['timerange']}, k {otvorene['k']}, "
              f"t_req {otvorene['t_req']:.2f}" + ("" if otvorene["regime_measured"] else
                                                   " (iný režim nie je zmeraný alebo je ten istý -> najviac ⏳)")
              + " — commitni tester/register/vaults.json (zámok), potom python -m tester.vault <beh> --hypothesis "
              + hyp, flush=True)
        if otvorene.get("warning"):
            print(f"POZOR: {otvorene['warning']}", flush=True)
    elif published:
        if market is None or rg.is_proxy(pair):
            raise SystemExit(f"pár {pair} nie je trh §1 (náhradný nástroj nemá publikovaný test)")
        if settings.get("fill") != "v2":
            raise SystemExit("publikovaný test ide len s fill v2 (§3) — nespúšťaj ho s --fill v1")
        if settings.get("skip_roll") == "off":
            raise SystemExit("publikovaný test ide s predvoleným rolovaním (--skip-roll auto)")
        # dva kroky (44_C C9): 1. otvorenie zámku a spálenia -> commit a push, 2. beh, len keď je zámok v HEAD —
        # vrátením necommitnutého `vaults.json` po pohľade na výsledok sa nedá získať druhý pokus
        try:
            otvorene = rg.published_lock(hyp)
            if otvorene is None:
                otvorene = rg.open_published(hyp, market, keys, konfig)
                print(f"publikovaný test {hyp} otvorený: {market} {settings['timerange']}, spálenie "
                      f"{', '.join(otvorene['zones'])} (k trezoru B teraz {otvorene['k']}). Teraz commitni a pushni "
                      "tester/register/vaults.json a spusti ten istý príkaz znova — beh pôjde až so zámkom v HEAD.")
                return 0
            if otvorene.get("run_token_used"):
                raise rg.RegisterError(f"publikovaný test {hyp} už bežal ({otvorene.get('run')}) — druhý = nová hypotéza")
            if otvorene.get("config_id") != konfig:
                raise rg.RegisterError(f"publikovaný test {hyp} je otvorený pre inú konfiguráciu")
            if not rg.published_lock_committed(hyp):
                raise rg.RegisterError("zámok publikovaného testu nie je commitnutý (tester/register/vaults.json) — "
                                       "commit a push pred behom")
        except rg.RegisterError as e:
            raise SystemExit(str(e))
        tq = rg.vault_t_req(market, "B", hypothesis=hyp, run_mode=rg.run_roll_mode(settings))
        otvorene = {**otvorene, "k": tq["k_eff"], "warning": tq["warning"]}
        if tq["warning"]:
            print(f"POZOR: {tq['warning']}", flush=True)
        run_token = otvorene["run_token"]
    elif hyp and not year_a:
        try:
            rg.require_header(hyp)
            if other:
                rg.check_search(settings["timerange"], "BTC" if str(pair).upper().startswith("ETH") else pair, "8c")
            else:
                rg.check_search(settings["timerange"], pair, "pokus")
        except rg.RegisterError as e:
            raise SystemExit(str(e))
    elif not args.timerange:
        raise SystemExit("--timerange je povinné (bez neho len s --vault alebo --year-a)")
    if year_a:
        try:   # rok A raz na hypotézu, token viazaný na túto konfiguráciu (41_C3 C3-19)
            run_token = rg.open_year_a(hyp, konfig)["run_token"]
        except rg.RegisterError as e:
            raise SystemExit(str(e))
    if not vault and not published and not (hyp and not year_a):
        # obyčajný beh, rok A hypotézy, --peek: na trezor ani rok A bez výslovného zápisu nesmie (32_A A3b)
        try:
            burn = rg.guard_run(settings["timerange"], pair, hypothesis=hyp, year_a=year_a, peek=peek, keys=keys,
                                note=args.note or "")
        except rg.RegisterError as e:
            raise SystemExit(str(e))
        if burn:
            peek_id = burn.get("id")
            print(f"POZOR: pozretie {', '.join(burn['zones'])} na {market} zapísané do vaults.json ako spálenie "
                  f"({', '.join(burn['keys'])}) — commitni ho", file=sys.stderr)
    note = args.note or ""
    if vault:
        note = (f"[{hyp}: trezor {market} {vault}, k {otvorene['k']}" + (" bez zhlukov" if otvorene.get("warning") else "")
                + f", t_req {otvorene['t_req']:.2f}] {note}").strip()
    elif year_a:
        note = f"[{hyp}: rok A] {note}".strip()
    elif published:
        note = (f"[{hyp}: publikovaný test {market}, k B {otvorene['k']}" + (" bez zhlukov" if otvorene.get("warning")
                                                                            else "") + f"] {note}").strip()
    elif other:
        note = f"[{hyp}: 8c {market or pair}] {note}".strip()
    elif hyp:
        note = f"[{hyp}] {note}".strip()
    elif peek:
        note = f"[peek: spálenie] {note}".strip()
    # webapp aj hub obdobie overia znova proti registru (otvorenie, hlavička, L, zapísané pozretie `peek_id`) —
    # pozretie zapísal CLI, druhýkrát sa nezapíše
    # trezor / rok A: jednorazový token otvorenia — prijatie behu (`BacktestRunner.submit`) ho spotrebuje a zapíše
    # `vault_run` / `year_a_run` pod id behu (41_C3 C3-19)
    info = {"hypothesis": hyp, "vault": vault, "year_a": bool(year_a) or None, "other_market": other, "peek_id": peek_id,
            "run_token": run_token, "published": bool(published) or None,
            "k_warning": otvorene.get("warning") if (vault or published) else None,
            "source": args.source if hyp and getattr(args, "source", "manual") != "manual" else None}
    settings["register_info"] = {k: v for k, v in info.items() if v}
    rec = _execute(args, params, settings, note)
    if rec.get("status") == "queued":
        if hyp:
            print("POZOR: beh vo fronte sa do registra nezapíše sám — po dobehnutí ho zapíš ručne "
                  "(python -m tester.register year-a|other-market|published, python -m tester.vault)", file=sys.stderr)
        return 0
    print(fmt_summary(rec))
    if hyp and rec.get("status") == "done":
        from ..store import RunStore

        trades = RunStore().trades(rec["id"])
        try:
            if vault:      # `vault_run` zapísalo už prijatie behu (token otvorenia)
                print(f"beh trezoru {rec['id']} je v registri (vault_run) — vyhodnotenie raz: "
                      f"python -m tester.vault {rec['id']} --hypothesis {hyp}")
            elif published:
                r = rg.record_published(hyp, rec, trades)
                print(f"publikovaný test {hyp}: PF {r.get('pf')}, t {r.get('t')} ({r['trades']} obchodov) — "
                      f"{'prešiel' if r['passed'] else 'NEPREŠIEL (❌)'}; zapísané do registra")
            elif year_a:
                r = rg.record_year_a(hyp, rec, trades)
                print(f"rok A {hyp}: PF {r.get('pf')} ({r['trades']} obchodov) zapísaný do registra")
            elif other:
                r = rg.record_other_market(hyp, rec, trades, home=other.upper())
                print(f"8c {hyp}: {r['market']} PF {r.get('pf')} zapísané do registra")
            else:
                rg.append(hyp, rg.attempt_of_run(rec, trades, args.source))
                print(f"zapísané do registra {hyp}: {rg.status(hyp)['budget_used']}/{rg.BUDGET} konfigurácií")
        except rg.RegisterError as e:
            print(f"POZOR: do registra sa nezapísalo: {e}", file=sys.stderr)
            return 1
    return 0 if rec.get("status") == "done" else 1
