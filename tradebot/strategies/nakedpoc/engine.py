"""Engine Naked POC & MSS Pro v2.1 SK — port Pine skriptu používateľa (11. 12. 2026), poradie krokov ako v Pine.

  1. **štruktúra** — pivoty `lenA` (interné) a `lenB` (externé), potvrdené až `len` barov vpravo; prerazenie
     posledného pivotu zavretím = iBOS / iMSS (A) a eBOS / eMSS (B); C (v2.0) = silná sviečka v smere setupu
     (telo ≥ `disp` × ATR predošlého baru), bez prerazenia.
  2. **naked POC** — na každej zmene vyššieho TF (`htf`, deň CME od 18:00 New York) vznikne zóna z riadku
     s najväčším objemom uzavretého baru vyššieho TF (riadok `ticks × tick`). Zóna je zrelá po `minDays`
     obchodných dňoch; prvý dotyk ju zmaže (aj nezrelú).
  3. **setup** — dotyk zrelej zóny zhora = long, zdola = short (najnovšia zóna vyhráva), keď je stratégia
     bez pozície a bez setupu. Od dotyku sa sleduje extrém reakcie.
  4. **vstup** — na neskoršom bare model v smere setupu (stačí jeden; priorita C > B > A), na zavretí;
     stop za extrém reakcie (alebo swing / stred / hrana POC) + `buffer` tickov, cieľ `rr` × riziko.

Footprint: Pine číta `request.footprint(ticks)` z tickov; port skladá profil z barov grafu (objem baru
rovnomerne do riadkov medzi low a high). Pri riadku 800 tickov (200 bodov MNQ) to vyjde takmer vždy rovnako.
Vstup ide trhovým príkazom (Pine `process_orders_on_close` ho vyplní na zavretí baru signálu, emulátor na
otvorení nasledujúceho).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from tradebot.core.drawing import DrawBox, DrawCommand, DrawLabel, DrawLine, LabelStyle, LineStyle
from tradebot.core.engine import EngineOutput
from tradebot.core.history import BarHistory
from tradebot.core.orders import MarketContext, OrderAction, OrderIntent
from tradebot.core.risk import TradePlan
from tradebot.core.types import Bar, Direction, InstrumentSpec, OrderType
from tradebot.core.warmup import Warmup

from ..divergence.ta import Pivots
from .config import AgeUnit, NakedPocConfig, PocTF, SizingMode, SlMode
from .drawing import NP_ENTRY, NP_MSS, NP_POC

__all__ = ["NakedPocEngine"]

_BULL = "#20BFA9"
_BEAR = "#EF5350"
_POC = "#E000E9"
_NY = ZoneInfo("America/New_York")
_SK = ZoneInfo("Europe/Bratislava")
_BOX_BARS = 30


@dataclass
class _Zone:
    top: float
    bottom: float
    born_day: int
    origin_ms: int
    born_ms: int = 0          # v2.1: koniec uzavretého baru vyššieho TF (Pine `time_close[1]`)
    born_bar: int = 0         # v2.1: poradie baru vyššieho TF (Pine `pocBarNumber`)
    bars: list | None = None  # (low, high, objem) barov profilu, z ktorého je zóna (pre `roll`); POC z tickov ich nemá


class NakedPocEngine:
    """Bar-by-bar engine. Volaj ``on_bar`` presne raz na každý uzavretý bar grafu."""

    def __init__(self, cfg: NakedPocConfig, inst: InstrumentSpec, chart_tf_minutes: int) -> None:
        if cfg.sizingMode is SizingMode.PCT:
            raise ValueError("sizingMode 'Percentage Risk' port nepozná (engine nevidí equity účtu)")
        self.cfg = cfg
        self.inst = inst
        self.tf = max(1, int(chart_tf_minutes))
        self.step_ms = self.tf * 60_000
        self.row = float(inst.tick_size) * int(cfg.row_ticks)
        self.htf_min = cfg.htf_minutes
        self.entry_ok = self.tf <= self.htf_min and self.tf in (1, 2, 3, 5, 15, 60)
        self.warmup = Warmup(self.tf).add(f"pivot {cfg.lenB} + ATR {cfg.atrLen}",
                                          2 * int(cfg.lenB) + int(cfg.atrLen) + 8)
        self.required_history = self.warmup.chart_bars
        self.history = BarHistory(maxlen=8, atr_len=int(cfg.atrLen))
        self.piv_a = Pivots(int(cfg.lenA))
        self.piv_b = Pivots(int(cfg.lenB))
        # štruktúra
        self.ah = self.al = self.bh = self.bl = None
        self.ahi = self.ali = self.bhi = self.bli = 0
        self.ah_t = self.al_t = self.bh_t = self.bl_t = 0
        self.ah_broken = self.al_broken = self.bh_broken = self.bl_broken = False
        self.trend = 0
        self.ext_trend = 0
        self.prev_atr = 0.0
        # profil vyššieho TF
        self.htf_key: tuple | None = None
        self.poc_bar_number = 0
        self.profile: dict[int, float] = {}
        self._prof_bars: list[tuple[float, float, float]] = []   #: bary profilu (low, high, objem), pre `roll`
        self.day_key = None
        self.day_number = 0
        self.zones: list[_Zone] = []
        self._tick_months: set[str] = set()
        self._tick_pocs: dict[tuple, tuple[float, float]] = {}
        # setup
        self.side = 0
        self.touched = 0
        self.poc_mid = self.poc_top = self.poc_bottom = 0.0
        self._setup_zone: _Zone | None = None   #: zóna, z ktorej je setup (pre `roll`)
        self.react_hi = self.react_lo = 0.0
        self.today_trades = 0

    # ------------------------------------------------------------------ #

    def _keys(self, t_ms: int) -> tuple:
        """(obchodný deň CME, perióda vyššieho TF) baru otvoreného v `t_ms`; deň začína 18:00 New York."""
        ny = datetime.fromtimestamp(t_ms / 1000, _NY)
        day = (ny + timedelta(hours=6)).date()
        mins = (ny.hour * 60 + ny.minute - 18 * 60) % 1440
        return day, (day, mins // self.htf_min if self.htf_min < 1440 else 0)

    def _bucket_end_ms(self, key: tuple) -> int:
        """Koniec periódy vyššieho TF `key` = (obchodný deň, poradie od 18:00 New York)."""
        day, n = key
        start = datetime(day.year, day.month, day.day, 18, 0, tzinfo=_NY) - timedelta(days=1)
        return int((start + timedelta(minutes=(n + 1) * min(self.htf_min, 1440))).timestamp() * 1000)

    def _mature(self, z: "_Zone", now_ms: int) -> bool:
        """Pine v2.1 `mature` podľa `effectiveAgeUnit` (čas = otvorenie baru grafu)."""
        cfg = self.cfg
        unit = cfg.age_unit
        if unit is AgeUnit.DAYS:
            return cfg.minDays == 0 or self.day_number - z.born_day >= cfg.minDays
        if unit is AgeUnit.HOURS:
            return cfg.minHours == 0 or now_ms - z.born_ms >= cfg.minHours * 3_600_000
        if unit is AgeUnit.MINUTES:
            return cfg.minMinutes == 0 or now_ms - z.born_ms >= cfg.minMinutes * 60_000
        return self.poc_bar_number - z.born_bar >= cfg.minPOCBars

    def _add_volume(self, bar: Bar) -> None:
        if bar.volume <= 0 or self.row <= 0:
            return
        self._add_row(self.profile, bar.low, bar.high, bar.volume)
        self._prof_bars.append((bar.low, bar.high, bar.volume))

    def _add_row(self, profile: dict[int, float], low: float, high: float, volume: float) -> None:
        a, b = int(math.floor(low / self.row)), int(math.floor(high / self.row))
        share = volume / (b - a + 1)
        for k in range(a, b + 1):
            profile[k] = profile.get(k, 0.0) + share

    def _profile_of(self, bars: list[tuple[float, float, float]]) -> dict[int, float]:
        profile: dict[int, float] = {}
        for lo, hi, v in bars:
            self._add_row(profile, lo, hi, v)
        return profile

    def _roll_zone(self, z: _Zone, jump: float) -> None:
        """Zóna z profilu barov sa z prenásobených barov postaví znova (riadky sú v tickoch), zóna z tickov × skok."""
        if z.bars:
            z.bars = [(lo * jump, hi * jump, v) for lo, hi, v in z.bars]
            z.top, z.bottom = self._poc_of(self._profile_of(z.bars))
        else:
            z.top, z.bottom = z.top * jump, z.bottom * jump

    def roll(self, jump: float) -> None:
        """Prvý bar nového kontraktu (`MarketContext.roll_jump`, U5.2): história barov, okná pivotov, swingy štruktúry,
        ATR predošlého baru, profil vyššieho TF, zóny POC a setup (zóna, reakcia) × skok, stav ako na rade
        `back_adjust`.

        - Profil a zóny z barov sa z prenásobených barov rozložia do riadkov znova.
        - Trend, príznaky prerazenia, indexy a časy sa nenásobia.
        """
        self.history.roll(jump)
        self.piv_a.roll(jump)
        self.piv_b.roll(jump)
        for name in ("ah", "al", "bh", "bl"):
            v = getattr(self, name)
            if v is not None:
                setattr(self, name, v * jump)
        self.prev_atr *= jump
        self._prof_bars = [(lo * jump, hi * jump, v) for lo, hi, v in self._prof_bars]
        self.profile = self._profile_of(self._prof_bars)
        for z in self.zones:
            self._roll_zone(z, jump)
        z = self._setup_zone
        if z is not None:
            self._roll_zone(z, jump)
            self.poc_mid, self.poc_top, self.poc_bottom = (z.top + z.bottom) / 2.0, z.top, z.bottom
        self.react_hi *= jump
        self.react_lo *= jump

    def _tick_poc(self, key: tuple) -> tuple[float, float] | None:
        """POC periódy vyššieho TF zo skutočných tickov (footprint ako v Pine); mesiace sa načítajú raz."""
        import pandas as pd

        from tradebot.core.ticks import read_ticks

        month = key[0].strftime("%Y-%m")
        if month not in self._tick_months:
            self._tick_months.add(month)
            m0 = pd.Timestamp(f"{month}-01", tz="UTC")
            df = read_ticks("databento", "NQ_USD", m0 - pd.Timedelta(hours=8), m0 + pd.offsets.MonthBegin(1) + pd.Timedelta(days=2),
                            columns=["price", "size"])
            if len(df):
                ny = df["date"].dt.tz_convert(_NY)
                day = (ny + pd.Timedelta(hours=6)).dt.date
                mins = ((ny.dt.hour * 60 + ny.dt.minute - 18 * 60) % 1440) // self.htf_min if self.htf_min < 1440 else 0
                rows = (df["price"] // self.row).astype("int64")
                g = pd.DataFrame({"day": day, "b": mins, "row": rows, "v": df["size"].astype("float64")})
                vol = g.groupby(["day", "b", "row"], sort=True)["v"].sum().reset_index()
                best = vol.loc[vol.groupby(["day", "b"])["v"].idxmax()]
                for d, b, r in zip(best["day"], best["b"], best["row"]):
                    self._tick_pocs[(d, int(b))] = ((int(r) + 1) * self.row, int(r) * self.row)
        return self._tick_pocs.get((key[0], int(key[1])))

    def _poc(self) -> tuple[float, float] | None:
        if self.cfg.pocFromTicks and self.htf_key is not None:
            return self._tick_poc(self.htf_key)
        return self._poc_of(self.profile)

    def _poc_of(self, profile: dict[int, float]) -> tuple[float, float] | None:
        if not profile:
            return None
        top = max(profile.values())
        k = min(k for k, v in profile.items() if v == top)
        return (k + 1) * self.row, k * self.row

    def _in_session(self, t_ms: int) -> bool:
        a, b = int(self.cfg.sessStartHHMM), int(self.cfg.sessEndHHMM)
        if a == b:
            return True
        sk = datetime.fromtimestamp(t_ms / 1000, _SK)
        hm = sk.hour * 100 + sk.minute
        return a <= hm < b if a < b else (hm >= a or hm < b)

    # ------------------------------------------------------------------ #

    def on_bar(self, bar: Bar, htf=None, ctx: MarketContext | None = None) -> EngineOutput:
        ctx = ctx or MarketContext(in_trade_window=True)
        cfg = self.cfg
        out = EngineOutput()
        if ctx.roll_jump != 1.0:
            self.roll(ctx.roll_jump)
        prev = self.history.current if self.history else None
        self.history.append(bar)
        idx = self.history.bar_index
        flat = ctx.position_size == 0.0

        # 1. štruktúra — pivoty sa hlásia s indexom pôvodného baru
        ph, pl = self.piv_a.push(bar.high, bar.low, bar.time)
        eh, el = self.piv_b.push(bar.high, bar.low, bar.time)
        if ph:
            self.ahi, self.ah, self.ah_t = ph
            self.ah_broken = False
        if pl:
            self.ali, self.al, self.al_t = pl
            self.al_broken = False
        if eh:
            self.bhi, self.bh, self.bh_t = eh
            self.bh_broken = False
        if el:
            self.bli, self.bl, self.bl_t = el
            self.bl_broken = False
        pc = prev.close if prev is not None else None
        up_a = self.ah is not None and not self.ah_broken and pc is not None and bar.close > self.ah >= pc
        dn_a = self.al is not None and not self.al_broken and pc is not None and bar.close < self.al <= pc
        up_b = self.bh is not None and not self.bh_broken and pc is not None and bar.close > self.bh >= pc
        dn_b = self.bl is not None and not self.bl_broken and pc is not None and bar.close < self.bl <= pc
        shift_up_a, shift_dn_a = up_a and self.trend != 1, dn_a and self.trend != -1
        shift_up_b, shift_dn_b = up_b and self.ext_trend != 1, dn_b and self.ext_trend != -1
        if up_a:
            self.ah_broken, self.trend = True, 1
        if dn_a:
            self.al_broken, self.trend = True, -1
        if up_b:
            self.bh_broken, self.ext_trend = True, 1
        if dn_b:
            self.bl_broken, self.ext_trend = True, -1
        atr_prev = self.prev_atr
        self.prev_atr = self.history.atr
        impulse = atr_prev > 0 and abs(bar.close - bar.open) >= atr_prev * cfg.disp

        # 2. deň a zóny POC (Pine: footprint uzavretého baru vyššieho TF, lookahead_on)
        day, hkey = self._keys(bar.time)
        day_change = self.day_key is not None and day != self.day_key
        if day_change:
            self.day_number += 1
            self.today_trades = 0
        self.day_key = day
        if self.htf_key is not None and hkey != self.htf_key:
            self.poc_bar_number += 1
            poc = self._poc()
            if poc is not None and cfg.pocFromTicks and ctx.roll_jump != 1.0:
                # perióda skončila rollom: tickový POC je zo starého kontraktu, × skok ako zóny, ktoré už sú
                poc = (poc[0] * ctx.roll_jump, poc[1] * ctx.roll_jump)
            if poc is not None:
                born = self.day_number + (1 if cfg.htf is not PocTF.D and not day_change else 0)
                self.zones.append(_Zone(poc[0], poc[1], born, bar.time, self._bucket_end_ms(self.htf_key),
                                        self.poc_bar_number, None if cfg.pocFromTicks else self._prof_bars))
                if len(self.zones) > int(cfg.zoneLimit):
                    self.zones.pop(0)
            self.profile = {}
            self._prof_bars = []
        self.htf_key = hkey
        self._add_volume(bar)

        # 3. expirácia setupu
        if self.side != 0 and cfg.expiry > 0 and idx - self.touched > cfg.expiry:
            self.side = 0

        # 4. dotyky zón (najnovšia vyhráva), každý dotyk zónu zmaže
        candidate = 0
        cand: _Zone | None = None
        for i in range(len(self.zones) - 1, -1, -1):
            z = self.zones[i]
            mature = self._mature(z, bar.time)
            overlap = bar.high >= z.bottom and bar.low <= z.top
            gap = pc is not None and ((pc < z.bottom and bar.low > z.top) or (pc > z.top and bar.high < z.bottom))
            if not (overlap or gap):
                continue
            direction = 0
            if pc is not None:
                direction = -1 if (pc < z.bottom and bar.open <= z.top) else 1 if (pc > z.top and bar.open >= z.bottom) else 0
            allowed = cfg.allowLong if direction == 1 else cfg.allowShort
            if mature and overlap and direction != 0 and allowed and cand is None:
                candidate, cand = direction, z
            if mature:
                out.drawings.append(DrawBox(NP_POC, z.origin_ms, z.top, bar.time, z.bottom, _POC, _POC + "30",
                                            obj_id=f"np_poc.{z.origin_ms}"))
            del self.zones[i]

        if self.entry_ok and candidate != 0 and self.side == 0 and flat and cand is not None:
            self.side, self.touched, self._setup_zone = candidate, idx, cand
            self.poc_mid, self.poc_top, self.poc_bottom = (cand.top + cand.bottom) / 2.0, cand.top, cand.bottom
            self.react_hi, self.react_lo = bar.high, bar.low

        # 5. vstup po prerazení štruktúry
        if self.side != 0:
            side = self.side
            self.react_hi, self.react_lo = max(self.react_hi, bar.high), min(self.react_lo, bar.low)
            a = (up_a if cfg.localBreak else shift_up_a) if side == 1 else (dn_a if cfg.localBreak else shift_dn_a)
            b = (up_b if cfg.localBreak else shift_up_b) if side == 1 else (dn_b if cfg.localBreak else shift_dn_b)
            c = impulse and (bar.close > bar.open if side == 1 else bar.close < bar.open)
            model = "C" if cfg.useC and c else "B" if cfg.useB and b else "A" if cfg.useA and a else ""
            if self.entry_ok and idx > self.touched and flat and model:
                out.orders += self._entry(bar, idx, side, model, out)

        return out

    def _entry(self, bar: Bar, idx: int, side: int, model: str, out: EngineOutput) -> list[OrderIntent]:
        cfg, inst = self.cfg, self.inst
        tick = float(inst.tick_size)
        if cfg.slMode is SlMode.SWING:
            base = (self.al if side == 1 and self.al is not None and self.ali >= self.touched else
                    self.ah if side == -1 and self.ah is not None and self.ahi >= self.touched else
                    self.react_lo if side == 1 else self.react_hi)
        else:
            base = self.react_lo if side == 1 else self.react_hi
        edge = self.poc_bottom if side == 1 else self.poc_top
        if cfg.slMode is SlMode.POC_MID:
            stop = inst.round_price(self.poc_mid)
        elif cfg.slMode is SlMode.POC_EDGE:
            stop = inst.round_price(edge - side * cfg.buffer * tick)
        else:
            stop = inst.round_price(base - side * cfg.buffer * tick)
        r = (bar.close - stop) * side
        if not self._in_session(bar.time):
            return []
        if cfg.dailyMax > 0 and self.today_trades >= cfg.dailyMax:
            return []
        if not (r >= tick and (cfg.minSL == 0 or r >= cfg.minSL) and (cfg.maxSL == 0 or r <= cfg.maxSL)):
            return []
        unit = r * float(inst.point_value)
        if cfg.sizingMode is SizingMode.FIXED:
            qty = float(cfg.qty)
        else:
            qty = float(min(cfg.maxContracts, math.floor(cfg.riskDollar / unit))) if unit > 0 else 0.0
        if qty < 1:
            return []
        target = inst.round_price(bar.close + side * cfg.rr * r)
        long = side == 1
        plan = TradePlan(direction=Direction.LONG if long else Direction.SHORT, entry=bar.close,
                         stop_loss=stop, take_profit=target, qty=qty, sl_distance=r)
        self.today_trades += 1
        self.side = 0
        color = _BULL if long else _BEAR
        out.drawings.append(DrawLabel(NP_ENTRY, bar.time, bar.low if long else bar.high,
                                      f"{'LONG' if long else 'SHORT'} {model}", "#ffffff",
                                      style=LabelStyle.UP if long else LabelStyle.DOWN, above=not long,
                                      bg_color=color, obj_id=f"np_entry.{bar.time}"))
        if model == "B":
            lvl, t0 = (self.bh, self.bh_t) if long else (self.bl, self.bl_t)
        else:
            lvl, t0 = (self.ah, self.ah_t) if long else (self.al, self.al_t)
        if lvl is not None:
            out.drawings.append(DrawLine(NP_MSS, t0, lvl, bar.time, lvl, color, style=LineStyle.DASHED,
                                         obj_id=f"np_mss.{bar.time}", text=f"MSS {model}"))
        out.drawings += self._boxes(bar, plan)
        return [OrderIntent(OrderAction.ENTRY, f"np:{idx}", idx, direction=plan.direction, plan=plan,
                            order_type=OrderType.MARKET, reason=f"MSS {model}")]

    def _boxes(self, bar: Bar, plan: TradePlan) -> list[DrawCommand]:
        from tradebot.core.drawing import DrawKind
        right = bar.time + _BOX_BARS * self.step_ms
        return [DrawBox(kind=kind, x1_ms=bar.time, y1=max(plan.entry, price), x2_ms=right,
                        y2=min(plan.entry, price), border_color=color, fill_color=color + "40",
                        border_width=0, obj_id=f"np{bar.time}.{kind.value}")
                for kind, price, color in ((DrawKind.TP_BOX, plan.take_profit, _BULL),
                                           (DrawKind.SL_BOX, plan.stop_loss, _BEAR))]

    def final_drawings(self, bar: Bar) -> list[DrawCommand]:
        return []
