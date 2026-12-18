"""Register pokusov, rozpočet, trezory a zámky podľa SMERNICE V2 (§1, §2, kroky 6 a 8; zadanie U6 a U7).

Prečo: DSR, haircut aj prah t na trezore stoja na tom, **koľko sa toho skúšalo**. Doteraz sa to číslo opisovalo
ručne z rannej tabuľky a obdobia na kontrolu sa pri ladení používali tiež. Tento modul to drží na jednom mieste
v gite (`tester/register/`, cesta v `tradebot.core.paths.REGISTER_DIR`):

    <hypotéza>.md      hlavička — commit PRED prvým behom (dôvod edge, zdroj, štúdie, mriežka, trhy, L, brány…)
    <hypotéza>.jsonl   pokusy, len pridávanie: čas, kľúč, trh, TF, parametre, obdobie, zdroj, git hash kódu, PF,
                       obchody a mesačný PnL
    vaults.json        trezory: počiatočné k trhu (z histórie behov a štúdií), kto a kedy trezor otvoril, zámok WF

Čo sa tu vynucuje (výnimka `RegisterError` = beh sa nespustí):

- **Hľadanie len na L trhu.** Mriežka, hyperopt, ručný beh, plató aj WF nesmú siahnuť na trezor B, rok A ani C
  (`check_search`). Trh sa určí z páru; pár mimo §1 (CFD, akcie, ETH) obmedzenie nemá.
- **Hlavička commitnutá pred prvým pokusom** a so všetkými povinnými časťami.
- **Rozpočet ≤ 300 konfigurácií** na hypotézu (všetky kópie a trhy, aj susedia v plató; WF, štúdia ani legacy sa
  do 300 nerátajú), **≤ 5 voľných parametrov** (bez tých, ktoré hlavička vymenuje ako pevné); strop 10 nových
  hypotéz za štvrťrok na trezor zrušil §15 (6. 12. 2026) — počet je len informácia (`new_in_quarter`).
- **Trezor sa otvára raz na hypotézu** (druhé `open_vault` pre tú istú hypotézu, trh a trezor sa odmietne) a len
  keď je v `vaults.json` spočítané počiatočné k. Každé otvorenie pridá k trezoru +1 za každý kľúč (kópiu rodiny).
- **WF raz na hypotézu** (`lock_wf`).

N pre DSR = počet konfigurácií v registri bez WF (+ odhad legacy a behy štúdie), N_eff = zhluky mesačného PnL
pri |ρ| > 0,5 s podlahou N/50. t_req = Φ⁻¹(1 − 0,025 / k) s úpravami zo smernice.

Príklady:

    python -m tester.register new orb-pondelok              # šablóna hlavičky (vyplniť a commitnúť)
    python -m tester.register check orb-pondelok            # je hlavička v poriadku a commitnutá?
    python -m tester.register status [orb-pondelok]         # N, N_eff, rozpočet, voľné parametre, trezory
    python -m tester.register periods MNQ                   # L, trezor B, rok A, okná L po rokoch
    python -m tester.register k0 [--write]                  # počiatočné k trezorov z histórie behov a štúdií
    python -m tester.register open orb-pondelok MNQ B --keys orb,orbnet   # otvorí trezor (zámok)
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import subprocess
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import NormalDist
from typing import Any, Iterable, Sequence

from tradebot.core.paths import (ARCHIVE_DIR, LEGACY_STATE_DIR, REGISTER_DIR, REGISTER_LEDGER_FILE, REPO, RUNS_DIR,
                                 STRATEGIES_DIR)

__all__ = [
    "RegisterError", "Market", "MARKETS", "YEAR_A", "STUDIES", "SOURCES", "BUDGET", "MAX_FREE_PARAMS",
    "MAX_NEW_PER_QUARTER", "new_in_quarter", "HEADER_SECTIONS",
    "k_eff_of", "vault_t_req", "compute_k_eff", "k_eff_series_path",
    "market_of", "market_of_instrument", "is_proxy", "guard_run", "check_run_request", "check_windows", "default_windows", "periods", "zones", "l_timerange", "l_windows", "check_search",
    "header_path", "header_problems", "header_template", "require_header", "header_markets", "header_fixed",
    "DEVIATIONS_SECTION", "header_deviations", "deviations_of_text", "header_start",
    "attempts", "append", "config_id", "n_trials", "n_eff", "free_params", "status",
    "PUBLISHED_SECTION", "PUBLISHED_LIMITS", "norm_market", "header_market_set", "check_other_market", "header_published", "published_n_of", "open_published", "record_published", "published_lock", "published_lock_committed", "token_spent",
    "load_vaults", "save_vaults", "k_of", "t_req", "open_vault", "lock_wf", "initial_k",
    "events", "append_event", "open_year_a", "header_flags", "header_limits", "measure_regime", "regime_line", "context",
    "monthly_by_config", "full_months", "year_a_timerange", "record_year_a", "record_other_market", "sign",
    "KROK10_SECTION", "header_krok10", "check_krok10", "VERDICTS", "family_root", "family_n", "header_family",
    "C_FROM", "C_LIST_MAX", "c_list", "set_c_list", "header_c_eval", "C_SECTION", "research_variants",
]


class RegisterError(RuntimeError):
    """Pokus alebo otvorenie trezoru, ktoré smernica nedovolí."""


# -- §1 rozdelenie dát ------------------------------------------------------- #

@dataclass(frozen=True)
class Market:
    """Pevné rozdelenie jedného trhu (§1). Dátumy vrátane oboch koncov, ISO."""

    name: str
    L: tuple[str, str]
    B: tuple[str, str]
    #: walk-forward: učenie a test v mesiacoch, posun = test
    wf: tuple[int, int]


#: Rok A je na všetkých trhoch spálený (len negatívna kontrola); C = nové dáta od commitu hraníc (`c_from`
#: vo `vaults.json`, kým tam nie je, trezor C sa neotvorí).
YEAR_A = ("2025-09-04", "2026-09-03")

MARKETS: dict[str, Market] = {m.name: m for m in (
    Market("ES", ("2015-01-01", "2025-09-03"), ("2010-06-06", "2014-12-31"), (24, 6)),
    Market("6E", ("2016-01-03", "2021-09-30"), ("2021-10-01", "2025-09-03"), (24, 6)),
    Market("MNQ", ("2019-05-05", "2022-09-30"), ("2022-10-01", "2025-09-03"), (18, 6)),
    Market("MYM", ("2019-06-02", "2022-09-30"), ("2022-10-01", "2025-09-03"), (18, 6)),
    Market("BTC", ("2019-09-08", "2022-09-30"), ("2022-10-01", "2025-09-03"), (18, 6)),
    Market("MGC", ("2023-01-01", "2025-09-03"), ("2020-01-01", "2022-12-31"), (18, 6)),
)}

#: pár (ako ho píše `--pair`) -> trh §1. BTC spot je ten istý podklad ako perp, preto tiež BTC (prísnejšie).
_PAIRS = {
    "ES/USD": "ES", "MES/USD": "ES", "6E/USD": "6E", "MNQ/USD": "MNQ", "MYM/USD": "MYM", "MGC/USD": "MGC",
    "BTC/USDT:USDT": "BTC", "BTC/USDT": "BTC",
}

#: Náhradné nástroje toho istého podkladu (CFD Dukascopy, Coinbase, IBKR…) -> trh §1. Rovnaký podklad v rovnakom
#: čase = ten istý trezor (32_A A3): hľadanie na NAS100 2022–25 by trezor MNQ videlo rovnako ako beh na MNQ.
#: ETH perp/spot je 8c príbuzný trh BTC — smie len na L BTC (8c „len na L druhého trhu“), preto tiež BTC.
_PROXIES = {
    "NAS100/USD": "MNQ", "US100/USD": "MNQ", "US100.CASH": "MNQ", "NQ/USD": "MNQ",
    "US500/USD": "ES", "US500.CASH": "ES", "SPX500/USD": "ES",
    "DJ30/USD": "MYM", "US30/USD": "MYM", "US30.CASH": "MYM", "YM/USD": "MYM",
    "XAU/USD": "MGC", "XAUUSD": "MGC", "GC/USD": "MGC",
    "EURUSD/USD": "6E", "EUR/USD": "6E", "EURUSD": "6E",
    "BTC/USD": "BTC", "BTC-USD": "BTC", "BTCUSD": "BTC",
    "ETH/USDT:USDT": "BTC", "ETH/USDT": "BTC", "ETH/USD": "BTC", "ETH-USD": "BTC",
}


#: Štúdie a prieskumy z §1 (iCloud), ktoré videli obdobia trhov: (meno, trh, od, do). Do k trezoru sa ráta
#: každá ako jedna hypotéza na každom trezore, ktorého obdobie videla. Triedenie starých rokov (26. 11.) tu nie
#: je — jeho behy sú v histórii behov a rátajú sa ako kľúče rodín.
STUDIES: tuple[tuple[str, str, str, str], ...] = (
    ("SP500-ES", "ES", "2019-01-01", "2026-09-03"),
    ("EUR-PRIESKUM", "6E", "2016-01-01", "2026-09-03"),
    ("NASDAQ-STUDIUM", "MNQ", "2019-01-01", "2026-09-03"),
    ("prieskum nocpon", "MNQ", "2019-01-01", "2026-09-03"),
    ("ZLATO-PRIESKUM", "MGC", "2011-01-01", "2026-09-30"),
    ("BTC-PRIESKUM", "BTC", "2019-09-01", "2026-09-30"),
    ("KLZAKY-STUDIA", "ES", "2016-01-01", "2026-09-03"),
    ("KLZAKY-STUDIA", "MGC", "2016-01-01", "2026-09-03"),
    ("KLZAKY-STUDIA", "MNQ", "2019-01-01", "2026-09-03"),
    ("KLZAKY-STUDIA", "MYM", "2019-01-01", "2026-09-03"),
    ("KLZAKY-STUDIA", "BTC", "2019-01-01", "2026-09-03"),
)


#: Referenčné okná ladenia (`tester/hyperopt.py`, `glsearch`, `checkup`) 10/2021–9/2026 videli na všetkých trhoch
#: všetky legacy rodiny (§1) -> trezor, ktorý do nich zasahuje, dostane do k všetky kľúče registra (prísny horný odhad).
REFERENCE_SPAN = ("2021-10-01", "2026-09-03")

#: Triedenie starých rokov (26. 11. 2026, 11 rodín): trh -> (od, do). Jeho behy bežali na Mac mini a v histórii
#: nemusia byť všetky, preto sa do k ráta najmenej týchto 11 rodín.
TRIEDENIE = {"ES": ("2010-07-01", "2021-09-30"), "MNQ": ("2019-01-01", "2021-09-30"),
             "MYM": ("2019-01-01", "2021-09-30"), "MGC": ("2020-01-01", "2021-09-30")}
TRIEDENIE_FAMILIES = 11


def _d(s: str) -> date:
    s = s.strip()
    return date.fromisoformat(s) if "-" in s else datetime.strptime(s, "%Y%m%d").date()


def _ymd(d: date) -> str:
    return d.strftime("%Y%m%d")


#: CFD a iné náhradné symboly pre „## Trhy“ (kľúče `_PROXIES` aj ich časť pred „/“), dlhšie skôr; bez ETH
_CFD_SYMBOLS = tuple(sorted({s for k in (*_PROXIES, *_PAIRS) if not k.startswith("ETH")   # 60_C L3: aj MES
                             for s in (k, k.split("/")[0]) if s not in MARKETS}, key=lambda s: (-len(s), s)))


def market_of(pair: str | None) -> str | None:
    """Trh §1 pre pár — aj pre náhradný nástroj toho istého podkladu (CFD, Coinbase, ETH ako 8c BTC), inak None
    (akcie, syntetické dáta, iné komodity: pre ne smernica rozdelenie nemá)."""
    if not pair:
        return None
    p = pair.strip().upper()
    if p in MARKETS:
        return p
    return _PAIRS.get(p) or _PROXIES.get(p)


def is_proxy(pair: str | None) -> bool:
    """Pár je náhradný nástroj trhu §1 (CFD, iný zdroj, ETH), nie súbor trhu — trezor sa na ňom neotvára."""
    return bool(pair) and pair.strip().upper() in _PROXIES     # type: ignore[union-attr]


#: kľúč nástroja natívneho hyperoptu (`tester.native_hyperopt.INSTRUMENTS`) -> trh §1
_INSTRUMENTS = {"mnq": "MNQ", "mnq_databento": "MNQ", "mym_databento": "MYM", "es_databento": "ES",
                "mgc_databento": "MGC", "6e_databento": "6E", "btcusdt_binance": "BTC", "btcusdt_binance_spot": "BTC",
                # náhradné nástroje toho istého podkladu (32_A A3)
                "nas100_dukascopy": "MNQ", "us500_dukascopy": "ES", "dj30_dukascopy": "MYM", "xau_dukascopy": "MGC",
                "eurusd_dukascopy": "6E", "btc_dukascopy": "BTC", "btcusd_coinbase": "BTC",
                "ethusdt_binance": "BTC", "ethusdt_binance_spot": "BTC", "eth_dukascopy": "BTC"}

#: trh §1 -> nástroj s 1m sviečkami (meranie iného režimu)
MARKET_INSTRUMENT = {"MNQ": "mnq_databento", "MYM": "mym_databento", "ES": "es_databento", "MGC": "mgc_databento",
                     "6E": "6e_databento", "BTC": "btcusdt_binance"}


def market_of_instrument(key: str | None) -> str | None:
    return _INSTRUMENTS.get((key or "").strip().lower())


def periods(market: str, vaults: dict[str, Any] | None = None) -> dict[str, tuple[date, date] | None]:
    """L, B, A a C trhu ako (od, do) vrátane. C je None, kým nie je vo `vaults.json` `c_from`."""
    m = MARKETS[market]
    c_from = ((vaults or {}).get("markets", {}).get(market) or {}).get("c_from")
    return {"L": (_d(m.L[0]), _d(m.L[1])), "B": (_d(m.B[0]), _d(m.B[1])), "A": (_d(YEAR_A[0]), _d(YEAR_A[1])),
            "C": (_d(c_from), date(9999, 12, 31)) if c_from else None}


def _span(timerange: str) -> tuple[date, date]:
    """Freqtrade `YYYYMMDD-YYYYMMDD` (koniec bez) -> (od, do) vrátane."""
    a, _, b = timerange.strip().partition("-")
    if not a or not b:
        raise RegisterError(f"obdobie {timerange!r} nemá tvar YYYYMMDD-YYYYMMDD")
    return _d(a), _d(b) - timedelta(days=1)


def zones(timerange: str, market: str) -> list[str]:
    """Ktorých častí rozdelenia sa obdobie dotkne: L, B, A, C (všetko po roku A) a `mimo` (pred dátami §1)."""
    od, do = _span(timerange)
    p = periods(market)
    out = [z for z in ("L", "B", "A") if od <= p[z][1] and do >= p[z][0]]   # type: ignore[index]
    if do > p["A"][1]:                                                         # type: ignore[index]
        out.append("C")
    first = min(p["L"][0], p["B"][0])                                          # type: ignore[index]
    if od < first:
        out.append("mimo")
    return out


def l_timerange(market: str) -> str:
    m = MARKETS[market]
    return f"{_ymd(_d(m.L[0]))}-{_ymd(_d(m.L[1]) + timedelta(days=1))}"


def l_windows(market: str) -> list[str]:
    """L po rokoch od začiatku L (posledné okno kratšie) — náhrada piatich referenčných okien pre `checkup`."""
    m = MARKETS[market]
    od, koniec = _d(m.L[0]), _d(m.L[1]) + timedelta(days=1)
    out = []
    while od < koniec:
        try:
            do = od.replace(year=od.year + 1)
        except ValueError:            # 29. 2.
            do = od.replace(year=od.year + 1, day=28)
        if (koniec - do).days < 120:   # zvyšok pod 4 mesiace pridať k poslednému roku
            do = koniec
        do = min(do, koniec)
        out.append(f"{_ymd(od)}-{_ymd(do)}")
        od = do
    return out


def check_search(timerange: str, pair: str | None, what: str = "hľadanie") -> None:
    """Hľadanie (mriežka, hyperopt, ručný pokus, plató, WF, checkup) smie len na L trhu (§2, U6.5)."""
    market = market_of(pair)
    if market is None:
        return
    z = zones(timerange, market)
    if z != ["L"]:
        bad = ", ".join(x for x in z if x != "L")
        raise RegisterError(f"{what} {timerange} na {market} siaha mimo L ({bad}). L {market} je {l_timerange(market)}; "
                            f"trezor sa púšťa len `--vault`, rok A je len kontrola (SMERNICA V2 §1)")


def check_run_request(timerange: str | None, pair: str | None, info: dict[str, Any] | None = None, *,
                      peek: bool = False, keys: Sequence[str] = (), note: str = "", root: Path | None = None,
                      local_peeks: bool = True, consume: bool = False, config: str | None = None,
                      lock_committed: Any = None, home_config: str | None = None,
                      run_id: str | None = None, run_config: str | None = None) -> dict[str, Any] | None:
    """Overí beh, ktorý prišiel zvonka (webapp API, hub), **sám** — `register_info` z klienta sa neberie na slovo
    (41_C3 C3-6). `info` = {hypothesis, vault, year_a, other_market, peek_id} z `cli run`:

    - `vault` -> otvorenie trezoru hypotézy musí byť v tomto registri a obdobie = obdobie otvorenia,
    - `year_a` -> hlavička hypotézy a presne rok A, `other_market` / `hypothesis` -> hlavička a L trhu,
    - `peek_id` -> pozretie musí byť zapísané v tomto `vaults.json` (to isté obdobie a pár) a **nepoužité**;
      `consume=True` (jediné miesto zaradenia behu, `BacktestRunner.submit`) ho označí ako použité, takže jedno
      spálenie = jeden beh (prehratie starého behu nové pozretie potrebuje); `local_peeks=False` (hub: iný klon)
      ho prijme a vráti, aby si ho volajúci zapísal sám,
    - inak obyčajný beh = `guard_run` (s `peek` zapíše spálenie).

    `config` = odtlačok parametrov, ako ich beh zadal (tak ho počíta aj otvorenie, `cli run`), a porovnáva sa s ním;
    `run_config` = odtlačok parametrov, s ktorými beh naozaj pobeží (riziko testu §17 natvrdo, `BacktestRunner.submit`)
    a s ktorými sa uloží — ten ide do udalosti `vault_run` / `year_a_run` / `published_run`, lebo vyhodnotenie ho
    počíta z parametrov uloženého behu. None = `config`."""
    info = info or {}
    hyp = info.get("hypothesis")
    if info.get("vault") or info.get("year_a") or info.get("published"):
        # trezor / rok A / publikovaný test: obdobie z otvorenia, jednorazový token behu a tá istá konfigurácia ako
        # pri otvorení (41_C3 C3-19) — po otvorení sa nedá skúšať viac konfigurácií a vybrať najlepšiu
        if info.get("published") and not local_peeks:
            raise RegisterError("publikovaný test sa púšťa len lokálne (token je v registri klonu), nie cez hub")
        if info.get("vault"):
            guard_run(timerange, pair, hypothesis=hyp, vault=info["vault"], root=root)
        elif info.get("published"):
            guard_run(timerange, pair, hypothesis=hyp, published=True, root=root)
        else:
            guard_run(timerange, pair, hypothesis=hyp, year_a=True, root=root)
        data = load_vaults(root)
        if info.get("vault"):
            o = _opened_in(data, hyp, market_of(pair) or "", info["vault"])
            what = f"trezor {market_of(pair)} {info['vault']}"
        elif info.get("published"):
            o = (data.get("published") or {}).get(hyp)
            what = "publikovaný test"
        else:
            o = (data.get("year_a") or {}).get(hyp)
            what = "rok A"
        if o is None:
            raise RegisterError(f"hypotéza {hyp}: {what} nie je otvorený")
        if not info.get("run_token") or info.get("run_token") != o.get("run_token"):
            flag = "vault" if info.get("vault") else ("published" if info.get("published") else "year-a")
            raise RegisterError(f"hypotéza {hyp}: {what} — beh bez platného tokenu otvorenia (len `cli run "
                                f"--hypothesis … --{flag}`)")
        if o.get("run_token_used"):
            raise RegisterError(f"hypotéza {hyp}: {what} už bežal ({o['run_token_used']}, beh {o.get('run')}) — "
                                "druhý beh = nová hypotéza")
        spent = token_spent(o.get("run_token"), root)
        if spent:   # 47_B D2: vaults.json vrátený na verziu pred behom (git checkout) druhý beh nepustí
            raise RegisterError(f"hypotéza {hyp}: {what} už bežal ({spent.get('time')}, beh {spent.get('run')}, "
                                f"{spent.get('where')}) — vrátený vaults.json token neobnoví; druhý beh = nová hypotéza")
        if info.get("published") and info.get("source") not in (None, "manual"):
            raise RegisterError(f"hypotéza {hyp}: publikovaný test je ručný beh (zdroj {info['source']} nie)")
        if o.get("config_id") and config is not None and config != o["config_id"]:
            raise RegisterError(f"hypotéza {hyp}: {what} — konfigurácia behu nie je tá, s ktorou sa otvoril")
        if info.get("published") and not (lock_committed or published_lock_committed)(hyp, root):
            # každá cesta behu (CLI, webapp API, BacktestRunner.submit) — 46_C D3
            raise RegisterError(f"hypotéza {hyp}: zámok publikovaného testu nie je commitnutý (vaults.json) — commit "
                                "a push pred behom")
        if consume:
            o["run_token_used"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            o["run"] = run_id
            save_vaults(data, root)                   # najprv zámok: zlyhaný zápis token nespáli (49_A F8)
            if info.get("vault"):
                row = append_event(hyp, "vault_run", {"market": market_of(pair), "vault": info["vault"], "run": run_id,
                                                      "timerange": timerange, "config_id": run_config or config or o.get("config_id"),
                                                      "keys": o.get("keys")}, root)
            elif info.get("published"):
                row = append_event(hyp, "published_run", {"market": market_of(pair), "run": run_id,
                                                          "timerange": timerange, "config_id": run_config or config or o.get("config_id"),
                                                          "keys": o.get("keys")}, root)
            else:
                row = append_event(hyp, "year_a_run", {"run": run_id, "timerange": timerange,
                                                       "config_id": run_config or config or o.get("config_id")}, root)
            _ledger_add({"kind": "run", "hypothesis": hyp, "lock": _lock_key(info, pair), "run_token": o["run_token"],
                         "run": run_id, "time": o["run_token_used"], "event_row": row}, root)
        return None
    if hyp and timerange:
        require_header(hyp, root)
        check_search(timerange, pair, "8c" if info.get("other_market") else "pokus")   # ETH = L BTC (market_of)
        home = info.get("other_market")
        check_krok10(hyp, config=config, source=info.get("source"), other_market=bool(home), root=root)  # 68_C C2
        if home:
            check_other_market(hyp, pair, home, root)                             # 49_A F6, 53_C H1, 54_A I1
        if _is_published(hyp, root):                  # 47_B D8: odmietnuť pred behom, nie až pri zápise pokusu
            if not home and info.get("source") not in (None, "manual"):
                raise RegisterError(f"hypotéza {hyp} je publikovaná (bez hľadania) — zdroj {info['source']} sa nepripúšťa")
            jedna = _sole_config(attempts(hyp, root))
            mine = home_config if home else config
            if jedna is not None and mine is not None and mine != jedna:
                raise RegisterError(f"hypotéza {hyp} je publikovaná: má jednu konfiguráciu (krok 3); iné parametre "
                                    "alebo TF = nová hypotéza" + (" (8c len s parametrami domáceho trhu)" if home else ""))
        return None
    pid = info.get("peek_id")
    if pid:
        if not local_peeks:
            return {"id": pid, "timerange": timerange, "pair": pair, "remote": True}
        m = market_of(pair)
        data = load_vaults(root)
        for x in ((data.get("markets") or {}).get(m or "") or {}).get("peeks") or []:
            if x.get("id") == pid and x.get("timerange") == timerange and x.get("pair") == pair:
                if x.get("used"):
                    raise RegisterError(f"pozretie {pid} už bolo použité ({x['used']}) — ďalší beh = nové --peek")
                if consume:
                    x["used"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    save_vaults(data, root)
                return x
        raise RegisterError(f"pozretie {pid} nie je zapísané vo vaults.json pre {pair} {timerange}")
    return guard_run(timerange, pair, peek=peek, keys=keys, note=note, root=root)


def check_windows(windows: Iterable[str], market: str | None, what: str = "hľadanie") -> None:
    """`check_search` pre každé okno; `market` je trh §1 (alebo None = bez obmedzenia)."""
    if market is None:
        return
    for w in windows:
        check_search(w, market, what)


def guard_run(timerange: str | None, pair: str | None, *, hypothesis: str | None = None, vault: str | None = None,
              year_a: bool = False, peek: bool = False, keys: Sequence[str] = (), note: str = "",
              root: Path | None = None, today: date | None = None, published: bool = False) -> dict[str, Any] | None:
    """Smie obyčajný beh (cli run, webapp, hub) na toto obdobie? (32_A A3b)

    - celé na L trhu (alebo pred dátami §1) alebo trh mimo §1 -> áno (None),
    - `vault` -> len beh otvoreného trezoru hypotézy presne na jeho obdobie,
    - `year_a` -> len kontrola roka A hypotézy s hlavičkou, presne na rok A,
    - `peek` -> výslovné pozretie: zapíše sa do `vaults.json` ako spálenie (trezor B: +1 do k za každý kľúč),
    - `published` -> len beh otvoreného publikovaného testu hypotézy presne na jeho okne a trhu (§7 T6),
    - inak `RegisterError`. Vráti zapísané spálenie (alebo None)."""
    market = market_of(pair)
    if published:
        if not hypothesis:
            raise RegisterError("publikovaný test potrebuje --hypothesis")
        o = (load_vaults(root).get("published") or {}).get(hypothesis)
        if o is None:
            raise RegisterError(f"hypotéza {hypothesis}: publikovaný test nie je otvorený (cli run --hypothesis … --published)")
        if timerange != o.get("timerange") or market != o.get("market"):
            raise RegisterError(f"publikovaný test {hypothesis} je {o.get('market')} {o.get('timerange')}, nie {market} {timerange}")
        return None
    if market is None or not timerange:
        return None
    z = [x for x in zones(timerange, market) if x != "mimo"]
    if not z or z == ["L"]:
        return None
    if vault:
        if not hypothesis:
            raise RegisterError("beh trezoru potrebuje hypotézu")
        o = opening(hypothesis, market, vault, root)
        if o is None:
            raise RegisterError(f"hypotéza {hypothesis} trezor {market} {vault} neotvorila (python -m tester.register open)")
        if timerange != o.get("timerange", timerange):
            raise RegisterError(f"beh trezoru {timerange} nie je obdobie otvorenia {o.get('timerange')}")
        return None
    if year_a:
        if not hypothesis:
            raise RegisterError("kontrola roka A potrebuje --hypothesis")
        require_header(hypothesis, root)
        if timerange != year_a_timerange():
            raise RegisterError(f"kontrola roka A je presne {year_a_timerange()}, nie {timerange}")
        return None
    bad = ", ".join(z)
    if not peek:
        raise RegisterError(
            f"beh {timerange} na {market} ({pair}) siaha na {bad} — trezor sa púšťa len `--hypothesis … --vault`, rok A "
            f"len `--hypothesis … --year-a`; výslovné pozretie `--peek` sa zapíše ako spálenie (SMERNICA V2 §1)")
    data = load_vaults(root)
    m = data.setdefault("markets", {}).setdefault(market, {})
    rec = {"id": uuid.uuid4().hex[:12], "date": (today or date.today()).isoformat(), "timerange": timerange,
           "pair": pair, "zones": z, "keys": sorted({k for k in keys if k}) or ["?"], "note": note[:200]}
    m.setdefault("peeks", []).append(rec)
    save_vaults(data, root)
    return rec


def default_windows(market: str | None, fallback: Sequence[str]) -> list[str]:
    """Okná hľadania a analytiky: L trhu po rokoch; pre trh mimo §1 `fallback` **bez roka A a všetkého po ňom**
    (rok A je všade len negatívna kontrola, §1 — 32_A A17)."""
    if market:
        return l_windows(market)
    a0 = _d(YEAR_A[0])
    return [w for w in fallback if _span(w)[1] < a0]


# -- hlavička hypotézy ------------------------------------------------------- #

#: Povinné časti hlavičky (nadpisy `## …`); každá musí mať obsah. `## Pevné parametre` a `## Výnimka` sú voliteľné.
HEADER_SECTIONS = ("Dôvod edge", "Zdroj", "Štúdie a výskumy", "Mriežka", "Trhy", "Obdobie L", "Hranice brán",
                   "Typ vstupu a filter IBS + pin bar")

_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_PLACEHOLDER = re.compile(r"^\s*(…|\.\.\.|TODO|_\(.*\)_)\s*$", re.I)


def _name(hypothesis: str) -> str:
    if not _NAME.match(hypothesis or ""):
        raise RegisterError(f"meno hypotézy {hypothesis!r}: malé písmená, číslice, - a _")
    return hypothesis


def header_path(hypothesis: str, root: Path | None = None) -> Path:
    return Path(root or REGISTER_DIR) / f"{_name(hypothesis)}.md"


def _sections(text: str) -> dict[str, str]:
    out: dict[str, list[str]] = {}
    cur = None
    for line in text.splitlines():
        if line.startswith("## "):
            cur = line[3:].strip()
            out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def header_problems(text: str) -> list[str]:
    """Čo hlavičke chýba (prázdny zoznam = v poriadku)."""
    s = _sections(text)
    problems = []
    for name in HEADER_SECTIONS:
        body = s.get(name)
        if body is None:
            problems.append(f"chýba časť „## {name}“")
        elif not body or all(_PLACEHOLDER.match(x) or not x.strip() for x in body.splitlines()):
            problems.append(f"časť „## {name}“ je prázdna")
    if s.get("Trhy") and not _markets_in(s["Trhy"]):
        problems.append("v „## Trhy“ nie je žiadny trh (ES, 6E, MNQ, MYM, BTC, MGC alebo CFD symbol)")
    try:
        _published_of_text(text)
    except RegisterError as e:
        problems.append(str(e))
    try:
        dev = deviations_of_text(text)
    except RegisterError as e:
        problems.append(str(e))
    else:
        grid = _grid_of_text(s.get("Mriežka", ""))
        for name, d in dev.items():
            if name in grid and not _grid_has(grid[name], d["value"]):
                problems.append(f"„## {DEVIATIONS_SECTION}“: {name} = {d['value']} je aj voľné pole „## Mriežka“ — "
                                "odchýlka je jej stred, musí byť v rozsahu a na kroku mriežky")
    return problems


#: Strojovo čitateľné odchýlky profilu východiska od ZAKLADu (96_A N1): riadky „`pole` = hodnota — dôvod“.
#: Automat smernice z nich vyrobí profil východiska (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta.
#: Odchýlka s „[cena]“ v dôvode je cenové pole — v 8c sa prepočíta pomerom ZAKLAD_<trh> ako ostatné body.
DEVIATIONS_SECTION = "Odchýlky od ZAKLADu"
_DEV_LINE = re.compile(r"^\s*(?:[-*]|\d+\.)\s+`([A-Za-z_][A-Za-z0-9_]*)`\s*=\s*(.+?)(?:\s+[—–]\s+(.*))?\s*$")


def _dev_value(raw: str) -> Any:
    t = raw.strip().strip("`").strip()
    if t.lower() in ("true", "false"):
        return t.lower() == "true"
    if re.fullmatch(_NUM, t):
        x = _num(t)
        return int(x) if re.fullmatch(r"-?\d+", t) else x
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'":
        t = t[1:-1]
    return t


def deviations_of_text(text: str) -> dict[str, dict[str, Any]]:
    """„## Odchýlky od ZAKLADu“: `{pole: {value, why, price}}`; bez časti prázdne (správanie ako pred 96_A)."""
    body = _sections(text).get(DEVIATIONS_SECTION)
    if body is None:
        return {}
    out: dict[str, dict[str, Any]] = {}
    for line in body.splitlines():
        if not re.match(r"^\s*(?:[-*]|\d+\.)\s", line):                  # odrážka = odchýlka, ostatné je výklad
            continue
        m = _DEV_LINE.match(line)
        if not m:
            raise RegisterError(f"„## {DEVIATIONS_SECTION}“: riadok {line.strip()[:60]!r} nie je „`pole` = hodnota — dôvod“")
        name, why = m.group(1), (m.group(3) or "").strip()
        if name in out:
            raise RegisterError(f"„## {DEVIATIONS_SECTION}“: {name} je dvakrát")
        if not why:
            raise RegisterError(f"„## {DEVIATIONS_SECTION}“: {name} nemá dôvod (… — dôvod)")
        out[name] = {"value": _dev_value(m.group(2)), "why": why, "price": "[cena]" in why}
    if not out:
        raise RegisterError(f"„## {DEVIATIONS_SECTION}“ je prázdna (bez odchýlok časť vynechaj)")
    return out


def header_deviations(hypothesis: str, root: Path | None = None) -> dict[str, dict[str, Any]]:
    return deviations_of_text(header_path(hypothesis, root).read_text(encoding="utf-8"))


def header_start(hypothesis: str, root: Path | None = None) -> dict[str, Any] | None:
    """Profil východiska = ZAKLAD z „## Východisko“ + odchýlky; bez odchýlok None (východisko je ZAKLAD)."""
    dev = header_deviations(hypothesis, root)
    base = header_base(hypothesis, root)
    if not dev or base is None or not base.exists():
        return None
    prof = json.loads(base.read_text(encoding="utf-8"))
    prof.update({k: d["value"] for k, d in dev.items()})
    return prof


def _same_profile(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Rovnaký profil bez ohľadu na komentár a titulok (agent dostane profil východiska ako súbor `{in}/…`)."""
    skip = ("_comment", "_title")
    return ({k: v for k, v in a.items() if k not in skip} == {k: v for k, v in b.items() if k not in skip})


def _markets_in(text: str) -> list[str]:
    found = [m for m in MARKETS if re.search(rf"(?<![A-Za-z0-9]){re.escape(m)}(?![A-Za-z0-9])", text)]
    # 56_C J1: trhy §1 aj CFD naraz; 58_C K1: všetky náhradné symboly z `_PROXIES` (aj bez „/USD“), bez ohľadu na
    # veľkosť písmen — „MNQ, DJ30“ je aj MYM. ETH sa nepočíta (je 8c príbuzný trh BTC, nie jeho náhrada)
    # 60_C L1: bodka na konci vety symbol neruší, L2: hranica pozná diakritiku a veľké písmená sa vyžadujú
    # (okrem „.cash“), aby „európsky“ alebo „gc“ nepridali trh
    cfd = [s for s in _CFD_SYMBOLS if re.search(_symbol_re(s), text)]
    return found + [c for c in cfd if c not in found]


def _symbol_re(s: str) -> str:
    """Hranica pozná diakritiku a bodku na konci vety; krátke dvojznačné symboly (EUR, GC, NQ, YM, XAU, MES) len
    veľkými písmenami, dlhšie bez ohľadu na ne (62_C M1: „us500.cash“ je ES)."""
    body = re.escape(s) if len(s) <= 3 else f"(?i:{re.escape(s)})"
    return rf"(?<![\w.]){body}(?![\w]|\.\w)"


def header_markets(hypothesis: str, root: Path | None = None) -> list[str]:
    text = header_path(hypothesis, root).read_text(encoding="utf-8")
    return _markets_in(_sections(text).get("Trhy", ""))


def norm_market(x: str | None) -> str:
    """Trh §1 pre symbol, pár alebo CFD (`NAS100`, `US100.cash` -> MNQ), inak symbol veľkými písmenami."""
    s = str(x or "")
    return market_of(s) or market_of(f"{s}/USD") or s.upper()


def header_market_set(hypothesis: str, root: Path | None = None) -> set[str]:
    """Trhy z „## Trhy“ normalizované na trh §1 (54_A I2); bez hlavičky RegisterError (I4)."""
    try:
        return {norm_market(m) for m in header_markets(hypothesis, root)}
    except FileNotFoundError:
        raise RegisterError(f"hypotéza {hypothesis} nemá hlavičku") from None


def check_other_market(hypothesis: str, pair: str | None, home: str, root: Path | None = None) -> None:
    """8c (53_C H1, 54_A I1): domovský trh je trh z hlavičky a beh ide na trh, ktorý **nie je** v hlavičke —
    trhy hlavičky sa ladili, ich L nie je negatívny test. ETH pár je 8c príbuzný trh BTC (`market_of` dá BTC)."""
    trhy = header_market_set(hypothesis, root)
    h = norm_market(home)
    if h not in trhy:
        raise RegisterError(f"8c: domovský trh {home} nie je v hlavičke hypotézy {hypothesis} („## Trhy“)")
    if h == "BTC" and str(pair or "").upper().startswith("ETH"):
        return                                                             # ETH perp = 8c príbuzný trh BTC
    m = market_of(pair)
    if m == h:
        raise RegisterError(f"8c ide na inom trhu než {home} — beh na domácom trhu je pokus bez --other-market")
    if m in trhy:
        raise RegisterError(f"8c: trh {m} je v hlavičke hypotézy {hypothesis} („## Trhy“) — jeho L sa ladil, "
                            "8c ide na trh mimo hlavičky")


def header_fixed(hypothesis: str, root: Path | None = None) -> set[str]:
    """Parametre, ktoré hlavička vyberá vopred (typ vstupu, IBS, pin bar…) — do 5 voľných sa nerátajú."""
    p = header_path(hypothesis, root)
    if not p.exists():
        return set()
    body = _sections(p.read_text(encoding="utf-8")).get("Pevné parametre", "")
    return set(re.findall(r"`([A-Za-z_][A-Za-z0-9_]*)`", body))


_GRID_ITEM = re.compile(r"^\s*\d+\.\s+`([A-Za-z_][A-Za-z0-9_]*)`(.*)$")
_NUM = r"-?\d+(?:[.,]\d+)?"


def _num(x: str) -> float:
    return float(x.replace(",", "."))


def header_grid(hypothesis: str, root: Path | None = None) -> dict[str, dict[str, Any]]:
    """Voľné polia z „## Mriežka“ (číslované položky): `{pole: {choices} | {low, high, step, unit} | {}, text}`.
    Text položky ostáva v `text` (väzby „= `x`“ / „spolu so `x`“ si číta `check_hyperopt`)."""
    return _grid_of_text(_sections(header_path(hypothesis, root).read_text(encoding="utf-8")).get("Mriežka", ""))


def _grid_has(item: dict[str, Any], value: Any) -> bool:
    """Hodnota je v položke mriežky (zoznam, alebo rozsah na kroku)."""
    if item.get("choices"):
        return _in_grid(value, item["choices"])
    if item.get("low") is None:
        return True
    try:
        v = float(value)
    except (TypeError, ValueError):
        return False
    if not item["low"] - 1e-9 <= v <= item["high"] + 1e-9:
        return False
    st = item.get("step")
    return not st or abs((v - item["low"]) / st - round((v - item["low"]) / st)) < 1e-6


def _grid_of_text(body: str) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for line in body.splitlines():
        m = _GRID_ITEM.match(line)
        if not m:
            continue
        name, rest = m.group(1), m.group(2)
        item: dict[str, Any] = {"text": rest}
        if (c := re.match(r"^\s*\{([^}]*)\}", rest)):
            item["choices"] = [x.replace("*", "").strip() for x in c.group(1).split(",") if x.strip()]
        elif (r := re.match(rf"^\s*({_NUM})\s*[–-]\s*({_NUM})\s*([a-z]+)?", rest)):
            item.update(low=_num(r.group(1)), high=_num(r.group(2)),
                        unit=r.group(3) if r.group(3) in ("abs", "atr", "ticks", "pct") else None)
            k = re.search(rf"krok\s+({_NUM})", rest)
            item["step"] = _num(k.group(1)) if k else None
        out[name] = item
    return out


def header_ties(hypothesis: str, root: Path | None = None) -> set[frozenset[str]]:
    """Väzby polí z „## Mriežka“: položka `x` = `y` alebo `x` … spolu so `y` (ladia sa ako jeden parameter)."""
    grid = header_grid(hypothesis, root)
    out: set[frozenset[str]] = set()
    for name, item in grid.items():
        t = item["text"]
        for other in re.findall(r"`([A-Za-z_][A-Za-z0-9_]*)`", t):
            if other != name and other in grid and (re.match(r"^\s*=", t) or "spolu" in t):
                out.add(frozenset((name, other)))
    return out


def header_requires_rr(hypothesis: str, root: Path | None = None) -> bool:
    body = _sections(header_path(hypothesis, root).read_text(encoding="utf-8")).get("Mriežka", "")
    return bool(re.search(r"väzba\s+RR", body, re.I))


def header_base(hypothesis: str, root: Path | None = None) -> Path | None:
    """Profil východiska z „## Východisko“ (prvá cesta k `.json` v spätných úvodzovkách)."""
    sec = _sections(header_path(hypothesis, root).read_text(encoding="utf-8"))
    body = next((v for k, v in sec.items() if k.startswith("Východisko")), "")
    m = re.search(r"`([^`]+\.json)`", body)
    return (REPO / m.group(1)) if m else None


def _in_grid(value: Any, choices: Sequence[str]) -> bool:
    for c in choices:
        if str(value).lower() == c.lower():
            return True
        try:
            if abs(float(value) - _num(c)) < 1e-9:
                return True
        except (TypeError, ValueError):
            pass
    return False


def check_hyperopt(hypothesis: str, *, strategy: str, pair: str | None, timeframe: str | None, profile: Path | None,
                   knobs: dict[str, dict[str, Any]], ties: dict[str, str], rr: Sequence[Sequence[str]],
                   epochs: int, extra: int = 0, root: Path | None = None, committed=None) -> int:
    """Smie `cli hyperopt --hypothesis` štartovať (83_B)? Hlavička commitnutá, trh behu v hlavičke, východisko
    = profil z „## Východisko“, TF a ladené polia z „## Mriežka“ v jej rozsahoch, väzby hlavičky dodržané, ≤ 5 voľných
    polí a `epochs + extra` (susedia výberu podľa okolia) ≤ zvyšok rozpočtu. `knobs` = `Plan.to_dict()["knobs"]`.
    Vráti zvyšok rozpočtu; inak RegisterError."""
    require_header(hypothesis, root, committed=committed or _committed)
    m = market_of(pair)
    if m is None or m not in header_market_set(hypothesis, root):
        raise RegisterError(f"hypotéza {hypothesis}: trh páru {pair} ({m or 'mimo §1'}) nie je v „## Trhy“ hlavičky")
    base = header_base(hypothesis, root)
    if base is None:
        raise RegisterError(f"hypotéza {hypothesis}: „## Východisko“ nemá profil (.json)")
    start = header_start(hypothesis, root)
    if start is not None:
        # 96_A N1: východisko = ZAKLAD + „## Odchýlky od ZAKLADu“ (súbor automatu, aj `{in}/…` na agentovi)
        try:
            got = json.loads(Path(profile).read_text(encoding="utf-8")) if profile is not None else None
        except (OSError, ValueError):
            got = None
        if got is None or not _same_profile(got, start):
            raise RegisterError(f"hypotéza {hypothesis}: východisko je {base.relative_to(REPO)} + „## "
                                f"{DEVIATIONS_SECTION}“ (profil automatu vychodisko.json), nie {profile}")
    elif profile is None or Path(profile).resolve() != base.resolve():
        raise RegisterError(f"hypotéza {hypothesis}: východisko je {base.relative_to(REPO)} (--profile), nie {profile}")
    if f"/strategies/{strategy}/" not in str(base).replace("\\", "/"):
        raise RegisterError(f"hypotéza {hypothesis}: východisko {base.name} nie je profil stratégie {strategy}")
    grid = header_grid(hypothesis, root)
    if "timeframe" in grid and grid["timeframe"].get("choices") and not _in_grid(timeframe, grid["timeframe"]["choices"]):
        raise RegisterError(f"hypotéza {hypothesis}: TF {timeframe} nie je v „## Mriežka“ ({', '.join(grid['timeframe']['choices'])})")
    for name, k in knobs.items():
        h = grid.get(name)
        if h is None:
            raise RegisterError(f"hypotéza {hypothesis}: {name} nie je voľné pole „## Mriežka“ ({', '.join(grid)})")
        if name in ties:
            raise RegisterError(f"hypotéza {hypothesis}: {name} je viazané (--tie), neladí sa")
        if k.get("choices") is not None:
            if not h.get("choices") and h.get("low") is None:
                raise RegisterError(f"hypotéza {hypothesis}: {name} nemá v hlavičke rozsah")
            for v in k["choices"]:
                ok = _in_grid(v, h["choices"]) if h.get("choices") else (
                    h["low"] - 1e-9 <= float(v) <= h["high"] + 1e-9
                    and (not h.get("step") or abs((float(v) - h["low"]) / h["step"] - round((float(v) - h["low"]) / h["step"])) < 1e-6))
                if not ok:
                    raise RegisterError(f"hypotéza {hypothesis}: {name}={v} je mimo „## Mriežka“")
        else:
            if h.get("low") is None:
                raise RegisterError(f"hypotéza {hypothesis}: {name} má v hlavičke zoznam ({', '.join(h.get('choices') or [])}), "
                                    "zadaj ho zoznamom a,b,c")
            lo, hi, st = float(k["low"]), float(k["high"]), float(k.get("step") or 0)
            if lo < h["low"] - 1e-9 or hi > h["high"] + 1e-9:
                raise RegisterError(f"hypotéza {hypothesis}: {name} {lo:g}–{hi:g} je mimo „## Mriežka“ {h['low']:g}–{h['high']:g}")
            if h.get("step"):
                def _grid_ok(x: float) -> bool:
                    q = x / h["step"]
                    return abs(q - round(q)) < 1e-6
                if st <= 0 or not _grid_ok(st) or not _grid_ok(lo - h["low"]):
                    raise RegisterError(f"hypotéza {hypothesis}: {name} krok {st:g} od {lo:g} nesedí s krokom hlavičky {h['step']:g}")
        if h.get("unit") and k.get("unit") and k["unit"] != h["unit"]:
            raise RegisterError(f"hypotéza {hypothesis}: {name} v jednotke {k['unit']}, hlavička {h['unit']}")
    hviazby = header_ties(hypothesis, root)
    for ciel, zdroj in ties.items():
        if frozenset((ciel, zdroj)) not in hviazby:
            raise RegisterError(f"hypotéza {hypothesis}: väzbu {ciel}={zdroj} hlavička nemá")
        if zdroj not in knobs:
            raise RegisterError(f"hypotéza {hypothesis}: --tie {ciel}={zdroj} potrebuje --param {zdroj}")
    for pair_ in hviazby:
        a, b = sorted(pair_)
        if (a in knobs or b in knobs) and ties.get(a) != b and ties.get(b) != a:
            raise RegisterError(f"hypotéza {hypothesis}: hlavička viaže {a} a {b} — pridaj --tie {b}={a} (alebo naopak)")
    if header_requires_rr(hypothesis, root) and not rr:
        raise RegisterError(f"hypotéza {hypothesis}: „## Mriežka“ má väzbu RR — pridaj --rr TP/SL")
    for pr in rr:
        for f in pr:
            if f not in grid:
                raise RegisterError(f"hypotéza {hypothesis}: --rr pole {f} nie je v „## Mriežka“")
    rows = attempts(hypothesis, root)
    volne = set(free_params(rows, header_fixed(hypothesis, root))) | set(knobs) | set(ties)
    tfs = {str(r.get("tf")) for r in rows if r.get("source") in BUDGET_SOURCES}
    if tfs and str(timeframe) not in tfs:
        volne.add("timeframe")
    if len(volne) > MAX_FREE_PARAMS:
        raise RegisterError(f"hypotéza {hypothesis}: {len(volne)} voľných polí ({', '.join(sorted(volne))}), najviac {MAX_FREE_PARAMS}")
    zvysok = BUDGET - len(_configs(rows, BUDGET_SOURCES))
    if epochs + extra > zvysok:
        raise RegisterError(f"hypotéza {hypothesis}: {epochs} epoch" + (f" + {extra} susedov plató" if extra else "")
                            + f" je nad zvyšok rozpočtu {zvysok} (z {BUDGET})")
    return zvysok


_NONE = re.compile(r"^\s*(žiadn[ayo]|nie|none|-|—)\b", re.I)


def _flag_section(body: str | None) -> bool:
    """Voliteľná časť hlavičky platí, keď má obsah a nezačína „Žiadna/Žiadny/Nie“."""
    if not body:
        return False
    lines = [x for x in body.splitlines() if x.strip() and not _PLACEHOLDER.match(x)]
    return bool(lines) and not _NONE.match(lines[0])


#: Výnimka z testu odolnosti „vstup o sviečku neskôr“ (krok 9) — len so súhlasom používateľa (12. 12. 2026, AOS so
#: stopom za signálnou sviečkou: oneskorený vstup je často už za stopom). Ostatné kontroly kroku 9 platia ďalej.
DELAY_SECTION = "Výnimka z odolnosti"


#: hranice, ktoré smie hlavička sprísniť (nikdy zmierniť): kľúč -> smer („min“ = vyššia je prísnejšia)
_LIMIT_DIR = {"dsr_neff_min": "min", "dsr_n_min": "min", "pbo_max": "max", "pf_haircut_min": "min",
              "sortino_min": "min", "wf_pf_min": "min", "wfe_min": "min", "wf_positive_min": "min",
              "vault_pf_min": "min", "vault_pf_green": "min", "vault_trades_min": "min", "vault_trades_green": "min"}


def header_limits(text: str) -> dict[str, float]:
    """Hranice brán z „## Hranice brán“ v tvare `` `kľúč` = číslo `` (alebo `kľúč: číslo`). Vezmú sa len tie,
    ktoré smernicu **sprísnia**; zmiernenie sa ignoruje (smernica je dolná hranica, 34_A A5)."""
    from .overfit import GATES

    base = {**GATES, "vault_pf_min": 1.10, "vault_pf_green": 1.15, "vault_trades_min": 150, "vault_trades_green": 200}
    body = _sections(text).get("Hranice brán", "")
    out: dict[str, float] = {}
    for k, v in re.findall(r"`?([a-z_0-9]+)`?\s*[:=≥≤]\s*([0-9]+(?:[.,][0-9]+)?)", body):
        if k not in _LIMIT_DIR:
            continue
        x = float(v.replace(",", "."))
        stricter = x >= base[k] if _LIMIT_DIR[k] == "min" else x <= base[k]
        if stricter:
            out[k] = x
    return out


#: Publikovaná hypotéza (SMERNICA V2 §7 T6, koniec kroku 10): vonkajšia hypotéza s parametrami zo zdroja, bez hľadania.
#: Jeden beh na okne po publikácii namiesto trezoru B a roka A (výnimka z 8a/8b). Rozhodnutie používateľa 30. 11. 2026:
#: úspech = najviac 🟡 (✅ len cez trezor C a podpis), kandidát (krok 4), plató (krok 5) a PBO sa neaplikujú.
PUBLISHED_SECTION = "Publikovaná hypotéza"
PUBLISHED_LIMITS = {"published_pf_min": 1.10, "published_t_min": 2.0, "published_trades_min": 0.0}
PUBLISHED_MIN_N = 3          # preklad na náš trh urobený človekom = N 3 (krok 10)
_PUB_TR = re.compile(r"`?published_timerange`?\s*[:=]\s*`?([0-9]{8}-[0-9]{8})")
_PUB_N = re.compile(r"`?published_n`?\s*[:=]\s*([0-9]+)")


def _published_of_text(text: str) -> dict[str, Any] | None:
    """`## Publikovaná hypotéza` z textu hlavičky: {timerange, n, published_pf_min, published_t_min,
    published_trades_min}, alebo None (časť chýba alebo začína „Žiadna“). Hranice sa smú len sprísniť."""
    body = _sections(text).get(PUBLISHED_SECTION)
    if not _flag_section(body):
        return None
    assert body is not None
    tr, n = _PUB_TR.search(body), _PUB_N.search(body)
    if not tr or not n:
        raise RegisterError(f"„## {PUBLISHED_SECTION}“ potrebuje `published_timerange` = YYYYMMDD-YYYYMMDD a `published_n` = N")
    if int(n.group(1)) < PUBLISHED_MIN_N:
        raise RegisterError(f"„## {PUBLISHED_SECTION}“: `published_n` {n.group(1)} < {PUBLISHED_MIN_N} "
                            "(preklad na náš trh človekom = N 3, krok 10)")
    out: dict[str, Any] = {"timerange": tr.group(1), "n": int(n.group(1)), **PUBLISHED_LIMITS}
    for k, v in re.findall(r"`?(published_(?:pf_min|t_min|trades_min))`?\s*[:=≥]\s*([0-9]+(?:[.,][0-9]+)?)", body):
        x = float(v.replace(",", "."))
        if x >= PUBLISHED_LIMITS[k]:
            out[k] = x
    return out


def header_published(hypothesis: str, root: Path | None = None) -> dict[str, Any] | None:
    """Publikovaná hypotéza z hlavičky (`_published_of_text`) alebo None."""
    p = header_path(hypothesis, root)
    if not p.exists():
        return None
    return _published_of_text(p.read_text(encoding="utf-8"))


#: Hlavička legacy hypotézy pre krok 10 (bez hľadania): `## Krok 10` s riadkami `config_id: <odtlačok>` — register
#: pripustí len tieto konfigurácie (žiadna mriežka, hyperopt, plató, WF ani štúdia; ručný pokus len s nimi).
KROK10_SECTION = "Krok 10"
_KROK10_ID = re.compile(r"config_id`?\s*[:=]\s*`?([0-9a-f]{8,64})")


def header_krok10(hypothesis: str, root: Path | None = None) -> set[str] | None:
    """Konfigurácie legacy hypotézy kroku 10 z hlavičky (`## Krok 10`), alebo None (hlavička časť nemá)."""
    p = header_path(hypothesis, root)
    if not p.exists():
        return None
    body = _sections(p.read_text(encoding="utf-8")).get(KROK10_SECTION)
    if body is None:
        return None
    return set(_KROK10_ID.findall(body))


def check_krok10(hypothesis: str | None, *, config: str | None = None, source: str | None = "manual",
                 other_market: bool = False, what: str = "beh", root: Path | None = None,
                 need_config: bool = False) -> None:
    """Legacy hypotéza kroku 10 (hlavička s „## Krok 10“) odmietne **pred behom** hľadanie (zdroj ≠ manual), 8c a
    konfiguráciu mimo hlavičky (68_C C2). `config` None = volajúci ju ešte nepozná (webapp API pred zložením
    configu); `need_config` ju vyžaduje. Bez časti „## Krok 10“ nerobí nič."""
    if not hypothesis:
        return
    k10 = header_krok10(hypothesis, root)
    if k10 is None:
        return
    if source not in (None, "manual"):
        raise RegisterError(f"hypotéza {hypothesis} je krok 10 bez hľadania — {what} so zdrojom {source} sa nepripúšťa")
    if other_market:
        raise RegisterError(f"hypotéza {hypothesis} je krok 10 — 8c (iný trh) do kroku 10 nepatrí")
    if config is None and need_config:
        raise RegisterError(f"hypotéza {hypothesis} je krok 10 — {what} bez odtlačku konfigurácie sa nepripúšťa")
    if config is not None and config not in k10:
        raise RegisterError(f"hypotéza {hypothesis} je krok 10: konfigurácia {config} nie je v „## {KROK10_SECTION}“ "
                            "hlavičky (iné parametre, TF alebo trh = hľadanie, nepripúšťa sa)")


def published_n_of(hypothesis: str, root: Path | None = None) -> int | None:
    """N publikovanej hypotézy z hlavičky (pre `n_trials` / `n_eff`), inak None. Pokazená časť = None (ohlási ju
    `header_problems`)."""
    try:
        pub = header_published(hypothesis, root)
    except RegisterError:
        return None
    return int(pub["n"]) if pub else None


_REGIME = re.compile(r"režim\s+([A-Z0-9]+)\s*:\s*(iný|rovnaký)\b(.*)$", re.I)


def header_flags(hypothesis: str, root: Path | None = None) -> dict[str, Any]:
    """Čo z hlavičky rozhoduje o prahoch trezoru a stave (34_A A5): bonus za ekonomický dôvod, výnimka pod
    50 obchodov za rok L (§16), hranice brán a zmeraný režim po trhoch (`{"MNQ": {"other": True, "line": …}}`)."""
    p = header_path(hypothesis, root)
    if not p.exists():
        return {"economic": False, "few_trades": False, "limits": {}, "regime": {}, "studies": [], "studies_vault": {},
                "published": None}
    text = p.read_text(encoding="utf-8")
    sec = _sections(text)
    regime: dict[str, dict[str, Any]] = {}
    for line in (sec.get("Iný režim") or "").splitlines():
        m = _REGIME.search(line.strip().strip("-* "))
        if m:
            regime[m.group(1).upper()] = {"other": m.group(2).lower() == "iný", "line": line.strip()}
    # štúdie z hlavičky (§1): hypotéza zo štúdie, ktorá videla trezor svojho trhu, má najviac 🟡 (41_C3 C3-8)
    studie_text = (sec.get("Štúdie a výskumy") or "").lower()
    studies = sorted({name for name, *_ in STUDIES if name.lower() in studie_text})
    trhy = {norm_market(m) for m in _markets_in(sec.get("Trhy", ""))}      # 56_C J2: CFD = trh podkladu
    studies_vault: dict[str, list[str]] = {}
    for name, mk, a, b in STUDIES:
        if name in studies and mk in trhy and mk in MARKETS:
            b0, b1 = periods(mk)["B"]                                        # type: ignore[misc]
            if _d(a) <= b1 and _d(b) >= b0:
                studies_vault.setdefault(mk, []).append(name)
    try:
        published = _published_of_text(text)
    except RegisterError:
        published = None
    return {"economic": _flag_section(sec.get("Bonus za ekonomický dôvod")),
            "few_trades": _flag_section(sec.get("Výnimka")),
            "no_delay": _flag_section(sec.get(DELAY_SECTION)),
            "limits": header_limits(text), "regime": regime, "studies": studies, "studies_vault": studies_vault,
            "published": published, "family": header_family(sec.get("Štúdie a výskumy") or "")}


_FAMILY_LINE = re.compile(r"N rodiny \(§15\)\s*:(.*)$", re.I)
_RELATED_LINE = re.compile(r"Príbuzné hypotézy \(§15\)\s*:(.*)$", re.I)


def header_family(text: str) -> dict[str, list[str]]:
    """Strojovo čitateľné N rodiny z „## Štúdie a výskumy“ (§15, 104_A bod 1): riadok `N rodiny (§15): legacy-noa,
    legacy-sigma` (súbory `legacy-*.jsonl`, berie sa `n` prvého riadku) a `Príbuzné hypotézy (§15): mnq-orb, …`
    (pripočítajú sa ich pokusy). Len informácia pre DSR (§13.3) — stav ani `N` hypotézy nemení."""
    fam: list[str] = []
    rel: list[str] = []
    for line in text.splitlines():
        line = line.strip().strip("-* ")
        m = _FAMILY_LINE.search(line)
        if m:
            fam += re.findall(r"legacy-[a-z0-9_]+", m.group(1))
        m = _RELATED_LINE.search(line)
        if m:
            rel += re.findall(r"[a-z0-9]+-[a-z0-9_-]+[a-z0-9]", m.group(1))
    return {"legacy": list(dict.fromkeys(fam)), "related": list(dict.fromkeys(rel))}


def family_n(hypothesis: str, root: Path | None = None) -> dict[str, Any]:
    """N rodiny hypotézy (§15, informácia): súčet `n` prvého riadku `legacy-<rodina>.jsonl` z hlavičky + pokusy
    príbuzných hypotéz (`n_trials`). Chýbajúci súbor rodiny je v `missing` (N sa nedomýšľa)."""
    p = header_path(hypothesis, root)
    fam = header_family(_sections(p.read_text(encoding="utf-8")).get("Štúdie a výskumy") or "") if p.exists() \
        else {"legacy": [], "related": []}
    parts: dict[str, int] = {}
    missing: list[str] = []
    for name in fam["legacy"]:
        f = _jsonl(name, root)
        first = next((x for x in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []) if x.strip()), None)
        if first is None:
            missing.append(name)
            continue
        parts[name] = int(json.loads(first).get("n") or 0)
    for name in fam["related"]:
        if name == hypothesis:
            continue
        parts[name] = n_trials(attempts(name, root), published_n_of(name, root)) + research_variants(name, root)
    return {"n": sum(parts.values()), "parts": parts, "missing": missing}


def research_variants(hypothesis: str, root: Path | None = None) -> int:
    """Počet variantov výskumu udalostí (`tester.research`), ktoré sa naozaj počítali.

    - Sčíta `variants_done` z udalostí `research` so stavom `done`, `failed` a `aborted`.
    - Do rozpočtu 300 ani do N pre DSR hypotézy nejde, len do N rodiny (§15).
    """
    return sum(int(e.get("variants_done") or 0) for e in events(hypothesis, "research", root)
               if e.get("status") in ("done", "failed", "aborted"))


def measure_regime(market: str, daily: Any) -> dict[str, Any]:
    """Iný režim trezoru B proti L (U7.6, §1): štvrťrok trezoru s mediánom denného ATR(14) % mimo medzikvartilového
    rozpätia štvrťročných mediánov L, alebo pokles podkladu od vrcholu > 15 %, aký v L nebol. `daily` = DataFrame
    s DatetimeIndex (UTC) a stĺpcami high, low, close."""
    import pandas as pd

    d = daily.sort_index()
    prev = d["close"].shift(1)
    tr = pd.concat([d["high"] - d["low"], (d["high"] - prev).abs(), (d["low"] - prev).abs()], axis=1).max(axis=1)
    atr_pct = (tr.rolling(14).mean() / d["close"] * 100).dropna()
    per = periods(market)

    def part(z: str) -> tuple[Any, Any]:
        a, b = per[z]                                                   # type: ignore[misc]
        idx = atr_pct.index
        sel = (idx.date >= a) & (idx.date <= b)
        cl = d["close"][(d.index.date >= a) & (d.index.date <= b)]
        return atr_pct[sel], cl

    def max_dd(cl: Any) -> float:
        if cl.empty:
            return 0.0
        return float((1 - cl / cl.cummax()).max() * 100)

    atr_l, cl_l = part("L")
    atr_b, cl_b = part("B")
    if atr_l.empty or atr_b.empty:
        raise RegisterError(f"{market}: na meranie režimu chýbajú dáta L alebo trezoru B")
    def quarters(x: Any) -> Any:
        ix = x.index.tz_convert(None) if getattr(x.index, "tz", None) is not None else x.index
        return x.groupby(ix.to_period("Q")).median()

    q_l, q_b = quarters(atr_l), quarters(atr_b)
    lo, hi = float(q_l.quantile(0.25)), float(q_l.quantile(0.75))
    outside = [str(q) for q, v in q_b.items() if v < lo or v > hi]
    dd_l, dd_b = max_dd(cl_l), max_dd(cl_b)
    drop = dd_b > 15.0 and dd_b > dd_l
    return {"market": market, "iqr_l": [round(lo, 4), round(hi, 4)], "quarters_outside": outside,
            "dd_l": round(dd_l, 1), "dd_b": round(dd_b, 1), "drop": drop, "other": bool(outside) or drop}


def regime_line(r: dict[str, Any]) -> str:
    """Riadok do „## Iný režim“ hlavičky (číta ho `header_flags`)."""
    why = []
    if r["quarters_outside"]:
        why.append(f"štvrťroky mimo IQR L {r['iqr_l'][0]}–{r['iqr_l'][1]} %: {', '.join(r['quarters_outside'])}")
    why.append(f"pokles B {r['dd_b']} % / L {r['dd_l']} %")
    return (f"- režim {r['market']}: {'iný' if r['other'] else 'rovnaký'} ({'; '.join(why)}; "
            f"tester.register regime {date.today().isoformat()})")


def _daily_bars(market: str) -> Any:
    import pandas as pd

    from tradebot.core.types import INSTRUMENTS

    from . import engines

    m1 = pd.read_feather(engines.one_minute_file(INSTRUMENTS[MARKET_INSTRUMENT[market]]))
    d = m1.set_index(pd.to_datetime(m1["date"], utc=True)) if "date" in m1.columns else m1
    return d.resample("1D").agg({"high": "max", "low": "min", "close": "last"}).dropna()


def header_template(hypothesis: str) -> str:
    return f"""# Hypotéza `{_name(hypothesis)}`

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*

## Dôvod edge
…

## Zdroj
…

## Štúdie a výskumy
…

## Mriežka
…

## Trhy
…

## Obdobie L
…

## Hranice brán
…

## Typ vstupu a filter IBS + pin bar
…

## Pevné parametre
Parametre vybrané vopred, ktoré sa neladia (do 5 voľných sa nerátajú), v `spätných apostrofoch`.

## Výnimka
Žiadna (napr. menej než 50 obchodov za rok L: t_req + 0,5 a ≥ 150 obchodov v trezore).

## Bonus za ekonomický dôvod
Žiadny (alebo vonkajší zdroj publikovaný pred prvým pohľadom na dáta / vedľajší jav s testom N = 1, §2: t_req − 0,3,
haircut z ½ N_eff).

## Iný režim
Meranie pred otvorením trezoru (ATR % štvrťrokov mimo IQR L alebo pokles > 15 %); bez merania najviac ⏳.
Riadok vloží `python -m tester.register regime <TRH>`.
"""


#: Registre s commitnutou podobou na disku bez gitu v tomto procese: register automatu smernice v hube → jeho snímka
#: (`set_head_dir`). Hub tak v kroku nevolá git.
_HEADS: dict[str, Path] = {}


def set_head_dir(root: Path, head: Path | None) -> None:
    """Commitnutá podoba registra `root` je adresár `head` (None = zase git)."""
    key = str(Path(root).resolve())
    if head is None:
        _HEADS.pop(key, None)
    else:
        _HEADS[key] = Path(head)


def _head_dir() -> Path | None:
    """Commitnutá podoba registra bez gitu (`TRADEBOT_REGISTER_HEAD`, úloha automatu smernice na agentovi), inak None."""
    from tradebot.core import paths as _paths

    return _paths.REGISTER_HEAD_DIR


def _repo_of(path: Path) -> tuple[Path, str] | None:
    """Git klon, v ktorom súbor leží, a cesta v ňom: klon repozitára, inak najbližší rodič s `.git` (klon registra
    automatu smernice v hube). Bez klonu None."""
    path = Path(path).resolve()
    for repo in (REPO.resolve(), *path.parents):
        try:
            rel = str(path.relative_to(repo)).replace("\\", "/")
        except ValueError:
            continue
        if (repo / ".git").exists():
            return repo, rel
    return None


def _snapshot_rel(path: Path) -> Path | None:
    """Súbor registra v commitnutej podobe bez gitu (`_head_dir`, `set_head_dir`), alebo None mimo režimu snímky."""
    resolved = Path(path).resolve()
    for root, snap in _HEADS.items():
        try:
            return Path(snap) / resolved.relative_to(Path(root))
        except ValueError:
            continue
    head = _head_dir()
    if head is None:
        return None
    from tradebot.core import paths as _paths

    try:
        return Path(head) / Path(path).resolve().relative_to(Path(_paths.REGISTER_DIR).resolve())
    except ValueError:
        return Path(head) / "__mimo_registra__"


def _head_text(path: Path, rev: str = "HEAD") -> str | None:
    """Obsah súboru v commite (`HEAD`, `@{upstream}`) alebo v snímke bez gitu; bez neho None."""
    snap = _snapshot_rel(path)
    if snap is not None:
        try:
            return snap.read_text(encoding="utf-8")
        except OSError:
            return None
    where = _repo_of(path)
    if where is None:
        return None
    repo, rel = where
    try:
        out = subprocess.run(["git", "show", f"{rev}:{rel}"], cwd=repo, capture_output=True, text=True, encoding="utf-8")
    except OSError:
        return None
    return out.stdout if out.returncode == 0 else None


def _committed(path: Path) -> bool:
    """Súbor je v gite a bez necommitnutých zmien (v režime snímky: zhodný so snímkou commitnutého registra)."""
    snap = _snapshot_rel(path)
    if snap is not None:
        try:
            norm = (lambda x: x.replace(bytes((13, 10)), bytes((10,))))
            return norm(snap.read_bytes()) == norm(Path(path).read_bytes())
        except OSError:
            return False
    where = _repo_of(path)
    if where is None:
        return False
    repo, rel = where
    try:
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=repo, capture_output=True).returncode == 0
        clean = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=repo, capture_output=True).returncode == 0
    except OSError:
        return False
    return tracked and clean


def require_header(hypothesis: str, root: Path | None = None, *, committed=_committed) -> Path:
    p = header_path(hypothesis, root)
    if not p.exists():
        raise RegisterError(f"hypotéza {hypothesis}: chýba hlavička {p} (python -m tester.register new {hypothesis})")
    problems = header_problems(p.read_text(encoding="utf-8"))
    if problems:
        raise RegisterError(f"hypotéza {hypothesis}: hlavička nie je hotová — " + "; ".join(problems))
    if not committed(p):
        raise RegisterError(f"hypotéza {hypothesis}: hlavička {p.name} nie je commitnutá (commit pred prvým behom)")
    return p


# -- pokusy ------------------------------------------------------------------ #

#: zdroj pokusu. Do rozpočtu 300 idú len BUDGET_SOURCES; do N pre DSR všetko okrem `wf`.
SOURCES = ("grid", "hyperopt", "manual", "study", "plateau", "wf", "legacy")
BUDGET_SOURCES = ("grid", "hyperopt", "manual", "plateau")
BUDGET = 300
MAX_FREE_PARAMS = 5
#: §15 (6. 12. 2026): strop nových hypotéz za štvrťrok na trezor je zrušený — prísnosť drží k_eff + BHY na trezore.
#: Ostáva len informácia (`new_in_quarter`); None = bez stropu.
MAX_NEW_PER_QUARTER: int | None = None


def _jsonl(hypothesis: str, root: Path | None) -> Path:
    return Path(root or REGISTER_DIR) / f"{_name(hypothesis)}.jsonl"


def _lines(hypothesis: str, root: Path | None) -> list[dict[str, Any]]:
    """Riadky `<hypotéza>.jsonl` a za nimi behy trezoru / roka A / publikovaného testu z lokálneho denníka, ktoré
    v `.jsonl` chýbajú (vrátený register, 49_A F2) — s `from_ledger: True`."""
    p = _jsonl(hypothesis, root)
    out = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()] if p.exists() else []
    mam = {(r.get("event"), r.get("run")) for r in out if r.get("event") in _RUN_EVENTS}
    for x in _ledger(root):
        if x.get("kind") == "run" and x.get("hypothesis") == hypothesis:
            e = dict(x.get("event_row") or {})
            if e.get("event") in _RUN_EVENTS and (e.get("event"), e.get("run")) not in mam:
                mam.add((e.get("event"), e.get("run")))
                out.append({**e, "from_ledger": True})
    return out


def attempts(hypothesis: str, root: Path | None = None) -> list[dict[str, Any]]:
    """Pokusy hypotézy (bez udalostí `event`: trezor, rok A, 8c, odolnosť, stav, podpis)."""
    return [r for r in _lines(hypothesis, root) if "event" not in r]


#: Udalosti registra (32_A A8, A16; 34_A A5, A11): výsledky, z ktorých sa počíta stav — nie z prepínačov.
EVENTS = ("vault_run", "vault_result", "year_a", "year_a_run", "other_market", "robust", "status", "signed", "wf_result",
          "published_run", "published_result", "step1", "verdict", "research")

#: Stav zo smernice, ktorý sa zapisuje ručne udalosťou `verdict` (§7 tabuľka triedenia, 66_A A3): ❌ má prednosť pred
#: všetkým, ⚠ pred ⏳ / 🟡 / ✅, ⏳ je strop (najviac ⏳). Prázdny `status` zruší skorší verdikt toho istého kľúča.
VERDICTS = ("❌", "⚠", "⏳", "")


#: udalosti behu s jednorazovým tokenom (zapisuje ich len prijatie behu) — kópia ide aj do lokálneho denníka
_RUN_EVENTS = ("vault_run", "year_a_run", "published_run")


def events(hypothesis: str, kind: str | None = None, root: Path | None = None) -> list[dict[str, Any]]:
    return [r for r in _lines(hypothesis, root) if "event" in r and (kind is None or r["event"] == kind)]


def append_event(hypothesis: str, kind: str, data: dict[str, Any], root: Path | None = None, *,
                 now: datetime | None = None) -> dict[str, Any]:
    """Zapíše udalosť (len pridávanie). `vault_result` a `year_a` sú nemenné: druhý zápis s iným výsledkom sa odmietne,
    ten istý (idempotentne) sa nezapíše znova."""
    if kind not in EVENTS:
        raise RegisterError(f"udalosť {kind!r} nie je jedna z {', '.join(EVENTS)}")
    _name(hypothesis)
    if kind == "verdict" and (data.get("status") not in VERDICTS or not data.get("reason") or not data.get("source")):
        raise RegisterError(f"verdikt potrebuje status z {VERDICTS}, dôvod (`reason`) a zdroj (`source`)")
    if kind in ("robust", "step1", "wf_result") and not data.get("partial"):
        # 68_C C2c: výsledok kroku 10 len pre konfiguráciu z hlavičky; legacy-* bez hlavičky kroku 10 nič
        if header_krok10(hypothesis, root) is not None:
            if kind == "wf_result" and not data.get("fixed"):
                raise RegisterError(f"hypotéza {hypothesis} je krok 10 — walk-forward len s pevnou konfiguráciou")
            check_krok10(hypothesis, config=data.get("config_id"), what=kind, root=root, need_config=True)
        elif hypothesis.startswith("legacy-") and kind in ("robust", "step1"):
            raise RegisterError(f"hypotéza {hypothesis}: {kind} legacy rodiny len cez krok 10 (hlavička s "
                                f"„## {KROK10_SECTION}“, python -m tester.legacy_gate)")
    row = {"event": kind, "time": (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"), **data}
    if kind in ("vault_result", "year_a", "published_result"):
        ident = ("market", "vault") if kind == "vault_result" else ()
        for old in events(hypothesis, kind, root):
            if all(old.get(k) == row.get(k) for k in ident):
                if old.get("run") == row.get("run") and old.get("status") == row.get("status") and old.get("pf") == row.get("pf"):
                    return old
                raise RegisterError(f"hypotéza {hypothesis}: {kind} už je zapísaný ({old.get('time')}, beh {old.get('run')}) "
                                    "— výsledok sa neprepisuje")
    p = _jsonl(hypothesis, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False, sort_keys=True, default=str) + "\n")
    return row


def config_id(rec: dict[str, Any]) -> str:
    """Konfigurácia = kľúč, trh, TF a parametre (obdobie nie: to isté nastavenie na inom okne nie je nový pokus)."""
    ident = {"key": rec.get("key"), "market": rec.get("market"), "tf": rec.get("tf"), "params": rec.get("params") or {}}
    return hashlib.sha1(json.dumps(ident, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _norm_params(key: str | None, params: dict[str, Any] | None) -> dict[str, Any]:
    """Parametre cez config stratégie (doplnené defaulty, bez `_` kľúčov) — ten istý config z profilu, z `--set`
    aj z behu histórie dá ten istý odtlačok. Neznámy kľúč / neplatné parametre: len bez `_` kľúčov."""
    p = {k: v for k, v in (params or {}).items() if not str(k).startswith("_")}
    try:
        from tradebot.strategies import get_spec

        return get_spec(key).config_cls.from_dict(p).to_dict()           # type: ignore[arg-type]
    except Exception:          # noqa: BLE001 — odtlačok musí vzniknúť aj bez platného configu
        return p


def config_of(key: str | None, pair: str | None, tf: str | None, params: dict[str, Any] | None) -> str:
    """Odtlačok konfigurácie (kľúč, trh, TF, normalizované parametre) — väzba udalostí robust / trezor / rok A na
    jednu konfiguráciu (41_C3 C3-5). Rovnaký tvar ako `config_id` pokusu."""
    return config_id({"key": key, "market": market_of(pair) or pair, "tf": tf, "params": _norm_params(key, params)})


def params_of(key: str | None, tf: str | None, params: dict[str, Any] | None) -> str:
    """Odtlačok parametrov bez trhu (8c: tá istá konfigurácia na inom trhu). Kópia rodiny pre iný trh má iný kľúč,
    preto sa porovnávajú len parametre a TF."""
    ident = {"tf": tf, "params": _norm_params(key, params)}
    return hashlib.sha1(json.dumps(ident, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _configs(rows: Iterable[dict[str, Any]], sources: Sequence[str]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        if r.get("source") in sources:
            out.setdefault(config_id(r), r)
    return out


#: zdroje, ktorých mesačný PnL ide do N_eff a PBO (bez WF, legacy a štúdie)
TRIAL_SOURCES = ("grid", "hyperopt", "manual", "plateau")


def _month_cover(timerange: str | None, month: str) -> int:
    """Koľko dní mesiaca `YYYY-MM` pokrýva obdobie riadku (bez obdobia -1 = nevie sa)."""
    if not timerange:
        return -1
    try:
        od, do = _span(timerange)
    except (RegisterError, ValueError):
        return -1
    y, m = int(month[:4]), int(month[5:7])
    m0 = date(y, m, 1)
    m1 = (date(y + 1, 1, 1) if m == 12 else date(y, m + 1, 1)) - timedelta(days=1)
    a, b = max(od, m0), min(do, m1)
    return max(0, (b - a).days + 1)


def monthly_by_config(rows: Iterable[dict[str, Any]], sources: Sequence[str] = TRIAL_SOURCES) -> dict[str, dict[str, float]]:
    """Mesačný PnL každej konfigurácie spojený zo **všetkých** jej riadkov (32_A A5): tá istá konfigurácia pustená
    po rokoch L dá jeden rad. Mesiac, ktorý majú dva riadky (prekryv okien, napr. 4.–30. 9.), sa berie z riadku,
    ktorého obdobie z neho pokrýva **viac dní** (41_C3 C3-14: okraj okna s 3 dňami by inak nahradil celý mesiac);
    pri zhode z prvého. Konfigurácia bez mesačného PnL má prázdny rad."""
    out: dict[str, dict[str, float]] = {}
    cover: dict[str, dict[str, int]] = {}
    for r in rows:
        if r.get("source") not in sources:
            continue
        cid = config_id(r)
        cur = out.setdefault(cid, {})
        cov = cover.setdefault(cid, {})
        for x in r.get("monthly") or []:
            if "month" not in x:
                continue
            mo = x["month"]
            c = _month_cover(r.get("timerange"), mo)
            if mo not in cur or c > cov[mo]:
                cur[mo], cov[mo] = float(x["pnl"]), c
    return out


def full_months(series: Iterable[dict[str, float]]) -> list[str]:
    """Všetky kalendárne mesiace od prvého po posledný mesiac radov (prázdny mesiac = 0, 34_A A6)."""
    ms = sorted({m for s in series for m in s})
    if not ms:
        return []
    y, mo = int(ms[0][:4]), int(ms[0][5:7])
    out = []
    while f"{y:04d}-{mo:02d}" <= ms[-1]:
        out.append(f"{y:04d}-{mo:02d}")
        mo += 1
        if mo > 12:
            y, mo = y + 1, 1
    return out


def n_trials(rows: Sequence[dict[str, Any]], published_n: int | None = None) -> int:
    """N pre DSR: konfigurácie bez WF; legacy a štúdia prispejú odhadom `n` (počet ich behov). Publikovaná hypotéza
    (§7 T6, `published_n` z hlavičky): preklad na náš trh človekom = N z hlavičky (aspoň 3); jej jediná konfigurácia
    sa k tomu nepripočíta (je to tá istá voľba)."""
    plain = _configs(rows, [s for s in SOURCES if s not in ("wf", "legacy", "study")])
    extra = sum(int(r.get("n") or 1) for r in rows if r.get("source") in ("legacy", "study"))
    if published_n:
        return max(len(plain), int(published_n)) + extra
    return len(plain) + extra


def _corr(a: Sequence[float], b: Sequence[float]) -> float:
    n = len(a)
    if n < 3:
        return 0.0
    ma, mb = sum(a) / n, sum(b) / n
    va = sum((x - ma) ** 2 for x in a)
    vb = sum((y - mb) ** 2 for y in b)
    if va <= 0 or vb <= 0:
        return 0.0
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(va * vb)


def n_eff(rows: Sequence[dict[str, Any]], rho: float = 0.5, published_n: int | None = None) -> int:
    """Počet zhlukov mesačného PnL konfigurácií pri |ρ| > rho (hltavo, poradie registra), podlaha N/50.
    Rad konfigurácie je spojený zo všetkých jej riadkov a doplnený nulami za všetky kalendárne mesiace (32_A A5)."""
    n = n_trials(rows, published_n)
    if n == 0:
        return 0
    by_cfg = monthly_by_config(rows)
    series = [m for m in by_cfg.values() if m]
    months = full_months(series)
    reps: list[dict[str, float]] = []
    for s_ in series:
        for rep in reps:
            if len(months) >= 6 and abs(_corr([s_.get(k, 0.0) for k in months], [rep.get(k, 0.0) for k in months])) > rho:
                break
        else:
            reps.append(s_)
    bez_mesiacov = len(by_cfg) - len(series)
    # konfigurácia bez mesačného PnL sa nedá zhlukovať -> ráta sa sama (prísnejšie); legacy/štúdia len cez podlahu
    return max(len(reps) + bez_mesiacov, math.ceil(n / 50))


def free_params(rows: Sequence[dict[str, Any]], fixed: Iterable[str] = ()) -> list[str]:
    """Parametre, ktorých hodnota sa medzi pokusmi rozpočtu mení (+ `timeframe`, ak sa mení TF)."""
    fixed = set(fixed)
    vals: dict[str, set[str]] = {}
    tfs: set[str] = set()
    for r in rows:
        if r.get("source") not in BUDGET_SOURCES:
            continue
        tfs.add(str(r.get("tf")))
        for k, v in (r.get("params") or {}).items():
            vals.setdefault(k, set()).add(json.dumps(v, sort_keys=True, default=str))
    # parameter, ktorý časť pokusov vôbec nemá, sa tiež mení (default proti hodnote)
    for k in vals:
        if any(k not in (r.get("params") or {}) for r in rows if r.get("source") in BUDGET_SOURCES):
            vals[k].add("<default>")
    out = sorted(k for k, v in vals.items() if len(v) > 1 and k not in fixed)
    if len(tfs) > 1 and "timeframe" not in fixed:
        out.append("timeframe")
    return out


def _quarter(ts: str) -> str:
    d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return f"{d.year}Q{(d.month - 1) // 3 + 1}"


def _first_time(rows: Sequence[dict[str, Any]]) -> str | None:
    t = [r["time"] for r in rows if r.get("time") and r.get("source") not in ("legacy",)]
    return min(t) if t else None


def _hypotheses(root: Path | None) -> list[str]:
    d = Path(root or REGISTER_DIR)
    return sorted(p.stem for p in d.glob("*.jsonl")) if d.exists() else []


def new_in_quarter(market: str, quarter: str, root: Path | None, skip: str | None = None) -> list[str]:
    """Nové hypotézy trezoru `market` s prvým pokusom v štvrťroku `quarter` — len informácia (§15 zrušil strop)."""
    out = []
    for h in _hypotheses(root):
        if h == skip:
            continue
        rows = attempts(h, root)
        if any(r.get("source") == "legacy" for r in rows):
            continue
        first = _first_time(rows)
        if first and _quarter(first) == quarter and any(r.get("market") == market for r in rows):
            out.append(h)
    return out


def _git_hash(key: str | None) -> str | None:
    if not key:
        return None
    from tradebot.strategies import get_spec

    try:
        spec = get_spec(key)
        name = getattr(spec, "base_key", None) or key
    except Exception:          # noqa: BLE001 — neznámy kľúč: hash sa nezapíše, pokus áno
        name = key
    try:
        rel = str((STRATEGIES_DIR / name).relative_to(REPO)).replace("\\", "/")
    except ValueError:
        return None
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%H", "--", rel], cwd=REPO, capture_output=True, text=True)
    except OSError:
        return None
    return out.stdout.strip() or None


def append(hypothesis: str, rec: dict[str, Any], root: Path | None = None, *, committed=_committed,
           now: datetime | None = None) -> dict[str, Any]:
    """Zapíše jeden pokus. Odmietne ho (RegisterError) bez hlavičky, mimo L, nad rozpočet, alebo nad 5 voľných
    parametrov (strop hypotéz za štvrťrok zrušil §15). Vráti zapísaný riadok."""
    src = rec.get("source")
    if src not in SOURCES:
        raise RegisterError(f"zdroj pokusu {src!r} nie je jeden z {', '.join(SOURCES)}")
    row = dict(rec)
    row.setdefault("time", (now or datetime.now(timezone.utc)).isoformat(timespec="seconds"))
    if not row.get("market") and row.get("pair"):
        row["market"] = market_of(row["pair"]) or row["pair"]
    if src != "legacy":
        require_header(hypothesis, root, committed=committed)
    if src not in ("legacy", "study") and row.get("timerange"):
        check_search(row["timerange"], row.get("pair") or row.get("market"), f"pokus ({src})")
    if src != "legacy" and "git" not in row:
        row["git"] = _git_hash(row.get("key"))
    rows = attempts(hypothesis, root)
    k10 = header_krok10(hypothesis, root) if src != "legacy" else None
    if k10 is not None:
        # legacy krok 10 (rozhodnutie 4. 12. 2026, 66_A A6): bez hľadania, len konfigurácie z hlavičky
        if src != "manual":
            raise RegisterError(f"hypotéza {hypothesis} je krok 10 bez hľadania — zdroj {src} sa nepripúšťa")
        cid = config_of(row.get("key"), row.get("pair") or row.get("market"), row.get("tf"), row.get("params"))
        if cid not in k10:
            raise RegisterError(f"hypotéza {hypothesis} je krok 10: konfigurácia {cid} nie je v „## {KROK10_SECTION}“ "
                                "hlavičky (iné parametre, TF alebo trh = hľadanie, nepripúšťa sa)")
    if src != "legacy" and roll_capable(row.get("key"), row.get("pair"), row.get("market")):
        regime = roll_regime(hypothesis, root)
        if regime is not None and (row.get("roll_adjust") or "off") != regime:
            raise RegisterError(f"hypotéza {hypothesis} ide v režime --roll-adjust {regime} — pokus v "
                                f"{row.get('roll_adjust') or 'off'} = nová hypotéza (U5.2 bod 6)")
    if _is_published(hypothesis, root):
        # publikovaná hypotéza (§7 T6) = parametre zo zdroja, žiadne hľadanie: len ručný beh jednej konfigurácie a WF
        # (legacy ani štúdia nie — N je `published_n` z hlavičky, 44_C C4)
        if src not in ("manual", "wf"):
            raise RegisterError(f"hypotéza {hypothesis} je publikovaná (bez hľadania) — zdroj {src} sa nepripúšťa")
        uz = _sole_config(rows)
        if src == "manual" and uz is not None and uz != config_of(row.get("key"), row.get("pair") or row.get("market"),
                                                                    row.get("tf"), row.get("params")):
            raise RegisterError(f"hypotéza {hypothesis} je publikovaná: má jednu konfiguráciu, iné parametre, TF "
                                "alebo trh = nová hypotéza")
    if src in BUDGET_SOURCES:
        configs = _configs(rows, BUDGET_SOURCES)
        if config_id(row) not in configs and len(configs) >= BUDGET:
            raise RegisterError(f"hypotéza {hypothesis}: rozpočet {BUDGET} konfigurácií je vyčerpaný (navýšenie sa nepripúšťa)")
        volne = free_params(rows + [row], header_fixed(hypothesis, root))
        if len(volne) > MAX_FREE_PARAMS:
            raise RegisterError(f"hypotéza {hypothesis}: {len(volne)} voľných parametrov ({', '.join(volne)}), "
                                f"najviac {MAX_FREE_PARAMS}; pevné vymenuj v hlavičke („## Pevné parametre“)")
    # §15 (6. 12. 2026): strop nových hypotéz za štvrťrok sa nevymáha (len informácia `new_in_quarter`)
    p = _jsonl(hypothesis, root)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False, sort_keys=True, default=str) + "\n")
    return row


def record_hyperopt(hypothesis: str, rec: dict[str, Any], epochs: Iterable[dict[str, Any]],
                    neighbours: Iterable[dict[str, Any]] = (), root: Path | None = None, *,
                    committed=None) -> int:
    """Epochy hyperoptu (`epochs.json`) do registra so zdrojom `hyperopt`, susedov výberu podľa okolia
    (`neighbours.json`) so zdrojom `plateau`. Nespustené (`skipped`) sa nezapisujú. Idempotentne: riadok s tým istým
    `run`, `epoch` a zdrojom sa druhý raz nezapíše (opakované stiahnutie z hubu). Vráti počet zapísaných riadkov."""
    from tradebot.adapters.freqtrade.hyperplan import Plan

    s = rec.get("settings") or {}
    z = s.get("hyperopt") or {}
    plan = Plan.from_dict({"strategy": s.get("strategy"), "knobs": _knobs_of(z.get("knobs") or {}, s.get("strategy")),
                           "meta": {k: z[k] for k in ("ties", "rr") if z.get(k)}})
    from .hyperopt import overrides

    run_id = rec.get("id")
    pair = s.get("pair")
    market = market_of(pair) or pair
    tr = l_timerange(market) if market in MARKETS else s.get("timerange")
    mam = {(r.get("run"), r.get("epoch"), r.get("source")) for r in attempts(hypothesis, root)}
    n = 0
    for src, rows in (("hyperopt", epochs), ("plateau", neighbours)):
        for i, e in enumerate(rows):
            if e.get("skipped"):
                continue
            ep = e.get("epoch") if src == "hyperopt" else f"n{i + 1}"
            if (run_id, ep, src) in mam:
                continue
            row = {"key": s.get("strategy"), "pair": pair, "market": market, "tf": s.get("timeframe"),
                   # normalizované cez config (veľkosť `{"value", "unit"}` -> číslo), ako parametre behu histórie
                   "params": _norm_params(s.get("strategy"), {**(rec.get("params") or {}),
                                                              **overrides(plan, e.get("params") or {})}),
                   "timerange": tr, "source": src, "run": run_id, "epoch": ep, "pf": e.get("profit_factor"),
                   "trades": e.get("trades"), "monthly": e.get("monthly") or [],
                   "fill": s.get("fill") or "v2", "skip_roll": s.get("skip_roll") or "auto",
                   **_roll_field(s)}
            append(hypothesis, row, root, committed=committed or _committed)
            mam.add((run_id, ep, src))
            n += 1
    return n


def _knobs_of(knobs: dict[str, Any], strategy: str | None) -> dict[str, Any]:
    """`settings.hyperopt.knobs` (text `od:do:krok` z CLI alebo dict z plánu) na tvar `Plan.from_dict`."""
    from . import sweep as sweep_mod

    return {k: (sweep_mod.to_knob(v) if isinstance(v, str) else v) for k, v in knobs.items()}


def monthly_pnl(trades: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mesačný PnL z obchodov behu (mesiac zatvorenia, `profit_abs`) — pre N_eff a PBO."""
    out: dict[str, float] = {}
    for t in trades:
        d = str(t.get("close_date") or t.get("open_date") or "")[:7]
        if len(d) == 7:
            out[d] = out.get(d, 0.0) + float(t.get("profit_abs") or 0.0)
    return [{"month": m, "pnl": round(v, 2)} for m, v in sorted(out.items())]


def attempt_of_run(rec: dict[str, Any], trades: Iterable[dict[str, Any]], source: str = "manual") -> dict[str, Any]:
    """Riadok registra z hotového behu histórie (`cli run --hypothesis`)."""
    s = rec.get("settings") or {}
    r = rec.get("result") or {}
    return {"key": s.get("strategy"), "pair": s.get("pair"), "market": market_of(s.get("pair")) or s.get("pair"),
            "tf": s.get("timeframe"), "params": rec.get("params") or {}, "timerange": s.get("timerange"),
            "source": source, "run": rec.get("id"), "pf": r.get("profit_factor"), "trades": r.get("trades"),
            "monthly": monthly_pnl(trades), **_roll_field(s, rec.get("result"))}


def _roll_field(settings: dict[str, Any], result: dict[str, Any] | None = None) -> dict[str, Any]:
    """Pole `roll_adjust` riadku či udalosti registra: efektívny stav behu; pri off sa nezapisuje (riadok ako doteraz).
    S výsledkom behu (`result`) platí jeho `roll_adjust` (zapisuje ho emulátor): agent so starším kódom by `on`
    z nastavení nepočítal."""
    src = result if result else settings
    return {"roll_adjust": "on"} if src.get("roll_adjust") == "on" else {}


def _adjusted_key(key: Any) -> bool:
    """Má stratégia (aj zoznam kľúčov `a,b` legacy rodiny) príznak `roll_adjusted`?"""
    from tradebot.strategies import STRATEGIES

    for k in str(key or "").split(","):
        spec = STRATEGIES.get(k.strip())
        if spec is not None and spec.roll_adjusted:
            return True
    return False


def has_rolls(pair: Any = None, market: Any = None) -> bool:
    """Má nástroj páru (bez páru zdroj dát trhu, `MARKET_INSTRUMENT`) `rolls.json`? CFD, krypto a akcie nie."""
    from tradebot.core.rolls import rolls_path
    from tradebot.core.types import INSTRUMENTS

    from .webapp.market import instrument_for_pair

    for get in (lambda: INSTRUMENTS[instrument_for_pair(str(pair))] if pair else None,
                lambda: INSTRUMENTS[MARKET_INSTRUMENT[str(market)]] if market in MARKET_INSTRUMENT else None):
        try:
            inst = get()
        except (KeyError, ValueError):
            inst = None
        if inst is not None:
            return rolls_path(inst) is not None
    return False


def roll_capable(key: Any, pair: Any = None, market: Any = None) -> bool:
    """Mení `--roll-adjust` beh? Len stratégia s `roll_adjusted` na nástroji s rollmi (U5.2 bod 6)."""
    return _adjusted_key(key) and has_rolls(pair, market)


#: udalosti registra, ktoré nesú výsledok behu s režimom back-adjustu (popri pokusoch)
_ROLL_EVENTS = ("robust", "wf_result", "year_a", "other_market", "published_result")


def roll_regime(hypothesis: str, root: Path | None = None) -> str | None:
    """Režim back-adjustu hypotézy (U5.2 bod 6, rozhodnutie používateľa 16. 12. 2026): `roll_adjust` prvého pokusu
    alebo výsledku (`_ROLL_EVENTS`) v poradí registra, ktorý `roll_capable` (bez kľúča = `off`). None = taký ešte nie
    je. Hypotéza drží svoj režim, aby N, PBO a porovnanie pokusov nemiešali dva rady; pri stratégii bez príznaku
    alebo na nástroji bez rollov sú oba režimy ten istý beh."""
    for r in _lines(hypothesis, root):
        if "event" in r and r["event"] not in _ROLL_EVENTS:
            continue
        if roll_capable(r.get("key") or r.get("strategy"), r.get("pair"), r.get("market")):
            return r.get("roll_adjust") or "off"
    return None


def roll_adjust_for(hypothesis: str | None, requested: str | None, root: Path | None = None, *,
                    key: Any = None, pair: Any = None, capable: bool | None = None) -> str:
    """Režim `--roll-adjust` behu: hypotéza s režimom (`roll_regime`) ho dosadí a iný výslovný režim odmietne
    (RegisterError); inak `requested`, bez neho predvolený `on` (`tradebot.core.rolls.DEFAULT_ADJUST`). Beh, ktorý
    režim nemení (`capable` False, alebo stratégia `key` bez príznaku, alebo pár `pair` bez rollov), režim hypotézy
    nekontroluje."""
    from tradebot.core.rolls import ADJUST_MODES, DEFAULT_ADJUST

    if requested not in (None, "", *ADJUST_MODES):
        raise RegisterError(f"roll_adjust {requested!r}: {', '.join(ADJUST_MODES)}")
    if capable is None:
        capable = not ((key and not _adjusted_key(key)) or (pair and not has_rolls(pair)))
    regime = roll_regime(hypothesis, root) if hypothesis and capable else None
    if regime is not None and requested and requested != regime:
        raise RegisterError(f"hypotéza {hypothesis} ide v režime --roll-adjust {regime} (jej prvý pokus) — "
                            f"{requested} = nová hypotéza (U5.2 bod 6)")
    return regime or requested or DEFAULT_ADJUST


def check_roll_regime(hypothesis: str, settings: dict[str, Any], what: str, root: Path | None = None,
                      result: dict[str, Any] | None = None) -> None:
    """Beh trezoru, roku A, publikovaného testu či 8c musí ísť v režime hypotézy (`roll_regime`); RegisterError inak."""
    if not roll_capable(settings.get("strategy"), settings.get("pair")):
        return
    regime = roll_regime(hypothesis, root)
    mode = _roll_field(settings, result).get("roll_adjust") or "off"
    if regime is not None and mode != regime:
        raise RegisterError(f"{what}: beh má --roll-adjust {mode}, hypotéza {hypothesis} ide v režime {regime}")


def vault_timerange(market: str, vault: str, data: dict[str, Any] | None = None) -> str:
    """Obdobie trezoru ako Freqtrade timerange (koniec bez). C končí dnes."""
    per = periods(market, data if data is not None else load_vaults())[vault]
    if per is None:
        raise RegisterError(f"trezor {market} {vault} nemá hranicu")
    do = min(per[1], date.today())
    return f"{_ymd(per[0])}-{_ymd(do + timedelta(days=1))}"


def status(hypothesis: str, root: Path | None = None) -> dict[str, Any]:
    rows = attempts(hypothesis, root)
    budget = len(_configs(rows, BUDGET_SOURCES))
    v = load_vaults(root)
    opened = [o for m in (v.get("markets") or {}).values() for o in (m.get("opened") or [])
              if o.get("hypothesis") == hypothesis]
    pub_n = published_n_of(hypothesis, root)
    return {"hypothesis": hypothesis, "attempts": len(rows), "budget_used": budget, "budget": BUDGET,
            "N": n_trials(rows, pub_n), "N_eff": n_eff(rows, published_n=pub_n),
            "free_params": free_params(rows, header_fixed(hypothesis, root)),
            "published": (v.get("published") or {}).get(hypothesis),
            "markets": sorted({str(r.get("market")) for r in rows if r.get("market")}),
            "sources": {s: sum(1 for r in rows if r.get("source") == s) for s in SOURCES if any(r.get("source") == s for r in rows)},
            "vaults_opened": opened, "wf": (v.get("wf") or {}).get(hypothesis)}


# -- trezory ----------------------------------------------------------------- #

def _vaults_path(root: Path | None) -> Path:
    return Path(root or REGISTER_DIR) / "vaults.json"


def load_vaults(root: Path | None = None) -> dict[str, Any]:
    p = _vaults_path(root)
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"version": 1, "markets": {}, "wf": {}}


def save_vaults(data: dict[str, Any], root: Path | None = None) -> Path:
    p = _vaults_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(p)
    return p


#: Začiatok trezoru C všetkých trhov (rozhodnutie 2A, 4. 12. 2026): nové dáta od 27. 11. 2026.
C_FROM = "2026-11-27"
#: Najviac kľúčov na trh, ktoré smú otvoriť trezor C (vopred commitnutý zoznam, 69_A A9, rozhodnutie 4. 12. 2026).
C_LIST_MAX = 10
#: Časť hlavičky s dátumom vyhodnotenia C (`c_eval: YYYY-MM-DD`) — C sa otvára raz, preto až po ňom (69_A A3).
C_SECTION = "Trezor C"
_C_EVAL = re.compile(r"c_eval`?\s*[:=]\s*`?(\d{4}-\d{2}-\d{2})")


def c_list(market: str, data: dict[str, Any] | None = None) -> list[str] | None:
    """Vopred commitnutý zoznam kľúčov, ktoré smú otvoriť trezor C trhu (`vaults.json` `markets.<M>.c_list.keys`),
    alebo None (zoznam nie je)."""
    m = (((data if data is not None else load_vaults()).get("markets") or {}).get(market) or {})
    cl = m.get("c_list")
    return list(cl.get("keys") or []) if isinstance(cl, dict) else None


def set_c_list(market: str, keys: Sequence[str], root: Path | None = None, *, note: str = "",
               today: date | None = None) -> dict[str, Any]:
    """Zapíše zoznam kľúčov pre trezor C (≤ `C_LIST_MAX`). Zoznam sa smie zapísať len kým C trhu nikto neotvoril;
    platí až po commite (otvorenie C ho číta z HEAD). Zoznam schvaľuje používateľ."""
    if market not in MARKETS:
        raise RegisterError(f"trh {market} nemá v §1 trezor")
    ks = sorted({k for k in keys if k})
    if not ks or len(ks) > C_LIST_MAX:
        raise RegisterError(f"zoznam pre C {market} má mať 1–{C_LIST_MAX} kľúčov, nie {len(ks)}")
    data = load_vaults(root)
    m = data.setdefault("markets", {}).setdefault(market, {})
    if any(o.get("vault") == "C" for o in m.get("opened") or []):
        raise RegisterError(f"trezor {market} C už niekto otvoril — zoznam sa nemení (nová verzia = nové k)")
    m["c_list"] = {"keys": ks, "date": (today or date.today()).isoformat(), "note": note[:200]}
    save_vaults(data, root)
    return m["c_list"]


def header_c_eval(hypothesis: str, root: Path | None = None) -> date | None:
    """Dátum vyhodnotenia trezoru C z hlavičky (`## Trezor C`, `c_eval: YYYY-MM-DD`), alebo None."""
    p = header_path(hypothesis, root)
    if not p.exists():
        return None
    m = _C_EVAL.search(_sections(p.read_text(encoding="utf-8")).get(C_SECTION) or "")
    return date.fromisoformat(m.group(1)) if m else None


def k_of(market: str, vault: str = "B", data: dict[str, Any] | None = None) -> int | None:
    """k trezoru = počiatočné k + každý kľúč každej hypotézy, ktorá ho otvorila, + každý kľúč výslovného pozretia
    (`--peek`), ktoré na trezor siahlo. None = k0 ešte nie je spočítané."""
    data = data if data is not None else load_vaults()
    m = (data.get("markets") or {}).get(market) or {}
    k0 = (m.get("k0") or {}).get(vault) if isinstance(m.get("k0"), dict) else None
    if vault == "C" and m.get("c_from") and isinstance(m.get("c_list"), dict):
        # C s vopred commitnutým zoznamom (69_A A9): k = dĺžka zoznamu (každý kľúč zoznamu je hypotéza na C) + pozretia
        peeks = sum(len(x.get("keys") or [1]) for x in (m.get("peeks") or []) if "C" in (x.get("zones") or []))
        return len(m["c_list"].get("keys") or []) + peeks
    if k0 is None and vault == "C" and m.get("c_from"):
        k0 = {"k": 0}            # C = nové dáta od commitu hraníc: pred prvým otvorením ich nevidel nikto
    if k0 is None:
        return None
    opened = sum(len(o.get("keys") or [1]) for o in (m.get("opened") or []) if o.get("vault") == vault)
    peeks = sum(len(x.get("keys") or [1]) for x in (m.get("peeks") or []) if vault in (x.get("zones") or []))
    # SMERNICA §20 bod 8: kľúč netestovateľný podľa §17 vypadol z k (zapísal ho `k-eff --write`)
    s17 = len(((m.get("k_eff") or {}).get("B") or {}).get("untestable_s17") or []) if vault == "B" else 0
    return int(k0["k"]) - s17 + opened + peeks


def t_req(k: int, *, economic: bool = False, few_trades: bool = False, skew: bool = False) -> float:
    """Φ⁻¹(1 − 0,025 / k), −0,3 za ekonomický dôvod, +0,5 pri výnimke pod 50 obchodov/rok, +0,3 pri šikmosti < −1."""
    if k < 1:
        raise ValueError("k musí byť aspoň 1")
    t = NormalDist().inv_cdf(1 - 0.025 / k)
    return t - (0.3 if economic else 0) + (0.5 if few_trades else 0) + (0.3 if skew else 0)


def _k_added(market: str, vault: str, data: dict[str, Any]) -> int:
    """Kľúče otvorení a výslovných pozretí trezoru (každý +1 k k aj k_eff)."""
    m = (data.get("markets") or {}).get(market) or {}
    opened = sum(len(o.get("keys") or [1]) for o in (m.get("opened") or []) if o.get("vault") == vault)
    peeks = sum(len(x.get("keys") or [1]) for x in (m.get("peeks") or []) if vault in (x.get("zones") or []))
    return opened + peeks


def k_eff_of(market: str, vault: str = "B", data: dict[str, Any] | None = None) -> int | None:
    """§13 bod 1: k trezoru B so zhlukmi kľúčov (`k_eff` vo `vaults.json`) + otvorenia a pozretia po zápise (každý
    kľúč +1). Bez k_eff alebo pre trezor C = `k_of`."""
    data = data if data is not None else load_vaults()
    k = k_of(market, vault, data)
    m = (data.get("markets") or {}).get(market) or {}
    ke = (m.get("k_eff") or {}).get(vault) if vault == "B" else None
    if k is None or not ke:
        return k
    return int(ke["k_eff"]) + _k_added(market, vault, data)


def run_roll_mode(settings: dict[str, Any] | None, result: dict[str, Any] | None = None) -> str | None:
    """Režim `--roll-adjust` behu (bez kľúča `off`), keď ho beh mení (`roll_capable`); inak None."""
    settings = settings or {}
    if not roll_capable(settings.get("strategy"), settings.get("pair")):
        return None
    return _roll_field(settings, result).get("roll_adjust") or "off"


def k_eff_roll_mismatch(market: str, vault: str, data: dict[str, Any], hypothesis: str | None,
                        root: Path | None = None, run_mode: str | None = None) -> str | None:
    """Varovanie, keď k_eff trezoru B je z radov v inom režime `--roll-adjust`, než drží hypotéza; inak None.
    Režim hypotézy je `roll_regime`; bez neho režim behu trezoru `run_mode` (`run_roll_mode`). Záznam bez
    `roll_adjust` je `off` (U5.2 bod 6); kontrola odpadne len pri zázname s `roll_keys` 0."""
    ke = ((((data.get("markets") or {}).get(market) or {}).get("k_eff") or {}).get(vault)) if vault == "B" else None
    if not ke or (ke.get("roll_keys") is not None and not int(ke["roll_keys"])):
        return None
    mode = (roll_regime(hypothesis, root) if hypothesis else None) or run_mode
    have = ke.get("roll_adjust") or "off"
    if mode is None or mode == have:
        return None
    head = (f"k_eff {market} {vault} je z radov --roll-adjust {have}, hypotéza {hypothesis} ide v režime {mode} — "
            "prah počíta s m = k bez zhlukov")
    if vault_b_evaluated(market, data):
        return head + " (k_eff je po vyhodnotenom otvorení zamrznuté, §12 bod 6)"
    return head + f"; prepočítaj `python -m tester.smernica k-eff-series {market}` v režime {mode} a `k-eff --write`"


def _k_fallback(market: str, vault: str, data: dict[str, Any]) -> int | None:
    """m pri k_eff v inom režime: k bez zhlukov a bez odpočtu §17 z toho záznamu (k0 + otvorenia + pozretia)."""
    k = k_of(market, vault, data)
    ke = (((data.get("markets") or {}).get(market) or {}).get("k_eff") or {}).get(vault) or {}
    return None if k is None else k + len(ke.get("untestable_s17") or [])


def vault_t_req(market: str, vault: str = "B", data: dict[str, Any] | None = None, *, hypothesis: str | None = None,
                economic: bool = False, few_trades: bool = False, skew: bool = False,
                root: Path | None = None, run_mode: str | None = None,
                opening: dict[str, Any] | None = None) -> dict[str, Any]:
    """§13 bod 2: prah t na trezore postupom BHY. m = k_eff (B) alebo k (C) vrátane otvárajúcej hypotézy; iné
    hypotézy s výsledkom trezoru dávajú svoje t, ostatné majú p = 1. Úpravy −0,3 / +0,5 / +0,3 ostávajú.
    k_eff v inom režime `--roll-adjust`, než drží hypotéza (`k_eff_roll_mismatch`), sa nepoužije: m = k (bez
    zhlukov a bez odpočtu §17, prah nie je nižší) a výsledok nesie `warning` a `k_fallback`.
    `opening` = zápis otvorenia trezoru B s `k_m`: m je z otvorenia + otvorenia a pozretia po ňom (k_eff po otvorení
    nemení); trezor C počíta m vždy z `k_of`."""
    from .smernica import rules

    data = data if data is not None else load_vaults()
    if vault == "B" and opening and opening.get("k_m") is not None:   # C nemá k_eff: m = k_of (aj zoznam C)
        warning = opening.get("k_warning")
        m_count = int(opening["k_m"]) + _k_added(market, vault, data) - int(opening.get("k_added") or 0)
    else:
        warning = k_eff_roll_mismatch(market, vault, data, hypothesis, root, run_mode)
        m_count = _k_fallback(market, vault, data) if warning else k_eff_of(market, vault, data)
    if m_count is None:
        raise RegisterError(f"trezor {market} {vault}: počiatočné k nie je spočítané")
    m = (data.get("markets") or {}).get(market) or {}
    others = [float(o["result"]["t"]) for o in (m.get("opened") or [])
              if o.get("vault") == vault and o.get("hypothesis") != hypothesis
              and isinstance(o.get("result"), dict) and o["result"].get("t") is not None]
    r = rules.bhy_t_req(max(1, int(m_count)), others)
    t = r["t_req"] - (0.3 if economic else 0) + (0.5 if few_trades else 0) + (0.3 if skew else 0)
    return {**r, "t_req": t, "t_req_base": r["t_req"], "k": k_of(market, vault, data), "k_eff": m_count,
            "others": len(others), "method": "BHY", "rules": rules.RULES_VERSION, "warning": warning,
            "k_fallback": bool(warning)}


def k_eff_series_path(market: str) -> Path:
    from tradebot.core.paths import K_EFF_DIR

    return Path(K_EFF_DIR) / f"{market}.json"


#: kľúč súboru sérií k_eff s režimom `--roll-adjust` kľúčov, ktoré režim menia (`smernica.keff`); bez neho `off`
K_EFF_ROLL_META = "_roll_adjust"
#: kľúč súboru sérií k_eff so zoznamom kľúčov netestovateľných podľa §17 (0 obchodov, `risk_untestable`); do k
#: ani do k_eff nejdú (SMERNICA §20 bod 8, rozhodnutie používateľa 16. 12. 2026)
K_EFF_UNTESTABLE_META = "_untestable_s17"
K_EFF_META = (K_EFF_ROLL_META, K_EFF_UNTESTABLE_META)


def vault_b_evaluated(market: str, data: dict[str, Any] | None = None) -> bool:
    """Trezor B trhu má vyhodnotené otvorenie: k ani k_eff sa už nemenia (§12 bod 6)."""
    m = ((data if data is not None else load_vaults()).get("markets") or {}).get(market) or {}
    return any(o.get("vault") == "B" and o.get("result") for o in (m.get("opened") or []))


def compute_k_eff(market: str, series: dict[str, Any], data: dict[str, Any] | None = None) -> dict[str, Any]:
    """k_eff trezoru B trhu z mesačného PnL kľúčov na L (§13 bod 1). Kľúče a k sú z počiatočného k (`k0.B`).
    Série v zmiešaných režimoch `--roll-adjust` odmietne: režim má každý kľúč so sériou, ktorý režim mení
    (`roll_capable`), z `K_EFF_ROLL_META`, bez záznamu `off`. Výsledok nesie režim (U5.2 bod 6).
    Kľúče z `K_EFF_UNTESTABLE_META` (0 obchodov podľa §17) z k aj zo zhlukov vypadnú (SMERNICA §20 bod 8)."""
    from .smernica import rules

    meta = dict(series.get(K_EFF_ROLL_META) or {})
    modes = {k: meta.get(k) or "off" for k, v in series.items()
             if k not in K_EFF_META and v and roll_capable(k, market=market)}
    regimes = sorted(set(modes.values()))
    if len(regimes) > 1:
        mixed = {r: sorted(k for k, v in modes.items() if v == r) for r in regimes}
        raise RegisterError(f"k_eff {market}: série v zmiešaných režimoch --roll-adjust {mixed} — prepočítaj "
                            f"`python -m tester.smernica k-eff-series {market}` v jednom režime")
    untestable = set(series.get(K_EFF_UNTESTABLE_META) or [])
    raw, series = series, {k: v for k, v in series.items() if k not in K_EFF_META}
    data = data if data is not None else load_vaults()
    m = (data.get("markets") or {}).get(market) or {}
    k0 = (m.get("k0") or {}).get("B")
    if not k0:
        raise RegisterError(f"trezor {market} B: počiatočné k nie je spočítané")
    if vault_b_evaluated(market, data):
        raise RegisterError(f"trezor {market} B už má vyhodnotené otvorenie — k sa po otvorení nemení (§12 bod 6)")
    k0_keys = list(k0.get("keys") or [])
    dropped = sorted(untestable & set(k0_keys))
    res = rules.k_eff(int(k0["k"]) - len(dropped), [k for k in k0_keys if k not in untestable], series)
    blob = json.dumps(raw, sort_keys=True, ensure_ascii=False).encode("utf-8")      # aj s režimom kľúčov
    return {**res, "untestable_s17": dropped, "roll_adjust": regimes[0] if regimes else "off", "roll_keys": len(modes),
            "computed": date.today().isoformat(),
            "series_sha256": hashlib.sha256(blob).hexdigest()}


def _years(a: date, b: date) -> float:
    return ((b - a).days + 1) / 365.25


def vault_length_ok(market: str) -> tuple[bool, str]:
    """Trezor ≥ 2 roky alebo ≥ 30 % použiteľných dát trhu (L + B), platí dlhšie z oboch; tolerancia 1 %."""
    p = periods(market)
    b = _years(*p["B"])                                              # type: ignore[misc]
    usable = _years(*p["L"]) + b                                     # type: ignore[misc]
    need = max(2.0, 0.3 * usable)
    return b >= need * 0.99, f"trezor {b:.2f} r, treba {need:.2f} r (2 roky alebo 30 % z {usable:.2f} r)"


def _head_vaults(root: Path | None = None) -> dict[str, Any] | None:
    """`vaults.json` v HEAD (commitnutá verzia) alebo None."""
    text = _head_text(_vaults_path(root))
    try:
        return None if text is None else json.loads(text)
    except ValueError:
        return None


def _k0_in_head(market: str, vault: str, root: Path | None = None) -> bool:
    """Počiatočné k trhu je v commitnutej verzii `vaults.json` (HEAD), nie len lokálne spočítané."""
    head = _head_vaults(root)
    return head is not None and k_of(market, vault, head) is not None


def _opened_in(data: dict[str, Any] | None, hypothesis: str, market: str, vault: str) -> dict[str, Any] | None:
    for o in (((data or {}).get("markets") or {}).get(market) or {}).get("opened") or []:
        if o.get("hypothesis") == hypothesis and o.get("vault") == vault:
            return o
    return None


def opening(hypothesis: str, market: str, vault: str, root: Path | None = None) -> dict[str, Any] | None:
    """Zápis otvorenia trezoru hypotézou (lokálny `vaults.json`) alebo None."""
    return _opened_in(load_vaults(root), hypothesis, market, vault)


def opening_committed(hypothesis: str, market: str, vault: str, root: Path | None = None) -> bool:
    """Otvorenie je aj v commitnutom `vaults.json` (32_A A16: zámok nesmie zmiznúť `git checkout`-om)."""
    return _opened_in(_head_vaults(root), hypothesis, market, vault) is not None


def open_vault(hypothesis: str, market: str, vault: str, keys: Sequence[str], root: Path | None = None, *,
               committed=_committed, k0_committed=_k0_in_head, head_vaults=_head_vaults,
               today: date | None = None, config_id: str | None = None,
               run_mode: str | None = None) -> dict[str, Any]:
    """Zapíše otvorenie trezoru (zámok). Vráti {"k": k vrátane tohto otvorenia, "t_req": …, "period": …}.
    `run_mode` = režim `--roll-adjust` behu trezoru (`run_roll_mode`) pre hypotézu bez režimu (`roll_regime`).
    Do zápisu idú aj podmienky z hlavičky (bonus, výnimka, hranice, režim) — pri vyhodnotení sa berú odtiaľ,
    nie z prepínačov (34_A A5). Zápis treba commitnúť; vyhodnotenie bez commitu otvorenia sa odmietne."""
    if market not in MARKETS:
        raise RegisterError(f"trh {market} nemá v §1 trezor")
    if vault not in ("B", "C"):
        raise RegisterError("trezor je B alebo C")
    if not keys:
        raise RegisterError("otvorenie trezoru potrebuje kľúče stratégií (kópie rodiny sa rátajú do k)")
    require_header(hypothesis, root, committed=committed)
    if market not in header_market_set(hypothesis, root):
        raise RegisterError(f"hypotéza {hypothesis}: trh {market} nie je v hlavičke („## Trhy“)")
    data = load_vaults(root)
    m = data.setdefault("markets", {}).setdefault(market, {})
    if vault == "C" and not m.get("c_from"):
        raise RegisterError(f"trezor {market} C: hranica C (`c_from`) nie je commitnutá vo vaults.json")
    c_eval = None
    if vault == "C":
        # 69_A A9: len kľúče z vopred commitnutého zoznamu (HEAD), k = dĺžka zoznamu
        zoznam = c_list(market, head_vaults(root) or {})
        if zoznam is None:
            raise RegisterError(f"trezor {market} C: zoznam kľúčov pre C nie je commitnutý (schvaľuje používateľ)")
        mimo = sorted(set(keys) - set(zoznam))
        if mimo:
            raise RegisterError(f"trezor {market} C: kľúče {', '.join(mimo)} nie sú v commitnutom zozname pre C")
        # 2A: zdroj dát C — Databento alebo NT s prejdenou kontrolou; MT5 (CFD) nikdy
        src = m.get("c_sources") or {}
        if any(x not in ("databento", "ninjatrader") for x in src):
            raise RegisterError(f"trezor {market} C: zdroj {', '.join(src)} nie je povolený (MT5 / CFD na trezor nejde)")
        if not any((v or {}).get("validated") for v in src.values()):
            raise RegisterError(f"trezor {market} C: zdroj dát C nie je overený (python -m tester.c_source check {market})")
        # 69_A A3: C sa otvára raz — až po dátume vyhodnotenia z hlavičky, okno C končí ním
        c_eval = header_c_eval(hypothesis, root)
        if c_eval is None:
            raise RegisterError(f"hypotéza {hypothesis}: hlavička nemá „## {C_SECTION}“ s `c_eval: YYYY-MM-DD`")
        if (today or date.today()) < c_eval:
            raise RegisterError(f"hypotéza {hypothesis}: trezor C sa otvára až {c_eval.isoformat()} (c_eval z hlavičky); "
                                "pozretie skôr = --peek (spálenie)")
    if k_of(market, vault, data) is None:
        raise RegisterError(f"trezor {market} {vault}: počiatočné k nie je spočítané (python -m tester.register k0 --write)")
    if not k0_committed(market, vault, root):
        raise RegisterError(f"trezor {market} {vault}: počiatočné k nie je commitnuté vo vaults.json (commit pred otvorením)")
    ke = (m.get("k_eff") or {}).get(vault)
    ke_head = ((((head_vaults(root) or {}).get("markets") or {}).get(market) or {}).get("k_eff") or {}).get(vault)
    if ke and ke != ke_head:
        raise RegisterError(f"trezor {market} {vault}: k_eff nie je commitnuté vo vaults.json (commit pred otvorením)")
    if vault == "B":
        ok, why = vault_length_ok(market)
        if not ok:
            raise RegisterError(f"trezor {market} B je krátky: {why}")
    if _opened_in(data, hypothesis, market, vault) or _opened_in(head_vaults(root), hypothesis, market, vault):
        raise RegisterError(f"hypotéza {hypothesis} už trezor {market} {vault} otvorila — druhé otvorenie = nová hypotéza")
    _refuse_reopen(hypothesis, f"vault:{market}:{vault}", f"trezor {market} {vault}", root)        # 49_A F1
    if vault == "B" and _is_published(hypothesis, root, data):
        raise RegisterError(f"hypotéza {hypothesis} je publikovaná (§7 T6): jej dôkaz je okno po publikácii, trezor B "
                            "sa neotvára (✅ len cez trezor C)")
    flags = header_flags(hypothesis, root)
    reg = flags["regime"].get(market)
    tr = vault_timerange(market, vault, data)
    if c_eval is not None:
        tr = f"{tr.split('-')[0]}-{_ymd(c_eval + timedelta(days=1))}"
    m.setdefault("opened", []).append({
        "hypothesis": hypothesis, "vault": vault, "keys": sorted(set(keys)), "date": (today or date.today()).isoformat(),
        "timerange": tr, "regime_measured": reg is not None, "regime_other": bool(reg and reg["other"]),
        "economic": flags["economic"], "few_trades": flags["few_trades"], "limits": flags["limits"],
        "studies_vault": flags["studies_vault"].get(market, []),
        "header_git": _git_file_hash(header_path(hypothesis, root)),
        # jednorazový token behu trezoru viazaný na konfiguráciu (41_C3 C3-19): spotrebuje ho prijatie behu
        # (`check_run_request(consume=True)`), ktoré zapíše `vault_run` — druhý beh na trezore sa odmietne
        "run_token": uuid.uuid4().hex, "config_id": config_id, "run_token_used": None})
    tq = vault_t_req(market, vault, data, hypothesis=hypothesis, economic=flags["economic"],
                     few_trades=flags["few_trades"], root=root, run_mode=run_mode)
    k = tq["k_eff"]
    # m a prah z otvorenia: vyhodnotenie ich berie odtiaľ, prepočet k_eff po otvorení ich nemení
    m["opened"][-1].update({"k_m": k, "k_added": _k_added(market, vault, data), "t_req": tq["t_req"],
                            "t_req_base": tq["t_req_base"], "k_warning": tq["warning"], "k_fallback": tq["k_fallback"]})
    save_vaults(data, root)
    _ledger_add({"kind": "open", "hypothesis": hypothesis, "lock": f"vault:{market}:{vault}",
                 "run_token": m["opened"][-1]["run_token"], "time": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                root)
    per = periods(market, data)[vault]
    return {"k": k, "t_req": tq["t_req"], "t_req_info": tq, "warning": tq["warning"],
            "period": [per[0].isoformat(), per[1].isoformat()] if per else None, "timerange": tr,
            "regime_measured": reg is not None and reg["other"], "run_token": m["opened"][-1]["run_token"]}


def open_year_a(hypothesis: str, config_id: str, root: Path | None = None, *, committed=_committed,
                today: date | None = None) -> dict[str, Any]:
    """Kontrola roka A raz na hypotézu (8a): jednorazový token behu viazaný na konfiguráciu, vo `vaults.json`
    `year_a[<hypotéza>]`. Druhé otvorenie sa odmietne (41_C3 C3-19)."""
    require_header(hypothesis, root, committed=committed)
    data = load_vaults(root)
    ya = data.setdefault("year_a", {})
    if hypothesis in ya:
        raise RegisterError(f"hypotéza {hypothesis}: rok A už bol otvorený {ya[hypothesis].get('date')} — rok A je raz")
    _refuse_reopen(hypothesis, "year_a", "rok A", root)                                              # 49_A F1
    if _is_published(hypothesis, root, data):
        raise RegisterError(f"hypotéza {hypothesis} je publikovaná (§7 T6): rok A leží v okne po publikácii, "
                            "druhý pohľad naň sa nepúšťa")
    ya[hypothesis] = {"date": (today or date.today()).isoformat(), "timerange": year_a_timerange(),
                      "config_id": config_id, "run_token": uuid.uuid4().hex, "run_token_used": None}
    save_vaults(data, root)
    _ledger_add({"kind": "open", "hypothesis": hypothesis, "lock": "year_a", "run_token": ya[hypothesis]["run_token"],
                 "time": datetime.now(timezone.utc).isoformat(timespec="seconds")}, root)
    return dict(ya[hypothesis])


def _sole_config(rows: Sequence[dict[str, Any]]) -> str | None:
    """Normalizovaný odtlačok (`config_of`) prvej konfigurácie rozpočtu — jediná konfigurácia publikovanej hypotézy."""
    for r in rows:
        if r.get("source") in BUDGET_SOURCES:
            return config_of(r.get("key"), r.get("pair") or r.get("market"), r.get("tf"), r.get("params"))
    return None


#: Kľúče, ktoré z registra stratégií vypadli, ale ich behy sú v archíve histórie alebo v stave automatu Mac mini
#: (`.nightsearch/archiv_pred_V2`). Legacy N rodiny ich musí zarátať (SMERNICA V2 krok 10, 64_A A5/A6):
#: {kľúč: koreň rodiny}. Rodinu s živým potomkom (napr. `nyvaes` s `logic_of="nyva"`) koreň spája.
DELETED_FAMILIES: dict[str, str] = {
    "nyva": "nyva",            # NYVA_SPEC vypadol z registra v 6c8109696 (balík žije, kópie nyvaes/nyvaesnet áno)
    "ibret": "ibret",          # IB RETRACE odstránená v 39bdf1379 (aj kópie trhov a C#)
    "ibretmgc": "ibret",
    "ibretmym": "ibret",
    "ibretnet": "ibret",
    "ibretmgcnet": "ibret",
    "ibretmymnet": "ibret",
    "nyvashape": "nyva",       # z registra vypadla v 6c8109696 (profil zmazal 4929f9510)
    "va80": "va80",            # MTK RANGE odstránená v b334c0905
    "va80net": "va80",
    "intraday": "intraday",    # INTRADAY 1.0 odstránená v 910335f5a
    # len v archíve behov (balík v dnešnej histórii gitu nie je): vlastné rodiny
    "orbgap": "orbgap",
    "bsprofile": "bsprofile",
    "eodmom": "eodmom",
    "uzlyprofilu": "uzlyprofilu",
    "pp_test": "pp_test",
}


def _family_parent(key: str) -> str | None:
    """Predloha kľúča v rodine: `base_key` (port do C#, kópia `eod`), inak `logic_of` len pri trhovej kópii
    (`spec.market` nastavený, SMERNICA 3a.8 `<predloha><trh>[net|eod]`); variant s vlastnou logikou bez trhu
    (`ibsentry`, `vwaporb`…) je samostatná rodina. Kľúč mimo registra podľa `DELETED_FAMILIES`."""
    try:
        from tradebot.strategies import STRATEGIES
    except Exception:          # noqa: BLE001 — bez registra stratégií len tabuľka zmazaných
        STRATEGIES = {}
    s = STRATEGIES.get(key)
    if s is None:
        p = DELETED_FAMILIES.get(key)
        return p if p and p != key else None
    if s.base_key:
        return s.base_key
    if s.logic_of and s.market:
        return s.logic_of
    return None


def family_root(key: str) -> str:
    """Koreň rodiny kľúča (rekurzívne cez `_family_parent`): `noaesnet` → `noaes` → `noa`, `nyvaes` → `nyva`.
    Jedno pravidlo pre legacy N (`legacy_all`) aj pre prekryv kľúčov (`_family`)."""
    from tradebot.strategies import canonical_key

    k = canonical_key(key) or key
    seen: set[str] = set()
    while k not in seen:
        seen.add(k)
        p = _family_parent(k)
        if not p:
            break
        k = canonical_key(p) or p
    return k


def _family(keys: Iterable[str]) -> set[str]:
    """Kľúče aj s predlohami po koreň rodiny (`family_root`): `noanet` dáva tie isté obchody ako `noa` (46_C D5)."""
    try:
        from tradebot.strategies import canonical_key
    except Exception:          # noqa: BLE001 — bez registra stratégií len samotné kľúče
        return set(keys)
    out: set[str] = set()
    for k in keys:
        out.add(k)
        c: str | None = canonical_key(k) or k
        seen: set[str] = set()
        while c and c not in seen:
            seen.add(c)
            out.add(c)
            p = _family_parent(c)
            c = (canonical_key(p) or p) if p else None
    return out


def _is_published(hypothesis: str, root: Path | None = None, data: dict[str, Any] | None = None) -> bool:
    """Hypotéza je publikovaná (§7 T6): hlavička má `## Publikovaná hypotéza` alebo vo `vaults.json` je jej zámok."""
    if published_n_of(hypothesis, root):
        return True
    return hypothesis in ((data if data is not None else load_vaults(root)).get("published") or {})


def open_published(hypothesis: str, market: str, keys: Sequence[str], config_id: str, root: Path | None = None, *,
                   committed=_committed, head_vaults=_head_vaults, today: date | None = None) -> dict[str, Any]:
    """Beh publikovanej hypotézy (§7 T6) raz: okno z hlavičky, jednorazový token viazaný na konfiguráciu
    (`vaults.json` `published[<hypotéza>]`) a spálenie trezoru, na ktorý okno siaha (trezor B: k + 1 za kľúč, ako
    `--peek`, s menom hypotézy). Okno nesmie siahať na trezor C. Vráti zápis zámku s `k` trezoru B."""
    require_header(hypothesis, root, committed=committed)
    pub = header_published(hypothesis, root)
    if pub is None:
        raise RegisterError(f"hypotéza {hypothesis}: hlavička nemá „## {PUBLISHED_SECTION}“ (`published_timerange`, `published_n`)")
    if market not in header_market_set(hypothesis, root):
        raise RegisterError(f"hypotéza {hypothesis}: trh {market} nie je v hlavičke („## Trhy“)")
    if not keys:
        raise RegisterError("beh publikovanej hypotézy potrebuje kľúče stratégií (kópie rodiny sa rátajú do k)")
    jedna = _sole_config(attempts(hypothesis, root))
    if jedna is None:
        raise RegisterError(f"hypotéza {hypothesis}: najprv krok 3 (ručný beh jej jedinej konfigurácie na L), potom T6")
    if config_id != jedna:
        raise RegisterError(f"hypotéza {hypothesis}: T6 musí bežať s jej jedinou konfiguráciou z registra (44_C C2)")
    data = load_vaults(root)
    pubs = data.setdefault("published", {})
    if hypothesis in pubs or hypothesis in ((head_vaults(root) or {}).get("published") or {}):
        raise RegisterError(f"hypotéza {hypothesis}: publikovaný test už bol otvorený — beží raz, druhý = nová hypotéza")
    _refuse_reopen(hypothesis, "published", "publikovaný test", root)                                # 49_A F1
    if hypothesis in (data.get("year_a") or {}):
        raise RegisterError(f"hypotéza {hypothesis}: rok A už bol otvorený — publikovaný test ho nahrádza, nie dopĺňa")
    if any(o.get("hypothesis") == hypothesis and o.get("vault") == "B"
           for m in (data.get("markets") or {}).values() for o in (m.get("opened") or [])):
        raise RegisterError(f"hypotéza {hypothesis}: trezor B už otvorila — publikovaný test sa nepúšťa")
    tr = pub["timerange"]
    z = [x for x in zones(tr, market) if x not in ("mimo",)]
    if "C" in z:
        raise RegisterError(f"okno publikovanej hypotézy {tr} siaha na trezor C {market} — C ostáva na ✅")
    # „raz“ aj naprieč hypotézami (44_C C3): okno nesmel nikto pozrieť s týmto kľúčom (`--peek`) a žiadna iná
    # publikovaná hypotéza nesmie mať prekryté okno na tom istom trhu so spoločným kľúčom alebo tou istou konfiguráciou
    od, do = _span(tr)
    kluce = _family(keys)
    for src in (data, head_vaults(root) or {}):
        for x in ((src.get("markets") or {}).get(market) or {}).get("peeks") or []:
            try:
                a, b = _span(str(x.get("timerange") or ""))
            except RegisterError:
                continue
            if a <= do and b >= od and kluce & _family(x.get("keys") or []):
                raise RegisterError(f"okno {tr} už pozrel {x.get('date')} kľúč {', '.join(sorted(x.get('keys') or []))} "
                                    f"(`--peek` {x.get('id')}) — publikovaný test by nebol prvý pohľad")
        for h, o in (src.get("published") or {}).items():
            if h == hypothesis or o.get("market") != market:
                continue
            a, b = _span(str(o.get("timerange")))
            if a <= do and b >= od and (kluce & _family(o.get("keys") or []) or o.get("config_id") == config_id):
                raise RegisterError(f"publikovaná hypotéza {h} už má test na {market} {o.get('timerange')} s tým istým "
                                    "kľúčom alebo konfiguráciou — kópia hypotézy nie je nový test")
    rec = {"date": (today or date.today()).isoformat(), "market": market, "timerange": tr, "keys": sorted(set(keys)),
           "config_id": config_id, "n": pub["n"],
           "limits": {k: pub[k] for k in PUBLISHED_LIMITS}, "zones": z,
           "header_git": _git_file_hash(header_path(hypothesis, root)),
           "run_token": uuid.uuid4().hex, "run_token_used": None}
    pubs[hypothesis] = rec
    burned = [x for x in z if x != "L"]
    if burned:
        m = data.setdefault("markets", {}).setdefault(market, {})
        m.setdefault("peeks", []).append({
            "id": uuid.uuid4().hex[:12], "date": rec["date"], "timerange": tr, "pair": None, "zones": burned,
            "keys": rec["keys"], "hypothesis": hypothesis, "note": f"publikovaná hypotéza {hypothesis} (§7 T6)",
            "used": rec["date"]})
    save_vaults(data, root)
    _ledger_add({"kind": "open", "hypothesis": hypothesis, "lock": "published", "run_token": rec.get("run_token"),
                 "time": datetime.now(timezone.utc).isoformat(timespec="seconds")}, root)
    return {**rec, "k": k_of(market, "B", data)}


def _ledger_path(root: Path | None) -> Path:
    """Lokálny denník registra: v spoločnom `.git` klonu (`REGISTER_LEDGER_FILE`); s `root` alebo s iným
    `REGISTER_DIR` (testy) vedľa toho registra — denník skutočného registra testy nikdy nezapíšu."""
    from tradebot.core import paths as _paths

    reg = Path(root if root is not None else REGISTER_DIR).resolve()
    if reg != Path(_paths.REGISTER_DIR).resolve():          # testy, iný register (51_C G4: `--root` skutočného nie)
        return reg / ".ledger.jsonl"
    return REGISTER_LEDGER_FILE


def _ledger(root: Path | None = None) -> list[dict[str, Any]]:
    p = _ledger_path(root)
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def _ledger_add(rec: dict[str, Any], root: Path | None = None) -> None:
    """Zapíše otvorenie zámku alebo spotrebovaný token s behom do denníka (len pridávanie, 47_B D2, 49_A F1)."""
    p = _ledger_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True, default=str) + "\n")


def _lock_key(info: dict[str, Any], pair: str | None) -> str:
    if info.get("vault"):
        return f"vault:{market_of(pair) or ''}:{info['vault']}"
    return "published" if info.get("published") else "year_a"


def _ledger_opened(hypothesis: str, lock: str, root: Path | None = None) -> dict[str, Any] | None:
    """Otvorenie zámku `lock` hypotézy podľa denníka (aj keď ho vrátený `vaults.json` už nemá)."""
    for x in _ledger(root):
        if x.get("kind") in ("open", "run") and x.get("hypothesis") == hypothesis and x.get("lock") == lock:
            return x
    return None


def _refuse_reopen(hypothesis: str, lock: str, what: str, root: Path | None) -> None:
    x = _ledger_opened(hypothesis, lock, root)
    if x is not None:
        raise RegisterError(f"hypotéza {hypothesis}: {what} už bol na tomto klone otvorený ({x.get('time')}) a vo "
                            "vaults.json chýba (vrátený register?) — otvorenie je raz; druhé = nová hypotéza")


def _upstream_vaults(root: Path | None = None) -> dict[str, Any] | None:
    """`vaults.json` vo vzdialenej vetve (`@{upstream}`, bez fetch) alebo None. V režime snímky je to snímka: hub ju
    pošle agentovi až po pushi."""
    text = _head_text(_vaults_path(root), "@{upstream}")
    try:
        return None if text is None else json.loads(text)
    except ValueError:
        return None


def _locks(data: dict[str, Any] | None) -> Iterable[dict[str, Any]]:
    """Všetky zámky s tokenom behu: otvorenia trezorov, rok A, publikované testy."""
    data = data or {}
    for m in (data.get("markets") or {}).values():
        yield from (m or {}).get("opened") or []
    yield from (data.get("year_a") or {}).values()
    yield from (data.get("published") or {}).values()


def token_spent(token: str | None, root: Path | None = None, *, upstream: Any = None) -> dict[str, Any] | None:
    """Token už raz pustil beh: lokálny denník (prežije `git checkout` aj `git clean` registra) alebo zámok
    s `run_token_used` v známom stave vzdialenej vetvy (`@{upstream}` bez fetch: po pushi a fetchi aj z iného
    klonu). Vráti {time, run, where} alebo None."""
    if not token:
        return None
    for x in _ledger(root):
        if x.get("kind") == "run" and x.get("run_token") == token:
            return {"time": x.get("time"), "run": x.get("run"), "where": "lokálny denník"}
    for o in _locks((upstream or _upstream_vaults)(root)):
        if o.get("run_token") == token and o.get("run_token_used"):
            return {"time": o.get("run_token_used"), "run": o.get("run"), "where": "vzdialená vetva"}
    return None


def published_lock(hypothesis: str, root: Path | None = None) -> dict[str, Any] | None:
    """Zámok publikovaného testu hypotézy z lokálneho `vaults.json`, alebo None."""
    return (load_vaults(root).get("published") or {}).get(hypothesis)


def published_lock_committed(hypothesis: str, root: Path | None = None) -> bool:
    """Zámok publikovaného testu je aj v commitnutom `vaults.json` (HEAD) s tým istým tokenom (44_C C9)."""
    head = ((_head_vaults(root) or {}).get("published") or {}).get(hypothesis)
    loc = published_lock(hypothesis, root)
    return bool(head and loc and head.get("run_token") == loc.get("run_token"))


def record_published(hypothesis: str, rec: dict[str, Any], trades: Iterable[dict[str, Any]],
                     root: Path | None = None) -> dict[str, Any]:
    """Výsledok publikovaného testu (§7 T6) z behu histórie, raz a nemenný. PF z `profit_abs`, t ako 8b
    (`tester.vault.t_stats`: min(t z R obchodov, t z mesačných súčtov R) pri ≥ 24 mesiacoch, inak HAC), počet obchodov;
    hranice zo zámku (= z hlavičky pri otvorení). Len beh, ktorý prijatie zapísalo ako `published_run`."""
    from .vault import months_of, r_multiples, t_stats

    s = rec.get("settings") or {}
    o = (load_vaults(root).get("published") or {}).get(hypothesis)
    if o is None:
        raise RegisterError(f"hypotéza {hypothesis}: publikovaný test nie je otvorený")
    if s.get("timerange") != o.get("timerange"):
        raise RegisterError(f"beh {rec.get('id')} nie je na okne publikovaného testu {o.get('timerange')} ({s.get('timerange')})")
    # tie isté kontroly ako `tester.vault.check_run` (44_C C10): spadnutý beh ani iné plnenie sa nezapíšu
    if rec.get("status") not in (None, "done"):
        raise RegisterError(f"beh {rec.get('id')} nedobehol ({rec.get('status')}) — výsledok sa nezapíše")
    if s.get("fill") != "v2":
        raise RegisterError(f"beh {rec.get('id')} nie je na fill v2 ({s.get('fill')}) — publikovaný test ide len s v2")
    if s.get("skip_roll") == "off":
        raise RegisterError(f"beh {rec.get('id')} má skip-roll off — publikovaný test ide s predvoleným rolovaním")
    check_roll_regime(hypothesis, s, f"publikovaný test, beh {rec.get('id')}", root, rec.get("result"))
    cid = config_of(s.get("strategy"), s.get("pair"), s.get("timeframe"), rec.get("params"))
    if not any(e.get("run") == rec.get("id") and e.get("config_id") == cid for e in events(hypothesis, "published_run", root)):
        raise RegisterError(f"beh {rec.get('id')} nie je beh publikovaného testu hypotézy {hypothesis} (published_run) — "
                            "len `cli run --hypothesis … --published`")
    rows = list(trades)
    pf, n = _pf_of(rows)
    ts = t_stats(r_multiples(rows), months_of(o["timerange"]))
    lim = o.get("limits") or dict(PUBLISHED_LIMITS)
    passed = (pf >= lim["published_pf_min"] and ts["t"] >= lim["published_t_min"]
              and n >= lim["published_trades_min"])
    return append_event(hypothesis, "published_result", {
        "run": rec.get("id"), "config_id": cid, "market": o.get("market"), "timerange": o.get("timerange"),
        "pf": None if not math.isfinite(pf) else round(pf, 4), "pf_inf": not math.isfinite(pf), "trades": n,
        "t": round(ts["t"], 4), "t_trades": round(ts["t_trades"], 4),
        "t_monthly": None if ts.get("t_monthly") is None else round(ts["t_monthly"], 4),
        "t_hac": round(ts["t_hac"], 4), "months": ts.get("months"), "limits": lim, "n": o.get("n"),
        "fill": s.get("fill"), "skip_roll": s.get("skip_roll"), "key": s.get("strategy"), "pair": s.get("pair"),
        **_roll_field(s, rec.get("result")), "passed": bool(passed),
        "status": "prešiel" if passed else "❌"}, root)


def _git_file_hash(path: Path) -> str | None:
    try:
        rel = str(path.resolve().relative_to(REPO.resolve())).replace("\\", "/")
        out = subprocess.run(["git", "log", "-1", "--format=%H", "--", rel], cwd=REPO, capture_output=True, text=True)
    except (ValueError, OSError):
        return None
    return out.stdout.strip() or None


def header_problems_section(path: Path, name: str) -> bool:
    """True, ak voliteľná časť hlavičky chýba alebo je len šablóna."""
    body = _sections(path.read_text(encoding="utf-8")).get(name, "")
    return not body or body.startswith("Meranie pred otvorením") or all(_PLACEHOLDER.match(x) or not x.strip()
                                                                        for x in body.splitlines())


def lock_wf(hypothesis: str, root: Path | None = None, *, today: date | None = None) -> None:
    """Walk-forward sa pre hypotézu púšťa raz (krok 6); druhý = nová hypotéza."""
    data = load_vaults(root)
    wf = data.setdefault("wf", {})
    if hypothesis in wf:
        # zámok bez jediného zapísaného výsledku WF (wf_result ani pokusu zo zdroja wf) = beh spadol pred výpočtom
        # (napr. 6. 12. 2026 WF bez Python runnera) — nič sa nevidelo, zámok sa smie vziať znova
        # WF „videl“ výsledok len vtedy, keď mal testovacie obchody; 0 obchodov mimo ladenia = meranie neprebehlo
        # (napr. 6. 12. 2026 WF bez výnimky pod limit obchodov — žiadny fold nemal použiteľné parametre)
        videl = any((e.get("gates") or {}).get("trades") != 0 for e in events(hypothesis, "wf_result", root))
        if videl:
            raise RegisterError(f"hypotéza {hypothesis}: walk-forward už bežal {wf[hypothesis].get('date')} — druhý = nová hypotéza")
        wf[hypothesis] = {**wf[hypothesis], "retry": (today or date.today()).isoformat()}
        save_vaults(data, root)
        return
    wf[hypothesis] = {"date": (today or date.today()).isoformat()}
    save_vaults(data, root)


def year_a_timerange() -> str:
    return f"{_ymd(_d(YEAR_A[0]))}-{_ymd(_d(YEAR_A[1]) + timedelta(days=1))}"


def _pf_of(trades: Iterable[dict[str, Any]]) -> tuple[float, int]:
    rows = list(trades)
    gp = sum(float(t.get("profit_abs") or 0) for t in rows if float(t.get("profit_abs") or 0) > 0)
    gl = -sum(float(t.get("profit_abs") or 0) for t in rows if float(t.get("profit_abs") or 0) < 0)
    return (gp / gl if gl > 0 else (math.inf if gp > 0 else 0.0)), len(rows)


def record_year_a(hypothesis: str, rec: dict[str, Any], trades: Iterable[dict[str, Any]],
                  root: Path | None = None) -> dict[str, Any]:
    """Rok A (8a, len negatívna kontrola) z behu histórie — PF sa počíta z obchodov, nezadáva sa číslom (34_A A11).
    Beh musí byť presne na roku A a raz; druhý výsledok sa neprepíše."""
    s = rec.get("settings") or {}
    if s.get("timerange") != year_a_timerange():
        raise RegisterError(f"beh {rec.get('id')} nie je na roku A {year_a_timerange()} ({s.get('timerange')})")
    check_roll_regime(hypothesis, s, f"rok A, beh {rec.get('id')}", root, rec.get("result"))
    # len beh, ktorý prijatie zapísalo ako `year_a_run` (token otvorenia roka A, 41_C3 C3-19)
    cid = config_of(s.get("strategy"), s.get("pair"), s.get("timeframe"), rec.get("params"))
    if not any(e.get("run") == rec.get("id") and e.get("config_id") == cid for e in events(hypothesis, "year_a_run", root)):
        raise RegisterError(f"beh {rec.get('id')} nie je beh otvorenia roka A hypotézy {hypothesis} (year_a_run) — "
                            "rok A len `cli run --hypothesis … --year-a`")
    pf, n = _pf_of(trades)
    return append_event(hypothesis, "year_a", {"run": rec.get("id"), "pf": None if not math.isfinite(pf) else round(pf, 4),
                                               "pf_inf": not math.isfinite(pf), "trades": n, "key": s.get("strategy"),
                                               "pair": s.get("pair"), "fill": s.get("fill"), **_roll_field(s, rec.get("result")),
                                               "config_id": config_of(s.get("strategy"), s.get("pair"), s.get("timeframe"),
                                                                      rec.get("params"))}, root)


def year_a_of(key: str | None, pair: str | None, tf: str | None, params: dict[str, Any] | None,
              root: Path | None = None) -> dict[str, Any] | None:
    """Zapísaný rok A (8a) konfigurácie z ktorejkoľvek hypotézy registra (posledný), alebo None. Stránka výsledkov
    rok A len **zobrazí** odtiaľto — nový beh na roku A mimo `cli run --year-a` nepúšťa (41_C3 C3-10)."""
    cid = config_of(key, pair, tf, params)
    found = None
    for h in _hypotheses(root):
        for e in events(h, "year_a", root):
            if e.get("config_id") == cid:
                found = {**e, "hypothesis": h}
    return found


#: Body v mene parametra = prah v bodoch / tickoch (8c: bodové prahy na inom trhu nesedia -> ⏳)
_POINT_PARAM = re.compile(r"(points|pts|ticks|pips)", re.I)


def point_thresholds(params: dict[str, Any]) -> list[str]:
    """Parametre s prahom v bodoch/tickoch, ktoré sú zapnuté (nenulové)."""
    out = []
    for k, v in (params or {}).items():
        if _POINT_PARAM.search(k) and not isinstance(v, bool) and isinstance(v, (int, float)) and v != 0:
            out.append(k)
    return sorted(out)


def record_other_market(hypothesis: str, rec: dict[str, Any], trades: Iterable[dict[str, Any]], *, home: str,
                        root: Path | None = None) -> dict[str, Any]:
    """8c: beh bez zmeny parametrov na **L** iného trhu (34_A A12). Overí, že obdobie leží v L toho trhu, určí, či je
    trh príbuzný (`tester.vault.RELATED`) alebo iného typu, a či má stratégia bodové prahy (-> najviac ⏳)."""
    from .vault import RELATED

    s = rec.get("settings") or {}
    check_other_market(hypothesis, s.get("pair"), home, root)                    # 53_C H1, 54_A I1, I3
    check_roll_regime(hypothesis, s, f"8c, beh {rec.get('id')}", root, rec.get("result"))   # U5.2 bod 6
    home = norm_market(home)
    market = market_of(s.get("pair"))
    if market is None and str(s.get("pair") or "").upper().startswith("ETH"):
        market = "ETH"
    tr = s.get("timerange") or ""
    if market in MARKETS and not str(s.get("pair") or "").upper().startswith("ETH"):
        check_search(tr, market, "8c (iný trh)")
    elif str(s.get("pair") or "").upper().startswith("ETH"):
        check_search(tr, "BTC", "8c (ETH na L BTC)")
        market = "ETH"
    related = market in RELATED.get(home, ())
    pf, n = _pf_of(trades)
    pts = point_thresholds(rec.get("params") or {})
    return append_event(hypothesis, "other_market", {
        "run": rec.get("id"), "market": market, "pair": s.get("pair"), "timerange": tr, "related": related,
        "pf": None if not math.isfinite(pf) else round(pf, 4), "trades": n, "points": pts, "home": home,
        "params_id": params_of(s.get("strategy"), s.get("timeframe"), rec.get("params")), "key": s.get("strategy"),
        **_roll_field(s, rec.get("result"))}, root)


def sign(hypothesis: str, *, by: str, status_row: dict[str, Any], root: Path | None = None) -> dict[str, Any]:
    """Podpis používateľa (✅) — záznam s dátumom, stavom a konfiguráciou, ku ktorej sa viaže. Bez neho ✅ nie je;
    nový výsledok po podpísanom stave podpis zruší (`context`)."""
    if not by.strip():
        raise RegisterError("podpis potrebuje meno (--by)")
    return append_event(hypothesis, "signed", {"by": by.strip(), "date": date.today().isoformat(),
                                               "status_time": status_row.get("time"),
                                               "config_id": status_row.get("config_id")}, root)


#: udalosti, po ktorých podpis ✅ prestane platiť (nový výsledok = treba nový podpis, 41_C3 C3-5)
_RESULT_EVENTS = ("robust", "vault_result", "year_a", "other_market", "wf_result", "published_result", "step1",
                  "verdict")


def context(hypothesis: str, root: Path | None = None, *, config: str | None = None,
            key: str | None = None) -> dict[str, Any]:
    """Všetko, z čoho sa počíta stav (32_A A8): N, N_eff, PBO a mesačné rady z pokusov, legacy/štúdia zo zdrojov
    a hlavičky, výsledky trezoru, roka A, 8c, odolnosti a podpis z udalostí, podmienky z hlavičky. Nič z prepínačov.

    Stav patrí **jednej konfigurácii** (41_C3 C3-5): `config` = odtlačok (`config_of`), bez neho konfigurácia
    poslednej udalosti `robust`. Odolnosť a plató sa zlučujú len z udalostí tejto konfigurácie; trezor a rok A len
    z behov s tou istou konfiguráciou; 8c s tými istými parametrami (`params_id`); WF s tým istým kľúčom stratégie.
    Podpis platí, len keď po stave, ktorý podpísal, nepribudol žiadny nový výsledok."""
    from .overfit import pbo_of_register

    rows = attempts(hypothesis, root)
    ev = _lines(hypothesis, root)
    robust_ev = [r for r in ev if r.get("event") == "robust"]
    if config is None and _is_published(hypothesis, root):
        # publikovaná hypotéza má jednu konfiguráciu (44_C C1): stav sa počíta len pre ňu, nie pre poslednú robust
        config = _sole_config(rows)
    if config is None:
        full = [r for r in robust_ev if not r.get("partial")]
        config = (full or robust_ev or [r for r in ev if r.get("event") == "step1"] or [{}])[-1].get("config_id")
    robust: dict[str, Any] = {}
    for r in robust_ev:                   # odolnosť a plató môžu prísť zvlášť: neskorší zápis prepíše kľúč
        if r.get("config_id") == config:
            robust.update({k: v for k, v in r.items() if k not in ("event", "partial", "time")})
    pid = robust.get("params_id")
    key = robust.get("key") or key        # `key` z volania: konfigurácia bez udalostí (verdikt kľúča, 73_B)

    def mine(kind: str) -> list[dict[str, Any]]:
        return [r for r in ev if r.get("event") == kind and r.get("config_id") == config]

    vault_runs = {r.get("run"): r for r in mine("vault_run")}
    vaults = [r for r in ev if r.get("event") == "vault_result" and (r.get("config_id") == config
                                                                     or (r.get("run") in vault_runs))]
    year_a = mine("year_a")
    others = [r for r in ev if r.get("event") == "other_market" and pid is not None and r.get("params_id") == pid]
    wfs = [r for r in ev if r.get("event") == "wf_result" and (key is None or r.get("strategy") in (None, key))]
    if _is_published(hypothesis, root):   # pevný WF publikovanej hypotézy platí len pre jej konfiguráciu (46_C D4)
        wfs = [r for r in wfs if r.get("config_id") == config]
    signed = [r for r in ev if r.get("event") == "signed"]
    sig = signed[-1] if signed else None
    if sig is not None:
        idx = [i for i, r in enumerate(ev) if r.get("event") == "status" and r.get("time") == sig.get("status_time")]
        po = idx and any(r.get("event") in _RESULT_EVENTS for r in ev[idx[-1] + 1:])
        if not idx or po or ev[idx[-1]].get("config_id") != config:
            sig = None                    # nový výsledok po podpísanom stave alebo iná konfigurácia -> nový podpis
    statuses = [r for r in ev if r.get("event") == "status"]
    step1 = mine("step1")
    key = key or (step1[-1].get("key") if step1 else None)
    # verdikt zo smernice (§7): posledný zápis pre kľúč (alebo celú hypotézu, `key` None) a konfiguráciu (alebo všetky)
    verdict: dict[str, Any] | None = None
    last: dict[tuple[Any, Any], dict[str, Any]] = {}
    for r in ev:
        if r.get("event") == "verdict" and r.get("key") in (None, key) and r.get("config_id") in (None, config):
            last[(r.get("key"), r.get("config_id"))] = r
    order = {"❌": 0, "⚠": 1, "⏳": 2}
    for r in last.values():
        if r.get("status") in order and (verdict is None or order[r["status"]] < order[verdict["status"]]):
            verdict = r
    header = header_flags(hypothesis, root)
    pb = pbo_of_register(rows)
    pub_n = (header.get("published") or {}).get("n")
    fam = family_n(hypothesis, root)
    # publikovaný test (§7 T6): výsledok len tej istej konfigurácie; bez robust udalosti jediný výsledok hypotézy
    # T6 beží raz na hypotézu: jeho výsledok je stav hypotézy bez ohľadu na konfiguráciu (44_C C1)
    pubs = [r for r in ev if r.get("event") == "published_result"]
    pub_flag = header.get("published") or (load_vaults(root).get("published") or {}).get(hypothesis)
    # beh s tokenom bez zapísaného výsledku (aj beh len z lokálneho denníka po vrátení registra, 49_A F2)
    vysledok = {"vault_run": "vault_result", "year_a_run": "year_a", "published_run": "published_result"}
    hotove = {(r.get("event"), r.get("run")) for r in ev if r.get("event") in vysledok.values()}
    pending = [r for r in ev if r.get("event") in vysledok and (vysledok[r["event"]], r.get("run")) not in hotove]
    return {"hypothesis": hypothesis, "config_id": config, "params_id": pid,
            "published": pub_flag, "published_result": pubs[-1] if pubs else None,
            "N": n_trials(rows, pub_n), "N_eff": n_eff(rows, published_n=pub_n), "pbo": None if pb is None else pb["pbo"],
            # §15 (104_A bod 1): N rodiny z hlavičky len ako informácia pre DSR (§13.3), stav ani `N` nemení
            "N_family": fam["n"], "N_total": n_trials(rows, pub_n) + fam["n"], "family": fam,
            "pbo_detail": pb, "legacy": any(r.get("source") == "legacy" for r in rows),
            "from_study": any(r.get("source") == "study" for r in rows) or bool(header.get("studies_vault")),
            "vault": vaults, "year_a": year_a[-1] if year_a else None,
            "other_market": others, "robust": robust or None,
            "wf": wfs[-1] if wfs else None, "signed": sig, "status": statuses[-1] if statuses else None,
            "header": header, "pending_runs": pending, "key": key,
            "krok10": header_krok10(hypothesis, root) is not None,
            "step1": step1[-1] if step1 else None, "verdict": verdict}


# -- počiatočné k ------------------------------------------------------------ #

def _settings_of_line(line: str) -> dict[str, Any] | None:
    i = line.find('"settings"')
    if i < 0:
        return None
    j = line.find("{", i)
    try:
        obj, _ = json.JSONDecoder().raw_decode(line, j)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def _runs_settings(runs_dir: Path, archive_dir: Path) -> Iterable[dict[str, Any]]:
    """Nastavenia všetkých behov histórie aj archívu (len `settings`, bez parsovania krivky)."""
    if runs_dir.exists():
        for p in runs_dir.glob("*/run.json"):
            try:
                s = json.loads(p.read_text(encoding="utf-8")).get("settings")
            except (OSError, ValueError):
                continue
            if isinstance(s, dict):
                yield s
    if archive_dir.exists():
        for p in sorted(archive_dir.glob("runs-*.jsonl.gz")):
            with gzip.open(p, "rt", encoding="utf-8") as f:
                for line in f:
                    s = _settings_of_line(line)
                    if s is not None:
                        yield s


def initial_k(runs_dir: Path | None = None, archive_dir: Path | None = None,
              settings: Iterable[dict[str, Any]] | None = None,
              registry_keys: Sequence[str] | None = None) -> dict[str, dict[str, Any]]:
    """Počiatočné k trezoru B každého trhu: kľúče stratégií (rodiny aj kópie), ktoré mali beh dotýkajúci sa
    obdobia trezoru, + štúdie §1, ktoré ho videli. Prísny horný odhad (§9): každý kľúč sa ráta, aj keď beh bol
    len jeden. Behy automatu na Mac mini mimo histórie (`gl_state`, `hyper_state`) tu nie sú."""
    from tradebot.strategies import canonical_key

    keys: dict[str, set[str]] = {m: set() for m in MARKETS}
    src = settings if settings is not None else _runs_settings(Path(runs_dir or RUNS_DIR), Path(archive_dir or ARCHIVE_DIR))
    n_runs: dict[str, int] = {m: 0 for m in MARKETS}
    for s in src:
        market = market_of(s.get("pair"))
        tr = s.get("timerange")
        if market is None or not tr:
            continue
        try:
            if "B" not in zones(tr, market):
                continue
        except (RegisterError, ValueError):
            continue
        key = canonical_key(s.get("strategy")) or "ibs"
        keys[market].add(key)
        n_runs[market] += 1
    if registry_keys is None:
        from tradebot.strategies import STRATEGIES

        registry_keys = [k for k in STRATEGIES if not k.startswith("demo")]
    out = {}
    for m in MARKETS:
        b0, b1 = periods(m)["B"]                                         # type: ignore[misc]
        studies = sorted({name for name, mk, a, b in STUDIES if mk == m and _d(a) <= b1 and _d(b) >= b0})
        parts = {"behy": len(keys[m])}
        rodiny = set(keys[m])
        if _d(REFERENCE_SPAN[0]) <= b1 and _d(REFERENCE_SPAN[1]) >= b0:
            rodiny |= set(registry_keys)             # referenčné okná videli všetky legacy kľúče
            parts["referenčné okná (všetky kľúče registra)"] = len(registry_keys)
        n_rodin = len(rodiny)
        tri = TRIEDENIE.get(m)
        if tri and _d(tri[0]) <= b1 and _d(tri[1]) >= b0 and n_rodin < TRIEDENIE_FAMILIES:
            parts["triedenie starých rokov (najmenej rodín)"] = TRIEDENIE_FAMILIES
            n_rodin = TRIEDENIE_FAMILIES
        parts["štúdie"] = len(studies)
        out[m] = {"k": n_rodin + len(studies), "keys": sorted(rodiny), "studies": studies, "parts": parts,
                  "runs": n_runs[m], "computed": date.today().isoformat(),
                  "note": "prísny horný odhad (§1, §9): kľúče s behom v trezore (história aj archív), pri prekryve "
                          "s referenčnými oknami 10/2021–9/2026 všetky kľúče registra, triedenie a štúdie §1; "
                          "gl_state/hyper_state z Mac mini nie sú v repe"}
    return out


def _params_of_line(line: str) -> dict[str, Any] | None:
    i = line.find('"params"')
    if i < 0:
        return None
    j = line.find("{", i)
    try:
        obj, _ = json.JSONDecoder().raw_decode(line, j)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def history_n(keys: Iterable[str], runs_dir: Path | None = None, archive_dir: Path | None = None) -> dict[str, int]:
    """Odhad N legacy stratégie z histórie behov (aj archívu): počet rôznych nastavení (parametre, pár, TF) na kľúč.
    Behy automatu Mac mini, ktoré sa do histórie nevrátili (`gl_state`, `hyper_state`, `glwr`, `glrr`), tu nie sú —
    ich odhad sa pripíše zvlášť (`register legacy … --n`)."""
    from tradebot.strategies import canonical_key

    chcene = {canonical_key(k) or k for k in keys}
    seen: dict[str, set[str]] = {k: set() for k in chcene}

    def add(s: dict[str, Any] | None, params: dict[str, Any] | None) -> None:
        if not isinstance(s, dict):
            return
        key = canonical_key(s.get("strategy")) or "ibs"
        if key in seen:
            ident = json.dumps([s.get("pair"), s.get("timeframe"), params or {}], sort_keys=True, default=str)
            seen[key].add(hashlib.sha1(ident.encode()).hexdigest())

    rd, ad = Path(runs_dir or RUNS_DIR), Path(archive_dir or ARCHIVE_DIR)
    if rd.exists():
        for p in rd.glob("*/run.json"):
            try:
                r = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            add(r.get("settings"), r.get("params"))
    if ad.exists():
        for p in sorted(ad.glob("runs-*.jsonl.gz")):
            with gzip.open(p, "rt", encoding="utf-8") as f:
                for line in f:
                    add(_settings_of_line(line), _params_of_line(line))
    return {k: len(v) for k, v in seen.items()}


def legacy_counts(state_dir: Path) -> dict[str, dict[str, int]]:
    """Odhad behov automatu Mac mini mimo histórie (U6.6, 32_A A14) zo stavových súborov `.nightsearch`
    (`gl_state.json`: `combos` alebo počet `seen`; `hyper_state.json`: `trials`; `wr_state.json`: `trials`;
    `rr_state.json`: `done` všetkých úloh, ktoré patria `glrr.KEY` = ibsentry). Vráti {kľúč: {zdroj: počet}}.
    Pozor: `gl_state.json` má ~1 GB — jednorazový príkaz, nie súčasť bežnej cesty."""
    out: dict[str, dict[str, int]] = {}

    def add(key: str, src: str, n: int) -> None:
        if key and n:
            out.setdefault(key, {})[src] = out.setdefault(key, {}).get(src, 0) + int(n)

    def load(name: str) -> Any:
        p = state_dir / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    gl = load("gl_state.json") or {}
    for k, v in gl.items():
        if isinstance(v, dict):
            add(k, "gl_state", int(v.get("combos") or len(v.get("seen") or [])))
    hy = load("hyper_state.json") or {}
    for k, n in (hy.get("trials") or {}).items():
        add(k, "hyper_state", int(n or 0))
    wr = load("wr_state.json") or {}
    for k, v in wr.items():
        if isinstance(v, dict):
            add(k, "glwr", int(v.get("trials") or len(v.get("seen") or [])))
    rr = load("rr_state.json") or {}
    add("ibsentry", "glrr", sum(int(v.get("done") or 0) for v in rr.values() if isinstance(v, dict)))
    return out


#: stavové súbory automatu Mac mini, ktoré `legacy-all --write` vyžaduje (`legacy_counts`)
LEGACY_STATE_FILES = ("gl_state.json", "hyper_state.json", "wr_state.json", "rr_state.json")


def legacy_all(state_dir: Path, *, keys: Iterable[str] | None = None, write: bool = False,
               root: Path | None = None, history: bool = True,
               report: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Legacy N pre všetky rodiny webapp (U6.6): `history_n` (história behov) + `legacy_counts` (automat).
    Rodina = koreň `family_root` a všetky kľúče s ním (porty, kópie trhov, zmazané z `DELETED_FAMILIES`); hypotéza
    registra `legacy-<koreň>`. `report["outside_families"]` = kľúče automatu bez rodiny (pri `write` chyba). S `write` sa zapíše
    riadok `source: legacy` (len raz na hypotézu — druhý zápis sa preskočí)."""
    from tradebot.strategies import STRATEGIES, canonical_key

    fam: dict[str, set[str]] = {}
    for k in [*STRATEGIES, *(d for d in DELETED_FAMILIES if d not in STRATEGIES)]:
        if k.startswith("demo"):
            continue
        fam.setdefault(family_root(k), set()).add(k)
    if write:                  # 65_C C1: prázdny alebo neúplný stav automatu by zapísal N len z histórie, raz a navždy
        chyba = [n for n in LEGACY_STATE_FILES if not (Path(state_dir) / n).exists()]
        if chyba:
            raise RegisterError(f"legacy-all --write: v {state_dir} chýba {', '.join(chyba)}")
    auto = legacy_counts(Path(state_dir))
    if write and not sum(sum(v.values()) for v in auto.values()):
        raise RegisterError(f"legacy-all --write: automat v {state_dir} dal 0 pokusov")
    vsetky = {canonical_key(m) or m for m in set().union(*fam.values())}
    mimo_rodin = sorted(k for k in auto if (canonical_key(k) or k) not in vsetky)
    if report is not None:
        report["outside_families"] = mimo_rodin
    if write and mimo_rodin and keys is None:
        raise RegisterError(f"legacy-all: kľúče automatu mimo rodín {mimo_rodin} — doplň DELETED_FAMILIES")
    if keys is not None:
        chcene = set(keys)
        fam = {b: m for b, m in fam.items() if b in chcene or m & chcene}
    # história sa prečíta raz pre všetky rodiny (archív má ~1,6 GB gz; po rodinách to bežalo hodiny)
    hist_all = history_n(sorted(set().union(*fam.values()))) if history and fam else {}
    rows = []
    for base, members in sorted(fam.items()):
        hist = {k: n for k, n in hist_all.items() if k in {canonical_key(m) or m for m in members}}
        mimo = {src: n for k in sorted(members) for src, n in (auto.get(k) or {}).items()}
        per_key = {k: auto[k] for k in sorted(members) if k in auto}
        n = sum(hist.values()) + sum(sum(v.values()) for v in per_key.values())
        row = {"hypothesis": f"legacy-{base}", "keys": sorted(members), "n": n, "history": hist,
               "outside_history": per_key, "sources": sorted(mimo)}
        if write:
            h = row["hypothesis"]
            if not any(r.get("source") == "legacy" for r in attempts(h, root)):
                append(h, {"source": "legacy", "key": ",".join(row["keys"]), "n": n, "history": hist,
                           "outside_history": per_key, "note": "legacy-all (U6.6): história + gl/hyper/wr/rr state"}, root)
                row["written"] = True
        rows.append(row)
    return rows


# -- CLI --------------------------------------------------------------------- #

def _print_status(st: dict[str, Any]) -> None:
    print(f"{st['hypothesis']}: {st['attempts']} pokusov, rozpočet {st['budget_used']}/{st['budget']}, "
          f"N {st['N']}, N_eff {st['N_eff']}, voľné parametre {len(st['free_params'])}/{MAX_FREE_PARAMS}"
          + (f" ({', '.join(st['free_params'])})" if st["free_params"] else ""))
    if st["sources"]:
        print("  zdroje: " + ", ".join(f"{k} {v}" for k, v in st["sources"].items()))
    for o in st["vaults_opened"]:
        print(f"  trezor {o['vault']} otvorený {o['date']} ({', '.join(o['keys'])})")
    if st["wf"]:
        print(f"  walk-forward {st['wf'].get('date')}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tester.register", description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", help="adresár registra (default tester/register)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new", help="šablóna hlavičky hypotézy")
    p.add_argument("hypothesis")
    p = sub.add_parser("check", help="je hlavička hotová a commitnutá?")
    p.add_argument("hypothesis")
    p = sub.add_parser("status", help="N, N_eff, rozpočet, voľné parametre a trezory")
    p.add_argument("hypothesis", nargs="?")
    p = sub.add_parser("periods", help="rozdelenie trhu (§1)")
    p.add_argument("market", nargs="?")
    p = sub.add_parser("k0", help="počiatočné k trezorov z histórie behov a štúdií")
    p.add_argument("--write", action="store_true", help="zapísať do vaults.json (potom commitnúť)")
    p = sub.add_parser("open", help="otvoriť trezor (raz na hypotézu)")
    p.add_argument("hypothesis")
    p.add_argument("market")
    p.add_argument("vault", choices=("B", "C"))
    p.add_argument("--keys", required=True, help="kľúče stratégií oddelené čiarkou (všetky kópie, ktoré trezor uvidia)")
    p = sub.add_parser("legacy", help="zapíše odhad N legacy stratégie (história behov + --n z Mac mini)")
    p.add_argument("hypothesis")
    p.add_argument("--keys", required=True, help="kľúče rodiny oddelené čiarkou (všetky kópie)")
    p.add_argument("--n", type=int, default=0, help="behy mimo histórie (gl_state, hyper_state, glwr, glrr, štúdie)")
    p.add_argument("--note", default="")
    p = sub.add_parser("regime", help="zmeria iný režim trezoru B proti L (riadok do hlavičky „## Iný režim“)")
    p.add_argument("market")
    p = sub.add_parser("year-a", help="zapíše rok A hypotézy z behu histórie (PF z obchodov, raz)")
    p.add_argument("hypothesis")
    p.add_argument("run_id")
    p = sub.add_parser("published", help="zapíše výsledok publikovaného testu (§7 T6) z behu histórie (raz)")
    p.add_argument("hypothesis")
    p.add_argument("run_id")
    p = sub.add_parser("other-market", help="zapíše 8c (iný trh, len jeho L) z behu histórie")
    p.add_argument("hypothesis")
    p.add_argument("run_id")
    p.add_argument("--home", required=True, help="domovský trh hypotézy (trh trezoru)")
    p = sub.add_parser("sign", help="podpis používateľa pre ✅ (len interaktívne, meno hypotézy na potvrdenie)")
    p.add_argument("hypothesis")
    p.add_argument("--by", required=True)
    p = sub.add_parser("legacy-all", help="legacy N všetkých rodín webapp (história + stav automatu; jednorazovo)")
    p.add_argument("--state-dir", default=str(LEGACY_STATE_DIR),
                   help="adresár s gl_state.json, hyper_state.json, wr_state.json, rr_state.json")
    p.add_argument("--write", action="store_true", help="zapísať riadky legacy do registra (inak len výpis)")
    p = sub.add_parser("c-list", help="zoznam kľúčov, ktoré smú otvoriť trezor C trhu (≤ 10, schvaľuje používateľ)")
    p.add_argument("market")
    p.add_argument("keys", nargs="*", help="kľúče; bez nich len vypíše zoznam")
    p.add_argument("--note", default="")
    p = sub.add_parser("k-eff", help="k_eff trezoru B z mesačného PnL kľúčov na L (§13 bod 1)")
    p.add_argument("market")
    p.add_argument("--series", help="JSON {kľúč: {RRRR-MM: PnL}} (predvolene tester/register/k_eff/<TRH>.json)")
    p.add_argument("--write", action="store_true", help="zapísať do vaults.json (commit pred otvorením trezoru)")
    p.add_argument("--allow-off", action="store_true",
                   help="zapísať aj série v režime --roll-adjust off (rozhodnutie 16. 12. 2026: k_eff ide v on)")
    p = sub.add_parser("treq", help="t_req pre k")
    p.add_argument("k", type=int)
    p.add_argument("--economic", action="store_true")
    p.add_argument("--few-trades", action="store_true")
    p.add_argument("--skew", action="store_true")
    p.add_argument("--others", default="", help="t iných hypotéz na trezore (čiarkou) pre BHY")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8")         # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass
    root = Path(a.root) if a.root else None
    try:
        if a.cmd == "c-list":
            if a.keys:
                cl = set_c_list(a.market, a.keys, root, note=a.note)
                print(f"zoznam pre C {a.market}: {', '.join(cl['keys'])} (k C = {len(cl['keys'])}) — commitni vaults.json")
            else:
                print(f"zoznam pre C {a.market}: {c_list(a.market, load_vaults(root))} (HEAD: "
                      f"{c_list(a.market, _head_vaults(root) or {})})")
            return 0
        if a.cmd == "new":
            path = header_path(a.hypothesis, root)
            if path.exists():
                raise RegisterError(f"{path} už existuje")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(header_template(a.hypothesis), encoding="utf-8")
            print(f"{path}: vyplň všetky časti a commitni ju pred prvým behom")
        elif a.cmd == "check":
            require_header(a.hypothesis, root)
            print(f"{a.hypothesis}: hlavička je hotová a commitnutá; trhy {', '.join(header_markets(a.hypothesis, root))}")
        elif a.cmd == "status":
            for h in ([a.hypothesis] if a.hypothesis else _hypotheses(root)):
                _print_status(status(h, root))
            data = load_vaults(root)
            if not a.hypothesis:
                for m in MARKETS:
                    k = k_of(m, "B", data)
                    print(f"trezor {m} B: " + (f"k {k}, t_req {t_req(k):.2f}" if k else "počiatočné k nie je spočítané"))
        elif a.cmd == "periods":
            for m in ([a.market] if a.market else list(MARKETS)):
                p_ = periods(m, load_vaults(root))
                print(f"{m}: L {p_['L'][0]} – {p_['L'][1]} ({l_timerange(m)}), trezor B {p_['B'][0]} – {p_['B'][1]}, "
                      f"rok A {p_['A'][0]} – {p_['A'][1]}, WF {MARKETS[m].wf[0]}/{MARKETS[m].wf[1]} mes.")
                print("   okná L: " + ", ".join(l_windows(m)))
        elif a.cmd == "k0":
            res = initial_k()
            for m, r in res.items():
                print(f"{m}: k0 {r['k']}, t_req {t_req(max(1, r['k'])):.2f} — "
                      + ", ".join(f"{k} {v}" for k, v in r["parts"].items())
                      + (f" ({', '.join(r['studies'])})" if r["studies"] else "") + f"; {r['runs']} behov v trezore")
            if a.write:
                data = load_vaults(root)
                for m, r in res.items():
                    mk = data.setdefault("markets", {}).setdefault(m, {})
                    mk.update({"L": list(MARKETS[m].L), "B": list(MARKETS[m].B), "A": list(YEAR_A)})
                    mk.setdefault("c_from", None)
                    mk.setdefault("k0", {})["B"] = r
                print(f"zapísané do {save_vaults(data, root)} — commitni ho, až potom sa trezor smie otvoriť")
        elif a.cmd == "open":
            r = open_vault(a.hypothesis, a.market, a.vault, [x.strip() for x in a.keys.split(",") if x.strip()], root)
            print(f"trezor {a.market} {a.vault} otvorený pre {a.hypothesis}: obdobie {r['period'][0]} – {r['period'][1]}, "
                  f"k {r['k']}, t_req {r['t_req']:.2f}" + ("" if r["regime_measured"] else
                                                          "; iný režim nie je zmeraný v hlavičke -> výsledok najviac ⏳"))
            if r["warning"]:
                print(f"varovanie: {r['warning']}")
        elif a.cmd == "legacy":
            keys = [x.strip() for x in a.keys.split(",") if x.strip()]
            hist = history_n(keys)
            n = sum(hist.values()) + max(0, a.n)
            append(a.hypothesis, {"source": "legacy", "key": ",".join(keys), "n": n, "history": hist,
                                  "outside_history": a.n, "note": a.note}, root)
            print(f"{a.hypothesis}: legacy N {n} = história {sum(hist.values())} "
                  f"({', '.join(f'{k} {v}' for k, v in hist.items())}) + mimo histórie {a.n}")
        elif a.cmd == "regime":
            mk = a.market.upper()
            if mk not in MARKETS:
                raise RegisterError(f"trh {mk} nemá v §1 trezor")
            r = measure_regime(mk, _daily_bars(mk))
            print(regime_line(r))
            print("-> vlož riadok do „## Iný režim“ hlavičky a commitni ju pred otvorením trezoru")
        elif a.cmd in ("year-a", "other-market", "published"):
            from .webapp.store import RunStore

            store = RunStore()
            rec = store.get(a.run_id)
            if rec is None:
                raise RegisterError(f"beh {a.run_id} v histórii nie je")
            if a.cmd == "published":
                r = record_published(a.hypothesis, rec, store.trades(a.run_id), root)
                print(f"{a.hypothesis}: publikovaný test PF {r.get('pf')}, t {r.get('t')}, {r['trades']} obchodov — "
                      + ("prešiel (najviac 🟡)" if r["passed"] else "neprešiel (❌)"))
            elif a.cmd == "year-a":
                r = record_year_a(a.hypothesis, rec, store.trades(a.run_id), root)
                print(f"{a.hypothesis}: rok A PF {r.get('pf')} ({r['trades']} obchodov) — len negatívna kontrola")
            else:
                r = record_other_market(a.hypothesis, rec, store.trades(a.run_id), home=a.home.upper(), root=root)
                print(f"{a.hypothesis}: 8c {r['market']} ({'príbuzný' if r['related'] else 'iný typ'}) PF {r.get('pf')}"
                      + (f"; bodové prahy {', '.join(r['points'])} -> najviac ⏳" if r["points"] else ""))
        elif a.cmd == "sign":
            from .overfit import STATUS_TEXT

            st = context(a.hypothesis, root)["status"]
            if not st or st.get("status") != "🟡" or not st.get("vault_green"):
                raise RegisterError("podpis ✅ len nad stavom z registra, ktorý čaká na podpis (python -m tester.overfit status)")
            if not sys.stdin.isatty():
                raise RegisterError("podpis je len interaktívny (používateľ), nie z automatu")
            ans = input(f"Podpisuješ ✅ ({STATUS_TEXT['✅']}) pre {a.hypothesis}? Napíš meno hypotézy: ").strip()
            if ans != a.hypothesis:
                raise RegisterError("nepodpísané")
            r = sign(a.hypothesis, by=a.by, status_row=st, root=root)
            print(f"{a.hypothesis}: podpísal {r['by']} {r['date']} — prepočítaj stav (python -m tester.overfit status)")
        elif a.cmd == "legacy-all":
            rep: dict[str, Any] = {}
            rows_la = legacy_all(Path(a.state_dir), write=a.write, root=root, report=rep)
            print(f"kľúče automatu mimo rodín: {', '.join(rep.get('outside_families') or []) or 'žiadne'}")
            for r in rows_la:
                print(f"{r['hypothesis']}: N {r['n']} ({', '.join(r['keys'])}; zdroje {', '.join(r['sources']) or 'len história'})"
                      + (" — zapísané" if r.get("written") else ""))
        elif a.cmd == "treq":
            from .smernica import rules

            others = [float(x) for x in a.others.split(",") if x.strip()]
            bhy = rules.bhy_t_req(a.k, others)["t_req"]
            adj = (-0.3 if a.economic else 0) + (0.5 if a.few_trades else 0) + (0.3 if a.skew else 0)
            print(f"BHY {bhy + adj:.2f} (§13), Bonferroni "
                  f"{t_req(a.k, economic=a.economic, few_trades=a.few_trades, skew=a.skew):.2f}")
        elif a.cmd == "k-eff":
            path = Path(a.series) if a.series else k_eff_series_path(a.market)
            series = json.loads(path.read_text(encoding="utf-8"))
            data = load_vaults(root)
            r = compute_k_eff(a.market, series, data)
            print(f"{a.market} B: k {r['k']} -> k_eff {r['k_eff']} ({len(r['clusters'])} zhlukov, {len(r['alone'])} "
                  f"kľúčov bez radu, {r['units']} jednotiek bez kľúča, {r['months']} mesiacov, "
                  f"--roll-adjust {r['roll_adjust']} pri {r['roll_keys']} kľúčoch s rollmi, "
                  f"{len(r['untestable_s17'])} kľúčov netestovateľných podľa §17 mimo k)")
            for c in r["clusters"]:
                if len(c) > 1:
                    print(f"  zhluk: {', '.join(c)}")
            if a.write and r["roll_keys"] and r["roll_adjust"] != "on" and not a.allow_off:
                raise RegisterError(f"série {a.market} sú v režime --roll-adjust off; k_eff ide v on (rozhodnutie "
                                    f"16. 12. 2026) — prepočítaj `python -m tester.smernica k-eff-series {a.market}`"
                                    f", inak --allow-off")
            if a.write:
                data["markets"][a.market].setdefault("k_eff", {})["B"] = r
                print(f"zapísané do {save_vaults(data, root)} — commitni ho, až potom sa trezor smie otvoriť")
    except RegisterError as e:
        print(f"chyba: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
