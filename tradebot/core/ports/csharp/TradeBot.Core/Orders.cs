// Co engine povie adapteru: order intenty, udalosti stavu, kontext trhu a plan obchodu.
// Zrkadlo `tradebot/core/orders.py` a datovej casti `tradebot/core/risk.py`.
using System;
using System.Collections.Generic;

namespace TradeBot.Core
{
    public enum OrderAction
    {
        Entry,
        Cancel,
        /// <summary>Zavri otvorenu poziciu za trhovu cenu - Pine `strategy.close(immediately=true)`.</summary>
        Close
    }

    /// <summary>Trailing parametre v cenovych bodoch aj v tickoch.</summary>
    public class TrailingPlan
    {
        public readonly double ActivationPriceDistance;
        public readonly double OffsetPriceDistance;
        public readonly double ActivationTicks;
        public readonly double OffsetTicks;
        /// <summary>Zamok (break-even): pri zisku aspon `LockActivationDistance` (0 = vypnute) ide stop na vstup
        /// + `LockLevelDistance` - Python `lock_activation_distance` / `lock_level_distance`, v JSON `la` / `ll`.</summary>
        public readonly double LockActivationDistance;
        public readonly double LockLevelDistance;

        public TrailingPlan(double activationPriceDistance, double offsetPriceDistance,
                            double activationTicks, double offsetTicks)
            : this(activationPriceDistance, offsetPriceDistance, activationTicks, offsetTicks, 0.0, 0.0)
        {
        }

        public TrailingPlan(double activationPriceDistance, double offsetPriceDistance,
                            double activationTicks, double offsetTicks, double lockActivationDistance, double lockLevelDistance)
        {
            ActivationPriceDistance = activationPriceDistance;
            OffsetPriceDistance = offsetPriceDistance;
            ActivationTicks = activationTicks;
            OffsetTicks = offsetTicks;
            LockActivationDistance = lockActivationDistance;
            LockLevelDistance = lockLevelDistance;
        }

        /// <summary>Efektivny stop po zohladneni trailingu - Pine `strategy.exit(trail_points=, trail_offset=)`.
        /// `extreme` je najlepsia cena od vstupu. Stop sa nikdy nevracia spat.</summary>
        public virtual double StopPrice(Direction direction, double entry, double baseStop, double extreme)
        {
            if (direction == Direction.Long)
            {
                if (LockActivationDistance > 0 && extreme - entry >= LockActivationDistance)
                    baseStop = Math.Max(baseStop, entry + LockLevelDistance);
                if (extreme - entry < ActivationPriceDistance) return baseStop;
                return Math.Max(baseStop, extreme - OffsetPriceDistance);
            }
            if (LockActivationDistance > 0 && entry - extreme >= LockActivationDistance)
                baseStop = Math.Min(baseStop, entry - LockLevelDistance);
            if (entry - extreme < ActivationPriceDistance) return baseStop;
            return Math.Min(baseStop, extreme + OffsetPriceDistance);
        }

        /// <summary>Dosiahne sviecka priaznivy extrem skor nez stranu, kde je stop?
        /// Pravidlo broker emulatora TradingView: blizsi extrem k otvaracej cene sa dosiahne skor.</summary>
        public static bool ExtremeBeforeStop(double barOpen, double high, double low, bool isLong)
        {
            return isLong
                ? Math.Abs(barOpen - low) > Math.Abs(high - barOpen)
                : Math.Abs(high - barOpen) > Math.Abs(barOpen - low);
        }
    }

    /// <summary>Hotovy plan obchodu - presne to, co ide do `strategy.entry` + `strategy.exit`.</summary>
    public sealed class TradePlan
    {
        public readonly Direction Direction;
        public readonly double Entry;
        public readonly double StopLoss;
        public readonly double TakeProfit;
        public readonly double Qty;
        public readonly double SlDistance;
        public readonly TrailingPlan Trailing;

        public TradePlan(Direction direction, double entry, double stopLoss, double takeProfit,
                         double qty, double slDistance, TrailingPlan trailing)
        {
            Direction = direction; Entry = entry; StopLoss = stopLoss; TakeProfit = takeProfit;
            Qty = qty; SlDistance = slDistance; Trailing = trailing;
        }

        public double RiskReward
        {
            get { return SlDistance > 0 ? Math.Abs(TakeProfit - Entry) / SlDistance : 0.0; }
        }
    }

    /// <summary>Zivot vstupu, ktory vie engine dopredu (docs/ROUTING.md, "Order, ktory vie fungovat sam"): vzdialeny
    /// vykonavac (MT5 exekutor) ho dodrzi aj vtedy, ked engine nebezi. Na backtest nema vplyv - engine svoje
    /// `cancel`/`close` posiela ako doteraz. Casy v ms UTC, 0 = nie je.</summary>
    public sealed class OrderLife
    {
        /// <summary>dokedy plati nevyplneny vstup</summary>
        public long CancelAtMs;
        /// <summary>absolutny cas, ked ma byt vsetko zavrete a zrusene (koniec seansy, EOD)</summary>
        public long CloseAtMs;
        /// <summary>najdlhsie drzanie pozicie od vyplnenia</summary>
        public long HoldMs;

        public bool IsEmpty { get { return CancelAtMs <= 0 && CloseAtMs <= 0 && HoldMs <= 0; } }

        /// <summary>Skorsi termin z dvoch (0 = ziadny) - obal priklada svoj termin k terminu strategie.</summary>
        public static long Earlier(long a, long b)
        {
            if (a <= 0) return b;
            if (b <= 0) return a;
            return Math.Min(a, b);
        }

        public void WriteJson(JsonWriter w)
        {
            w.BeginObject();
            if (CancelAtMs > 0) w.Key("cancel_at").Value(CancelAtMs);
            if (CloseAtMs > 0) w.Key("close_at").Value(CloseAtMs);
            if (HoldMs > 0) w.Key("hold_ms").Value(HoldMs);
            w.EndObject();
        }
    }

    /// <summary>Co ma adapter spravit. Engine sam nikdy neobchoduje.</summary>
    public sealed class OrderIntent
    {
        public readonly OrderAction Action;
        public readonly string OrderId;
        /// <summary>identita zdroja signalu (IBS: uid zony)</summary>
        public readonly int SourceId;
        public Direction? Direction;
        public TradePlan Plan;
        public OrderType OrderType = OrderType.Limit;
        public string Reason = "";
        /// <summary>len pri vstupe a len ked ho engine (alebo obal) pozna; null = nic</summary>
        public OrderLife Life;

        public OrderIntent(OrderAction action, string orderId, int sourceId)
        {
            Action = action; OrderId = orderId; SourceId = sourceId;
        }

        public OrderIntent(OrderAction action, string orderId, int sourceId, string reason)
            : this(action, orderId, sourceId)
        {
            Reason = reason;
        }

        public void WriteJson(JsonWriter w)
        {
            w.BeginObject();
            WriteFields(w);
            w.EndObject();
        }

        /// <summary>Polia zameru do uz otvoreneho objektu (live telemetria ich klade vedla `seq`, `bt`...).</summary>
        public void WriteFields(JsonWriter w)
        {
            w.Key("a").Value(Action == OrderAction.Entry ? "entry" : (Action == OrderAction.Cancel ? "cancel" : "close"));
            w.Key("id").Value(OrderId).Key("src").Value(SourceId);
            if (Direction.HasValue) w.Key("dir").Value((int)Direction.Value);
            w.Key("ot").Value(EnumText.Text(OrderType));
            if (!string.IsNullOrEmpty(Reason)) w.Key("r").Value(Reason);
            if (Plan != null)
            {
                w.Key("p").BeginObject();
                w.Key("dir").Value((int)Plan.Direction).Key("e").Value(Plan.Entry).Key("sl").Value(Plan.StopLoss);
                w.Key("tp").Value(Plan.TakeProfit).Key("q").Value(Plan.Qty).Key("sd").Value(Plan.SlDistance);
                if (Plan.Trailing != null)
                {
                    w.Key("tr").BeginObject();
                    w.Key("ap").Value(Plan.Trailing.ActivationPriceDistance).Key("op").Value(Plan.Trailing.OffsetPriceDistance);
                    w.Key("at").Value(Plan.Trailing.ActivationTicks).Key("ot").Value(Plan.Trailing.OffsetTicks);
                    if (Plan.Trailing.LockActivationDistance > 0)
                        w.Key("la").Value(Plan.Trailing.LockActivationDistance).Key("ll").Value(Plan.Trailing.LockLevelDistance);
                    w.EndObject();
                }
                w.EndObject();
            }
            if (Life != null && !Life.IsEmpty)
            {
                w.Key("life");
                Life.WriteJson(w);
            }
        }
    }

    /// <summary>Zaznam prechodu - pre logy, diagnostiku a porovnavacie testy.</summary>
    public sealed class StateEvent
    {
        public readonly long TsMs;
        public readonly int ZoneUid;
        public readonly int FromState;
        public readonly int ToState;
        public readonly string Reason;

        public StateEvent(long tsMs, int zoneUid, int fromState, int toState, string reason)
        {
            TsMs = tsMs; ZoneUid = zoneUid; FromState = fromState; ToState = toState; Reason = reason ?? "";
        }

        public void WriteJson(JsonWriter w)
        {
            w.BeginObject();
            WriteFields(w);
            w.EndObject();
        }

        /// <summary>Polia udalosti do uz otvoreneho objektu (live telemetria).</summary>
        public void WriteFields(JsonWriter w)
        {
            w.Key("ts").Value(TsMs).Key("z").Value(ZoneUid).Key("f").Value(FromState).Key("to").Value(ToState);
            w.Key("r").Value(Reason);
        }
    }

    /// <summary>Co o svete engine sam nevie a musi mu to povedat adapter.</summary>
    public sealed class MarketContext
    {
        public bool InTradeWindow;
        /// <summary>&gt; 0 long, &lt; 0 short, 0 flat - Pine `strategy.position_size`</summary>
        public double PositionSize;
        public bool DailyWinLimitReached;
        /// <summary>+1 bullish, -1 bearish, 0 neurcene</summary>
        public int MarketBias;
        /// <summary>id orderov, ktore u brokera prave realne bezia (vyplnene vstupy)</summary>
        public HashSet<string> OpenOrderIds = new HashSet<string>();
        /// <summary>vstupy strategie, ktore obal vstupov (limitka, potvrdenie) este drzi - Python `pending_entry_ids`</summary>
        public HashSet<string> PendingEntryIds = new HashSet<string>();
        /// <summary>vstupy strategie, ktore obal zahodil (filter, nevyplnena limitka) - Python `dropped_entry_ids`</summary>
        public HashSet<string> DroppedEntryIds = new HashSet<string>();
        /// <summary>Skok rollu futures na prvom bare noveho kontraktu, inak 1.0 - Python `roll_jump` (SMERNICA V2 U5.2).
        /// Nastavi ho len emulator pri `--roll-adjust on`; zive hostitelske vrstvy (NinjaTrader, MT5) posielaju 1.0.</summary>
        public double RollJump = 1.0;

        /// <summary>Python `dataclasses.replace(ctx)` - kopia pre vnutorny engine pod obalom vstupov.</summary>
        public MarketContext Copy()
        {
            MarketContext c = new MarketContext();
            c.InTradeWindow = InTradeWindow;
            c.PositionSize = PositionSize;
            c.DailyWinLimitReached = DailyWinLimitReached;
            c.MarketBias = MarketBias;
            c.OpenOrderIds = new HashSet<string>(OpenOrderIds);
            c.PendingEntryIds = new HashSet<string>(PendingEntryIds);
            c.DroppedEntryIds = new HashSet<string>(DroppedEntryIds);
            c.RollJump = RollJump;
            return c;
        }
    }
}
