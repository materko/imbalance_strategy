"""Výskumná fáza E3-C (schválenie 18. 12. 2026): profily TF, overnight, zhlukovanie, závislosť obchodov, rodiny,
nízka frekvencia a výnimka 20/rok, kontrolovaná dĺžka histórie a trezoru, náklady podľa TF.

Metodika: `docs/audity/2026-12-14-alternativy-smernice/52_METODIKA_E3C.md`. Svet je `ProfileWorld` (podtrieda
`e2.DegradedWorld` bez degradácie, κ = 1): tá istá mriežka, výhoda, rodiny a pravda ako E2/E3, ale udalosti majú
**profil TF** z obchodov hypotéz na L (`e3c_profiles.json`, skript `51_profily.py`):

| mechanizmus | E3 | E3-C |
|---|---|---|
| hodina vstupu | rovnomerne 14:30–21:00 UTC | rozdelenie hodín vstupu TF z L |
| držanie | U(30, 180) min | lognormálne (medián, p90 TF), kalendárne minúty; overnight vyplynie z hodiny a držania; profil s overnight < 2 % zatvára o 21:00 UTC |
| udalosti za deň | Poisson | záporne binomické (disperzia `nb_k`) alebo najviac 1 obchod konfigurácie za obchodný deň (`day_cap`) |
| závislosť | nezávislé | Markov na vlastných obchodoch konfigurácie po jednej pozícii: P(výhra \\| výhra) = p + (1 − p)ρ, P(výhra \\| strata) = p − pρ — marginálne p a PF bez zmeny, ρ₁ obchodov = ρ |
| trh | `register.MARKETS` | aj syntetický `SYN-<L>` (L rokov, B = 0,86 L, za B ešte 10 rokov na horizonty trezoru) |

Generátor nemení `World` ani `DegradedWorld` (odtlačky existujúcich stage ostávajú; test). Syntetický trh sa do
`register.MARKETS` vloží len počas jednej úlohy v procese a hneď sa odstráni (`synthetic_market`), k a t_req sú pevne
MNQ zo snapshotu. Parametre generátora (hustota udalostí pre cieľovú frekvenciu po jednej pozícii, disperzia dní) sú v
`e3c_params.json` (spočítané `python -m tester.calibration.e3c params` na kalibračných seedoch, commitnuté pred
behom). Seedy: 5 000 000 + časť · 50 000 + bunka · 500 + svet; varianty závislosti, nákladu a horizonty trezoru sú
na tých istých svetoch (párovo, spoločné náhodné čísla).
"""

from __future__ import annotations

import contextlib
import json
import math
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

import numpy as np

from .e2 import POST_MONTHS, DegradedWorld, _add_months
from .world import ACCEPT, GRID, Scenario, World, _seed, _trading_days

PROFILES_PATH = Path(__file__).with_name("e3c_profiles.json")
PARAMS_PATH = Path(__file__).with_name("e3c_params.json")

SEED_BASE = 5_000_000
PART_STRIDE = 50_000
CELL_STRIDE = 500
SEED_END = 5_299_999
BASE_COST = 0.0329                 # náklad sveta r150 (E2, E3) v R
#: priamo simulované profily (C1) a ich TF
DIRECT = {"rychly": "3m", "intraday": "15m", "hodinovy": "1h", "swing": "4h"}
#: závislosť obchodov kandidáta (ρ₁) — rovnaké úrovne pri každom profile vrátane 4h
DEP = {"nez": 0.0, "ac_slaba": 0.05, "ac_stredna": 0.10, "ac_zaporna": -0.10}
W1 = {1.00: 400, 1.50: 150, 1.75: 150}                       # C1, C2
W3 = {1.00: 400, 1.50: 150, 1.75: 150, 2.00: 150}            # C3
W4 = {1.00: 200, 1.50: 150, 1.75: 150, 2.00: 150}            # C4 (nuly len v agregovaných skupinách, 52 § 6)
FAMILIES_C2 = ("binary", "garch", "regime")
N_C2 = (1000, 2000)
FREQ_C3 = (20, 30, 50, 75, 100, 150, 250, 375)     # 375 ≈ rýchly profil 3m (oddelenie profilu od frekvencie, 52 § 5.5)
FREQ_EXC = {"C3": 100, "C4": 50}   # výnimka 20/rok sa počíta pri frekvencii ≤ 100 (C3) a ≤ 50 (C4)
L_YEARS_C4 = (2.5, 3.4, 5.0, 7.0, 10.0)
FREQ_C4 = (20, 50, 100, 225)
B_RATIO = 0.86                     # B / L MNQ
B_MAX_YEARS = 10.0                 # za L syntetického trhu: horizonty trezoru do 10 rokov
VAULT_YEARS = (1.0, 2.0, 3.0, 5.0, 7.0, 10.0)
C3_PROFILE = "hodinovy"            # C3 a C4: profil 1h (držanie, overnight, hodiny), frekvencia podľa bunky
SYN_START = date(2001, 1, 2)
COST_C5 = "tf"                     # C5: náklad = medián nákladu TF z L (e3c_profiles.json)


# ------------------------------------------------------------------------------------------------ profily a parametre
_PROF: dict[str, Any] = {}
_PAR: dict[str, Any] = {}


def profiles() -> dict[str, Any]:
    if not _PROF:
        _PROF.update(json.loads(PROFILES_PATH.read_text(encoding="utf-8")))
    return _PROF


def params() -> dict[str, Any]:
    if not _PAR and PARAMS_PATH.exists():
        _PAR.update(json.loads(PARAMS_PATH.read_text(encoding="utf-8")))
    return _PAR


def profile_of(name: str) -> dict[str, Any]:
    """Cieľ priamo simulovaného profilu (tercil hypotéz TF okolo mediánu frekvencie, 51_profily.py)."""
    return profiles()["direct"][name]


def tf_cost(tf: str) -> float:
    """Medián nákladu v R všetkých hypotéz TF na L (odhad, 51_profily.py); C5."""
    return float(profiles()["tf"][tf]["cost_r_p25_50_75"][1])


def gen_key(profile: str, per_year: float) -> str:
    return f"{profile}|{per_year:g}"


# ------------------------------------------------------------------------------------------------ syntetický trh
def syn_name(l_years: float) -> str:
    return f"SYN-{l_years:g}"


def _years_after(d: date, years: float) -> date:
    return d + timedelta(days=round(years * 365.25))


def syn_market(l_years: float) -> Any:
    """Syntetický trh: L od 2. 1. 2001 dlhé `l_years` rokov, B hneď za ním dlhé 0,86 L (produkčný trezor), WF 18/6."""
    from ..register import Market

    l1 = _years_after(SYN_START, l_years) - timedelta(days=1)
    b0 = l1 + timedelta(days=1)
    b1 = _years_after(b0, B_RATIO * l_years) - timedelta(days=1)
    return Market(syn_name(l_years), (SYN_START.isoformat(), l1.isoformat()), (b0.isoformat(), b1.isoformat()), (18, 6))


@contextlib.contextmanager
def synthetic_market(l_years: float | None) -> Iterator[str]:
    """Vloží syntetický trh do `register.MARKETS` len na čas jednej úlohy (in-process) a konštanty trhu (okná, WF,
    k a t_req pevne MNQ) do cache `pipeline`; po úlohe ho odstráni. `None` = nič (skutočný MNQ)."""
    if l_years is None:
        yield "MNQ"
        return
    from ..register import MARKETS
    from . import pipeline

    m = syn_market(l_years)
    if m.name in MARKETS and MARKETS[m.name] != m:
        raise RuntimeError(f"{m.name} už v MARKETS s inou definíciou")
    MARKETS[m.name] = m
    try:
        from ..register import l_windows
        from ..walkforward import train_count, wf_windows

        mnq = pipeline.market_constants("MNQ")
        pipeline._MARKET[m.name] = {
            "L": l_windows(m.name), "L_range": f"{m.L[0].replace('-', '')}-{pipeline._next_day(m.L[1])}",
            "B_range": f"{m.B[0].replace('-', '')}-{pipeline._next_day(m.B[1])}", "wf": wf_windows(m.name),
            "train": train_count(m.name), "k": mnq["k"], "t_req_base": mnq["t_req_base"]}
        yield m.name
    finally:
        MARKETS.pop(m.name, None)
        pipeline._MARKET.pop(m.name, None)


# ------------------------------------------------------------------------------------------------ svet
def _ts(d: date) -> float:
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()


def markov_wins(u: np.ndarray, p: np.ndarray, rho: float) -> np.ndarray:
    """Výhry obchodov v poradí: P(výhra | výhra) = p + (1 − p)ρ, P(výhra | strata) = p − pρ (stacionárne p, ρ₁ = ρ).
    Vektorovo: mimo pásma medzi oboma prahmi rozhoduje u samo, v pásme sa výsledok kopíruje (ρ > 0) alebo
    strieda (ρ < 0) od posledného rozhodnutého obchodu."""
    n = len(u)
    if n == 0 or rho == 0:
        return u < p
    a = p + (1 - p) * rho
    b = p - p * rho
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    det = (u < lo) | (u >= hi)
    det[0] = True
    val = u < lo
    val[0] = u[0] < p[0]
    i = np.arange(n)
    last = np.maximum.accumulate(np.where(det, i, 0))
    w = val[last]
    if rho < 0:
        w = w ^ (((i - last) % 2) == 1)
    return w


@dataclass
class ProfileWorld(DegradedWorld):
    """Stabilná výhoda (κ = 1) s profilom TF udalostí a voliteľnou závislosťou obchodov (pozri modul)."""

    profile: str = "intraday"
    per_year: float = 225.0         # cieľ: obchodov optima za rok na L po jednej pozícii
    rho: float = 0.0
    l_years: float | None = None    # syntetický trh (None = trh scenára)
    gen: dict[str, Any] | None = None   # parametre generátora (None = z e3c_params.json; kalibrácia ich dáva sama)

    def __post_init__(self) -> None:
        from ..register import MARKETS

        s = self.scenario
        if s.kind != "stable" or s.overlap is not None or s.width is not None:
            raise ValueError("ProfileWorld: len stabilná výhoda so štandardným tvarom")
        prof = profile_of(self.profile)
        gp = self.gen if self.gen is not None else params().get("gen", {}).get(gen_key(self.profile, self.per_year))
        if gp is None:
            raise ValueError(f"e3c_params.json nemá parametre generátora {gen_key(self.profile, self.per_year)}")
        m = MARKETS[s.market]
        self.L = (date.fromisoformat(m.L[0]), date.fromisoformat(m.L[1]))
        self.B = (date.fromisoformat(m.B[0]), date.fromisoformat(m.B[1]))
        b1 = self.B[1] + timedelta(days=1)
        end = _add_months(b1, POST_MONTHS) - timedelta(days=1)
        if self.l_years is not None:   # horizonty trezoru do 10 rokov za L
            end = max(end, _years_after(self.L[1] + timedelta(days=1), B_MAX_YEARS))
        lo, hi = self.L[0], end
        self.span = (lo.isoformat(), hi.isoformat())
        # svet nezávisí od nákladu, závislosti ani amplitúdy (párové varianty na tých istých udalostiach)
        ident = {"family": s.family, "market": s.market, "profile": self.profile, "per_year": self.per_year,
                 "span": self.span}
        rng = np.random.default_rng(_seed("e3c-world", ident, self.seed))
        geo = np.random.default_rng(_seed("e3c-optimum", self.seed))
        self.opt = geo.uniform(0.2, 0.8, len(GRID))
        self.opt2 = np.clip(self.opt + geo.choice([-1, 1], len(GRID)) * geo.uniform(0.3, 0.45, len(GRID)), 0, 1)
        self.peaks = None
        self.keep = 1.0
        self.day_cap = bool(gp.get("day_cap"))
        days = _trading_days(lo, hi)
        lam = float(gp["lam_acc"]) / ACCEPT * self.scale        # udalostí za obchodný deň (nominálne)
        k = gp.get("nb_k")
        if k:                                                   # záporne binomické: Poisson s gama intenzitou dňa
            lam_d = rng.gamma(float(k), lam / float(k), len(days))
        else:
            lam_d = np.full(len(days), lam)
        counts = rng.poisson(lam_d)
        n = int(counts.sum())
        day_idx = np.repeat(np.arange(len(days)), counts)
        hours = np.asarray(prof["hours"], dtype=float)
        hr = rng.choice(24, size=n, p=hours / hours.sum())
        base = np.array([_ts(d) for d in days])
        self.t_open = base[day_idx] + hr * 3600.0 + rng.uniform(0, 3600.0, n)
        mu = math.log(float(prof["hold_med"]))
        sig = max(1e-6, math.log(float(prof["hold_p90"]) / float(prof["hold_med"])) / 1.2815515655446004)
        self.t_close = self.t_open + np.maximum(1.0, rng.lognormal(mu, sig, n)) * 60.0
        self.tday = np.floor((self.t_open + 7200.0) / 86400.0).astype(np.int64)    # obchodný deň (uzávierka 22:00 UTC)
        self.eod = float(prof["overnight"]) < 0.02
        if self.eod:    # profil bez overnight: pozícia sa zatvorí najneskôr o 21:00 UTC svojho obchodného dňa
            end = (self.tday + 1) * 86400.0 - 3 * 3600.0
            day_end = (self.tday + 1) * 86400.0 - 7200.0 - 1.0       # 21:59:59 UTC, posledná sekunda obchodného dňa
            self.t_close = np.minimum(np.maximum(self.t_open + 60.0, np.minimum(self.t_close, end)), day_end)
        self.q = rng.uniform(0, 1, n)
        self.v = rng.uniform(0, 1, (n, len(GRID)))
        lv = np.zeros(len(days))
        eps = rng.normal(0, 0.08, len(days))
        for i in range(1, len(days)):
            lv[i] = 0.985 * lv[i - 1] + eps[i]
        from .world import _observed_regime

        self.atr = np.exp(lv)[day_idx]
        self.hi_vol = self.atr > np.quantile(np.exp(lv), 2 / 3) if len(days) else np.zeros(0, bool)
        self.obs = _observed_regime(np.exp(lv))[day_idx] if len(days) else np.zeros(0, int)
        t0, t1 = _ts(min(self.L[0], self.B[0])), _ts(max(self.L[1], self.B[1]))
        self.tpos = np.clip((self.t_open - t0) / max(1.0, t1 - t0), 0, 1)
        self.in_L = (self.t_open >= _ts(self.L[0])) & (self.t_open < _ts(self.L[1]) + 86400)
        lmid = _ts(self.L[0]) + (_ts(self.L[1]) + 86400 - _ts(self.L[0])) / 2
        self.in_L1 = self.in_L & (self.t_open < lmid)
        self.u = rng.uniform(0, 1, n)
        if s.family == "garch":
            z = rng.standard_t(4, n) / math.sqrt(2.0)
            sg = np.empty(n)
            var, w, a, b = 1.0, 0.02, 0.08, 0.90
            for i in range(n):
                sg[i] = math.sqrt(var)
                var = w + a * (sg[i] * z[i]) ** 2 + b * var
            self.z = z * sg / math.sqrt(w / (1 - a - b))
            self.z_off = float(np.maximum(-1.0, self.z).mean()) if n else 0.0
        if s.family == "regime":
            st = np.empty(n)
            cur = 1.0
            flip = rng.uniform(0, 1, n)
            order = np.argsort(self.t_open, kind="stable")      # stav podľa času, nie podľa poradia generovania
            for j in order:
                if flip[j] > 0.97:
                    cur = -cur
                st[j] = cur
            self.reg = st
        self.n = n
        # DegradedWorld bez degradácie (úroveň 1,50 → κ = 1) a bez dennej závislosti E2-AC
        self.shape, self.onset, self.level, self.ac = "sudden", "trans", 1.50, None
        self._m = np.ones(n)
        self._dc = np.zeros(n)
        self._shift = np.zeros(n)
        self._mag = np.ones(n)
        self.keep_regime = None

    # -- obchody ----------------------------------------------------------------------------------------------------
    def _accept(self, params: dict[str, Any], x: np.ndarray) -> np.ndarray:
        idx = World._accept(self, params, x)
        if self.day_cap and len(idx):    # najviac jeden obchod konfigurácie za obchodný deň (prvý v čase)
            o = idx[np.argsort(self.t_open[idx], kind="stable")]
            first = np.concatenate([[True], self.tday[o][1:] != self.tday[o][:-1]])
            idx = np.sort(o[first])
        return idx

    def _outcome(self, idx: np.ndarray, x: np.ndarray, delay: bool) -> np.ndarray:
        s = self.scenario
        g = self._g(idx, x)
        mu = self.amp * g * self._m[idx] * (s.delay_keep if delay else 1.0)
        if s.family == "garch":
            return np.maximum(-1.0, mu + self.z[idx] - self.z_off)
        p = (1.0 + mu) / (1.0 + s.rr)
        if s.family == "regime":
            p = p + 0.06 * self.reg[idx]
        return np.where(self.u[idx] < np.clip(p, 0.0, 1.0), s.rr, -1.0)

    def gross_pf(self, params: dict[str, Any], window: tuple[float, float]) -> float | None:
        """Populačný PF konfigurácie v období **pred nákladmi** (pravda binárnym vzorcom s c = 0, jedna pozícia)."""
        from .world import grid_x

        s = self.scenario
        idx, _ = self.r_gross(params)
        idx = idx[self._one_position(params, idx)]
        idx = idx[(self.t_open[idx] >= window[0]) & (self.t_open[idx] < window[1])]
        if not len(idx):
            return None
        p = np.clip((1.0 + self.amp * self._g(idx, grid_x(params)) * self._m[idx]) / (1.0 + s.rr), 0.0, 1.0)
        loss = float((1 - p).sum())
        return float((p * s.rr).sum()) / loss if loss > 0 else None

    def r_gross(self, params: dict[str, Any], *, delay: bool = False) -> tuple[np.ndarray, np.ndarray]:
        """Ako `World.r_gross`; pri ρ ≠ 0 (binárna) sa výsledky obchodov po jednej pozícii berú z Markovovho reťazca
        v poradí vstupu (udalosti, ktoré konfigurácia pri jednej pozícii nevyplní, ostávajú nezávislé a nepoužijú sa)."""
        idx, r = World.r_gross(self, params, delay=delay)
        if self.rho == 0 or self.scenario.family != "binary" or not len(idx):
            return idx, r
        from .world import grid_x

        m = np.nonzero(self._one_position(params, idx))[0]
        o = m[np.argsort(self.t_open[idx[m]], kind="stable")]
        s = self.scenario
        x = grid_x(params)
        mu = self.amp * self._g(idx[o], x) * self._m[idx[o]] * (s.delay_keep if delay else 1.0)
        p = np.clip((1.0 + mu) / (1.0 + s.rr), 0.0, 1.0)
        w = markov_wins(self.u[idx[o]], p, self.rho)
        r = r.copy()
        r[o] = np.where(w, s.rr, -1.0)
        return idx, r


def world_of(job: dict[str, Any], amp: float) -> ProfileWorld:
    return ProfileWorld(Scenario(**job["scn"]), job["world_seed"], amp=amp, profile=job["profile"],
                        per_year=job["per_year"], rho=DEP[job["dep"]], l_years=job.get("l_years"))


# ------------------------------------------------------------------------------------------------ plán
def _scn(pf: float, family: str = "binary", market: str = "MNQ", cost: float = BASE_COST) -> dict[str, Any]:
    """Scenár sveta (amplitúdu nesie kalibrácia `e3c_params.json` podľa rodiny, PF a nákladu; `trades_L` sa
    nepoužíva — hustotu nesie profil a frekvencia)."""
    from .e2 import base_scenario

    return asdict(replace(base_scenario(), pf=pf, family=family, market=market, cost_r=cost, trades_L=1000))


def amp_key(family: str, pf: float, cost: float) -> str:
    return f"{family}|{pf:.2f}|{cost:.4f}"


def _cells() -> list[dict[str, Any]]:
    """Bunky (časť, index bunky, svety a všetko, čo definuje svet); varianty na tých istých svetoch sa pridajú v
    `plan` ako ďalšie úlohy s tým istým `world_seed`."""
    out: list[dict[str, Any]] = []
    c = 0
    for pf, w in W1.items():                                   # C1: profil × PF (× závislosť v pláne)
        for prof in DIRECT:
            out.append({"part": "C1", "cell": c, "worlds": w, "profile": prof, "pf": pf, "family": "binary",
                        "per_year": round(profile_of(prof)["per_year"]), "l_years": None})
            c += 1
    c = 0
    for fam in FAMILIES_C2:                                    # C2: rodiny × N (rýchly profil; intraday má 1 obchod/deň)
        for n in N_C2:
            for pf, w in W1.items():
                out.append({"part": "C2", "cell": c, "worlds": w, "profile": "rychly", "pf": pf, "family": fam,
                            "per_year": round(n / mnq_l_years()), "l_years": None, "n_target": n})
                c += 1
    c = 0
    for f in FREQ_C3:                                          # C3: nízka frekvencia, MNQ
        for pf, w in W3.items():
            out.append({"part": "C3", "cell": c, "worlds": w, "profile": C3_PROFILE, "pf": pf, "family": "binary",
                        "per_year": f, "l_years": None})
            c += 1
    c = 0
    for ly in L_YEARS_C4:                                      # C4: dĺžka L × frekvencia, syntetický trh
        for f in FREQ_C4:
            for pf, w in W4.items():
                out.append({"part": "C4", "cell": c, "worlds": w, "profile": C3_PROFILE, "pf": pf, "family": "binary",
                            "per_year": f, "l_years": ly})
                c += 1
    return out


_MNQ_LY: list[float] = []


def mnq_l_years() -> float:
    if not _MNQ_LY:
        from ..register import MARKETS

        m = MARKETS["MNQ"]
        _MNQ_LY.append(((date.fromisoformat(m.L[1]) - date.fromisoformat(m.L[0])).days + 1) / 365.25)
    return _MNQ_LY[0]


PART_NO = {"C0": 0, "C1": 1, "C2": 2, "C3": 3, "C4": 4}


def gen_needs() -> list[tuple[str, float, float | None]]:
    """(profil, frekvencia, roky L syntetického trhu) — kombinácie, pre ktoré treba parametre generátora."""
    return sorted({(c["profile"], float(c["per_year"]), c["l_years"]) for c in _cells()},
                  key=lambda x: (x[0], x[1], x[2] or 0))


def plan() -> list[dict[str, Any]]:
    """Pevný plán E3-C (52 § 5): C0 replika E3, C1–C4 svety, C5 druhé vyhodnotenie svetov C1 `nez` s nákladom TF
    (a) pri rovnakej hrubej výhode a (b) pri rovnakom čistom PF po nákladoch TF."""
    from .e3 import _scn as e3_scn

    jobs: list[dict[str, Any]] = []
    for i in range(400):                                       # C0: replika bunky E3 (N 1 000, PF 1,50, MNQ)
        jobs.append({"kind": "e3", "part": "C0", "scn": e3_scn(1.50, 1000), "seed": SEED_BASE + i, "cell": 0,
                     "market": "MNQ", "n_target": 1000, "pf_target": 1.50})
    for cl in _cells():
        p = PART_NO[cl["part"]]
        deps = tuple(DEP) if cl["part"] == "C1" else ("nez",)
        for i in range(cl["worlds"]):
            ws = SEED_BASE + p * PART_STRIDE + cl["cell"] * CELL_STRIDE + i
            base = {"kind": "e3c", "part": cl["part"], "cell": cl["cell"], "profile": cl["profile"],
                    "per_year": float(cl["per_year"]), "pf_target": cl["pf"], "family": cl["family"],
                    "l_years": cl["l_years"], "n_target": cl.get("n_target"), "world_seed": ws, "seed": ws,
                    "cost": BASE_COST, "amp_cost": BASE_COST,
                    "exception": cl["per_year"] <= FREQ_EXC.get(cl["part"], 0),
                    "horizons": cl["part"] == "C4"}
            for dep in deps:
                jobs.append({**base, "dep": dep})
            if cl["part"] == "C1" and cl["pf"] > 1.00:         # C5 na svetoch C1 `nez` (PF 1,50 a 1,75)
                c = tf_cost(DIRECT[cl["profile"]])
                jobs.append({**base, "dep": "nez", "part": "C5", "c5": "hruba", "cost": c, "amp_cost": BASE_COST})
                jobs.append({**base, "dep": "nez", "part": "C5", "c5": "cista", "cost": c, "amp_cost": c})
    seeds = [j["seed"] for j in jobs]
    if min(seeds) < SEED_BASE or max(seeds) > SEED_END:
        raise ValueError("e3c: seedy mimo bloku 5 000 000 – 5 299 999")
    for j in jobs:
        j["key"] = json.dumps({k: v for k, v in j.items() if k != "key"}, sort_keys=True)
    keys = [j["key"] for j in jobs]
    if len(set(keys)) != len(keys):
        raise ValueError("e3c: duplicitné úlohy")
    return jobs


def smoke_plan() -> list[dict[str, Any]]:
    """Dymový beh (stage `e3c_smoke`, 52 § 7): vrstvená vzorka plánu — každá časť, bunka, závislosť a variant C5
    (C0 3, C1/C2/C3/C5 po 2, C4 po 1 svete), seedy prečíslované do 4 970 000+ (nikdy výskum), párovanie zachované."""
    pick: list[dict[str, Any]] = []
    seen: dict[tuple, int] = {}
    for j in plan():
        g = (j["part"], j.get("cell"), j.get("dep"), j.get("c5"))
        lim = 2 if j["part"] in ("C1", "C2", "C3", "C5") else (3 if j["part"] == "C0" else 1)
        if seen.get(g, 0) < lim:
            seen[g] = seen.get(g, 0) + 1
            pick.append(j)
    remap: dict[int, int] = {}
    out = []
    for j in pick:
        ws = j.get("world_seed", j["seed"])
        remap.setdefault(ws, SMOKE_SEED0 + len(remap))
        j = {k: v for k, v in j.items() if k != "key"}
        j["seed"] = remap[ws]
        if "world_seed" in j:
            j["world_seed"] = remap[ws]
        j["key"] = json.dumps(j, sort_keys=True)
        out.append(j)
    if max(remap.values()) >= 4_980_000:
        raise ValueError("e3c_smoke: seedy mimo 4 970 000 – 4 979 999")
    return out


def amp_needs() -> list[tuple[str, float, float]]:
    out = set()
    for j in plan():
        if j["kind"] == "e3c":
            out.add((j["family"], j["pf_target"], j["amp_cost"]))
    return sorted(out)


# ------------------------------------------------------------------------------------------------ úloha
def _alt_vault(rows: list[dict[str, Any]], t_req: float, timerange: str) -> dict[str, Any]:
    """C-H7 (výskumné): t trezoru ako max p-hodnôt EWC (ν = ⌊0,4 n^{2/3}⌋, referencia t_ν) a mesačného t
    (referencia t_{M−1}) proti p prahu produkčného t_req (normálne); ostatné podmienky 8b ako produkcia."""
    from scipy import stats

    from ..vault import _monthly, months_of, r_multiples

    rs = r_multiples(rows)
    x = np.array([r["r"] for r in rs], dtype=float)
    n = len(x)
    if n < 3:
        return {"t_ewc": None, "p": 1.0}
    T = n
    nu = max(1, int(math.floor(0.4 * T ** (2 / 3))))
    tt = np.arange(1, T + 1) - 0.5
    cosm = math.sqrt(2.0 / T) * np.cos(np.pi * np.arange(1, nu + 1)[:, None] * tt[None, :] / T)
    m = float(x.mean())
    lam = cosm @ (x - m)
    om = float((lam ** 2).mean())
    t_ewc = m / math.sqrt(om / T) if om > 0 else 0.0
    p = float(stats.t.sf(t_ewc, nu))
    mon = list(_monthly(rs, months_of(timerange)).values())
    t_mon = None
    if len(mon) >= 2:
        mm = float(np.mean(mon))
        sd = float(np.std(mon, ddof=1))
        t_mon = mm / sd * math.sqrt(len(mon)) if sd > 0 else 0.0
        p = max(p, float(stats.t.sf(t_mon, len(mon) - 1)))
    return {"t_ewc": t_ewc, "t_mon": t_mon, "p": p, "p_req": float(stats.norm.sf(t_req)), "pass_t": p <= stats.norm.sf(t_req)}


def _vault_parts(rows: list[dict[str, Any]], timerange: str, mc: dict[str, Any], market: str, few: bool) -> dict[str, Any]:
    from ..vault import evaluate as vault_evaluate

    ve = vault_evaluate(rows, k=mc["k"], market=market, timerange=timerange, regime_ok=True,
                        t_req_base=mc["t_req_base"], mc_paths=0, few_trades=few)
    out = {"status": ve["status"], "passed": ve["status"] in ("🟡", "✅"), "t": ve["t"], "t_req": ve["t_req"],
           "pf": ve["pf"], "trades": ve["trades"], "years_positive": ve.get("years_positive")}
    if not few:
        a = _alt_vault(rows, ve["t_req"], timerange)
        other = ve["status"] != "⏳" and ve["pf"] >= 1.10 and (ve.get("years_positive") or 0) >= 0.6   # dno ako 8b
        out["alt"] = {**a, "passed": bool(a.get("pass_t")) and other}
    return out


def run_job(job: dict[str, Any], amps: dict[str, float]) -> dict[str, Any]:
    """Celá cesta (`alternatives.alt_job`: kroky 4, 5, WF prod a K8, 9, 8) na svete `ProfileWorld` + výnimka 20/rok
    (druhé hľadanie s dnom 20/rok, t_req + 0,5), horizonty trezoru (C4), C-H7, pravda, počty a intervaly pre
    klasifikáciu (ako E3)."""
    from .alternatives import alt_job
    from .e2 import periods
    from .pipeline import market_constants
    from .runner import SyntheticRunner

    amp = amps[amp_key(job["family"], job["pf_target"], job["amp_cost"])]
    with synthetic_market(job.get("l_years")) as market:
        scn = Scenario(**{**_scn(job["pf_target"], job["family"], market, job["cost"])})
        world = ProfileWorld(scn, job["world_seed"], amp=amp, profile=job["profile"], per_year=job["per_year"],
                             rho=DEP[job["dep"]], l_years=job.get("l_years"))
        out = alt_job(scn, job["seed"], amp, unified=True, epochs4=200, schemes=("prod", "K8"), early_exit=False,
                      world=world)
        for k in ("part", "cell", "profile", "per_year", "pf_target", "family", "l_years", "dep", "n_target", "c5",
                  "cost"):
            out[k] = job.get(k)
        out["market"] = market
        mc = market_constants(market)
        per = periods(market)
        runner = SyntheticRunner(world, one_position=True)
        cand = (out.get("steps") or {}).get("k4", {}).get("params")
        ex: dict[str, Any] = {"search_winner": bool(cand)}
        rng = np.random.default_rng([job["seed"], 7])
        if cand and job["family"] != "garch":     # pravda binárnym vzorcom (pri GARCH neplatí; tam `truth` z alt_job)
            out["truth_e2"] = {k: world.truth(cand, per[k]) for k in ("L", "B")}
            out["truth_e2"]["opt_L"] = world.truth(world.opt_params(), per["L"])
            out["truth_e2"]["opt_B"] = world.truth(world.opt_params(), per["B"])
            out["truth_e2"]["gross_B"] = world.gross_pf(cand, per["B"])            # PF pred nákladmi (52 § 5.4)
            out["truth_e2"]["opt_gross_B"] = world.gross_pf(world.opt_params(), per["B"])
        if cand:
            ex.update(_extras(runner, cand, market, mc, per, rng))
            out["k8_alt"] = _vault_parts(runner.rows(cand, mc["B_range"]), mc["B_range"], mc, market, False).get("alt")
            if job.get("horizons"):
                out["horizons"] = _horizons(runner, cand, world, mc, market, few=False)
            if (out["steps"].get("k8") or {}).get("passed"):   # diagnostika F1_30 (52 § 0): obchody B schválených
                out["trades_B"] = [int(round(r["profit_abs"] * 10)) for r in runner.rows(cand, mc["B_range"])]
        out["e3"] = ex
        if job.get("exception"):
            out["exception"] = _exception(world, scn, job, mc, market, runner, per,
                                          np.random.default_rng([job["seed"], 8]))   # vlastný prúd bootstrapu X
    return out


def _extras(runner: Any, cand: dict[str, float], market: str, mc: dict[str, Any], per: dict[str, tuple[float, float]],
            rng: np.random.Generator) -> dict[str, Any]:
    """Počty, n_eff, ρ₁, držanie, overnight, deň ≥ 2 a intervaly PF (ako E3) pre kandidáta."""
    from ..register import MARKETS
    from ..robust import window_days
    from ..smernica.rules import years_ok, years_positive_ok
    from .alternatives import _pf, n_eff
    from .e2 import _wr
    from .e3 import _counts, pf_ci

    m = MARKETS[market]
    yrs = {k: (per[k][1] - per[k][0]) / (365.25 * 86400) for k in ("L", "B")}
    rows_L = runner.rows(cand, _wr(*per["L"]))
    rows_B = runner.rows(cand, mc["B_range"])
    l0 = date.fromisoformat(m.L[0])
    first = f"{l0.strftime('%Y%m%d')}-{_add_months(l0, m.wf[0]).strftime('%Y%m%d')}"
    roky = {}
    for w in mc["L"]:
        r = runner.rows(cand, w)
        roky[w] = {"pf": _pf(r), "trades": len(r), "months": window_days(w) / 30.44}
    k6 = {}
    neL = n_eff([r["profit_abs"] for r in rows_L])
    neB = n_eff([r["profit_abs"] for r in rows_B])

    def shape(rows: list[dict[str, Any]]) -> dict[str, Any]:
        if not rows:
            return {}
        op = [datetime.fromisoformat(r["open_date"]) for r in rows]
        cl = [datetime.fromisoformat(r["close_date"]) for r in rows]
        td = [(o + timedelta(hours=2)).date() for o in op]
        cnt: dict[date, int] = {}
        for d in td:
            cnt[d] = cnt.get(d, 0) + 1
        return {"hold_med": float(np.median([(c - o).total_seconds() / 60 for o, c in zip(op, cl)])),
                "overnight": float(np.mean([(o + timedelta(hours=2)).date() != (c + timedelta(hours=2)).date()
                                            for o, c in zip(op, cl)])),
                "multi_day": float(np.mean([cnt[d] >= 2 for d in td]))}

    ciL, ciB = pf_ci(rows_L, rng), pf_ci(rows_B, rng)
    return {"L": _counts(rows_L, yrs["L"]), "B": _counts(rows_B, yrs["B"]), "is_first_train": len(runner.rows(cand, first)),
            "neff_L": neL["n_eff"], "neff_B": neB["n_eff"], "rho1_L": neL["rho1"], "rho1_B": neB["rho1"],
            "pf_ci_L": list(ciL), "pf_ci_B": list(ciB), "shape_L": shape(rows_L), **k6,
            "years_ok_L": bool(years_ok({w: {"trades": y["trades"], "months": y["months"]} for w, y in roky.items()})),
            "years_ok_L_few": bool(years_ok({w: {"trades": y["trades"], "months": y["months"]} for w, y in roky.items()},
                                            few_trades=True)),
            "k4_years_positive": bool(years_positive_ok(roky)), "years_L": {w: y["trades"] for w, y in roky.items()}}


def _horizons(runner: Any, cand: dict[str, float], world: ProfileWorld, mc: dict[str, Any], market: str,
              few: bool) -> dict[str, Any]:
    """C4: trezor ako prefix obdobia za L dlhý h rokov (h z `VAULT_YEARS` a produkčné 0,86 L); ten istý kandidát,
    k a t_req (pevne MNQ). Pri dlhom trezore sa ďalšie roky berú zo syntetického pokračovania za B."""
    out = {}
    b0 = world.L[1] + timedelta(days=1)
    for h in (*VAULT_YEARS, "prod"):
        if h == "prod":
            tr = mc["B_range"]
        else:
            e = _years_after(b0, float(h))
            tr = f"{b0:%Y%m%d}-{e:%Y%m%d}"
        rows = runner.rows(cand, tr)
        v = _vault_parts(rows, tr, mc, market, few)
        out[str(h)] = {k: v.get(k) for k in ("status", "passed", "t", "t_req", "pf", "trades")}
        tb = tuple(datetime.strptime(x, "%Y%m%d").replace(tzinfo=timezone.utc).timestamp() for x in tr.split("-"))
        out[str(h)]["true_pf"] = world.truth(cand, tb).get("pf")
    return out


def _exception(world: ProfileWorld, scn: Scenario, job: dict[str, Any], mc: dict[str, Any], market: str,
               runner: Any, per: dict[str, tuple[float, float]], rng: np.random.Generator) -> dict[str, Any]:
    """Výnimka § 16 (C3, C4): hľadanie s dnom 20 obchodov za rok, kandidát krok 4 s 20/rok, ostatné kroky ako
    produkcia, trezor s t_req + 0,5 a ≥ 150 obchodmi. Ten istý svet a seed optimalizátora ako produkcia (párovo)."""
    from .alternatives import alt_job

    rec = alt_job(scn, job["seed"], world.amp, unified=True, epochs4=200, schemes=("prod", "K8"), early_exit=False,
                  world=world, min_trades=20, few_trades=True)
    cand = (rec.get("steps") or {}).get("k4", {}).get("params")
    out = {"steps": rec.get("steps"), "truth": rec.get("truth")}
    if cand and job["family"] != "garch":
        out["truth_e2"] = {k: world.truth(cand, per[k]) for k in ("L", "B")}
    if cand:
        out["e3"] = _extras(runner, cand, market, mc, per, rng)
        if job.get("horizons"):
            out["horizons"] = _horizons(runner, cand, world, mc, market, few=True)
        if ((rec.get("steps") or {}).get("k8") or {}).get("passed"):
            out["trades_B"] = [int(round(r["profit_abs"] * 10)) for r in runner.rows(cand, mc["B_range"])]
    return out


# ------------------------------------------------------------------------------------------------ parametre generátora
#: technické seedy (dymový rozsah 4 900 000 – 4 999 999, nikdy výskum): parametre generátora, testy, dymový beh
PARAM_SEED0 = 4_950_000
VERIFY_SEED0 = 4_955_000
TEST_SEED0 = 4_960_000
SMOKE_SEED0 = 4_970_000
PARAM_WORLDS = 24
VERIFY_WORLDS = 40
TOL = {"pf": 0.02, "freq": 0.05, "hold": 0.10, "overnight": 0.05, "multi": 0.05, "rho": 0.02}


def _probe(profile: str, per_year: float, gp: dict[str, Any], seed: int, *, amp: float = 0.0, rho: float = 0.0,
           family: str = "binary", pf: float = 1.50, cost: float = BASE_COST, scale: float = 1.0, market: str = "MNQ",
           l_years: float | None = None) -> ProfileWorld:
    scn = Scenario(**_scn(pf, family, market, cost))
    return ProfileWorld(scn, seed, amp=amp, profile=profile, per_year=per_year, rho=rho, gen=gp, scale=scale,
                        l_years=l_years)


def _truth_pf(ws: list[ProfileWorld], period: str) -> tuple[float, float]:
    """(čistý, hrubý) populačný PF optima zlúčený cez svety v období L alebo B (presná pravda)."""
    w0 = ws[0]
    tb = (_ts(w0.L[0]), _ts(w0.L[1]) + 86400) if period == "L" else (_ts(w0.B[0]), _ts(w0.B[1]) + 86400)
    tr = [w.truth(w.opt_params(), tb) for w in ws]
    net = sum(t.get("win") or 0 for t in tr) / sum(t.get("loss") or 0 for t in tr)
    from .world import grid_x

    gw = gl = 0.0
    for w in ws:
        op = w.opt_params()
        idx, _ = w.r_gross(op)
        idx = idx[w._one_position(op, idx)]
        idx = idx[(w.t_open[idx] >= tb[0]) & (w.t_open[idx] < tb[1])]
        p = np.clip((1.0 + w.amp * w._g(idx, grid_x(op))) / (1.0 + w.scenario.rr), 0.0, 1.0)
        gw += float((p * w.scenario.rr).sum())
        gl += float((1 - p).sum())
    return net, gw / gl


def _shape_of(ws: list[ProfileWorld]) -> dict[str, float]:
    """Realizované obchody optima po jednej pozícii na L: za rok, medián držania, overnight, deň ≥ 2, ρ₁ (L ∪ B)."""
    per, hold, ovn, multi, rho = [], [], [], [], []
    for w in ws:
        op = w.opt_params()
        idx, r = w.r_gross(op)
        m = w._one_position(op, idx)
        idx, r = idx[m], r[m]
        o = np.argsort(w.t_open[idx], kind="stable")
        idx, r = idx[o], r[o]
        inl = w.in_L[idx]
        ly = ((w.L[1] - w.L[0]).days + 1) / 365.25
        per.append(inl.sum() / ly)
        h = (w.t_close[idx] - w.t_open[idx])[inl] / 60.0
        hold.append(float(np.median(h)) if len(h) else math.nan)
        td_o = w.tday[idx][inl]
        td_c = np.floor((w.t_close[idx][inl] + 7200.0) / 86400.0).astype(np.int64)
        ovn.append(float(np.mean(td_o != td_c)) if len(td_o) else math.nan)
        _u, inv, cnt = np.unique(td_o, return_inverse=True, return_counts=True)
        multi.append(float(np.mean(cnt[inv] >= 2)) if len(td_o) else math.nan)
        x = r - r.mean()
        rho.append(float(x[1:] @ x[:-1] / (x @ x)) if len(x) > 2 and x @ x > 0 else math.nan)
    f = lambda v: float(np.nanmean(v))  # noqa: E731
    return {"per_year": f(per), "hold_med": f(hold), "overnight": f(ovn), "multi_day": f(multi), "rho1": f(rho)}


def _solve_lam(profile: str, per_year: float, gp: dict[str, Any]) -> dict[str, Any]:
    """Hustota akceptovaných udalostí za deň tak, aby optimum po jednej pozícii malo na L `per_year` obchodov
    za rok (bisekcia v log λ na tých istých svetoch)."""
    seeds = [PARAM_SEED0 + i for i in range(PARAM_WORLDS)]
    lo, hi = math.log(per_year / 261 * 0.5), math.log(per_year / 261 * 40)
    for _ in range(16):
        mid = (lo + hi) / 2
        g = {**gp, "lam_acc": math.exp(mid)}
        real = _shape_of([_probe(profile, per_year, g, s) for s in seeds])["per_year"]
        lo, hi = (mid, hi) if real < per_year else (lo, mid)
    return {**gp, "lam_acc": math.exp((lo + hi) / 2)}


def build_params() -> dict[str, Any]:
    """Parametre generátora pre všetky kombinácie (profil, frekvencia) plánu: `day_cap` pri profile bez dní s ≥ 2
    obchodmi (cieľ < 0,05), inak disperzia `nb_k` kalibrovaná na podiel obchodov v dňoch ≥ 2 pri vlastnej frekvencii
    profilu (Poisson, ak už ten dáva viac ako cieľ — vyššie zhlukovanie sa dá len zvýšiť), a hustota `lam_acc`."""
    gen: dict[str, Any] = {}
    nbk: dict[str, Any] = {}
    for prof in DIRECT:
        t = profile_of(prof)
        if t["multi_day"] < 0.05:
            nbk[prof] = {"day_cap": True, "nb_k": None, "note": "najviac 1 obchod za deň (cieľ deň ≥ 2 < 0,05)"}
            continue
        f0 = round(t["per_year"])
        g0 = _solve_lam(prof, f0, {"nb_k": None})
        m0 = _shape_of([_probe(prof, f0, g0, PARAM_SEED0 + i) for i in range(PARAM_WORLDS)])["multi_day"]
        if m0 >= t["multi_day"]:
            nbk[prof] = {"day_cap": False, "nb_k": None,
                         "note": f"Poisson dáva deň ≥ 2 {m0:.3f} ≥ cieľ {t['multi_day']:.3f} (menej sa nedá)"}
            continue
        lo, hi = math.log(0.05), math.log(1000.0)
        for _ in range(12):
            mid = (lo + hi) / 2
            g = _solve_lam(prof, f0, {"nb_k": math.exp(mid)})
            m = _shape_of([_probe(prof, f0, g, PARAM_SEED0 + i) for i in range(PARAM_WORLDS)])["multi_day"]
            lo, hi = (lo, mid) if m < t["multi_day"] else (mid, hi)
        nbk[prof] = {"day_cap": False, "nb_k": math.exp((lo + hi) / 2), "note": "kalibrované"}
    for prof, f, _ly in gen_needs():
        key = gen_key(prof, f)
        if key in gen:
            continue
        base = {"day_cap": nbk[prof]["day_cap"], "nb_k": nbk[prof]["nb_k"]}
        gen[key] = _solve_lam(prof, f, base)
    return {"gen": gen, "nb": nbk, "seeds": {"param": [PARAM_SEED0, PARAM_SEED0 + PARAM_WORLDS - 1]}}


def amp_table() -> dict[str, Any]:
    """Amplitúda výhody pre každú (rodina, PF, náklad) plánu: `world.calibrate` (čistý PF optima na L) na scenári
    MNQ s N 1 000 — PF optima nezávisí od hustoty ani časovania udalostí (overí `verify`)."""
    from .world import calibrate

    out = {}
    for fam, pf, cost in amp_needs():
        scn = Scenario(**{**_scn(pf, fam, "MNQ", cost)})
        c = calibrate(scn)
        out[amp_key(fam, pf, cost)] = {"amp": c["amp"], "verify_L": c["verify_L"]["pf"], "verify_B": c["verify_B"]["pf"]}
    return out


def verify(par: dict[str, Any]) -> dict[str, Any]:
    """Overenie na overovacích seedoch (mimo kalibrácie): (1) PF optima na L a v B na ProfileWorld pre každú
    amplitúdu (zlúčené cez svety, ± 0,02), (2) frekvencia každej kombinácie (± 5 %), (3) tvar profilov C1 (držanie
    ± 10 %, overnight a deň ≥ 2 ± 0,05) a (4) ρ₁ každej závislosti v každom profile (± 0,02)."""
    from .world import _pf_of

    out: dict[str, Any] = {"pf": {}, "freq": {}, "shape": {}, "rho": {}, "problems": []}
    gen = par["gen"]
    seeds = [VERIFY_SEED0 + i for i in range(VERIFY_WORLDS)]
    rep_gen = {fam: gen_key("rychly", round(N_C2[0] / mnq_l_years())) if fam != "binary" else None
               for fam in FAMILIES_C2}
    for key, a in par["amps"].items():
        fam, pf, cost = key.split("|")
        pf, cost = float(pf), float(cost)
        gk = rep_gen.get(fam) or gen_key("hodinovy", round(profile_of("hodinovy")["per_year"]))
        prof, f = gk.split("|")
        if fam == "garch":         # pravda binárnym vzorcom pri GARCH neplatí: realizovaný PF na veľkej vzorke
            ws = [_probe(prof, float(f), gen[gk], s, amp=a["amp"], family=fam, pf=pf, cost=cost, scale=40.0)
                  for s in seeds[:10]]
            res = {p: _pf_of(ws, p, ci=False)["pf"] for p in ("L", "B")}
        else:                      # presná pravda (bez šumu výsledku): zlúčené očakávané výhry a straty optima
            ws = [_probe(prof, float(f), gen[gk], s, amp=a["amp"], family=fam, pf=pf, cost=cost, scale=4.0)
                  for s in seeds[:20]]
            res = {}
            for p in ("L", "B"):
                res[p], res[f"{p}_gross"] = _truth_pf(ws, p)
        out["pf"][key] = res
        for p, v in ((k, v) for k, v in res.items() if k in ("L", "B")):
            if abs(v - pf if pf != 1.00 else v - 1.00) > TOL["pf"]:
                out["problems"].append(f"PF {key} {p} {v:.3f}")
    for key, gp in gen.items():
        prof, f = key.split("|")
        sh = _shape_of([_probe(prof, float(f), gp, s) for s in seeds])
        out["freq"][key] = sh["per_year"]
        if abs(sh["per_year"] / float(f) - 1) > TOL["freq"]:
            out["problems"].append(f"frekvencia {key} {sh['per_year']:.1f}")
    # syntetický trh (C4): tie isté parametre generátora dávajú cieľovú frekvenciu aj na SYN (kontrola A, M5)
    for ly, f in ((2.5, 20), (5.0, 100), (10.0, 225)):
        with synthetic_market(ly) as mk:
            gk = gen_key(C3_PROFILE, f)
            sh = _shape_of([_probe(C3_PROFILE, f, gen[gk], s, market=mk, l_years=ly) for s in seeds[:20]])
        out["freq"][f"{mk}|{gk}"] = sh["per_year"]
        if abs(sh["per_year"] / f - 1) > TOL["freq"]:
            out["problems"].append(f"frekvencia {mk} {gk} {sh['per_year']:.1f}")
    # binárny PF 1,50 na každom priamom profile (PF optima nezávisí od časovania; kontrola A, M5)
    a15 = par["amps"][amp_key("binary", 1.50, BASE_COST)]["amp"]
    out["pf_profiles"] = {}
    for prof in DIRECT:
        f = round(profile_of(prof)["per_year"])
        ws = [_probe(prof, f, gen[gen_key(prof, f)], s, amp=a15, scale=4.0) for s in seeds[:20]]
        r = {p: _truth_pf(ws, p) for p in ("L", "B")}
        out["pf_profiles"][prof] = r
        for p, (net, _g) in r.items():
            if abs(net - 1.50) > TOL["pf"]:
                out["problems"].append(f"PF profil {prof} {p} {net:.3f}")
    for prof in DIRECT:
        t = profile_of(prof)
        gk = gen_key(prof, round(t["per_year"]))
        for dep, rho in DEP.items():
            a = par["amps"][amp_key("binary", 1.50, BASE_COST)]["amp"]
            sh = _shape_of([_probe(prof, round(t["per_year"]), gen[gk], s, amp=a, rho=rho) for s in seeds])
            out["rho"][f"{prof}|{dep}"] = sh["rho1"]
            if abs(sh["rho1"] - rho) > TOL["rho"]:
                out["problems"].append(f"ρ₁ {prof} {dep} {sh['rho1']:.3f}")
            if dep == "nez":
                out["shape"][prof] = {**sh, "target": {k: t[k] for k in ("per_year", "hold_med", "overnight", "multi_day")}}
                if abs(sh["hold_med"] / t["hold_med"] - 1) > TOL["hold"]:
                    out["problems"].append(f"držanie {prof} {sh['hold_med']:.0f} (cieľ {t['hold_med']:.0f})")
                for k, tk in (("overnight", "overnight"), ("multi_day", "multi")):
                    poisson_min = k == "multi_day" and par["nb"][prof]["nb_k"] is None and not par["nb"][prof]["day_cap"]
                    if poisson_min and sh[k] >= t[k] - TOL[tk]:     # menej zhlukovania ako Poisson sa nedá (52 § 1.2)
                        out.setdefault("notes", []).append(
                            f"{k} {prof} {sh[k]:.3f} (cieľ {t[k]:.3f}): Poisson je minimum, zhlukovanie mierne vyššie "
                            "ako na L (konzervatívne)")
                    elif abs(sh[k] - t[k]) > TOL[tk]:
                        out["problems"].append(f"{k} {prof} {sh[k]:.3f} (cieľ {t[k]:.3f})")
    return out


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="python -m tester.calibration.e3c")
    ap.add_argument("cmd", choices=("params", "verify", "missing", "plan"))
    a = ap.parse_args(argv)
    if a.cmd == "plan":
        import collections

        jobs = plan()
        c = collections.Counter((j["part"], j.get("dep", "")) for j in jobs)
        print(len(jobs), dict(c))
        return 0
    if a.cmd in ("verify", "missing"):   # overenie (a pri `missing` doplnenie hustoty nových kombinácií plánu)
        par = json.loads(PARAMS_PATH.read_text(encoding="utf-8"))
        if a.cmd == "missing":
            for prof, f, _ly in gen_needs():
                key = gen_key(prof, f)
                if key not in par["gen"]:
                    nb = par["nb"][prof]
                    par["gen"][key] = _solve_lam(prof, f, {"day_cap": nb["day_cap"], "nb_k": nb["nb_k"]})
            have = set(par["amps"])
            if {amp_key(*x) for x in amp_needs()} - have:
                raise SystemExit("chýbajú amplitúdy — treba `params`")
        _PAR.clear()
        _PAR.update(par)
    else:
        par = build_params()
        _PAR.clear()
        _PAR.update(par)
        par["amps"] = amp_table()
    par["verify"] = verify(par)
    PARAMS_PATH.write_text(json.dumps(par, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(par["verify"]["problems"], ensure_ascii=False))
    print(json.dumps({k: v for k, v in par["verify"].items() if k != "problems"}, ensure_ascii=False)[:4000])
    return 0 if not par["verify"]["problems"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
