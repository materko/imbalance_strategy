"""Prevedie `IBSEngine` cez MultiCharts `CalcBar()` — bez závislosti na PowerLanguage.

Celá logika adaptéra je tu, aby sa dala testovať na obyčajnom Pythone. Trieda
`IBS_Signal` (v `signal.py`) už len prekladá volania na PowerLanguage .NET API
a nesmie obsahovať žiadne rozhodovanie.

### Prečo sa ordre posielajú znova každý bar
Toto je najväčší rozdiel oproti Pine aj Freqtrade. V Pine `strategy.entry` položí
order, ktorý **leží**, kým ho niekto nezruší. V MultiCharts platí order len na
nasledujúci bar — ak sa nepošle znova, ticho zmizne.

Runner preto drží množinu „živých" orderov a na každom bare vráti kompletný zoznam
toho, čo sa má poslať. `OrderIntent(CANCEL)` znamená jednoducho vypadnutie
z tej množiny, nie osobitné volanie.

### HTF okno
Zámerne sa nepoužíva `Data2` séria priamo, ale ten istý `htf_window_opens()` ako
vo Freqtrade — inak by sa obe platformy rozišli práve v tom mieste, ktoré nás
na TradingView stálo najviac času (viď docs/audity/GOLDEN_binance_2026-08-24.md).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace

from ...core import Bar, DrawCommand, InstrumentSpec, MarketContext
from ...core.config import StrategyConfig
from ...core.orders import OrderAction, OrderIntent
from ...core.risk import TradePlan, TrailingPlan
from ...core.types import Direction
from ...strategies import StrategySpec, spec_for_config
from ...core.entry_confirm import wrap_entry_confirm
from ...core.entry_filter import wrap_entry_filter
from ...core.entry_order import wrap_entry_order
from ...core.entry_sizing import wrap_entry_sizing

__all__ = ["LiveOrder", "MCRunner", "BarOutput"]


@dataclass(frozen=True, slots=True)
class LiveOrder:
    """Order, ktorý má tento bar ležať na trhu."""

    order_id: str
    #: identita zdroja signálu (IBS: uid zóny)
    source_id: int
    direction: Direction
    plan: TradePlan
    #: True = poslať ako market (Pin Bar / Engulfing s `pbEngOrderType=Market`)
    market: bool = False
    #: True = stop vstup: plní sa až pri prerazení `plan.entry`, nie pri návrate k nej.
    #: `market` a `stop` sa navzájom vylučujú; keď je oboje False, je to limitka.
    stop: bool = False

    @property
    def is_long(self) -> bool:
        return self.direction is Direction.LONG

    @property
    def zone_uid(self) -> int:
        """IBS názov toho istého poľa."""
        return self.source_id


@dataclass
class BarOutput:
    """Čo má študia na tomto bare spraviť."""

    #: vstupné ordre, ktoré sa majú (znova) poslať
    entries: list[LiveOrder] = field(default_factory=list)
    #: výstupné ordre pre otvorenú pozíciu — (stop, limit) alebo None
    exit_plan: TradePlan | None = None
    #: SL na tento bar. Rovná sa `exit_plan.stop_loss`, kým sa neaktivuje trailing;
    #: potom je posunutý za cenou, takže sa musí posielať zvlášť.
    exit_stop: float | None = None
    drawings: list[DrawCommand] = field(default_factory=list)
    #: id orderov, ktoré tento bar prestali platiť — len na logovanie
    cancelled: list[str] = field(default_factory=list)
    #: Pine `closeAtSessionEnd` — zavri otvorenú pozíciu za trhovú cenu.
    close_session: bool = False


class MCRunner:
    """Jeden graf = jeden runner. Volaj `on_bar` presne raz za uzavretý bar.

    Stratégia sa berie z registry podľa triedy configu (`spec_for_config`).
    """

    def __init__(self, cfg: StrategyConfig, inst: InstrumentSpec, chart_tf_minutes: int,
                 spec: StrategySpec | None = None) -> None:
        self.spec = spec or spec_for_config(cfg)
        self.cfg = cfg
        self.inst = inst
        self.chart_tf_minutes = chart_tf_minutes
        self.step_ms = chart_tf_minutes * 60_000
        if self.spec.engine_factory is None:      # nie `assert` — ten pri `python -O` zmizne (audit N-CORE-9)
            raise ValueError(f"{self.spec.key}: chýba engine_factory")
        # market vstupy stratégie ako limitky, keď to config chce (`entryOrderType`); inak ten istý engine
        engine = wrap_entry_filter(self.spec.engine_factory(cfg, inst, chart_tf_minutes), cfg, chart_tf_minutes)
        self.engine = wrap_entry_sizing(wrap_entry_order(wrap_entry_confirm(engine, cfg), cfg), cfg)

        #: feeder informatívneho TF (Data2; IBS: okno detekčného TF zón) alebo None —
        #: jedna implementácia pre Freqtrade aj MultiCharts, tu drží len minimum histórie.
        self.htf = self.spec.htf_feeder(cfg, chart_tf_minutes) if self.spec.htf_feeder else None
        if self.htf is not None and hasattr(self.htf, "limit_history"):
            self.htf.limit_history()
        self.htf_ms = getattr(self.htf, "htf_ms", None)
        #: order_id -> LiveOrder; posiela sa znova, kým z množiny nevypadne
        self._live: dict[str, LiveOrder] = {}
        #: ordery zamietnuté brokerom (`reject`): ďalší ENTRY s tým istým id sa ignoruje, kým ho engine nezruší
        self.dead: set[str] = set()
        #: hlásenia pre log hostiteľa (emulátor ich vypíše a zmaže): trailing pozície, ktorý runner pri rolle nenásobí
        self.roll_notes: list[str] = []
        #: plán obchodu, ktorý sa práve drží (na SL/TP výstupy)
        self._open_plan: TradePlan | None = None
        self._open_id: str | None = None
        #: Najlepšia cena od otvorenia pozície — vstup do trailingu.
        #: None = prvý bar pozície. Zámerne nie NaN: MultiCharts x Python beží s
        #: odmaskovanými FPU výnimkami a porovnanie NaN by zhodilo celý CalcBar.
        self._open_extreme: float | None = None
        self.last_ts: int | None = None
        #: `TotalTrades` z MultiCharts na predchádzajúcom bare — z jeho nárastu pri
        #: nulovej pozícii sa pozná obchod otvorený aj zavretý vnútri jedného baru.
        self._closed_trades: int | None = None
        #: Pine `dailyWinsCount` / `lastDayKey`: výhry v aktuálnom dni UTC (číslo dňa od epochy)
        self._win_day: int | None = None
        self._wins_today = 0
        #: minulý bar poslal `close_session` pri otvorenej pozícii -> prvý uzavretý obchod,
        #: ktorý príde, je SESSION_END. Pine ho do výhier nepočíta: zóna ide na -1 v tom
        #: istom bare a vetva `dailyWinsCount += 1` (stav 5) ju už neuvidí.
        self._session_close_sent = False

    # ------------------------------------------------------------------ #
    # HTF
    # ------------------------------------------------------------------ #

    def feed_htf(self, bar: Bar) -> None:
        """Zaeviduje uzavretý bar informatívneho TF (MultiCharts `Data2`) — viď `HTFFeeder.feed`.

        Stratégia bez informatívneho TF ho ignoruje.
        """
        if self.htf is not None:
            self.htf.feed(bar)

    @property
    def htf_bars(self) -> dict[int, Bar]:
        return self.htf.bars if self.htf is not None else {}

    @property
    def htf_vol_sma(self) -> dict[int, float]:
        return self.htf.vol_sma if self.htf is not None else {}

    # ------------------------------------------------------------------ #
    # hlavný krok
    # ------------------------------------------------------------------ #

    def on_bar(self, bar: Bar, *, position_size: float = 0.0, closed_trades: int | None = None,
               closed_trade_pnls: Sequence[float] | None = None, filled_order_id: str | None = None,
               roll_jump: float = 1.0) -> BarOutput:
        """Spracuje jeden uzavretý bar grafu.

        `position_size` je `self.MarketPosition` zo študie: > 0 long, < 0 short.
        Engine z toho číta `oppositeOpen` a OCO. `closed_trades` je `TotalTrades`
        zo študie: keď narastie a pozícia je stále nula, order sa vyplnil AJ zavrel
        vnútri baru (market vstup a TP v tom istom bare) — bez toho by sa vyplnený
        order posielal ďalej a v Pine by takýto obchod bol jediný.

        `closed_trade_pnls` je realizovaný zisk (po poplatkoch) obchodov uzavretých od
        minulého volania, v poradí uzavretia — z nich sa počíta Pine `dailyWinLimitReached`
        (`maxDailyWins`). `None` = adaptér to nevie, limit sa neuplatní (pôvodné správanie).

        `filled_order_id` je order, ktorý pozíciu otvoril (alebo otvoril a hneď zavrel), keď to hostiteľ vie —
        emulátor áno, študia MultiCharts nie. Bez neho sa pri dvoch čakajúcich orderoch berie posledný a obchod
        by dostal SL/TP toho druhého (audit N-CORE-2).

        `roll_jump` ide do `MarketContext.roll_jump` bez zmeny (emulátor pri `--roll-adjust on`, inak 1.0; U5.2).
        Plán otvorenej pozície a extrém trailingu runner pri `roll_jump != 1.0` prenásobí skokom, ako engine svoj stav:
        SL a TP idú ďalej v mierke nového kontraktu (úloha 8 U5.2).
        """
        if self.last_ts is not None and bar.time <= self.last_ts:
            return BarOutput()  # MultiCharts vie zavolať CalcBar na tom istom bare
        self.last_ts = bar.time
        daily_limit = self._daily_win_limit(bar, closed_trade_pnls)

        round_trip_id: str | None = None
        if (
            closed_trades is not None and self._closed_trades is not None
            and closed_trades > self._closed_trades and position_size == 0.0
            and self._open_plan is None and self._live
        ):
            _plan, round_trip_id = self._adopt_open_plan(filled_order_id)
            if round_trip_id is not None:
                self._live.pop(round_trip_id, None)
        if closed_trades is not None:
            self._closed_trades = closed_trades
        if roll_jump != 1.0 and self._open_plan is not None:
            self._roll_open_plan(roll_jump)

        # Pozícia sa otvorila -> ktorý order to bol, sa určí ešte PRED enginom, aby
        # dostal FILLED v tom istom bare (Freqtrade runner simuluje fill tiež pred enginom).
        # Vyplnený order sa z množiny živých vyradí — v Pine vyplnená `strategy.entry`
        # už neexistuje; inak by sa po zavretí pozície poslal znova (market vstup).
        if position_size != 0.0 and self._open_plan is None:
            self._open_plan, self._open_id = self._adopt_open_plan(filled_order_id)
            self._open_extreme = None
            if self._open_id is not None:
                self._live.pop(self._open_id, None)

        # `open_order_ids` sú pre engine ordre, ktoré VYPLNILI a držia pozíciu (rovnako
        # ako `_open_ids` vo Freqtrade runneri) — nie čakajúce limitky. Obchodné okno si
        # engine nastaví sám (IBS z vlastných hodín seáns); stratégia bez seáns obchoduje vždy.
        open_ids = frozenset({self._open_id}) if position_size != 0.0 and self._open_id else frozenset()
        if round_trip_id is not None:
            open_ids = frozenset({round_trip_id})  # engine dostane FILLED; ďalší bar už "zavretý"
        ctx = MarketContext(
            in_trade_window=True,
            position_size=position_size,
            daily_win_limit_reached=daily_limit,
            open_order_ids=open_ids,
            roll_jump=roll_jump,
        )
        htf = self.htf.window_for(bar.time) if self.htf is not None else None
        out = self.engine.on_bar(bar, htf, ctx)

        result = BarOutput(drawings=list(out.drawings), close_session=out.close_session)
        for intent in out.orders:
            if intent.action is OrderAction.CANCEL:
                self.dead.discard(intent.order_id)
                if self._live.pop(intent.order_id, None) is not None:
                    result.cancelled.append(intent.order_id)
                # Engine na konci seansy posle CANCEL aj na order, ktory drzi poziciu
                # (spolu s CLOSE). Plan treba podrzat, kym MultiCharts poziciu naozaj
                # nezavrie — inak by sa v tom bare neposlal ani SL/TP, ani zatvorenie,
                # a pozicia by prezila vikend (NAS100 24.10.2025 -> 30.10.2025).
                if intent.order_id == self._open_id and position_size == 0.0:
                    self._open_plan = None
                    self._open_id = None
                    self._open_extreme = None
            elif intent.plan is not None and intent.order_id not in self.dead:
                self._live[intent.order_id] = self._to_live(intent)

        # Pozícia je otvorená -> ordre na vstup už nemajú čo robiť, ale SL/TP áno.
        if position_size != 0.0:
            result.exit_plan = self._open_plan
            result.exit_stop = self._trailed_stop(bar)
        else:
            self._open_plan = None
            self._open_id = None
            self._open_extreme = None
            result.entries = list(self._live.values())

        self._session_close_sent = out.close_session and position_size != 0.0
        return result

    def _daily_win_limit(self, bar: Bar, closed_trade_pnls: Sequence[float] | None) -> bool:
        """Pine `dailyWinLimitReached` pre tento bar; potom pripočíta výhry z tohto baru.

        Rovnaká definícia ako vo Freqtrade runneri a v Pine: deň = UTC deň času baru
        (`todayKey`), výhra = uzavretý obchod so ziskom > 0 (`strategy.closedtrades.profit`),
        započíta sa v bare, v ktorom sa uzavretie zistí. Limit sa vyhodnotí PRED
        pripočítaním — výhra z tohto baru blokuje vstupy až od ďalšieho baru.
        """
        day = bar.time // 86_400_000
        if day != self._win_day:
            self._win_day = day
            self._wins_today = 0
        max_wins = getattr(self.cfg, "maxDailyWins", None)
        limit = max_wins is not None and self._wins_today >= max_wins
        if closed_trade_pnls is not None:
            pnls = list(closed_trade_pnls)
            if self._session_close_sent and pnls:
                pnls = pnls[1:]  # SESSION_END sa v Pine do výhier nepočíta
            self._wins_today += sum(1 for p in pnls if p > 0)
        return limit

    def _roll_open_plan(self, jump: float) -> None:
        """Prvý bar nového kontraktu (back-adjust, úloha 8 U5.2): ceny plánu, vzdialenosti trailingu a extrém × skok.
        Potomok `TrailingPlan` ostáva bez zmeny a runner to zapíše do `roll_notes` (C# `McRunner` rovnako); stratégie
        s `roll_adjusted` ho nemajú (`test_rolls_held`)."""
        plan = self._open_plan
        trailing = plan.trailing
        if trailing is not None and type(trailing) is TrailingPlan:
            trailing = trailing.scaled(jump)
        elif trailing is not None:
            self.roll_notes.append(f"POZOR: trailing {type(trailing).__name__} pozicie {self._open_id} runner pri rolle"
                                   " nenasobi (uloha 8 U5.2)")
        self._open_plan = replace(plan, entry=plan.entry * jump, stop_loss=plan.stop_loss * jump,
                                  take_profit=plan.take_profit * jump, sl_distance=plan.sl_distance * jump,
                                  trailing=trailing)
        if self._open_extreme is not None:
            self._open_extreme *= jump

    def _trailed_stop(self, bar: Bar) -> float | None:
        """SL na tento bar — posunutý trailingom, ak už je aktivovaný.

        MultiCharts nemá ekvivalent Pine `trail_points`/`trail_offset`, takže sa stop
        prepočíta tu a pošle sa ako obyčajný stop order. Extrém sa aktualizuje pred
        výpočtom, rovnako ako vo Freqtrade aj v offline simulácii.
        """
        plan = self._open_plan
        if plan is None:
            return None
        if plan.trailing is None:
            return plan.stop_loss

        long = plan.direction is Direction.LONG
        best = bar.high if long else bar.low
        if self._open_extreme is None:  # prvý bar pozície
            self._open_extreme = plan.entry
        self._open_extreme = max(self._open_extreme, best) if long else min(
            self._open_extreme, best
        )
        # stop sa pošle na ďalší bar — platí od jeho otvorenia
        return plan.trailing.stop_price_at(
            bar.time + self.step_ms, plan.direction, plan.entry, plan.stop_loss, self._open_extreme
        )

    def _to_live(self, intent: OrderIntent) -> LiveOrder:
        from ...core.types import OrderType

        return LiveOrder(
            order_id=intent.order_id,
            source_id=intent.source_id,
            direction=intent.direction,
            plan=intent.plan,
            market=intent.order_type is OrderType.MARKET,
            stop=intent.order_type is OrderType.STOP,
        )

    def reject(self, order_id: str) -> None:
        """Broker order zamietol (emulátor: vstup v okne rolovania, SMERNICA V2 U5): vypadne z množiny živých
        a znova sa neposiela, ani keď ho engine pošle znova — kým ho sám nezruší (CANCEL). Engine o zamietnutí
        nedostane osobitnú správu (kontrakt `MarketContext` ju nemá); vidí len, že sa order nevyplnil."""
        self._live.pop(order_id, None)
        self.dead.add(order_id)

    def forget_orders(self) -> None:
        """Po predhistórii emulátora: čakajúce ordery z nej sa brokerovi neposlali (engine ich zruší sám)."""
        self._live.clear()

    def _adopt_open_plan(self, filled_order_id: str | None = None) -> tuple[TradePlan | None, str | None]:
        """Ktorý z čakajúcich orderov sa práve vyplnil.

        MultiCharts nepovie, ktorý order pozíciu otvoril — vie len `MarketPosition`.
        Ak čaká práve jeden, je to jednoznačné. Ak viac (LONG aj SHORT cez OCO),
        vezme sa ten, ktorý engine vytvoril ako posledný; ten druhý aj tak vzápätí
        dostane CANCEL cez OCO vetvu stavového automatu.
        """
        if not self._live:
            return None, None
        if filled_order_id is not None and filled_order_id in self._live:
            return self._live[filled_order_id].plan, filled_order_id
        order_id, live = next(reversed(self._live.items()))
        return live.plan, order_id
