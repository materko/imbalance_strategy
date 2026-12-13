"""Čo engine povie adaptéru: order intenty, udalosti stavu a kontext trhu.

Generické pre každú stratégiu. `OrderIntent.source_id` je identita zdroja signálu
(pri IBS uid zóny — `zone_uid` je alias), aby adaptér vedel spárovať CANCEL/CLOSE
s pôvodným ENTRY bez toho, aby poznal vnútro stratégie.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from .risk import TradePlan
from .types import Direction, OrderType

__all__ = ["OrderAction", "OrderIntent", "StateEvent", "MarketContext", "entry_fills"]


class OrderAction(str, Enum):
    ENTRY = "entry"
    CANCEL = "cancel"
    #: Zavri otvorenu poziciu za trhovu cenu - Pine `strategy.close(immediately=true)`.
    CLOSE = "close"


@dataclass(frozen=True, slots=True)
class OrderIntent:
    """Čo má adaptér spraviť. Engine sám nikdy neobchoduje."""

    action: OrderAction
    order_id: str
    #: identita zdroja signálu (IBS: uid zóny)
    source_id: int = 0
    direction: Direction | None = None
    plan: TradePlan | None = None
    order_type: OrderType = OrderType.LIMIT
    reason: str = ""

    @property
    def zone_uid(self) -> int:
        """IBS názov toho istého poľa."""
        return self.source_id


def entry_fills(order_type: OrderType, direction: Direction, entry: float, low: float, high: float) -> bool:
    """Vyplní sa čakajúci vstup na bare s týmto `low`/`high`? Jedno pravidlo pre všetky modely vyplnenia.

    - **Market** sa vyplní vždy — na prvom bare po zadaní, nech je cena kdekoľvek.
    - **Limit** sa vyplní, keď sa obchoduje za jeho cenu **alebo lepšiu**: long pri `low <= entry`,
      short pri `high >= entry`. Bar, ktorý limitku celý preskočí (gap), ju vyplní tiež — tak to robí
      broker, TradingView, NinjaTrader aj Freqtrade pri zadaní. Podmienka „cena leží vnútri baru"
      by taký order nechala visieť navždy.
    - **Stop** zrkadlovo: long pri `high >= entry`, short pri `low <= entry`.
    """
    long = direction is Direction.LONG
    if order_type is OrderType.MARKET:
        return True
    if order_type is OrderType.STOP:
        return high >= entry if long else low <= entry
    return low <= entry if long else high >= entry


@dataclass(frozen=True, slots=True)
class StateEvent:
    """Záznam prechodu — pre logy, diagnostiku a golden testy."""

    ts_ms: int
    zone_uid: int
    from_state: int
    to_state: int
    reason: str = ""


@dataclass
class MarketContext:
    """Čo o svete engine sám nevie a musí mu to povedať adaptér."""

    in_trade_window: bool
    #: > 0 long, < 0 short, 0 flat — Pine `strategy.position_size`
    position_size: float = 0.0
    #: Pine `dailyWinLimitReached` (IBS)
    daily_win_limit_reached: bool = False
    #: Pine `marketBias`: +1 bullish, -1 bearish, 0 neurčené (IBS)
    market_bias: int = 0
    #: id orderov, ktoré u brokera práve reálne bežia (Pine `strategy.opentrades`)
    open_order_ids: frozenset[str] = field(default_factory=frozenset)
    #: vstupy stratégie, ktoré obal (limitka, potvrdenie sviečkou) ešte drží — order čaká, obchod nie je
    pending_entry_ids: frozenset[str] = field(default_factory=frozenset)
    #: vstupy stratégie, ktoré obal zahodil (limitka sa nevyplnila, potvrdenie neprišlo, filter) — obchod nebol;
    #: posiela sa raz, na ďalšom bare po zahodení
    dropped_entry_ids: frozenset[str] = field(default_factory=frozenset)
    #: skok rollu futures (close nového kontraktu / close starého, `rolls.json`) na prvom bare nového kontraktu,
    #: inak 1.0; viac rollov medzi dvoma barmi = súčin. Stratégia s `StrategySpec.roll_adjusted` ním na tom bare
    #: vynásobí ceny a rozsahy, ktoré drží naprieč dňami (back-adjust pomerom, SMERNICA V2 U5.2). Emulátor ho
    #: nastaví len pri `--roll-adjust on`; živé hostiteľské vrstvy (NinjaTrader, MT5) posielajú vždy 1.0.
    roll_jump: float = 1.0
