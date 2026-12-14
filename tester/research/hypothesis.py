"""Hypothesis Engine (P3): jazyk pravidiel a kontrola konfigurácie hypotézy.

- Hypotéza je súbor JSON; jadro výskumu ju nepozná menom.
- Výraz je strom uzlov; uzol premennej je `{"f": "sma", "length": 50}`, uzol operátora `{"op": "gt", "args": [...]}`.
- Hodnota `"$meno"` sa nahradí parametrom variantu z `params` (mriežka variantov).
- Kľúč `tf` v uzle premennej berie premennú z vyššieho TF až po zatvorení jej baru.
- Kľúč `shift` v uzle premennej posunie hodnotu o `shift` barov dozadu (len kladné číslo).
- Logika je trojhodnotová: podmienka bez dosť histórie je neznáma, `not` z nej pravdu nespraví.
- Vlastný operátor sa registruje dekorátorom `@custom` v `tester/research/plugins/<meno>.py`.
- Kľúč `market` v uzle premennej berie premennú iného trhu §1 po zatvorení jeho baru (udalosť na viacerých trhoch).
- Zmena režimu je výraz nad premennými `regime_vol`, `regime_trend`, `regime_volume` a `stress`.
- Operátor `signal` importuje vstupy existujúcej stratégie z behu v histórii (`tester.research.signals`).
- Podporované sú všetky typy udalostí §6.2 zadania.
- Voliteľné pole `roll` (`exclude` alebo `adjust`) určí horizont cez rolovanie futures; chýbajúce pole je `exclude`.
"""

from __future__ import annotations

import importlib.util
import itertools
import json
import math
import re
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

from tradebot.core.candles import timeframe_minutes
from tradebot.core.paths import RESEARCH_PLUGINS

from . import features as ft

__all__ = ["HypothesisError", "load", "validate", "variants", "evaluate", "leaves", "history", "custom", "CUSTOM",
           "ref_markets",
           "load_plugins", "OUTCOMES", "OUTCOMES_LATER", "REQUIRED", "BASELINES", "METRICS", "parse_metric",
           "horizons_of", "session_bars", "valid_id", "ORDER_TYPES", "order_errors", "advice", "CLOCK_FEATURES", "THRESHOLDS", "threshold_errors",
           "REQUIRED_BASELINES", "required_baselines"]


class HypothesisError(ValueError):
    """Konfigurácia hypotézy nie je platná."""


REQUIRED = ("hypothesis_id", "family_id", "explanation", "event", "direction", "outcome", "markets", "timeframes",
            "params", "filters", "horizons", "baseline", "primary_metric", "test", "min_effect", "criteria", "data")
DIRECTIONS = ("long", "short", "both", "nondirectional")
OUTCOMES = ("directional_return", "absolute_return", "future_volatility", "target_hit", "time_to_target",
            "mean_reversion", "continuation", "reversal", "barrier_outcome", "relative_return", "regime_transition")
OUTCOMES_LATER: tuple[str, ...] = ()
BASELINES = ("random", "hour_matched", "vol_matched", "regime_matched", "unconditional", "time_shift",
             "circular_shift")
REPEAT_MODES = ("every", "first", "cooldown", "session_once", "non_overlapping", "reset")
ENTRY_MODES = ("next_open", "signal_close", "latency", "order")
#: typy príkazu vstupu `order` (§8.2) a najdlhšia platnosť príkazu v minútach
ORDER_TYPES = ("limit", "stop")
ORDER_MAX_MINUTES = 1440
TESTS = ("hac_t", "block_bootstrap")
#: horizont cez rolovanie futures (pole `roll`): `exclude` ho vylúči, `adjust` prepočíta ceny pomerom `jump`
ROLL_MODES = ("exclude", "adjust")
#: prahy §19.4 smernice (záväzné): (kľúč, porovnanie, hodnota); hypotéza ani úloha ich nesmie zoslabiť
THRESHOLDS = (
    ("criteria.alpha", "le", 0.05),
    ("criteria.min_n_eff", "ge", 30),
    ("stability.years_min", "ge", 2),
    ("stability.years_positive_min", "ge", 2 / 3),
    ("stability.cost_check", "ge", 1.5),
    ("stability.delay_check", "ge", 1),
    ("stability.plateau_neighbor_median_ratio", "ge", 0.5),
    ("stability.plateau_neighbor_min_positive", "is", True),
)


def _delay_ok(x: Any) -> bool:
    """Oneskorenie vstupu v baroch: celé číslo 0 až 10 000 (bool nie)."""
    return isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 10_000


def _int_ok(x: Any, lo: int, hi: int | None = None) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= lo and (hi is None or x <= hi)


def threshold_errors(criteria: dict[str, Any] | None, stability: dict[str, Any] | None,
                     min_effect: Any = None) -> list[str]:
    """Porušenia prahov §19.4 (prázdny zoznam = prahy sú také alebo prísnejšie ako tabuľka).

    - Chýbajúca hodnota berie predvolenú hodnotu kódu, ktorá sa rovná tabuľke.
    - `min_effect` nesmie byť záporný, inak stav NO_EDGE (horná hranica CI pod `min_effect`) nemá zmysel.
    - NaN a nekonečno sú porušenie: `json.loads` ich prijme a porovnanie s NaN je vždy nepravda (audit A3).
    - Zoznam stability je zoznam konečných čísel; oneskorenia (`entry_delays`, `delay_check`) sú celé 0 až 10 000 barov.
    """
    from .stability import DEFAULTS as STAB

    e: list[str] = []
    for part, block in (("criteria", criteria), ("stability", stability)):
        if block is not None and not isinstance(block, dict):
            e.append(f"`{part}` je slovník")
    src = {"criteria": criteria if isinstance(criteria, dict) else {},
           "stability": stability if isinstance(stability, dict) else {}}
    for part, block in src.items():
        for name, v in block.items():
            if isinstance(v, float) and not math.isfinite(v):
                e.append(f"`{part}.{name}` {v!r} nie je konečné číslo")
            elif part == "stability" and isinstance(STAB.get(name), list):
                bad = [v] if not isinstance(v, list) else [
                    x for x in v if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x)
                    or name == "entry_delays" and not _delay_ok(x)]
                if bad:
                    e.append(f"`{part}.{name}` má prvok {bad[0]!r}; je to zoznam konečných čísel"
                             + (" (celé 0 až 10 000)" if name == "entry_delays" else ""))
            elif part == "stability" and name == "delay_check" and not _delay_ok(v):
                e.append(f"`stability.delay_check` {v!r} je celé číslo 1 až 10 000")
    for key, op, limit in THRESHOLDS:
        part, name = key.split(".")
        if name not in src[part]:
            continue
        v = src[part][name]
        try:
            bad = (v is not limit) if op == "is" else (not math.isfinite(float(v)) or
                                                       (float(v) > limit if op == "le" else float(v) < limit))
        except (TypeError, ValueError):
            bad = True
        if bad:
            want = {"le": "≤", "ge": "≥", "is": "="}[op]
            e.append(f"`{key}` {v!r} porušuje prah §19.4 ({want} {limit:g})" if op != "is"
                     else f"`{key}` {v!r} porušuje prah §19.4 (= {limit})")
    if min_effect is not None:
        try:
            if not math.isfinite(float(min_effect)):
                e.append(f"`min_effect` {min_effect!r} nie je konečné číslo")
            elif not float(min_effect) >= 0:
                e.append(f"`min_effect` {min_effect!r} nesmie byť záporný")
        except (TypeError, ValueError):
            pass
    return e


#: povinné kontrolné vzorky: `circular_shift` drží zhluky udalostí, `unconditional` meria prah §19.4
#: „nepodmienené správanie excess > 0“ (audit A3)
REQUIRED_BASELINES = ("circular_shift", "unconditional")


def required_baselines(methods: Any) -> list[str]:
    """Porušenia povinných kontrolných vzoriek v zozname `baseline.methods`."""
    return [f"`baseline.methods` musí obsahovať `{b}`" for b in REQUIRED_BASELINES if b not in (methods or ())]


#: metriky na výber primárnej metriky `<metrika>@<horizont>`
METRICS = ("net_atr", "gross_atr", "net_pts", "gross_pts", "net_usd", "net_ticks", "net_pct", "abs_atr",
           "cont_net_atr", "rev_net_atr", "fvol", "rel_pct")
#: posledný znak je písmeno alebo číslica, aby ID našiel riadok „Príbuzné hypotézy (§15)“ registra (audit A1.12)
_ID = re.compile(r"^rs-[a-z0-9][a-z0-9_-]{0,59}[a-z0-9]$")

CUSTOM: dict[str, Callable[..., Any]] = {}

_BOOL_OPS = ("gt", "lt", "ge", "le", "eq", "between", "cross_above", "cross_below", "rising", "falling",
             "consecutive", "within", "sequence", "and", "or", "not", "signal")
_VALUE_OPS = ("add", "sub", "mul", "div", "abs", "neg", "max", "min", "highest", "lowest", "percentile", "zscore",
              "change", "shift")
_N_OPS = ("rising", "falling", "consecutive", "within", "sequence", "highest", "lowest", "percentile", "zscore",
          "change", "shift")
_ARITY = {"gt": 2, "lt": 2, "ge": 2, "le": 2, "eq": 2, "between": 3, "cross_above": 2, "cross_below": 2,
          "rising": 1, "falling": 1, "consecutive": 1, "within": 1, "sequence": 2, "not": 1, "add": 2, "sub": 2,
          "mul": 2, "div": 2, "abs": 1, "neg": 1, "max": 2, "min": 2, "highest": 1, "lowest": 1, "percentile": 1,
          "zscore": 1, "change": 1, "shift": 1}
_FEATURE_KEYS = ("f", "tf", "shift", "market")


def custom(name: str):
    """Zaregistruje vlastný operátor: `fn(frame, **params) -> Series` (bool alebo číslo)."""
    def wrap(fn):
        CUSTOM[name] = fn
        return fn
    return wrap


_PLUGINS_LOADED: set[str] = set()


def load_plugins(directory: Path | None = None) -> list[str]:
    """Načíta `*.py` z adresára pluginov (vlastné premenné a operátory)."""
    d = Path(directory or RESEARCH_PLUGINS)
    out = []
    for p in sorted(d.glob("*.py")) if d.exists() else []:
        if p.name.startswith("_") or str(p) in _PLUGINS_LOADED:
            continue
        spec = importlib.util.spec_from_file_location(f"tester_research_plugin_{p.stem}", p)
        mod = importlib.util.module_from_spec(spec)          # type: ignore[arg-type]
        spec.loader.exec_module(mod)                         # type: ignore[union-attr]
        _PLUGINS_LOADED.add(str(p))
        out.append(p.stem)
    return out


# -- výrazy ------------------------------------------------------------------ #

def _resolve(v: Any, params: dict[str, Any]) -> Any:
    if isinstance(v, str) and v.startswith("$"):
        k = v[1:]
        if k not in params:
            raise HypothesisError(f"parameter {v} nie je v `params`")
        return params[k]
    return v


def _tri(x: pd.Series | np.ndarray, valid: Any) -> pd.Series:
    """Bool -> 1.0 / 0.0, neznáme -> NaN."""
    arr = np.where(np.asarray(valid, dtype=bool), np.asarray(x, dtype=bool).astype("float64"), np.nan)
    return pd.Series(arr)


def _const(x: float, n: int) -> pd.Series:
    return pd.Series(np.full(n, float(x)))


def _num(node: Any, fr: ft.Frame, params: dict[str, Any]) -> pd.Series:
    s = evaluate(node, fr, params)
    return pd.Series(np.asarray(s, dtype="float64"))


def _n(node: dict[str, Any], params: dict[str, Any]) -> int:
    n = _resolve(node.get("n"), params)
    if n is None or int(n) < 1:
        raise HypothesisError(f"operátor {node['op']} potrebuje `n` ≥ 1")
    return int(n)


def evaluate(node: Any, fr: ft.Frame, params: dict[str, Any]) -> pd.Series:
    """Hodnota výrazu na každom bare: číslo, alebo 1.0 / 0.0 / NaN pri podmienke."""
    n = len(fr)
    node = _resolve(node, params)
    if isinstance(node, bool):
        return _const(float(node), n)
    if isinstance(node, (int, float)):
        return _const(node, n)
    if isinstance(node, str):
        return pd.Series(fr.series(node).to_numpy(dtype="float64"))
    if not isinstance(node, dict):
        raise HypothesisError(f"neznámy uzol výrazu {node!r}")
    if "f" in node:
        name = node["f"]
        p = {k: _resolve(v, params) for k, v in node.items() if k not in _FEATURE_KEYS}
        tf = _resolve(node.get("tf"), params)
        mk = _resolve(node.get("market"), params)
        if mk and str(mk).upper() != getattr(fr, "market", None):
            s = fr.series_other(str(mk).upper(), name, tf, **p)
        else:
            s = fr.series_htf(tf, name, **p) if tf else fr.series(name, **p)
        sh = int(_resolve(node.get("shift", 0), params) or 0)
        if sh < 0:
            raise HypothesisError("`shift` musí byť ≥ 0 (záporný posun je pohľad do budúcnosti)")
        return pd.Series(s.shift(sh).to_numpy(dtype="float64") if sh else s.to_numpy(dtype="float64"))
    if "param" in node:
        return _const(_resolve("$" + node["param"], params), n)
    op = node.get("op")
    args = node.get("args") or []
    if op == "custom":
        fn = CUSTOM.get(node.get("name", ""))
        if fn is None:
            raise HypothesisError(f"vlastný operátor {node.get('name')!r} nie je zaregistrovaný (plugins/)")
        p = {k: _resolve(v, params) for k, v in (node.get("params") or {}).items()}
        s = fn(fr, **p)
        arr = np.asarray(s, dtype="float64")
        return pd.Series(arr)
    if op == "signal":
        from .signals import signal_mask
        return pd.Series(signal_mask(fr, str(_resolve(node.get("run"), params)), side=str(node.get("side", "any")),
                                     include_non_market=bool(node.get("include_non_market", False))))
    if op in ("and", "or"):
        xs = [_num(a, fr, params).to_numpy() for a in args]
        m = np.vstack(xs)
        known_false = (m == 0).any(axis=0) if op == "and" else None
        known_true = (m == 1).any(axis=0) if op == "or" else None
        any_nan = np.isnan(m).any(axis=0)
        if op == "and":
            out = np.where(known_false, 0.0, np.where(any_nan, np.nan, 1.0))
        else:
            out = np.where(known_true, 1.0, np.where(any_nan, np.nan, 0.0))
        return pd.Series(out)
    if op == "not":
        x = _num(args[0], fr, params)
        return 1.0 - x
    if op in ("gt", "lt", "ge", "le", "eq"):
        a, b = _num(args[0], fr, params), _num(args[1], fr, params)
        valid = a.notna() & b.notna()
        r = {"gt": a > b, "lt": a < b, "ge": a >= b, "le": a <= b, "eq": (a - b).abs() <= 1e-9}[op]
        return _tri(r, valid)
    if op == "between":
        x, lo, hi = (_num(a, fr, params) for a in args)
        return _tri((x >= lo) & (x <= hi), x.notna() & lo.notna() & hi.notna())
    if op in ("cross_above", "cross_below"):
        a, b = _num(args[0], fr, params), _num(args[1], fr, params)
        a1, b1 = a.shift(1), b.shift(1)
        valid = a.notna() & b.notna() & a1.notna() & b1.notna()
        r = (a > b) & (a1 <= b1) if op == "cross_above" else (a < b) & (a1 >= b1)
        return _tri(r, valid)
    if op in ("rising", "falling"):
        x = _num(args[0], fr, params)
        k = _n(node, params)
        d = x.diff()
        ok = (d > 0) if op == "rising" else (d < 0)
        cnt = ok.astype(float).rolling(k, min_periods=k).sum()
        return _tri(cnt == k, cnt.notna() & d.rolling(k, min_periods=k).count().eq(k))
    if op == "consecutive":
        c = _num(args[0], fr, params)
        k = _n(node, params)
        s = c.rolling(k, min_periods=k).sum()
        return _tri(s == k, s.notna())
    if op == "within":
        c = _num(args[0], fr, params)
        k = _n(node, params)
        mx = c.rolling(k, min_periods=1).max()
        return pd.Series(np.where(mx == 1, 1.0, np.where(c.rolling(k, min_periods=1).count() == 0, np.nan, 0.0)))
    if op == "sequence":
        a, b = _num(args[0], fr, params), _num(args[1], fr, params)
        k = _n(node, params)
        prior = a.shift(1).rolling(k, min_periods=1).max()
        out = np.where((b == 1) & (prior == 1), 1.0, np.where(b.isna() | prior.isna(), np.nan, 0.0))
        return pd.Series(out)
    if op in ("add", "sub", "mul", "div", "max", "min"):
        a, b = _num(args[0], fr, params), _num(args[1], fr, params)
        if op == "add":
            return a + b
        if op == "sub":
            return a - b
        if op == "mul":
            return a * b
        if op == "div":
            return a / b.replace(0, np.nan)
        return np.maximum(a, b) if op == "max" else np.minimum(a, b)
    if op in ("abs", "neg"):
        x = _num(args[0], fr, params)
        return x.abs() if op == "abs" else -x
    if op in ("highest", "lowest", "percentile", "zscore", "change", "shift"):
        x = _num(args[0], fr, params)
        k = _n(node, params)
        if op == "highest":
            return x.rolling(k, min_periods=k).max()
        if op == "lowest":
            return x.rolling(k, min_periods=k).min()
        if op == "percentile":
            return ft._rolling_rank(x, k)
        if op == "zscore":
            m = x.rolling(k, min_periods=k).mean()
            sd = x.rolling(k, min_periods=k).std()
            return (x - m) / sd.replace(0, np.nan)
        if op == "change":
            return x - x.shift(k)
        return x.shift(k)
    raise HypothesisError(f"neznámy operátor {op!r}")


def leaves(node: Any, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Uzly premenných vo výraze (na zápis hodnôt pri udalosti a na zahrievanie)."""
    params = params or {}
    node = _resolve(node, params) if isinstance(node, str) and node.startswith("$") else node
    out: list[dict[str, Any]] = []
    if isinstance(node, str):
        out.append({"f": node})
    elif isinstance(node, dict):
        if "f" in node:
            out.append({k: _resolve(v, params) for k, v in node.items()})
        for a in node.get("args") or []:
            out += leaves(a, params)
    return out


def history(node: Any, fr: ft.Frame | None, params: dict[str, Any], tf_minutes: int, *, roll: bool = False) -> int:
    """Potrebná história výrazu v baroch TF experimentu (najdlhšia premenná + okná operátorov).

    - `roll` berie `roll_history` premennej (okno pre vylúčenie udalosti s rolovaním v zahriatí, audit A4).
    """
    node = _resolve(node, params)
    if isinstance(node, str):
        return ft.get(node).bars_of_history({}, tf_minutes, roll=roll) if node in ft.REGISTRY else 0
    if not isinstance(node, dict):
        return 0
    if "f" in node:
        f = ft.get(node["f"]) if node["f"] in ft.REGISTRY else None
        p = {k: _resolve(v, params) for k, v in node.items() if k not in _FEATURE_KEYS}
        tf = _resolve(node.get("tf"), params)
        h = f.bars_of_history(p, timeframe_minutes(tf) if tf else tf_minutes, roll=roll) if f else 0
        if tf:
            h = int(np.ceil(h * timeframe_minutes(tf) / tf_minutes)) + int(np.ceil(timeframe_minutes(tf) / tf_minutes))
        return h + int(_resolve(node.get("shift", 0), params) or 0)
    extra = int(_resolve(node.get("n", 0), params) or 0) + 1 if node.get("op") in _N_OPS + ("cross_above", "cross_below") else 0
    if node.get("op") == "custom":
        extra = int((node.get("params") or {}).get("history", 0))
    return extra + max([history(a, fr, params, tf_minutes, roll=roll) for a in node.get("args") or []] or [0])


def _check_node(node: Any, path: str, errors: list[str], params: set[str]) -> None:
    if isinstance(node, str):
        if node.startswith("$"):
            if node[1:] not in params:
                errors.append(f"{path}: parameter {node} nie je v `params`")
        elif node not in ft.PRICE_SOURCES and node not in ft.REGISTRY:
            errors.append(f"{path}: neznáma premenná {node!r}")
        return
    if isinstance(node, (int, float, bool)):
        return
    if not isinstance(node, dict):
        errors.append(f"{path}: neznámy uzol {node!r}")
        return
    if "f" in node:
        name = node["f"]
        if name not in ft.PRICE_SOURCES and name not in ft.REGISTRY:
            errors.append(f"{path}: neznáma premenná {name!r}")
            return
        if name in ft.REGISTRY:
            unknown = set(node) - set(_FEATURE_KEYS) - set(ft.get(name).params)
            if unknown:
                errors.append(f"{path}: premenná {name} nemá parametre {sorted(unknown)}")
        if "tf" in node and not str(node["tf"]).startswith("$"):
            try:
                timeframe_minutes(str(node["tf"]))
            except Exception:
                errors.append(f"{path}: neznámy TF {node['tf']!r}")
        mk = node.get("market")
        if mk is not None and not str(mk).startswith("$"):
            from .. import register as rg
            if str(mk).upper() not in rg.MARKETS:
                errors.append(f"{path}: trh {mk!r} nie je trh §1")
        oth = node.get("other")
        if name in ft.XM_FEATURES and oth is not None and not str(oth).startswith("$"):
            from .. import register as rg
            if str(oth).upper() not in rg.MARKETS:
                errors.append(f"{path}: druhý trh {oth!r} nie je trh §1")
        sh = node.get("shift", 0)
        if isinstance(sh, (int, float)) and sh < 0:
            errors.append(f"{path}: `shift` < 0 je pohľad do budúcnosti")
        for k, v in node.items():
            if isinstance(v, str) and v.startswith("$") and v[1:] not in params:
                errors.append(f"{path}.{k}: parameter {v} nie je v `params`")
        return
    if "param" in node:
        if node["param"] not in params:
            errors.append(f"{path}: parameter {node['param']} nie je v `params`")
        return
    op = node.get("op")
    if op == "signal":
        if not node.get("run"):
            errors.append(f"{path}: operátor signal potrebuje `run` (ID behu v histórii)")
        if node.get("side", "any") not in ("any", "long", "short"):
            errors.append(f"{path}: `side` je any, long alebo short")
        return
    if op == "custom":
        if node.get("name") not in CUSTOM:
            errors.append(f"{path}: vlastný operátor {node.get('name')!r} nie je zaregistrovaný")
        return
    if op not in _BOOL_OPS and op not in _VALUE_OPS:
        errors.append(f"{path}: neznámy operátor {op!r}")
        return
    args = node.get("args") or []
    want = _ARITY.get(op)
    if want is not None and len(args) != want:
        errors.append(f"{path}: operátor {op} má {want} argumenty, nie {len(args)}")
    if op in ("and", "or") and len(args) < 2:
        errors.append(f"{path}: operátor {op} potrebuje aspoň 2 argumenty")
    if op in _N_OPS and node.get("n") is None:
        errors.append(f"{path}: operátor {op} potrebuje `n`")
    for i, a in enumerate(args):
        _check_node(a, f"{path}.{op}[{i}]", errors, params)


def parse_metric(s: str) -> tuple[str, int]:
    m = re.fullmatch(r"([a-z_]+)@(\d+)", str(s or ""))
    if not m:
        raise HypothesisError(f"primárna metrika {s!r} nemá tvar <metrika>@<horizont v baroch>")
    return m.group(1), int(m.group(2))


def session_bars(sessions: int, session_len: int) -> int:
    """Počet barov pre `sessions` seáns: k × `session_len` (medián barov na seansu, `features.session_length`), aspoň 1."""
    return max(1, int(sessions) * int(session_len))


def horizons_of(cfg: dict[str, Any], tf_minutes: int, session_len: int | None = None) -> list[int]:
    """Horizonty v baroch TF.

    - `horizons` sú bary.
    - `horizons_minutes` sa prepočítajú na bary; minúty, ktoré TF nedelí, sa vynechajú.
    - `horizons_sessions` sa prepočítajú cez `session_bars`; potrebujú `session_len` z dát trhu a TF.
    """
    hs = {int(h) for h in cfg.get("horizons") or []}
    for mins in cfg.get("horizons_minutes") or []:
        if int(mins) % tf_minutes == 0:
            hs.add(int(mins) // tf_minutes)
    if cfg.get("horizons_sessions"):
        if not session_len:
            raise HypothesisError("`horizons_sessions` potrebuje dĺžku seansy v baroch z dát (session_len)")
        for k in cfg["horizons_sessions"]:
            hs.add(session_bars(k, session_len))
    return sorted(h for h in hs if h >= 1)


def order_errors(en: dict[str, Any], cfg: dict[str, Any]) -> list[str]:
    """Chyby vstupu `order` (§8.2): limitný alebo stop príkaz s odstupom v ATR a platnosťou v minútach."""
    e: list[str] = []
    if en.get("type") not in ORDER_TYPES:
        e.append(f"`entry.type` je jedno z {ORDER_TYPES}")
    off = en.get("offset_atr", 0)
    if isinstance(off, bool) or not isinstance(off, (int, float)) or not math.isfinite(off) or off < 0:
        e.append("`entry.offset_atr` je konečné číslo ≥ 0")
    vm = en.get("valid_minutes")
    if isinstance(vm, bool) or not isinstance(vm, int) or not 1 <= vm <= ORDER_MAX_MINUTES:
        e.append(f"`entry.valid_minutes` je celé číslo 1 až {ORDER_MAX_MINUTES}")
    if cfg.get("direction") not in ("long", "short") or "event_short" in cfg:
        e.append("vstup `order` potrebuje jeden smer (`direction: long` alebo `short`, bez `event_short`)")
    return e


def validate(cfg: dict[str, Any]) -> list[str]:
    """Zoznam chýb konfigurácie (prázdny = platná)."""
    load_plugins()
    e: list[str] = []
    for k in REQUIRED:
        if k not in cfg:
            e.append(f"chýba `{k}`")
    if e:
        return e
    if not _ID.match(str(cfg["hypothesis_id"])):
        e.append("`hypothesis_id` má tvar rs-<meno> (malé písmená, číslice, - a _; aspoň 2 znaky, koniec písmeno "
                 "alebo číslica)")
    for k in ("family_id", "explanation"):
        if not str(cfg.get(k) or "").strip():
            e.append(f"`{k}` je prázdne")
    if str(cfg.get("explanation") or "").lstrip().startswith("DOPLŇ"):
        e.append("`explanation` je zástupný text šablóny; napíš ekonomické vysvetlenie")
    if cfg["direction"] not in DIRECTIONS:
        e.append(f"`direction` je jedno z {DIRECTIONS}")
    if cfg["direction"] == "both" and "event_short" not in cfg:
        e.append("`direction: both` potrebuje `event_short`")
    params = cfg.get("params") or {}
    if not isinstance(params, dict) or any(not isinstance(v, list) or not v for v in params.values()):
        e.append("`params` je slovník meno -> neprázdny zoznam hodnôt")
        params = {}
    names = set(params)
    _check_node(cfg["event"], "event", e, names)
    if "event_short" in cfg:
        _check_node(cfg["event_short"], "event_short", e, names)
    for i, f in enumerate(cfg.get("filters") or []):
        if not isinstance(f, dict) or "name" not in f or "expr" not in f:
            e.append(f"filters[{i}]: filter je {{\"name\": …, \"expr\": …}}")
            continue
        _check_node(f["expr"], f"filters[{i}]", e, names)
    outs = cfg.get("outcome") or []
    for o in outs:
        if o in OUTCOMES_LATER:
            e.append(f"výsledok {o} patrí do neskoršej etapy")
        elif o not in OUTCOMES:
            e.append(f"neznámy typ výsledku {o!r}")
    if "mean_reversion" in outs:
        ref = (cfg.get("outcome_params") or {}).get("reference")
        if ref is None:
            e.append("`mean_reversion` potrebuje `outcome_params.reference` (uzol premennej)")
        else:
            _check_node(ref, "outcome_params.reference", e, names)
    if "relative_return" in outs:
        rel = (cfg.get("outcome_params") or {}).get("relative_to")
        from .. import register as rg
        if not rel or str(rel).upper() not in rg.MARKETS:
            e.append("`relative_return` potrebuje `outcome_params.relative_to` (trh §1)")
    if cfg["direction"] == "nondirectional" and "directional_return" in outs:
        e.append("nesmerová udalosť nemá `directional_return` (použi absolute_return, continuation, reversal)")
    mk = cfg.get("markets") or []
    if not mk:
        e.append("`markets` je prázdne")
    for m in mk:
        from .. import register as rg
        if str(m).upper() not in rg.MARKETS:
            e.append(f"trh {m!r} nie je trh §1")
    for tf in cfg.get("timeframes") or []:
        try:
            if timeframe_minutes(str(tf)) < 1:
                raise ValueError
        except Exception:
            e.append(f"neznámy TF {tf!r} (najjemnejší je 1m)")
    if not cfg.get("timeframes"):
        e.append("`timeframes` je prázdne")
    hs = cfg.get("horizons") or []
    if not hs or any(not isinstance(h, int) or h < 1 for h in hs):
        e.append("`horizons` je zoznam celých čísel ≥ 1 (bary)")
    for k in ("horizons_minutes", "horizons_sessions"):
        v = cfg.get(k)
        if v is not None and (not isinstance(v, list) or any(isinstance(x, bool) or not isinstance(x, int) or x < 1
                                                             for x in v)):
            e.append(f"`{k}` je zoznam celých čísel ≥ 1")
    rp = cfg.get("repeat") or {"mode": "every"}
    if not isinstance(rp, dict):
        e.append("`repeat` je slovník")
        rp = {"mode": "every"}
    if rp.get("mode") not in REPEAT_MODES:
        e.append(f"`repeat.mode` je jedno z {REPEAT_MODES}")
    if rp.get("mode") == "cooldown" and not _int_ok(rp.get("bars"), 1):
        e.append("`repeat.mode: cooldown` potrebuje `bars`, celé číslo ≥ 1")
    if rp.get("mode") == "reset":
        if "reset" not in rp:
            e.append("`repeat.mode: reset` potrebuje `reset` (výraz)")
        else:
            _check_node(rp["reset"], "repeat.reset", e, names)
    en = cfg.get("entry") or {"mode": "next_open"}
    if not isinstance(en, dict):
        e.append("`entry` je slovník")
        en = {"mode": "next_open"}
    if en.get("mode") not in ENTRY_MODES:
        e.append(f"`entry.mode` je jedno z {ENTRY_MODES}")
    if en.get("mode") == "order":
        e += order_errors(en, cfg)
    lat = en.get("latency_minutes", 1)
    if en.get("mode") == "latency" and (isinstance(lat, bool) or not isinstance(lat, (int, float))
                                        or not math.isfinite(lat) or not 0 < lat <= ORDER_MAX_MINUTES):
        e.append(f"`entry.latency_minutes` je číslo v (0; {ORDER_MAX_MINUTES}]")
    bl = cfg.get("baseline") or {}
    if not isinstance(bl, dict):
        e.append("`baseline` je slovník")
        bl = {}
    if "seed" in bl and not _int_ok(bl["seed"], 0):
        e.append(f"`baseline.seed` {bl['seed']!r} je celé číslo ≥ 0")
    for b in bl.get("methods") or []:
        if b not in BASELINES:
            e.append(f"neznáma kontrolná vzorka {b!r} (povolené: {', '.join(BASELINES)})")
    if not bl.get("methods"):
        e.append("`baseline.methods` je prázdne")
    else:
        e += required_baselines(bl["methods"])
    it = bl.get("iterations")
    if isinstance(it, bool) or not isinstance(it, int) or it < 100:
        e.append(f"`baseline.iterations` {it!r} musí byť celé číslo ≥ 100 (predvolene 1000)")
    try:
        metric, h = parse_metric(cfg["primary_metric"])
        if metric not in METRICS:
            e.append(f"metrika {metric!r} nie je jedna z {METRICS}")
        if h not in hs:
            e.append(f"horizont primárnej metriky {h} nie je v `horizons`")
        if metric == "rel_pct" and "relative_return" not in outs:
            e.append("metrika rel_pct potrebuje výsledok `relative_return`")
        if cfg["direction"] == "nondirectional" and metric not in ("abs_atr", "cont_net_atr", "rev_net_atr", "fvol"):
            e.append("nesmerová udalosť má primárnu metriku abs_atr, cont_net_atr alebo fvol")
    except HypothesisError as x:
        e.append(str(x))
    if cfg["test"] not in TESTS:
        e.append(f"`test` je jedno z {TESTS}")
    try:
        float(cfg["min_effect"])
    except (TypeError, ValueError):
        e.append("`min_effect` je číslo v jednotke primárnej metriky")
    cr = cfg.get("criteria") or {}
    al = cr.get("alpha", 0.05) if isinstance(cr, dict) else 0.05
    if isinstance(al, bool) or not isinstance(al, (int, float)) or not 0 < al < 0.5:
        e.append("`criteria.alpha` je v (0; 0,5)")
    bs = cr.get("bootstrap", 1000) if isinstance(cr, dict) else 1000
    if not _int_ok(bs, 100):
        e.append(f"`criteria.bootstrap` {bs!r} je celé číslo ≥ 100")
    e += threshold_errors(cr, cfg.get("stability"), cfg.get("min_effect"))
    if not isinstance(cfg.get("data"), dict):
        e.append("`data` je slovník (`timerange` alebo null = celé L)")
    if "roll" in cfg and cfg["roll"] not in ROLL_MODES:
        e.append(f"`roll` je jedno z {ROLL_MODES} (predvolené exclude)")
    return e


def valid_id(name: str) -> bool:
    """Meno má tvar ID hypotézy výskumu (`rs-…`)."""
    return bool(_ID.match(str(name)))


def load(path: Path | str) -> dict[str, Any]:
    p = Path(path)
    try:
        cfg = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as x:                 # ValueError: zlý JSON aj kódovanie iné ako UTF-8
        raise HypothesisError(f"{p}: {x}") from None
    if not isinstance(cfg, dict):
        raise HypothesisError(f"{p.name}: hypotéza je objekt JSON")
    if p.stem != cfg.get("hypothesis_id"):
        raise HypothesisError(f"{p.name}: meno súboru musí byť `hypothesis_id`.json")
    return cfg


def variants(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Mriežka parametrov -> zoznam variantov (poradie je pevné)."""
    params = cfg.get("params") or {}
    keys = sorted(params)
    return [dict(zip(keys, vals)) for vals in itertools.product(*(params[k] for k in keys))] or [{}]


def _walk(node: Any):
    if isinstance(node, dict):
        yield node
        for a in node.get("args") or []:
            yield from _walk(a)


def ref_markets(cfg: dict[str, Any]) -> list[str]:
    """Iné trhy, ktoré hypotéza číta (uzly s `market`, parameter `other` medzitrhových premenných, `relative_to`)."""
    vals: set[str] = set()
    params = cfg.get("params") or {}
    roots = [cfg.get("event"), cfg.get("event_short"), (cfg.get("repeat") or {}).get("reset"),
             (cfg.get("outcome_params") or {}).get("reference")] + [f.get("expr") for f in cfg.get("filters") or []]

    def add(v):
        if isinstance(v, str) and v.startswith("$"):
            vals.update(str(x).upper() for x in params.get(v[1:], []))
        elif v:
            vals.add(str(v).upper())
    for r in roots:
        for n in _walk(r):
            if "f" in n:
                if n.get("market") is not None:
                    add(n["market"])
                if n["f"] in ft.XM_FEATURES:
                    add(n.get("other", ft.get(n["f"]).params.get("other")))
    if "relative_return" in (cfg.get("outcome") or []):
        add((cfg.get("outcome_params") or {}).get("relative_to"))
    return sorted(vals)


#: premenné, ktoré viažu udalosť na čas dňa; pri nich kontrolná vzorka `hour_matched` losuje tie isté hodiny
CLOCK_FEATURES = ("hour", "minute", "minutes_from_open", "minutes_to_close", "minutes_to_fomc", "minutes_to_ecb")
#: rozptyl výsledku jedného baru v ATR(14) (ES 30m na L: 0,75); rozptyl h barov je asi tento počet × √h
BAR_SD_ATR = 0.75
#: odhad potrebných udalostí, nad ktorým `advice` varuje (denná udalosť má na 10 rokoch L asi 2 500 udalostí)
ADVICE_MAX_N = 10_000


def advice(cfg: dict[str, Any]) -> list[str]:
    """Upozornenia k návrhu hypotézy z poučení výskumných úloh; nič neblokujú (docs/prieskum/VYSKUM_ULOHY_2026-12-13.md).

    - Udalosť s premennou z `CLOCK_FEATURES` a kontrolná vzorka `hour_matched`: vzorka losuje tie isté hodiny.
    - `min_effect` voči primárnemu horizontu: odhad potrebných udalostí so silou `criteria.power` je nad `ADVICE_MAX_N`.
    """
    from .stats import required_n

    out: list[str] = []
    roots = [cfg.get("event"), cfg.get("event_short")] + [f.get("expr") for f in cfg.get("filters") or []]
    clock = sorted({str(n["f"]) for r in roots for n in _walk(r) if str(n.get("f")) in CLOCK_FEATURES})
    if clock and "hour_matched" in ((cfg.get("baseline") or {}).get("methods") or []):
        out.append(f"udalosť viaže čas dňa ({', '.join(clock)}) a kontrolná vzorka `hour_matched` losuje tie isté hodiny; "
                   "výhodu ukázať nemôže, vynechaj ju vopred v úlohe alebo hypotéze")
    try:
        _, h = parse_metric(cfg.get("primary_metric"))
    except HypothesisError:
        return out
    crit = cfg.get("criteria") or {}
    n = required_n(BAR_SD_ATR * math.sqrt(h), float(cfg.get("min_effect") or 0),
                   float(crit.get("alpha", 0.05)), float(crit.get("power", 0.8)))
    if n is not None and n > ADVICE_MAX_N:
        need = float(cfg["min_effect"]) * math.sqrt(n / ADVICE_MAX_N)
        out.append((f"`min_effect` {cfg['min_effect']} ATR pri horizonte {h} barov chce podľa hrubého odhadu asi "
                    f"{n:,.0f} udalostí (rozptyl asi {BAR_SD_ATR * math.sqrt(h):.1f} ATR zo všetkých barov; v čase "
                    f"udalostí býva menší). Bez takého počtu udalostí hrozí INSUFFICIENT_SAMPLE; pri {ADVICE_MAX_N:,} "
                    f"udalostiach test rozlíši efekt asi {need:.2f} ATR").replace(",", " "))
    return out
