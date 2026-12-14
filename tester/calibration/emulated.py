"""T2 (doplnok 4): ten istý syntetický svet cez **plný emulátor** MultiCharts (`emulator.emulate`, fill v2 MNQ).

Rýchly model (`SyntheticRunner`) berie obchody sveta ako hotové riadky: R a náklad v R. Tu sa z tých istých udalostí
postavia 1m sviečky a stratégia, ktorá pri udalosti pošle trhový vstup so SL a TP. Broker emulátora potom robí všetko
sám: plnenie na open ďalšieho baru so sklzom v2, SL/TP z 1m sviečok (TP až po prejdení o `pass`), poplatky v2,
**jedna pozícia naraz** (udalosť počas otvoreného obchodu sa nevyplní) a čas vstupu/výstupu podľa minút.

Stratégia je skript nad `MCRunner.on_bar` (ako v testoch emulátora), engine nosiča (`aosapt`) sa nevolá. Sviečky
sú len okolo vstupu a výstupu udalosti (medzi nimi cena stojí, takže SL ani TP nepadne); medzery emulátor preskočí.
Platí len pre rodinu `binary` (výsledok je presne SL alebo TP); GARCH a režimy sa cez emulátor nemerajú.

Rozdiely voči rýchlemu modelu, ktoré T2 **má** ukázať: prekryv udalostí v čase (jedna pozícia), skutočné náklady
a sklz v2 namiesto pevného `cost_r`, zaokrúhlenie na tick, čas vstupu o bar neskôr. „Vstup o sviečku neskôr“ v
kroku 9 ide v emulátore produkčnou cestou `entry_delay=1`; cena v medzere stojí, takže výhodu nezmenší (rozdiel
modelu, nie smernice — v správe zvlášť).
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Sequence

import numpy as np

from .runner import CARRIER, window_ts
from .world import PKEYS, RISK, World

__all__ = ["EmulatedRunner", "SL_POINTS", "one_position_mask"]

#: vzdialenosť SL v bodoch MNQ; pri 2 $/bod a 10 kontraktoch je 1 R = 1 000 $ (rovnako ako `world.RISK`)
SL_POINTS = 50.0
QTY = RISK / (SL_POINTS * 2.0)
PRICE0 = 20_000.0
TF = 15          # graf 15m, detail 1m
MS = 60_000


@contextmanager
def _scripted(schedule: dict[int, Any]):
    """`MCRunner.on_bar` vráti pre bar s časom v `schedule` jeho výstup, inak prázdny (len v tomto procese)."""
    from tradebot.adapters.multicharts import runner as runner_mod
    from tradebot.adapters.multicharts.runner import BarOutput

    orig = runner_mod.MCRunner.on_bar

    def on_bar(self, bar, *, position_size=0.0, closed_trades=None, closed_trade_pnls=None, filled_order_id=None):
        self.last_ts = bar.time
        return schedule.get(bar.time) or BarOutput()

    runner_mod.MCRunner.on_bar = on_bar
    try:
        yield
    finally:
        runner_mod.MCRunner.on_bar = orig


def _live(order_id: str, entry: float, rr: float):
    from tradebot.adapters.multicharts.runner import LiveOrder
    from tradebot.core.risk import TradePlan
    from tradebot.core.types import Direction

    p = TradePlan(direction=Direction.LONG, entry=entry, stop_loss=entry - SL_POINTS,
                  take_profit=entry + rr * SL_POINTS, qty=QTY, sl_distance=SL_POINTS)
    return LiveOrder(order_id=order_id, source_id=1, direction=Direction.LONG, plan=p, market=True, stop=False)


def one_position_mask(t_open: np.ndarray, t_close: np.ndarray) -> np.ndarray:
    """Ktoré udalosti emulátor vyplní pri **jednej pozícii naraz** (poradie vstupu podľa času): signál na bare
    `TF` minút, vstup na open ďalšieho baru, výstup v minúte zatvorenia; udalosť, ktorej vstup padne pred koniec
    otvorenej pozície (+1 min), sa nevyplní. Jediná definícia pre emulátor (T2) aj rýchly model `one_position`."""
    step = TF * MS
    order = np.argsort(t_open, kind="stable")
    keep = np.zeros(len(t_open), dtype=bool)
    busy_until = -1
    for e in order:
        sig_bar = int(t_open[e] * 1000) // step * step
        entry_bar = sig_bar + step
        if entry_bar <= busy_until:
            continue
        keep[e] = True
        busy_until = max(entry_bar + MS, int(t_close[e] * 1000) // MS * MS) + MS
    return keep


class EmulatedRunner:
    """Rozhranie ako `SyntheticRunner`; obchody konfigurácie sa raz za konfiguráciu spočítajú emulátorom na celom
    L ∪ B a okná sa z nich vyberú podľa času vstupu (to isté, čo robí produkcia pri behu po oknách)."""

    fill_mode = "v2"
    fee = 0.0
    inst = None

    def __init__(self, world: World, *, workers: int = 8, cost_mult: float = 1.0, delay: bool = False,
                 one_position: bool = True) -> None:
        from tradebot.strategies import get_spec

        if world.scenario.family != "binary":
            raise ValueError("T2 emulátor len pre rodinu binary")
        self.world = world
        self.spec = get_spec(CARRIER)
        self.workers = workers
        self.cost_mult = cost_mult
        self.delay = delay
        self.calls = 0
        self._by_cfg: dict[tuple, list[dict[str, Any]]] = {}
        self.stats = {"events": 0, "filled": 0}

    def params_of(self, config: str) -> dict[str, float]:
        from .runner import params_of_config

        return params_of_config(json.loads(config))

    def _emulate(self, params: dict[str, Any]) -> list[dict[str, Any]]:
        key = tuple(sorted((k, float(v)) for k, v in params.items() if k in PKEYS))
        if key in self._by_cfg:
            return self._by_cfg[key]
        import pandas as pd

        from tradebot.adapters.multicharts.emulator import emulate, rows_from_trades
        from tradebot.adapters.multicharts.runner import BarOutput
        from tradebot.core.fill import model_for
        from tradebot.core.types import INSTRUMENTS
        from tradebot.strategies import get_spec

        w, s = self.world, self.world.scenario
        # výsledok udalosti zo sveta; pri „vstupe o sviečku neskôr“ s tou istou stratou výhody (`delay_keep`) ako
        # rýchly model (zjednotenie T2, 14. 12. 2026); cena v medzere stojí, emulátor vstúpi o bar neskôr
        idx, r = w.r_gross(params, delay=self.delay)
        order = np.argsort(w.t_open[idx], kind="stable")
        idx, r = idx[order], r[order]
        step = TF * MS
        minutes: dict[int, tuple[float, float, float, float]] = {}
        schedule: dict[int, Any] = {}
        atr_of: dict[int, float] = {}
        busy_until = -1
        for j, e in enumerate(idx):
            e = int(e)
            sig_bar = int(w.t_open[e] * 1000) // step * step          # bar signálu; vstup na open ďalšieho baru
            entry_bar = sig_bar + step
            if entry_bar <= busy_until:                              # pozícia ešte otvorená (`one_position_mask`)
                continue
            exit_ms = max(entry_bar + MS, int(w.t_close[e] * 1000) // MS * MS)
            p = PRICE0
            for m in range(sig_bar, entry_bar + 2 * MS, MS):          # bar signálu a začiatok baru vstupu
                # neprepísať sviečku výstupu predošlého obchodu, ktorá padne do baru signálu (inak by obchod
                # nevystúpil a ďalšie udalosti by vypadli — chyba nosiča T2, nie emulátora; oprava 14. 12. 2026)
                minutes.setdefault(m, (p, p, p, p))
            if r[j] > 0:
                hi = p + float(s.rr) * SL_POINTS + 5.0
                minutes[exit_ms] = (p, hi, p, hi)
            else:
                lo = p - SL_POINTS - 5.0
                minutes[exit_ms] = (p, p, lo, lo)
            minutes[exit_ms + MS] = (minutes[exit_ms][3],) * 4
            schedule[sig_bar] = BarOutput(entries=[_live(f"E{e}", p, float(s.rr))])
            atr_of[entry_bar] = float(w.atr[e])
            busy_until = exit_ms + MS
        self.stats["events"] += len(idx)
        if not minutes:
            self._by_cfg[key] = []
            return []
        ms = sorted(minutes)
        frame = pd.DataFrame({
            "date": pd.to_datetime(ms, unit="ms", utc=True),
            "open": [minutes[m][0] for m in ms], "high": [minutes[m][1] for m in ms],
            "low": [minutes[m][2] for m in ms], "close": [minutes[m][3] for m in ms], "volume": [1.0] * len(ms),
        })
        inst = INSTRUMENTS["mnq_databento"]
        spec = get_spec(CARRIER)
        with _scripted(schedule):
            res, _ = emulate(spec.config_cls(), inst, frame, TF, spec=spec, fill=model_for("mnq_databento"),
                             blocked=[], entry_delay=1 if self.delay else 0)
        rows = rows_from_trades(res.trades, inst, 0.0)
        for row, t in zip(rows, [t for t in res.trades if t.exit is not None and t.close_ms is not None]):
            row["atr"] = atr_of.get(t.open_ms // step * step, 1.0)
            if self.cost_mult != 1.0:          # 2× náklad: poplatky a sklz v2 ešte raz (ako `robust` fee × 2)
                extra = (self.cost_mult - 1.0) * float(row["fees_abs"])
                row["profit_abs"] = round(row["profit_abs"] - extra, 4)
                row["fees_abs"] = round(row["fees_abs"] + extra, 4)
        self.stats["filled"] += len(rows)
        self._by_cfg[key] = rows
        if len(self._by_cfg) > 5000:
            self._by_cfg.clear()
        return rows

    def rows(self, params: dict[str, Any], window: str) -> list[dict[str, Any]]:
        a, b = window_ts(window)
        out = []
        for row in self._emulate(params):
            t = datetime.fromisoformat(row["open_date"]).replace(tzinfo=timezone.utc).timestamp() \
                if datetime.fromisoformat(row["open_date"]).tzinfo is None else \
                datetime.fromisoformat(row["open_date"]).timestamp()
            if a <= t < b:
                out.append(row)
        return out

    def run_many(self, items: Sequence[tuple[str, str]]) -> list[dict[str, Any]]:
        self.calls += len(items)
        return [{"rows": self.rows(self.params_of(c), w)} for c, w in items]
