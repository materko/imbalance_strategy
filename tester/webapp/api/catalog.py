"""Katalóg stratégií (`/api/catalog`) — karta Stratégie: každá stratégia s profilmi po
skupinách (prešli smernicou / repozitár / vlastné) a najlepším behom z histórie.

Všetko sa skladá z toho, čo už existuje: zoznam behov z indexu (`store.all()`), profily
z `repo_profiles` / `profiles` a krivka najlepšieho behu z jeho `run.json`. Trh a typ
stratégie (`STRATEGIA_TRH_TYP`) aj zlúčenie C# portov s predlohou robí stránka.
"""

from __future__ import annotations

import os
import re
import threading
from pathlib import Path, PurePath
from typing import Any

from fastapi import APIRouter

from tradebot.strategies import STRATEGIES

from .. import profiles as user_profiles, vyber
from ..filecache import FileCache
from ..repo_profiles import profile_info
from ..store import strategy_of
from .context import AppContext

#: Najlepší beh stratégie: aspoň toľko obchodov, PF > 1 a znesiteľný drawdown; poradie podľa
#: zisku na jednotku drawdownu. PF nad stropom je skoro vždy pár obchodov bez strát, nie edge.
BEST_MIN_TRADES = 40
BEST_MAX_DD = 35.0
BEST_MAX_PF = 50.0

#: Krivka do karty: toľko bodov stačí na tvar, viac je len objem odpovede.
EQUITY_POINTS = 48


def profile_group(name: str, strategy: str) -> str:
    """`user` (vlastný profil testera) alebo `repo`. Skupina „prešiel smernicou“ (smernica V1, čísla z roka A v názve
    profilu) je zrušená (§13, rozhodnutie používateľa 5. 12. 2026); stav dáva len register."""
    return "user" if user_profiles.is_user(name, strategy) else "repo"


_LEAD = re.compile(r"^>\s*V jednej vete:\s*(.+)$", re.M)


#: Poradie stavov SMERNICE V2 (U10: najprv stav, potom PF po haircute z L a WF; nikdy rok A ani trezor).
STAV_RANK = {"✅": 0, "🟡": 1, "⏳": 2, "⚠": 3, "❌": 4}


def profile_haircut(claimed: dict[str, Any], best_run: dict[str, Any] | None,
                    robust: dict[str, Any] | None) -> dict[str, Any] | None:
    """PF po haircute Harvey–Liu (`tester.robust … --save` -> `_robust.pf_live`); nezmerané = None („—“ vo webapp,
    nikdy odhad z PF smernice ani z behu — SMERNICA V2 U10)."""
    if (robust and robust.get("smernica") == "V2" and robust.get("source") == "register"
            and robust.get("pf_live") is not None):
        return {"pf": robust.get("pf"), "pf_live": robust["pf_live"], "src": "robust"}
    return None


def v2_view(robust: dict[str, Any] | None) -> dict[str, Any]:
    """Stĺpce SMERNICE V2 profilu (U10) z `_robust`: hodnota, alebo None (= „—“, nikdy 0), a `fail` = hodnota
    nesplnila bránu (červená). Pri legacy sú DSR, PBO a haircut len informácia (`info`)."""
    from ...smernica.rules import INFO, L_TRADES_MEAN_MIN

    # stav a stĺpce len z kópie stavu registra (`tester.overfit status --profile`): `_robust` bez `source: register`
    # a hypotézy (ručná úprava, starý skript, glaudit) sa ukazuje ako nezmerané (41_C3 C3-4)
    r = robust if (robust and robust.get("smernica") == "V2" and robust.get("source") == "register"
                   and robust.get("hypothesis")) else {}
    other = r.get("other_market") or {}
    if isinstance(other, list):          # kópia z registra (`tester.overfit status --profile`): zoznam 8c behov
        rel = [o["pf"] for o in other if o.get("related") and o.get("pf") is not None]
        typ = [o["pf"] for o in other if not o.get("related") and o.get("pf") is not None]
        other = {"related_pf": min(rel) if rel else None, "type_pf": min(typ) if typ else None}
    out: dict[str, Any] = {
        "stav": r.get("status"), "stav_reason": r.get("status_reason") or ("nezmerané" if not r else ""),
        "pf_v2": r.get("pf_v2"), "pf_live": r.get("pf_live"), "dsr_neff": r.get("dsr_neff"), "dsr": r.get("dsr"),
        "pbo": r.get("pbo"), "n": r.get("trials"), "n_eff": r.get("n_eff"), "t": r.get("t"), "t_req": r.get("t_req"),
        "k": r.get("k"), "sortino": r.get("sortino"), "trades_year": r.get("trades_per_year"),
        "years": r.get("years"),
        "mc_dd95": r.get("mc_dd95"), "other_related": other.get("related_pf"), "other_type": other.get("type_pf"),
        "year_a": r.get("year_a_pf"), "wfe": r.get("wfe"), "walk_forward": r.get("walk_forward"),
        "legacy": bool(r.get("legacy")), "info": list(r.get("info") or []), "date": r.get("date"),
        "wr": r.get("wr"), "source": r.get("source"), "hypothesis": r.get("hypothesis"),
        "detail": {"wfe": r.get("wfe"), "k": r.get("k"), "tp_touch_share": r.get("tp_touch_share"),
                   "burned": r.get("burned"), "vault_status": r.get("vault_status"), "risk_pct": r.get("risk_pct")},
    }
    # §13: DSR, PBO, haircut, break-even, test proti náhode a Sortino sú len informácia — nikdy nie sú červené
    years = out["years"] or {}
    out["info"] = sorted(set(out["info"]) | set(INFO))
    out["fail"] = {
        "t": out["t"] is not None and out["t_req"] is not None and out["t"] < out["t_req"],
        "walk_forward": out["walk_forward"] is False,
        "other_related": out["other_related"] is not None and out["other_related"] < 0.95,
        "other_type": out["other_type"] is not None and out["other_type"] < 1.05,
        "trades_year": years.get("trades_ok") is False
        or (not years and out["trades_year"] is not None and out["trades_year"] < L_TRADES_MEAN_MIN),
        "years": years.get("positive_ok") is False,
    }
    return out


def profile_order(view: dict[str, Any], name: str = "") -> tuple:
    """Zoraďovací kľúč profilu (menší = vyššie): stav, potom PF v2 na L, potom meno. Haircut je podľa §13 len
    informácia; rok A, trezor ani PF z titulu (stará smernica, rok A) v ňom nie sú. Nespočítaný stav ide za ⏳."""
    pf = view.get("pf_v2")
    return (STAV_RANK.get(view.get("stav") or "", 2.5), -(pf if pf is not None else -1.0), name)


def explainer_lead(markdown: str) -> str:
    """Veta „V jednej vete: …“ z vysvetlivky — popis stratégie na karte katalógu (prázdny, keď chýba)."""
    m = _LEAD.search(markdown or "")
    return re.sub(r"\*\*|__|`", "", m.group(1)).strip() if m else ""   # bez Markdownu — karta ukazuje holý text


def _profile_stem(value: Any) -> str:
    """Meno profilu z `settings.profile` behu — býva meno aj cesta k súboru."""
    return PurePath(str(value).replace("\\", "/")).stem.lower() if value else ""


def payoff_ratio(result: dict[str, Any]) -> float | None:
    """Dosiahnuté RR: priemerný zisk / priemerná strata = PF × počet strát / počet ziskov."""
    try:
        pf, wins, losses = float(result["profit_factor"]), int(result["wins"]), int(result["losses"])
    except (KeyError, TypeError, ValueError):
        return None
    return round(pf * losses / wins, 3) if wins > 0 and losses > 0 else None


def realized_r(trades: list[dict[str, Any]]) -> dict[str, Any]:
    """Kde obchody zatvárajú v R: (výstup − vstup) / (vstup − počiatočný stop), so znamienkom smeru.

    Priemer ziskových, stratových a všetkých obchodov — „Ø zisk zatvára na +0,52 R, Ø strata na −0,98 R“.
    Obchod bez stopu (`initial_stop_loss_abs`) sa nepočíta. Prázdny slovník, keď nie je z čoho.
    """
    rs: list[float] = []
    for t in trades or []:
        try:
            o, c, sl = float(t["open_rate"]), float(t["close_rate"]), float(t["initial_stop_loss_abs"])
        except (KeyError, TypeError, ValueError):
            continue
        risk = abs(o - sl)
        if risk <= 0:
            continue
        rs.append((c - o) / risk * (-1.0 if t.get("is_short") else 1.0))
    if not rs:
        return {}
    win, loss = [r for r in rs if r > 0], [r for r in rs if r < 0]
    return {"r_win": round(sum(win) / len(win), 3) if win else None,
            "r_loss": round(sum(loss) / len(loss), 3) if loss else None,
            "r_avg": round(sum(rs) / len(rs), 3), "r_n": len(rs)}


def _metrics(rec: dict[str, Any]) -> dict[str, Any]:
    s, r = rec.get("settings") or {}, rec.get("result") or {}
    return {"id": rec.get("id"), "pair": s.get("pair"), "timeframe": s.get("timeframe"),
            "timerange": s.get("timerange"), "engine": s.get("engine"),
            **{k: r.get(k) for k in ("trades", "pnl_pct", "profit_factor", "winrate",
                                     "max_drawdown_pct", "break_even_pct")},
            "rr": payoff_ratio(r)}


def _score(rec: dict[str, Any]) -> float | None:
    """Zisk na jednotku drawdownu, keď beh prejde sitom `BEST_*`; inak `None`."""
    r = rec.get("result") or {}
    try:
        trades, pf = float(r.get("trades") or 0), float(r.get("profit_factor") or 0)
        pnl, dd = float(r.get("pnl_pct") or 0), float(r.get("max_drawdown_pct") or 0)
    except (TypeError, ValueError):
        return None
    if rec.get("status") != "done" or trades < BEST_MIN_TRADES or not 1 < pf <= BEST_MAX_PF or dd >= BEST_MAX_DD:
        return None
    return pnl / max(dd, 1.0)


def equity_curve(rec: dict[str, Any] | None, points: int = EQUITY_POINTS) -> list[float]:
    """Kumulatívny zisk z `series.equity` (`[čas, zisk obchodu, súčet]`), preriedený na `points`."""
    eq = ((rec or {}).get("series") or {}).get("equity") or []
    vals = [float(p[2]) for p in eq if isinstance(p, (list, tuple)) and len(p) > 2
            and isinstance(p[2], (int, float))]
    if len(vals) > points:
        vals = [vals[round(i * (len(vals) - 1) / (points - 1))] for i in range(points)]
    return [round(v, 2) for v in vals]


_MC_EDGE = re.compile(r"P\(edge > poplatok\) = \*\*([\d.]+) %\*\*")
_MC_DD = re.compile(r"max drawdown: medián ([\d.]+) %, 95\. percentil ([\d.]+) %")


def _mc_of(path: Path) -> dict[str, float] | None:
    """Čísla Monte Carlo z jednej analytiky; `None` = súbor chýba alebo ich nemá."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    e, d = _MC_EDGE.search(text), _MC_DD.search(text)
    if not (e or d):
        return None
    return {**({"p_edge": float(e.group(1))} if e else {}), **({"dd95": float(d.group(2))} if d else {})}


def monte_carlo(key: str, cache: FileCache | None = None) -> dict[str, float]:
    """Monte Carlo (bootstrap) z analytiky stratégie (`docs/ANALYTIKA.md`, nastavenie č. 1): pravdepodobnosť,
    že edge prekoná poplatok, a 95. percentil max drawdownu. Pri C# porte bez vlastnej analytiky z predlohy."""
    from tester.checkup import doc_path

    spec = STRATEGIES.get(key)
    base = (spec.base_key if spec is not None else None) or key   # predlohu povie spec, nie meno kľúča (M-WEB-10)
    for k in dict.fromkeys((key, base)):
        try:
            path = doc_path(k)
        except (KeyError, ValueError):
            continue
        if cache is not None and not path.is_file():   # väčšina stratégií analytiku nemá; `stat` je lacnejší ako `open`
            continue
        mc = cache.get("mc", path, lambda p=path: _mc_of(p)) if cache is not None else _mc_of(path)
        if mc:
            return mc
    return {}



#: stratégia je „nová“ (filter a karta Nové), keď jej balík pribudol v gite najviac pred toľkými dňami
NEW_DAYS = 7
_ADDED: dict[str, Any] = {}


def strategy_added() -> dict[str, int]:
    """Kedy pribudol balík stratégie do gitu (`__init__.py`, unix čas); necommitnutý balík chýba = je nový.

    Jeden `git log` na všetky stratégie, výsledok sa drží päť minút."""
    import subprocess
    import time

    from tradebot.core.paths import REPO

    if _ADDED.get("at", 0) > time.time() - 300:
        return _ADDED["data"]
    out: dict[str, int] = {}
    try:
        txt = subprocess.run(["git", "log", "--diff-filter=A", "--format=@%ct", "--name-only", "--",
                              "tradebot/strategies/*/__init__.py"], cwd=REPO, capture_output=True,
                             text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        txt = ""
    ts = 0
    for line in txt.splitlines():
        if line.startswith("@"):
            ts = int(line[1:])
        elif line.endswith("/__init__.py"):
            key = line.split("/")[-2]
            out[key] = min(out.get(key, ts), ts) if key in out else ts
    try:   # sledované v gite, ale bez „pridania“ v histórii (presun balíka) = staré
        for line in subprocess.run(["git", "ls-files", "--", "tradebot/strategies/*/__init__.py"], cwd=REPO,
                                   capture_output=True, text=True, timeout=30).stdout.splitlines():
            out.setdefault(line.split("/")[-2], 0)
    except (OSError, subprocess.SubprocessError):
        pass
    _ADDED.update(at=time.time(), data=out)
    return out


_STATUS_EVENT = b'"event": "status"'


def last_status(path: Path, block: int = 1 << 16) -> dict[str, Any] | None:
    """Posledná udalosť `status` z denníka registra (`.jsonl`), čítaná od konca po blokoch.

    Denník má megabajty a stav býva na jeho konci — celý súbor sa číta, len keď stav nie je nikde. `None` = žiadny."""
    import json as _json

    try:
        with open(path, "rb") as fh:
            end = fh.seek(0, os.SEEK_END)
            zvysok = b""
            while end > 0:
                start = max(0, end - block)
                fh.seek(start)
                buf = fh.read(end - start) + zvysok
                end = start
                riadky = buf.split(b"\n")
                zvysok = riadky.pop(0) if start > 0 else b""   # prvý kus bloku môže byť koniec dlhšieho riadku
                for riadok in reversed(riadky):
                    if _STATUS_EVENT in riadok:
                        ev = _json.loads(riadok.decode("utf-8"))
                        return {"status": ev.get("status"), "reason": ev.get("reason")}
    except OSError:
        return None
    return None


def hypothesis_states(cache: FileCache | None = None) -> dict[str, dict[str, Any]]:
    """Najlepší stav hypotéz automatu smernice za Python predlohu (`<trh>-<kľúč>[-r2|-p16…]` v registri, bez legacy-*)
    — pre stratégie bez profilu so stavom, aby karta ukázala výsledok testov namiesto „nezmerané“."""
    from tradebot.core.paths import REGISTER_DIR

    out: dict[str, dict[str, Any]] = {}
    for md in sorted(REGISTER_DIR.glob("*.md")):
        h = md.stem
        m = re.match(r"(?:mnq|es|mgc|mym|btc|6e)-([a-z0-9_]+?)(?:-(?:r\d+|p\d+|k\d+|l))*$", h)
        js = md.with_suffix(".jsonl")
        if not m or not js.exists():
            continue
        ev = cache.get("register_status", js, lambda p=js: last_status(p)) if cache is not None else last_status(js)
        if not ev:
            continue
        st = ev.get("status")
        cur = out.get(m.group(1))
        if st and (cur is None or STAV_RANK.get(st, 9) < STAV_RANK.get(cur["stav"], 9)):
            out[m.group(1)] = {"stav": st, "hypothesis": h, "reason": ev.get("reason") or "", "market": h.split("-")[0]}
    return out

def catalog(records: list[dict[str, Any]], load_run, load_trades=None, cache: FileCache | None = None,
            runs_root: Path | None = None, index: Any = None) -> list[dict[str, Any]]:
    """Karta za každú stratégiu registry. `load_run(id)` vráti celý záznam behu (so `series`),
    `load_trades(id)` jeho obchody (na „kde zatvára v R“; bez neho sa nepočíta).

    `cache` (`filecache.FileCache`) = profily, vysvetlivky, analytiky a register sa otvoria, len keď sa zmenili;
    s `runs_root` (adresár behov) aj krivka a R najlepšieho behu. Výsledok je ten istý ako bez cache.
    S `index` (`RunIndex` histórie) nesie stav hypotézy a profilu poznámku §17 (`s17`, SMERNICA §20 bod 5)."""
    by_strategy: dict[str, list[dict[str, Any]]] = {}
    for rec in records:
        by_strategy.setdefault(strategy_of(rec), []).append(rec)

    def cached(kind: str, path: Path, compute):
        return cache.get(kind, path, compute) if cache is not None else compute()

    def run_file(run_id: str, name: str) -> Path | None:
        return Path(runs_root) / run_id / name if cache is not None and runs_root is not None else None

    s17_memo: dict[str, str | None] = {}

    def s17_of(hypothesis: str | None) -> str | None:
        """Poznámka §17 hypotézy z indexu lokálnej histórie pri každom skladaní; stav nemení a do súborov nejde."""
        if index is None or not hypothesis:
            return None
        if hypothesis not in s17_memo:
            from ... import register as rg
            from ...overfit import untestable_s17

            try:
                js = rg._jsonl(hypothesis, None)
                ids = cached("register_runs", js, lambda: [str(r["run"]) for r in rg._lines(hypothesis, None)
                                                           if r.get("run")])
                res = untestable_s17(hypothesis, ids=ids, index=index)
            except (rg.RegisterError, OSError, ValueError):
                res = None
            s17_memo[hypothesis] = res["note"] if res else None
        return s17_memo[hypothesis]

    out = []
    hyp = hypothesis_states(cache)
    import time as _time

    added = strategy_added()
    novy_od = _time.time() - NEW_DAYS * 86400
    for key in vyber.ordered(list(STRATEGIES)):
        spec = STRATEGIES[key]
        runs = by_strategy.get(key, [])
        scored = [(sc, rec) for rec in runs if (sc := _score(rec)) is not None]
        best = max(scored, key=lambda x: x[0])[1] if scored else None

        # najlepší beh každého profilu (podľa mena súboru, behy nesú meno aj cestu)
        best_of_profile: dict[str, tuple[float, dict[str, Any]]] = {}
        for sc, rec in scored:
            stem = _profile_stem((rec.get("settings") or {}).get("profile"))
            if stem and (stem not in best_of_profile or sc > best_of_profile[stem][0]):
                best_of_profile[stem] = (sc, rec)

        profiles = []
        vlastne = set(user_profiles.user_names(key))   # `profile_group` po jednom profile prechádzal adresár zakaždým
        for name, info in vyber.filter_map(key, profile_info(key, cache)).items():
            group = "user" if name in vlastne else "repo"
            hit = best_of_profile.get(name.lower())
            claimed: dict[str, Any] = {}
            best_run = _metrics(hit[1]) if hit else None
            profiles.append({
                "name": name, "group": group, "title": info.get("title") or "",
                "pair": info.get("pair") or "", "timeframe": info.get("timeframe") or "",
                "created": info.get("created") or "",
                "claimed": claimed, "best_run": best_run,
                "robust": info.get("robust"),
                "haircut": profile_haircut(claimed, best_run, info.get("robust")),
                "v2": v2_view(info.get("robust")),
            })
        # poradie profilov počíta server (UI ho len preberá cez `rank`): stav -> PF po haircute (32_A A11)
        profiles.sort(key=lambda p: profile_order(p["v2"], p["name"]))
        for i, p in enumerate(profiles):
            p["rank"] = i
            p["v2"]["s17"] = s17_of(p["v2"]["hypothesis"]) if p["v2"]["stav"] else None

        best_out = None
        if best:
            bid = best["id"]
            rf, tf = run_file(bid, "run.json"), run_file(bid, "trades.json")
            eq = (cache.get("equity", rf, lambda: equity_curve(load_run(bid))) if rf is not None
                  else equity_curve(load_run(bid)))
            rr: dict[str, Any] = {}
            if load_trades:
                rr = (cache.get("realized_r", tf, lambda: realized_r(load_trades(bid))) if tf is not None
                      else realized_r(load_trades(bid)))
            best_out = {**_metrics(best), "profile": _profile_stem((best.get("settings") or {}).get("profile")),
                        "equity": eq, **rr}
        stavy = [p["v2"]["stav"] for p in profiles if p["v2"]["stav"]]
        h = None
        if not stavy:   # kópia (…net, …eod, trhová) berie hypotézy svojej Python predlohy
            # kópia pre iný trh (…es, …mgc, …eur …) berie len hypotézu toho istého trhu
            # (len ak bez prípony ostane iná stratégia — `trendlines`, `ibszones` nie sú kópie pre ES)
            m = re.search(r"(es|mgc|mym|btc|eur|mnq)(?:net|eod|neteod)?$", key)
            trh = ({"eur": "6e"}.get(m.group(1), m.group(1)) if m and key[:m.start()] in STRATEGIES else None)
            for k in (getattr(spec, "base_key", None), getattr(spec, "logic_of", None), key,
                      re.sub(r"(neteod|net|eod|es|mgc|mym|btc|eur|mnq)+$", "", key)):
                if k and k in hyp and (trh is None or hyp[k]["market"] == trh):
                    h = {**hyp[k], "s17": s17_of(hyp[k]["hypothesis"])}
                    break
        out.append({
            "stav": min(stavy, key=lambda s: STAV_RANK.get(s, 9)) if stavy else (h or {}).get("stav"),
            "hyp": h,
            "key": key, "title": spec.title, "csharp": spec.csharp_dir is not None, "selected": vyber.selected(key),
            "added": added.get(key) or None, "is_new": added.get(key, _time.time()) >= novy_od,
            "druh": spec.druh,
            "default_timeframe": spec.default_timeframe, "has_explainer": spec.explainer_path.is_file(),
            "lead": cached("lead", spec.explainer_path, lambda s=spec: explainer_lead(s.explainer())),
            "runs": sum(1 for r in runs if r.get("status") == "done"),
            "last_run": max((r.get("id") or "" for r in runs), default="") or None,
            "best": best_out, "profiles": profiles, "mc": monte_carlo(key, cache),
        })
    if cache is not None:
        cache.flush()
    return out


def _stat(path) -> tuple[int, int]:
    try:
        st = os.stat(path)
    except OSError:
        return (0, 0)
    return (st.st_mtime_ns, st.st_size)


def inputs_key(store) -> tuple | None:
    """Odtlačok všetkého, z čoho sa katalóg skladá: história behov (index), výber stratégií a profilov, súbory
    profilov (repozitár aj vlastné), vysvetlivky, analytiky a register hypotéz. Len `stat` a jeden dopyt do
    indexu — nič sa nečíta. `None` = index nefunguje, katalóg sa necachuje."""
    from tester.checkup import doc_path
    from tradebot.core import paths

    if not store.index.sync():
        return None
    runs = store.index.signature()
    if runs is None:
        return None
    files: list[tuple] = []
    try:   # stav hypotézy z registra (`hypothesis_states`) — denník aj hlavička
        for e in sorted(os.scandir(paths.REGISTER_DIR), key=lambda e: e.name):
            if e.name.endswith((".jsonl", ".md")):
                st = e.stat()
                files.append(("register", e.name, st.st_mtime_ns, st.st_size))
    except OSError:
        pass
    dirs = {str(user_profiles._dir())}
    for key, spec in STRATEGIES.items():
        dirs.add(str(spec.profile_dir))
        files.append((key, _stat(spec.explainer_path), _stat(doc_path(key))))
    for d in sorted(dirs):
        try:
            entries = sorted((e for e in os.scandir(d) if e.name.endswith(".json")), key=lambda e: e.name)
        except OSError:
            continue
        for e in entries:
            try:
                st = e.stat()
            except OSError:
                continue
            files.append((d, e.name, st.st_mtime_ns, st.st_size))
    return (runs, vyber.version(), hash(tuple(files)))


def build(ctx: AppContext) -> APIRouter:
    router = APIRouter()
    store = ctx.store
    #: Posledný zložený katalóg a odtlačok vstupov, z ktorých vznikol. Karta Stratégie ho pýta pri každom
    #: otvorení a skladanie znamenalo celú históriu z indexu, stovky JSON profilov a dokumenty 96 stratégií
    #: (audit M-WEB-3) — teraz sa skladá len vtedy, keď sa niečo z toho zmenilo.
    cache: dict[str, Any] = {"key": None, "value": None}
    cache_lock = threading.Lock()
    #: Odvodené údaje zo súborov (profily, vysvetlivky, analytiky, register, krivky behov) v sqlite vedľa indexu
    #: behov — nové skladanie aj po reštarte webapp otvorí len súbory, ktoré sa zmenili (`filecache`).
    files = FileCache(store.index.path.parent / "files.sqlite3")
    build_lock = threading.Lock()   # dve karty naraz neskladajú katalóg dvakrát

    @router.get("/api/catalog")
    def catalog_view():
        """Všetky stratégie s profilmi a najlepším behom — karta Stratégie."""
        key = inputs_key(store)
        with cache_lock:
            if key is not None and cache["key"] == key:
                return cache["value"]
        with build_lock:
            with cache_lock:
                if key is not None and cache["key"] == key:
                    return cache["value"]
            value = {"strategies": catalog(store.all(), store.get, store.trades, cache=files, runs_root=store.root,
                                         index=store.index)}
            if key is not None:
                with cache_lock:
                    cache["key"], cache["value"] = key, value
        return value

    @router.get("/api/catalog/{key}/report")
    def report_view(key: str, profile: str = ""):
        """Hodnotenie stratégie s profilom — okno po kliknutí na kartu (výkon, analytika, posudok…)."""
        from . import catalog_report as cr

        # len behy tejto stratégie z indexu — celá história na každé otvorenie okna netreba (audit M-WEB-4)
        k = cr.resolve_key(key)
        return cr.report(k, profile, store.of_strategy(k), store.get, store.trades)

    @router.get("/api/catalog/{key}/doc")
    def doc_view(key: str, id: str):
        """Dokument stratégie alebo meranie zo zoznamu `docs` hodnotenia (Markdown)."""
        from . import catalog_report as cr

        k = cr.resolve_key(key)
        return {"id": id, "markdown": cr.read_doc(k, id)}

    return router
