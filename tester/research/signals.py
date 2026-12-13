"""Import vstupných signálov existujúcej stratégie (§6.2 bod 8, §15 „Existujúce stratégie“).

- Zdroj je beh v histórii (`tester/runs/<id>/trades.json`); výskum ho skúma bez pôvodného SL, TP a trailingu.
- Signálny bar je prvý bar výskumu, ktorý sa zatvoril v čase vstupu obchodu alebo po ňom (audit A1.2).
- Vstup výskumu tak nikdy nie je pred okamihom, keď stratégia signál poznala, ani pri jemnejšom TF behu.
- Predvolene sa berú len vstupy market príkazom: pri limite a stope by čas plnenia prezradil budúcu cenu.
- Beh bez `order_type` sa bez `include_non_market` odmietne, lebo typ príkazu nie je známy.
- Obdobie behu musí ležať celé v L trhu; pozícia z trezoru B by inak ovplyvnila vstupy v L (audit A1.13).
- Trh behu musí byť trh experimentu (`tester.register.market_of`).
- Beh nesie stav pozície stratégie: kým je obchod otvorený, ďalší vstup nevznikne; to je obmedzenie importu.
- Stratégia so skutočným footprintom sa z OHLCV plnohodnotne zopakovať nedá; import berie len jej časy vstupov.
- Udalosti mimo obdobia experimentu (mimo L) do výskumu nejdú, lebo Frame obsahuje len bary z L.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from tradebot.core.paths import RUNS_DIR

from .. import register as rg

__all__ = ["load_run", "signal_mask", "SignalError"]


class SignalError(ValueError):
    """Beh sa nedá použiť ako zdroj signálov."""


@lru_cache(maxsize=32)
def load_run(run_id: str, runs_dir: str | None = None) -> tuple[dict[str, Any], tuple[dict[str, Any], ...]]:
    d = Path(runs_dir or RUNS_DIR) / run_id
    try:
        run = json.loads((d / "run.json").read_text(encoding="utf-8"))
        trades = json.loads((d / "trades.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise SignalError(f"beh {run_id}: {e}") from None
    return run.get("settings") or {}, tuple(trades)


def signal_mask(fr: Any, run_id: str, *, side: str = "any", include_non_market: bool = False,
                runs_dir: str | None = None) -> np.ndarray:
    """1.0 na signálnych baroch vstupov behu, inak 0.0."""
    settings, trades = load_run(run_id, runs_dir)
    run_market = rg.market_of(settings.get("pair"))
    if getattr(fr, "market", None) and run_market != fr.market:
        raise SignalError(f"beh {run_id} je na {settings.get('pair')} ({run_market}), experiment na {fr.market}")
    tr = settings.get("timerange")
    if run_market and (not tr or rg.zones(str(tr), run_market) != ["L"]):
        raise SignalError(f"beh {run_id}: obdobie {tr or 'neuvedené'} nie je celé v L trhu {run_market}")
    out = np.zeros(len(fr))
    if not trades:
        return out
    t = pd.DataFrame(list(trades))
    if not include_non_market:
        if "order_type" not in t.columns:
            raise SignalError(f"beh {run_id} nemá `order_type`; vstupy len s include_non_market: true")
        t = t[t["order_type"].astype(str) == "market"]
    if side == "long":
        t = t[~t["is_short"].astype(bool)]
    elif side == "short":
        t = t[t["is_short"].astype(bool)]
    if t.empty:
        return out
    opened = pd.to_datetime(t["open_date"], utc=True).to_numpy(dtype="datetime64[ns]")
    ct = fr.close_time.to_numpy(dtype="datetime64[ns]")
    k = np.searchsorted(ct, opened, side="left")
    ok = k < len(ct)
    gap = np.timedelta64(int(fr.tf_minutes), "m")
    ok[ok] &= (ct[k[ok]] - opened[ok]) < gap          # bar obsahuje čas vstupu, inak mimo obdobia Frame
    out[k[ok]] = 1.0
    return out
