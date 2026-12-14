"""Syntetický svet kalibrácie: udalosti so zasadenou výhodou známej veľkosti a tvaru, z ktorých každá konfigurácia
5-rozmernej mriežky dostane svoje obchody.

### Model
- **Udalosti:** kandidátske signály v obchodných dňoch L ∪ B trhu (`register.MARKETS`). Každá má čas, kvalitu `q`,
  šum výsledku (spoločný pre všetky konfigurácie, takže susedia mriežky zdieľajú obchody aj výsledky) a volatilitu
  dňa `atr` (pomalý log-AR(1) proces), z ktorej robust počíta tercily.
- **Konfigurácia** `c` (normované `x ∈ [0, 1]^5`) berie udalosti, ktorých poloha `v_e ∈ [0, 1]^5` je od `x_c`
  bližšie ako `ACCEPT_R` (RMS vzdialenosť na toruse, konfigurácie ležia v `[0,25; 0,75]^5`, podiel `ACCEPT` = 30 % udalostí pre každú konfiguráciu).
  Susedia mriežky tak zdieľajú väčšinu obchodov aj výsledkov, vzdialené konfigurácie málo. Každá konfigurácia
  obchoduje ~`trades_L` obchodov na L.
- **Výhoda:** hrubá očakávaná hodnota v R `μ(c, e) = A · g(x_c) · m(e)`. `g` je tvar (široký vrch, vrch s plató,
  dva vrchy; pri `drift` sa optimum v čase presúva; 0 pri trhu bez výhody), `m` je čas (degradujúca výhoda) alebo režim (výhoda len pri vysokej
  volatilite). `A` sa kalibruje tak, aby **čistý PF optima po nákladoch** na nezávislej vzorke bol presne cieľový
  (`calibrate`).
- **Rodiny generátorov** (aby sa smernica nekalibrovala na jeden generátor):
  - `binary`: R = +RR / −1, nezávislé;
  - `garch`: R = max(−1, μ + σ_t · z), z ~ Student-t(4), σ_t z GARCH(1,1) po udalostiach (tučné chvosty, zhluky);
  - `regime`: R = +RR / −1, ale pravdepodobnosť výhry posúva skrytý Markovov režim (zhluky výhier a strát,
    autokorelácia výsledkov).
- **Náklad** `cost_r` v R na obchod (pri 1 000 $ riziku 0,05 R = 50 $), v `profit_abs`; „2× náklad“ ho zdvojnásobí.
- **Vstup o sviečku neskôr:** výhoda klesne na `delay_keep` (0,85) a šum sa nemení.

Všetko je deterministické zo `(scenár, seed)`. Produkčný register ani dáta sa nečítajú, okrem pevných dátumov L/B
a okien WF z `tester.register.MARKETS`.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any

import numpy as np

__all__ = ["GRID", "SPACE", "Scenario", "World", "calibrate", "true_pf", "grid_x", "CENTER"]

#: 5-rozmerná mriežka (polia configu `aosapt`, aby ju produkčný plán a `config_json` prijali bez zmeny)
GRID: dict[str, tuple[float, float, float]] = {
    "len": (10, 50, 5), "slopeLen": (1, 10, 1), "bodyMin": (50, 90, 5), "atrMult": (0.5, 3.0, 0.25),
    "beR": (0.5, 3.0, 0.25),
}
SPACE: dict[str, str] = {k: f"{lo:g}:{hi:g}:{st:g}" for k, (lo, hi, st) in GRID.items()}
#: ZAKLAD = stred mriežky (zaokrúhlený na krok)
CENTER: dict[str, float] = {k: lo + round((hi - lo) / 2 / st) * st for k, (lo, hi, st) in GRID.items()}
KINDS = ("null", "stable", "plateau", "narrow", "spike", "twopeak", "degrade", "regime", "drift", "runi", "rtrue",
         "rnull", "lonly", "lpart", "nwide", "nacorr", "rfake")
#: R5 (14. 12. 2026): režimové scenáre s filtrom pozorovateľného režimu `regf` (0 vypnutý, 1 nízka, 2 stredná,
#: 3 vysoká volatilita podľa **predošlého** dňa voči jeho 250 dňom pred ním — dostupné v čase rozhodnutia):
#: `runi` = univerzálna výhoda (filter nepomáha), `rtrue` = výhoda len pri pozorovanej vysokej volatilite,
#: `rnull` = bez výhody (filter vyberá len náhodne ziskové obdobia).
REGIME_KINDS = ("runi", "rtrue", "rnull", "rfake")
#: ALT2 (14. 12. 2026): náročnejšie nuly — bez skutočnej výhody v B, ale s nádejou prejsť krokom 4:
#: `lonly` = výhoda len v L (vývojové obdobie), v B nič; `lpart` = výhoda len v prvej polovici L;
#: `nwide` = náhodné široké plató: hladké náhodné pole (4 vrcholy so znamienkom) len v L, v B nič;
#: `nacorr` = bez výhody, výsledky autokorelované (spoločný skrytý stav všetkých konfigurácií, dlhé série);
#: `rfake` = režimová výhoda v L v náhodnom pozorovanom režime, v B v inom (náhodná režimová výhoda).
#: Ďalšie náročné nuly sa skladajú z existujúcich: `null` + `garch` (zhluky volatility), `null` s malým počtom
#: obchodov a 1 000 epochami (náhodné maximá; `overlap` 0,3 = málo korelované varianty, bez neho silne korelované),
#: `stable` PF 1,00 (nulová čistá výhoda po nákladoch).
NULLISH_KINDS = ("null", "rnull", "nacorr")
FIELD_BUMPS = 4
#: kľúče parametrov konfigurácie: mriežka + filter režimu
PKEYS = (*GRID, "regf")
#: filter režimu nesie pole `kind` nosiča (`aosapt`); poradie = susedia pri plató
REGF_CHOICES = ("SMA", "EMA", "WMA", "RMA")
#: šírka σ tvaru g podľa druhu (RMS vzdialenosť v normovaných súradniciach; krok mriežky ≈ 0,1–0,125 na os)
WIDTH = {"stable": 0.30, "degrade": 0.30, "regime": 0.30, "drift": 0.18, "narrow": 0.08, "spike": 0.03}
FAMILIES = ("binary", "garch", "regime")
SESSION_UTC = (14 * 60 + 30, 21 * 60)        # minúty dňa, keď vznikajú signály
RISK = 1000.0                                # $ na 1 R
#: podiel udalostí, ktoré berie jedna konfigurácia, a k nemu RMS polomer na toruse [0, 1]^5 (kvantil 0,30)
ACCEPT = 0.30
ACCEPT_R = 0.253171
PRICE = 10_000.0


@dataclass(frozen=True)
class Scenario:
    kind: str                       # KINDS
    family: str = "binary"          # FAMILIES
    pf: float | None = None         # cieľový čistý PF optima (None pri `null` = nulová hrubá výhoda)
    trades_L: int = 300             # obchodov optima na L trhu `market`
    market: str = "MNQ"
    rr: float = 1.5
    cost_r: float = 0.05
    delay_keep: float = 0.85
    width: float | None = None      # σ tvaru (None = `WIDTH` druhu)
    overlap: float | None = None    # cieľový Jaccard obchodov suseda o 1 krok (None = pôvodné `ACCEPT_R`)

    @property
    def id(self) -> str:
        pf = "0" if self.pf is None else f"{self.pf:.2f}"
        extra = (f"-w{self.width:g}" if self.width is not None else "") + \
            (f"-j{self.overlap:g}" if self.overlap is not None else "")
        return f"{self.kind}-{self.family}-pf{pf}-n{self.trades_L}-{self.market}{extra}"

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "id": self.id}


def grid_x(params: dict[str, Any]) -> np.ndarray:
    """Normované súradnice konfigurácie (chýbajúce pole = stred)."""
    return np.array([(float(params.get(k, CENTER[k])) - lo) / (hi - lo) for k, (lo, hi, _st) in GRID.items()])


def _seed(*parts: Any) -> int:
    return int.from_bytes(hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).digest()[:8], "big")


def accept_for(overlap: float | None) -> tuple[float, float]:
    """(podiel `keep`, podiel udalostí na konfiguráciu), pri ktorom má sused o 1 krok mriežky (jeden parameter) v
    priemere Jaccard obchodov `overlap`. Guľa `ACCEPT_R` ostáva; konfigurácia si z nej nechá náhodný (deterministický
    podľa bodu mriežky) podiel `keep` udalostí. Pri prekryve gule ρ = |A∩B| / |A| je Jaccard kρ / (2 − kρ).
    ρ sa meria Monte Carlo s pevným seedom; `None` = pôvodný model (keep 1)."""
    if overlap is None:
        return 1.0, ACCEPT
    if overlap not in _ACCEPT_CACHE:
        rho = _ball_rho()
        k = 2 * overlap / (rho * (1 + overlap))
        if not 0 < k <= 1:
            raise ValueError(f"prekryv {overlap} je mimo dosahu modelu (max {rho / (2 - rho):.3f})")
        _ACCEPT_CACHE[overlap] = (k, ACCEPT * k)
    return _ACCEPT_CACHE[overlap]


def _ball_rho() -> float:
    if "rho" not in _RHO:
        rng = np.random.default_rng(12345)
        v = rng.uniform(0, 1, (400_000, len(GRID)))
        c0 = np.full(len(GRID), 0.5)

        def inside(c: np.ndarray) -> np.ndarray:
            d = np.abs(v - c)
            d = np.minimum(d, 1.0 - d)
            return np.sqrt((d * d).mean(axis=1)) < ACCEPT_R

        a = inside(c0)
        out = []
        for k, (lo, hi, st) in enumerate(GRID.values()):
            c1 = c0.copy()
            c1[k] += 0.5 * st / (hi - lo)
            out.append((a & inside(c1)).sum() / a.sum())
        _RHO["rho"] = float(np.mean(out))
    return _RHO["rho"]


_RHO: dict[str, float] = {}
_ACCEPT_CACHE: dict[float, tuple[float, float]] = {}


def _shape(kind: str, x: np.ndarray, opt: np.ndarray, opt2: np.ndarray, width: float | None = None,
           peaks: np.ndarray | None = None) -> float:
    d = math.sqrt(float(np.mean((x - opt) ** 2)))
    if kind in NULLISH_KINDS:
        return 0.0
    w = width if width is not None else WIDTH.get(kind, 0.30)
    if kind == "spike":           # izolované maximá: niekoľko bodov mriežky, mimo nich nič
        ds = np.sqrt(((peaks - x[None, :]) ** 2).mean(axis=1))
        return float(np.exp(-(ds * ds) / (2 * w ** 2)).max())
    if kind == "narrow":
        return math.exp(-d * d / (2 * w ** 2))
    if kind == "plateau":
        return 0.9 * math.exp(-d * d / (2 * 0.45 ** 2)) + 0.1 * math.exp(-d * d / (2 * 0.07 ** 2))
    if kind == "twopeak":
        d2 = math.sqrt(float(np.mean((x - opt2) ** 2)))
        return max(math.exp(-d * d / (2 * 0.18 ** 2)), 0.85 * math.exp(-d2 * d2 / (2 * 0.18 ** 2)))
    return math.exp(-d * d / (2 * w ** 2))      # stable, degrade, regime: široký vrch


def _observed_regime(daily_atr: np.ndarray, lookback: int = 250, warmup: int = 60) -> np.ndarray:
    """Pozorovateľný režim dňa d: tercil ATR **dňa d − 1** medzi ATR dní d − 1 − lookback … d − 2 (1 nízka, 2 stredná,
    3 vysoká); prvých `warmup` dní 2. Používa len minulosť — dá sa určiť pred prvým obchodom dňa."""
    n = len(daily_atr)
    out = np.full(n, 2, dtype=int)
    for d in range(warmup + 1, n):
        hist = daily_atr[max(0, d - 1 - lookback):d - 1]
        y = daily_atr[d - 1]
        lo, hi = np.quantile(hist, 1 / 3), np.quantile(hist, 2 / 3)
        out[d] = 1 if y <= lo else (3 if y > hi else 2)
    return out


def _trading_days(d0: date, d1: date) -> list[date]:
    return [d0 + timedelta(days=i) for i in range((d1 - d0).days + 1) if (d0 + timedelta(days=i)).weekday() < 5]


@dataclass
class World:
    """Udalosti jedného sveta. `amp` = A (kalibrované), `span` = (od, do) dátumy; predvolene L ∪ B trhu."""

    scenario: Scenario
    seed: int
    amp: float = 0.0
    span: tuple[str, str] | None = None
    scale: float = 1.0              # násobok hustoty udalostí (kalibrácia na veľkej vzorke)
    _cache: dict[tuple, Any] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        from ..register import MARKETS

        s = self.scenario
        m = MARKETS[s.market]
        self.L = (date.fromisoformat(m.L[0]), date.fromisoformat(m.L[1]))
        self.B = (date.fromisoformat(m.B[0]), date.fromisoformat(m.B[1]))
        lo, hi = (min(self.L[0], self.B[0]), max(self.L[1], self.B[1])) if self.span is None else \
            (date.fromisoformat(self.span[0]), date.fromisoformat(self.span[1]))
        # svet nezávisí od nákladu ani od `delay_keep` (rýchly model s iným nákladom = ten istý svet, T2)
        ident = {k: v for k, v in s.to_dict().items() if k not in ("cost_r", "delay_keep", "id")}
        rng = np.random.default_rng(_seed("world", ident, self.seed, self.span, self.scale))
        geo = np.random.default_rng(_seed("optimum", ident, self.seed))
        self.opt = geo.uniform(0.2, 0.8, len(GRID))
        self.opt2 = np.clip(self.opt + geo.choice([-1, 1], len(GRID)) * geo.uniform(0.3, 0.45, len(GRID)), 0, 1)
        # spike: optimum a ďalšie 2 izolované maximá presne na bodoch mriežky
        snap = lambda xs: np.array([round(xv * (hi - lo) / st) * st / (hi - lo)  # noqa: E731
                                    for xv, (lo, hi, st) in zip(xs, GRID.values())])
        if s.kind == "nwide":     # hladké náhodné pole L (pole B sa nepoužíva); optimum = najvyšší vrch poľa L
            self.field = {p: (geo.uniform(0.0, 1.0, (FIELD_BUMPS, len(GRID))), geo.choice([-1.0, 1.0], FIELD_BUMPS))
                          for p in ("L", "B")}
            self.field["L"][1][0] = 1.0
            cand = self.field["L"][0][int(np.argmax([self._field("L", c) for c in self.field["L"][0]]))]
            self.opt = np.clip(cand, 0.05, 0.95)
        if s.kind == "rfake":     # režim výhody v L a iný v B (náhodne, z pozorovateľných 1–3)
            self.reg_L = int(geo.integers(1, 4))
            self.reg_B = int(geo.choice([r for r in (1, 2, 3) if r != self.reg_L]))
        if s.kind == "spike":
            self.opt = snap(self.opt)
            self.peaks = np.array([self.opt] + [snap(geo.uniform(0.1, 0.9, len(GRID))) for _ in range(2)])
        else:
            self.peaks = None
        self.keep, accept_share = accept_for(s.overlap)
        days = _trading_days(lo, hi)
        l_days = len(_trading_days(*self.L))
        # konfigurácia berie podiel ACCEPT udalostí -> hustota tak, aby na L mala `trades_L`
        per_day = s.trades_L / l_days / accept_share * self.scale
        if s.kind in ("rtrue", "rfake"):   # optimum obchoduje len v tretine dní (filter), na L má mať `trades_L`
            per_day *= 3.0
        counts = rng.poisson(per_day, len(days))
        n = int(counts.sum())
        day_idx = np.repeat(np.arange(len(days)), counts)
        minute = rng.uniform(*SESSION_UTC, n)
        base = np.array([datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp() for d in days])
        self.t_open = base[day_idx] + minute * 60.0
        self.t_close = self.t_open + rng.uniform(30, 180, n) * 60.0
        self.q = rng.uniform(0, 1, n)
        self.v = rng.uniform(0, 1, (n, len(GRID)))
        # volatilita dňa: log-AR(1), pomalá; `atr` udalosti = jej deň
        lv = np.zeros(len(days))
        eps = rng.normal(0, 0.08, len(days))
        for i in range(1, len(days)):
            lv[i] = 0.985 * lv[i - 1] + eps[i]
        self.atr = np.exp(lv)[day_idx]
        self.hi_vol = self.atr > np.quantile(np.exp(lv), 2 / 3) if len(days) else np.zeros(0, bool)
        self.obs = _observed_regime(np.exp(lv))[day_idx] if len(days) else np.zeros(0, int)
        # pozícia v čase 0..1 cez L ∪ B (degradácia)
        t0 = datetime(min(self.L[0], self.B[0]).year, min(self.L[0], self.B[0]).month, min(self.L[0], self.B[0]).day,
                      tzinfo=timezone.utc).timestamp()
        t1 = datetime(max(self.L[1], self.B[1]).year, max(self.L[1], self.B[1]).month, max(self.L[1], self.B[1]).day,
                      tzinfo=timezone.utc).timestamp()
        self.tpos = np.clip((self.t_open - t0) / max(1.0, t1 - t0), 0, 1)
        self.in_L = (self.t_open >= _ts(self.L[0])) & (self.t_open < _ts(self.L[1]) + 86400)
        lmid = _ts(self.L[0]) + (_ts(self.L[1]) + 86400 - _ts(self.L[0])) / 2
        self.in_L1 = self.in_L & (self.t_open < lmid)
        # šum výsledku podľa rodiny
        self.u = rng.uniform(0, 1, n)
        if s.family == "garch":
            z = rng.standard_t(4, n) / math.sqrt(2.0)          # rozptyl t(4) = 2
            sig = np.empty(n)
            var, w, a, b = 1.0, 0.02, 0.08, 0.90
            for i in range(n):
                sig[i] = math.sqrt(var)
                var = w + a * (sig[i] * z[i]) ** 2 + b * var
            self.z = z * sig / math.sqrt(w / (1 - a - b))
            # orezanie straty na −1 R posúva priemer nahor: bez výhody má byť hrubá stredná hodnota 0
            self.z_off = float(np.maximum(-1.0, self.z).mean()) if n else 0.0
        if s.family == "regime" or s.kind == "nacorr":
            # skrytý stav spoločný všetkým konfiguráciám; `nacorr` = dlhé série (prepnutie 0,3 % na udalosť) a silnejší
            st = np.empty(n)
            cur = 1.0
            flip = rng.uniform(0, 1, n)
            thr = 0.997 if s.kind == "nacorr" else 0.97
            for i in range(n):
                if flip[i] > thr:
                    cur = -cur
                st[i] = cur
            self.reg = st
        self.n = n

    # -- výhoda a obchody ---------------------------------------------------------------------------------------------
    def modifier(self) -> np.ndarray:
        """m(e): čas alebo režim; inak 1."""
        k = self.scenario.kind
        if k == "degrade":
            return 2.0 * (1.0 - self.tpos)         # priemer cez L ∪ B ≈ 1, na začiatku L 2×, na konci B 0
        if k == "regime":
            return np.where(self.hi_vol, 3.0, 0.0)   # výhoda len v hornej tretine volatility
        if k == "rtrue":
            return np.where(self.obs == 3, 3.0, 0.0)  # výhoda len pri pozorovanej vysokej volatilite
        if k == "rfake":
            return np.where(self.in_L, np.where(self.obs == self.reg_L, 3.0, 0.0),
                            np.where(self.obs == self.reg_B, 3.0, 0.0))
        if k == "lonly":
            return self.in_L.astype(float)
        if k == "lpart":
            return 2.0 * self.in_L1                  # priemer cez L ≈ 1, druhá polovica L a B 0
        return np.ones(self.n)

    def _field(self, period: str, x: np.ndarray) -> float:
        """Hladké náhodné pole `nwide` (σ 0,30, súčet `FIELD_BUMPS` vrchov so znamienkom), normované na max 1."""
        c, sg = self.field[period]
        d2 = ((c - x[None, :]) ** 2).mean(axis=1)
        return float((sg * np.exp(-d2 / (2 * 0.30 ** 2))).sum())

    def _fnorm(self, period: str) -> float:
        """Hodnota poľa periódy na optime (normovanie na 1)."""
        return max(1e-9, self._field(period, self.opt))

    def _g(self, idx: np.ndarray, x: np.ndarray) -> np.ndarray | float:
        """Tvar g pre udalosti `idx` konfigurácie `x` (pri `drift` a `nwide` závisí od času)."""
        s = self.scenario
        if s.kind == "drift":          # optimum sa počas L ∪ B lineárne presúva z `opt` do `opt2`
            o = self.opt[None, :] + self.tpos[idx, None] * (self.opt2 - self.opt)[None, :]
            dd = np.sqrt(((x[None, :] - o) ** 2).mean(axis=1))
            w = s.width if s.width is not None else WIDTH["drift"]
            return np.exp(-dd * dd / (2 * w ** 2))
        if s.kind == "nwide":
            # náhodné pole len v L (normované na 1 v optime); v B žiadna výhoda — pravda je čistá −náklad
            return np.where(self.in_L[idx], self._field("L", x) / self._fnorm("L"), 0.0)
        return _shape(s.kind, x, self.opt, self.opt2, s.width, self.peaks)

    def edge_of(self, params: dict[str, Any]) -> float:
        """Skutočný tvar g(x) konfigurácie (0 až 1) — pravda pre audit optimalizátora."""
        if self.scenario.kind == "nwide":
            return self._field("L", grid_x(params)) / self._fnorm("L")
        return _shape(self.scenario.kind, grid_x(params), self.opt, self.opt2, self.scenario.width, self.peaks)

    def r_gross(self, params: dict[str, Any], *, delay: bool = False) -> tuple[np.ndarray, np.ndarray]:
        """(index udalostí konfigurácie, hrubé R)."""
        x = grid_x(params)
        regf = int(params.get("regf", 0)) if self.scenario.kind in REGIME_KINDS else 0
        ikey = (*np.round(x, 9), regf)
        cached = self._cache.get(("idx", ikey))
        if cached is not None:
            idx = cached
        else:
            idx = self._accept(params, x)
            if regf:
                idx = idx[self.obs[idx] == regf]
            self._cache[("idx", ikey)] = idx
        return idx, self._outcome(idx, x, delay)

    def _accept(self, params: dict[str, Any], x: np.ndarray) -> np.ndarray:
        d = np.abs(self.v - (0.25 + 0.5 * x))        # konfigurácie v strede torusu: krajné hodnoty nie sú susedia
        d = np.minimum(d, 1.0 - d)
        idx = np.nonzero(np.sqrt((d * d).mean(axis=1)) < ACCEPT_R)[0]
        if self.keep < 1.0:      # vlastný podiel udalostí konfigurácie (deterministický podľa bodu mriežky)
            key = tuple(round((float(params.get(k, CENTER[k])) - lo) / st) for k, (lo, hi, st) in GRID.items())
            coin = np.random.default_rng(_seed("keep", self.seed, key)).uniform(0, 1, self.n)
            idx = idx[coin[idx] < self.keep]
        return idx

    def _outcome(self, idx: np.ndarray, x: np.ndarray, delay: bool) -> np.ndarray:
        s = self.scenario
        g = self._g(idx, x)
        mu = self.amp * g * self.modifier()[idx] * (s.delay_keep if delay else 1.0)
        if s.family == "garch":
            r = np.maximum(-1.0, mu + self.z[idx] - self.z_off)
        else:
            p = (1.0 + mu) / (1.0 + s.rr)
            if s.family == "regime":
                p = p + 0.06 * self.reg[idx]
            elif s.kind == "nacorr":
                p = p + 0.12 * self.reg[idx]
            r = np.where(self.u[idx] < np.clip(p, 0.0, 1.0), s.rr, -1.0)
        return r

    def _one_position(self, params: dict[str, Any], idx: np.ndarray) -> np.ndarray:
        """Maska udalostí, ktoré by emulátor vyplnil pri jednej pozícii naraz (to isté pravidlo ako T2,
        `emulated.one_position_mask`); udalosti `idx` sú zoradené podľa indexu, maska v ich poradí."""
        key = ("onepos", tuple(sorted((k, float(v)) for k, v in params.items() if k in PKEYS)))
        if key not in self._cache:
            from .emulated import one_position_mask

            self._cache[key] = one_position_mask(self.t_open[idx], self.t_close[idx])
        return self._cache[key]

    def rows(self, params: dict[str, Any], t_from: float, t_to: float, *, cost_mult: float = 1.0,
             delay: bool = False, one_position: bool = False) -> list[dict[str, Any]]:
        """Obchody konfigurácie otvorené v [t_from, t_to) ako riadky emulátora (long, 1 R = 1 000 $).
        `one_position` = len udalosti, ktoré by plný emulátor vyplnil pri jednej pozícii naraz (zjednotenie T2)."""
        key = (tuple(sorted((k, float(v)) for k, v in params.items() if k in PKEYS)), t_from, t_to, cost_mult, delay,
               one_position)
        if key in self._cache:
            return self._cache[key]
        idx, r = self.r_gross(params, delay=delay)
        if one_position:
            m = self._one_position(params, idx)
            idx, r = idx[m], r[m]
        keep = (self.t_open[idx] >= t_from) & (self.t_open[idx] < t_to)
        idx, r = idx[keep], r[keep]
        fee = self.scenario.cost_r * RISK * cost_mult
        amount = RISK / (PRICE * 0.01)
        out = []
        order = np.argsort(self.t_close[idx], kind="stable")
        for j in order:
            e = int(idx[j])
            g = float(r[j]) * RISK
            out.append({
                "open_date": datetime.fromtimestamp(self.t_open[e], timezone.utc).isoformat(),
                "close_date": datetime.fromtimestamp(self.t_close[e], timezone.utc).isoformat(),
                "open_rate": PRICE, "close_rate": PRICE * (1 + 0.01 * float(r[j])), "amount": amount,
                "point_value": 1.0, "leverage": 1.0, "is_short": False, "stake_amount": PRICE * amount,
                "initial_stop_loss_abs": PRICE * 0.99, "stop_loss_abs": PRICE * 0.99,
                "gross_abs": round(g, 2), "fees_abs": round(fee, 2), "profit_abs": round(g - fee, 2),
                "profit_ratio": (g - fee) / (PRICE * amount),
                "exit_reason": "stop_loss" if r[j] <= -1.0 else "exit_signal", "atr": float(self.atr[e]),
            })
        if len(self._cache) > 20000:
            self._cache.clear()
        self._cache[key] = out
        return out

    def opt_params(self) -> dict[str, float]:
        """Najbližší bod mriežky k optimu."""
        out = {}
        for (k, (lo, hi, st)), xv in zip(GRID.items(), self.opt):
            out[k] = lo + round(xv * (hi - lo) / st) * st
        if self.scenario.kind == "rtrue":
            out["regf"] = 3
        if self.scenario.kind == "rfake":
            out["regf"] = self.reg_L
        return out

    def true_mean_r(self, params: dict[str, Any], period: str = "B", *, net: bool = True) -> float | None:
        """Skutočná stredná hodnota obchodu konfigurácie v R (očakávanie modelu nad jej udalosťami v období, bez šumu
        výsledku) — pravda pre „falošné schválenie“: schválená konfigurácia s čistou hodnotou ≤ 0 nemá výhodu.
        Pri `garch` je to μ bez vplyvu orezania straty na −1 R (malý rozdiel, rovnaký pre všetky varianty)."""
        s = self.scenario
        lo, hi = self.L if period == "L" else self.B
        idx, _ = self.r_gross(params)
        idx = idx[(self.t_open[idx] >= _ts(lo)) & (self.t_open[idx] < _ts(hi) + 86400)]
        if not len(idx):
            return None
        mu = float(np.mean(self.amp * self._g(idx, grid_x(params)) * self.modifier()[idx]))
        return mu - s.cost_r if net else mu


def _ts(d: date) -> float:
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp()


def _net_of(worlds: list[World], period: str, *, gross: bool = False) -> np.ndarray:
    out = []
    for w in worlds:
        lo, hi = (w.L if period == "L" else w.B)
        idx, r = w.r_gross(w.opt_params())
        keep = (w.t_open[idx] >= _ts(lo)) & (w.t_open[idx] < _ts(hi) + 86400)
        out.append(r[keep] - (0.0 if gross else w.scenario.cost_r))
    return np.concatenate(out) if out else np.zeros(0)


def _pf_of(worlds: list[World], period: str = "L", *, ci: bool = True) -> dict[str, Any]:
    """Čistý PF optima nad zlúčenými svetmi v období L alebo B, s 95 % CI (bootstrap po svetoch, lebo obchody
    jedného sveta zdieľajú režim volatility a nie sú nezávislé)."""
    per = [_net_of([w], period) for w in worlds]
    net = np.concatenate(per) if per else np.zeros(0)
    gp, gl = float(net[net > 0].sum()), float(-net[net < 0].sum())
    pf = gp / gl if gl > 0 else math.inf
    out = {"pf": pf, "trades": int(len(net)), "worlds": len(worlds), "mean_r_net": float(net.mean()) if len(net) else None,
           "ci95": [None, None]}
    if ci:   # hrubý PF (pred nákladmi) a jeho CI rovnakým bootstrapom
        gper = [_net_of([w], period, gross=True) for w in worlds]
        gr = np.concatenate(gper) if gper else np.zeros(0)
        ggp, ggl = float(gr[gr > 0].sum()), float(-gr[gr < 0].sum())
        out["pf_gross"] = ggp / ggl if ggl > 0 else math.inf
        out["mean_r_gross"] = float(gr.mean()) if len(gr) else None
    if ci and len(per) > 1:
        rng = np.random.default_rng(_seed("pfci", worlds[0].scenario.to_dict(), worlds[0].seed, period))
        g = np.array([x[x > 0].sum() for x in per])
        loss = np.array([-x[x < 0].sum() for x in per])
        gg = np.array([x[x > 0].sum() for x in gper])
        gl2 = np.array([-x[x < 0].sum() for x in gper])
        boot, bootg = [], []
        for _ in range(1000):
            k = rng.integers(0, len(per), len(per))
            boot.append(g[k].sum() / loss[k].sum() if loss[k].sum() > 0 else math.inf)
            bootg.append(gg[k].sum() / gl2[k].sum() if gl2[k].sum() > 0 else math.inf)
        out["ci95"] = [float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))]
        out["ci95_gross"] = [float(np.quantile(bootg, 0.025)), float(np.quantile(bootg, 0.975))]
    return out


#: koľko nezávislých svetov má veľká vzorka (režim volatility sveta je jedna realizácia — treba ich veľa)
SAMPLE_WORLDS = 100


def big_sample(scn: Scenario, seed: int, trades: int = 1_000_000) -> list[World]:
    """Nezávislá veľká vzorka: `SAMPLE_WORLDS` svetov so seedmi odvodenými od `seed`, spolu ~`trades` obchodov na L."""
    scale = max(1.0, trades / SAMPLE_WORLDS / max(1, scn.trades_L))
    return [World(scn, _seed("sample", seed, i) % 2**62, scale=scale) for i in range(SAMPLE_WORLDS)]


def true_pf(scn: Scenario, amp: float, *, seed: int, period: str = "L", trades: int = 1_000_000) -> dict[str, Any]:
    """Čistý PF optima na **nezávislej** veľkej vzorke."""
    ws = big_sample(scn, seed, trades)
    for w in ws:
        w.amp = amp
    return _pf_of(ws, period)


#: seed nezávislých vzoriek kalibrácie sily (oddelený od kalibračných 0…999 999 aj potvrdzovacích 1 000 000…)
CALIBRATION_SAMPLE_SEED = 9_000_000_001
VERIFY_SAMPLE_SEED = 9_000_000_002


def calibrate(scn: Scenario, *, trades: int = 1_000_000) -> dict[str, Any]:
    """A tak, aby čistý PF optima na L (nezávislá vzorka) bol `scn.pf`; pri `null` A = 0. Overenie na druhej
    nezávislej vzorke (`VERIFY_SAMPLE_SEED`) ide do výsledku ako skutočná sila zasadenej výhody v L aj B."""
    if scn.kind in NULLISH_KINDS or scn.pf is None:
        amp = 0.0
    else:
        ws = big_sample(scn, CALIBRATION_SAMPLE_SEED, trades)
        lo, hi = 0.0, 3.0
        for _ in range(22):
            mid = (lo + hi) / 2
            for w in ws:
                w.amp = mid
            if _pf_of(ws, ci=False)["pf"] < scn.pf:
                lo = mid
            else:
                hi = mid
        amp = (lo + hi) / 2
    vs = big_sample(scn, VERIFY_SAMPLE_SEED, trades)
    for w in vs:
        w.amp = amp
    return {"scenario": scn.to_dict(), "amp": amp, "verify_L": _pf_of(vs, "L"), "verify_B": _pf_of(vs, "B")}
