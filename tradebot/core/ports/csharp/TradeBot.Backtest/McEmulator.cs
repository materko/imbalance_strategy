// Nativny backtest C# strategie s emulovanym brokerom MultiCharts - riadok po riadku zrkadlo
// `tradebot/adapters/multicharts/runner.py` (MCRunner) a `emulator.py` (emulate). Engine sa vola
// priamo (bez mosta cez pythonnet a JSON), inak je cesta ta ista:
//
// * order zadany na close baru plati na dalsi bar; market sa plni na otvoreni jeho prvej minuty,
//   limitka pri dotyku (alebo na otvoreni, ak je cena uz za limitom), stop vstup pri prerazeni;
// * naraz jedna pozicia; SL a TP sa rozhoduju po 1m sviecikach, SL aj TP v tej istej minute = SL;
// * koniec seansy zavrie poziciu na close baru; trailing stop sa prepocita na close kazdeho baru;
// * indikatory s vlastnou predhistoriou sa seeduju z 1m dat pred prvym barom (`seed_engine`).
//
// Zhodu s Python emulatorom (obchod po obchode) strazi `tester/tests/test_csharp_backtest.py`.
using System;
using System.Collections.Generic;
using TradeBot.Core;

namespace TradeBot.Backtest
{
    public sealed class EmuTrade
    {
        public string OrderId;
        public Direction Direction;
        public double Qty;
        public double Entry;
        public long OpenMs;
        public double StopInitial;
        public double TakeProfit;
        public bool Market;
        public double StopLast;
        public double Exit = double.NaN;
        public long CloseMs;
        public string Reason = "";
        public double MaxPrice;
        public double MinPrice;
        /// <summary>fill v2: naklad strany ako podiel nominalu (NaN = poplatok behu) a peniaze navyse (swap CFD).</summary>
        public double FeeOpen = double.NaN, FeeClose = double.NaN, ExtraCost;
        /// <summary>Back-adjust (U5.2, uloha 8): sucin skokov rollov, cez ktore pozicia presla (Python `roll_scale`);
        /// vystup, max/min a posledny stop obchodu su v mierke stareho kontraktu (cena radu / RollScale).</summary>
        public double RollScale = 1.0;
        /// <summary>Pocet rollov, cez ktore pozicia presla (Python `rolls_crossed`; RollHeld, StopMoved).</summary>
        public int RollsCrossed;

        public bool IsLong { get { return Direction == Direction.Long; } }
        public bool Closed { get { return !double.IsNaN(Exit); } }
    }

    public sealed class EmuResult
    {
        public List<EmuTrade> Trades = new List<EmuTrade>();
        public int Bars;
        public long FirstMs, LastMs;
        public double FirstClose = double.NaN, LastClose = double.NaN;
        public int Ambiguous;
        /// <summary>Vstupy zamietnute brokerom (unikatne order_id): vstup v okne rolovania (34_A A1).</summary>
        public int Rejected;
        /// <summary>fill v2 CFD: limitky za trhom pri prvom odoslani vyplnene ako market (unikatne order_id).</summary>
        public int LimitAsMarket;
        /// <summary>Pocet okien rolovania bez vstupov v behu.</summary>
        public int RollWindows;
        /// <summary>Okna rolovania, v ktorych broker zamietol aspon jeden vstup (Python `rejected_windows`).</summary>
        public int RejectedWindows;
        /// <summary>Back-adjust (U5.2): vstupy zo stareho kontraktu zrusene na prvom bare noveho (Python `roll_cancelled`).</summary>
        public int RollCancelled;
        /// <summary>Signaly, ktorych vstup `EntrySizingEngine` vynechal, lebo strata na stope by prekrocila riziko
        /// (Python `skipped_risk`), a vynechane vstupne ordery (Python `skipped_risk_orders`).</summary>
        public int SkippedRisk, SkippedRiskOrders;
        /// <summary>Back-adjust (U5.2, uloha 8): obchody drzane cez aspon jeden roll (Python `roll_held`).</summary>
        public int RollHeld;
        public string Log = "";
        /// <summary>Close posledneho baru kazdeho dna UTC (zaciatok dna v ms) - krivka trhu v suhrne behu.</summary>
        public SortedDictionary<long, double> Daily = new SortedDictionary<long, double>();
    }

    /// <summary>Order, ktory ma tento bar lezat na trhu (Python `LiveOrder`).</summary>
    internal sealed class LiveOrder
    {
        public string OrderId;
        public Direction Direction;
        public TradePlan Plan;
        public bool Market;
        public bool Stop;
    }

    /// <summary>Python `dict` zivych orderov: prepis existujuceho kluca drzi jeho poradie, novy ide na koniec.</summary>
    internal sealed class LiveBook
    {
        private readonly List<string> _order = new List<string>();
        private readonly Dictionary<string, LiveOrder> _map = new Dictionary<string, LiveOrder>();

        public int Count { get { return _map.Count; } }

        public void Set(LiveOrder o)
        {
            if (!_map.ContainsKey(o.OrderId)) _order.Add(o.OrderId);
            _map[o.OrderId] = o;
        }

        public bool Remove(string id)
        {
            if (id == null || !_map.Remove(id)) return false;
            _order.Remove(id);
            return true;
        }

        public LiveOrder Last { get { return _order.Count == 0 ? null : _map[_order[_order.Count - 1]]; } }

        public LiveOrder Get(string id)
        {
            LiveOrder o;
            return id != null && _map.TryGetValue(id, out o) ? o : null;
        }

        public void Clear() { _order.Clear(); _map.Clear(); }

        public List<LiveOrder> Values()
        {
            List<LiveOrder> v = new List<LiveOrder>(_order.Count);
            foreach (string id in _order) v.Add(_map[id]);
            return v;
        }
    }

    internal sealed class BarOutput
    {
        public List<LiveOrder> Entries = new List<LiveOrder>();
        public TradePlan ExitPlan;
        public double? ExitStop;
        public bool CloseSession;
    }

    /// <summary>Python `MCRunner` - jeden graf, `OnBar` presne raz za uzavrety bar.</summary>
    internal sealed class McRunner
    {
        public readonly IEngine Engine;
        public readonly IHtfFeeder Htf;
        private readonly long _stepMs;
        private readonly int? _maxDailyWins;
        private readonly LiveBook _live = new LiveBook();
        /// <summary>Ordery zamietnute brokerom - dalsi ENTRY s tym istym id sa ignoruje, kym ho engine nezrusi.</summary>
        public readonly HashSet<string> Dead = new HashSet<string>();
        /// <summary>Hlasenia pre log emulatora (Python `roll_notes`): trailing pozicie, ktory runner pri rolle nenasobi.</summary>
        public readonly List<string> RollNotes = new List<string>();
        private TradePlan _openPlan;
        private string _openId;
        private double? _openExtreme;
        private long? _lastTs;
        private int? _closedTrades;
        private long? _winDay;
        private int _winsToday;
        private bool _sessionCloseSent;

        public McRunner(IEngine engine, Dictionary<string, object> config, int chartTfMinutes)
        {
            Engine = engine;
            Htf = engine.CreateHtfFeeder();
            _stepMs = chartTfMinutes * CandleOps.MinuteMs;
            object mdw;
            if (config.TryGetValue("maxDailyWins", out mdw) && mdw != null) _maxDailyWins = Json.ToInt(mdw);
        }

        public void FeedHtf(Bar b) { if (Htf != null) Htf.Feed(b); }

        /// <summary>Po predhistorii: cakajuce ordery z nej broker nedostal (Python `forget_orders`).</summary>
        public void ForgetOrders() { _live.Clear(); }

        /// <summary>Python `MCRunner.reject`: order vypadne zo zivych a znova sa neposiela, kym ho engine nezrusi.</summary>
        public void Reject(string orderId) { _live.Remove(orderId); Dead.Add(orderId); }

        /// <summary>`filledOrderId` = order, ktory poziciu otvoril (emulator to vie) - Python `filled_order_id`,
        /// bez neho posledny zalozeny (audit N-CORE-2). `rollJump` ide do `MarketContext.RollJump` bez zmeny (U5.2).</summary>
        public BarOutput OnBar(Bar bar, double positionSize, int closedTrades, List<double> closedTradePnls, string filledOrderId,
                               double rollJump)
        {
            if (_lastTs.HasValue && bar.Time <= _lastTs.Value) return new BarOutput();
            _lastTs = bar.Time;
            bool dailyLimit = DailyWinLimit(bar, closedTradePnls);

            string roundTripId = null;
            if (_closedTrades.HasValue && closedTrades > _closedTrades.Value && positionSize == 0.0
                && _openPlan == null && _live.Count > 0)
            {
                LiveOrder last = _live.Get(filledOrderId) ?? _live.Last;
                roundTripId = last.OrderId;
                _live.Remove(roundTripId);
            }
            _closedTrades = closedTrades;
            if (rollJump != 1.0 && _openPlan != null) RollOpenPlan(rollJump);

            if (positionSize != 0.0 && _openPlan == null)
            {
                LiveOrder last = _live.Get(filledOrderId) ?? _live.Last;
                _openPlan = last != null ? last.Plan : null;
                _openId = last != null ? last.OrderId : null;
                _openExtreme = null;
                if (_openId != null) _live.Remove(_openId);
            }

            // ako `EngineHost.OnBar`: InTradeWindow ostava false (most ho do C# neposiela)
            MarketContext ctx = new MarketContext();
            ctx.PositionSize = positionSize;
            ctx.DailyWinLimitReached = dailyLimit;
            ctx.RollJump = rollJump;
            if (positionSize != 0.0 && _openId != null) ctx.OpenOrderIds.Add(_openId);
            if (roundTripId != null) { ctx.OpenOrderIds.Clear(); ctx.OpenOrderIds.Add(roundTripId); }
            HtfWindow htf = Htf != null ? Htf.WindowFor(bar.Time) : null;
            EngineOutput o = Engine.OnBar(bar, htf, ctx);

            BarOutput result = new BarOutput();
            result.CloseSession = o.CloseSession;
            foreach (OrderIntent intent in o.Orders)
            {
                if (intent.Action == OrderAction.Cancel)
                {
                    Dead.Remove(intent.OrderId);
                    _live.Remove(intent.OrderId);
                    if (intent.OrderId == _openId && positionSize == 0.0)
                    {
                        _openPlan = null;
                        _openId = null;
                        _openExtreme = null;
                    }
                }
                else if (intent.Plan != null && !Dead.Contains(intent.OrderId))
                {
                    LiveOrder live = new LiveOrder();
                    live.OrderId = intent.OrderId;
                    live.Direction = intent.Direction.HasValue ? intent.Direction.Value : intent.Plan.Direction;
                    live.Plan = intent.Plan;
                    live.Market = intent.OrderType == OrderType.Market;
                    live.Stop = intent.OrderType == OrderType.Stop;
                    _live.Set(live);
                }
            }

            if (positionSize != 0.0)
            {
                result.ExitPlan = _openPlan;
                result.ExitStop = TrailedStop(bar);
            }
            else
            {
                _openPlan = null;
                _openId = null;
                _openExtreme = null;
                result.Entries = _live.Values();
            }
            _sessionCloseSent = o.CloseSession && positionSize != 0.0;
            return result;
        }

        private bool DailyWinLimit(Bar bar, List<double> pnls)
        {
            long day = CandleOps.FloorDiv(bar.Time, 86400000L);
            if (!_winDay.HasValue || day != _winDay.Value)
            {
                _winDay = day;
                _winsToday = 0;
            }
            bool limit = _maxDailyWins.HasValue && _winsToday >= _maxDailyWins.Value;
            if (pnls != null)
            {
                int start = _sessionCloseSent && pnls.Count > 0 ? 1 : 0;   // SESSION_END sa v Pine nepocita
                for (int i = start; i < pnls.Count; i++) if (pnls[i] > 0) _winsToday++;
            }
            return limit;
        }

        /// <summary>Prvy bar noveho kontraktu (back-adjust, uloha 8 U5.2): ceny planu, vzdialenosti trailingu a extrem
        /// x skok (Python `_roll_open_plan`). Potomok `TrailingPlan` ostava bez zmeny a runner to zapise do RollNotes.</summary>
        private void RollOpenPlan(double jump)
        {
            TradePlan p = _openPlan;
            TrailingPlan tr = p.Trailing;
            if (tr != null && tr.GetType() == typeof(TrailingPlan))
                tr = new TrailingPlan(tr.ActivationPriceDistance * jump, tr.OffsetPriceDistance * jump, tr.ActivationTicks * jump,
                                      tr.OffsetTicks * jump, tr.LockActivationDistance * jump, tr.LockLevelDistance * jump);
            else if (tr != null)
                RollNotes.Add("POZOR: trailing " + tr.GetType().Name + " pozicie " + _openId + " runner pri rolle nenasobi (uloha 8 U5.2)");
            _openPlan = new TradePlan(p.Direction, p.Entry * jump, p.StopLoss * jump, p.TakeProfit * jump, p.Qty,
                                      p.SlDistance * jump, tr);
            if (_openExtreme.HasValue) _openExtreme = _openExtreme.Value * jump;
        }

        private double? TrailedStop(Bar bar)
        {
            TradePlan plan = _openPlan;
            if (plan == null) return null;
            if (plan.Trailing == null) return plan.StopLoss;
            bool isLong = plan.Direction == Direction.Long;
            double best = isLong ? bar.High : bar.Low;
            if (!_openExtreme.HasValue) _openExtreme = plan.Entry;
            _openExtreme = isLong ? Math.Max(_openExtreme.Value, best) : Math.Min(_openExtreme.Value, best);
            return plan.Trailing.StopPrice(plan.Direction, plan.Entry, plan.StopLoss, _openExtreme.Value);
        }
    }

    /// <summary>Bary pre jeden graf a okno: graf, 1m detail rozdeleny po baroch grafu a vyssie TF (lenivo).
    /// Po `Prepare` sa uz len cita, takze ho smie zdielat viac vlakien naraz.</summary>
    public sealed class EmuData
    {
        public readonly Candles M1;
        public readonly int ChartTf;
        public readonly Bar[] Chart;
        public readonly Bar[] Detail;
        internal readonly Dictionary<long, int[]> ByBar = new Dictionary<long, int[]>();
        private readonly Candles _inRange;
        private readonly Dictionary<int, Bar[]> _htf = new Dictionary<int, Bar[]>();
        private readonly Dictionary<int, long[]> _htfCloses = new Dictionary<int, long[]>();

        private readonly bool _fromBounded;
        private readonly long _toMs;
        private readonly Dictionary<int, Bar[]> _pre = new Dictionary<int, Bar[]>();

        private EmuData(Candles m1, int chartTf, long fromMs, long toMs)
        {
            M1 = m1;
            ChartTf = chartTf;
            _fromBounded = fromMs != long.MinValue;
            _toMs = toMs;
            _inRange = CandleOps.Slice(m1, fromMs, toMs);
            Chart = CandleOps.Bars(CandleOps.Resample(_inRange, chartTf));
            Detail = CandleOps.Bars(_inRange);
            long step = chartTf * CandleOps.MinuteMs;
            // 1m bary podla baru grafu (kluc od epochy, ako `b.time // step * step` v Pythone); su zoradene
            for (int i = 0; i < Detail.Length;)
            {
                long key = CandleOps.FloorDiv(Detail[i].Time, step) * step;
                int j = i;
                while (j < Detail.Length && CandleOps.FloorDiv(Detail[j].Time, step) * step == key) j++;
                if (!ByBar.ContainsKey(key)) ByBar[key] = new int[] { i, j - i };
                i = j;
            }
        }

        /// <summary>Koniec dat (exkluzivne); long.MaxValue = bez hranice.</summary>
        internal long ToMs { get { return _toMs; } }

        /// <summary>`fromMs`/`toMs`: long.MinValue / long.MaxValue = bez hranice.</summary>
        public static EmuData Prepare(Candles m1, int chartTf, long fromMs, long toMs)
        {
            return new EmuData(m1, chartTf, fromMs, toMs);
        }

        public Bar[] HtfBars(int minutes)
        {
            lock (_htf)
            {
                Bar[] b;
                if (!_htf.TryGetValue(minutes, out b))
                {
                    b = CandleOps.Bars(CandleOps.Resample(_inRange, minutes));
                    long[] closes = new long[b.Length];
                    for (int i = 0; i < b.Length; i++) closes[i] = b[i].Time + minutes * CandleOps.MinuteMs;
                    _htf[minutes] = b;
                    _htfCloses[minutes] = closes;
                }
                return b;
            }
        }

        public long[] HtfCloses(int minutes)
        {
            HtfBars(minutes);
            lock (_htf) { return _htfCloses[minutes]; }
        }

        /// <summary>Python `warmup_bars`: poslednych `n` barov grafu pred oknom (len pri ohranicenom zaciatku okna).</summary>
        public Bar[] PreBars(int n)
        {
            if (!_fromBounded || Chart.Length == 0 || n <= 0) return new Bar[0];
            lock (_pre)
            {
                Bar[] b;
                if (_pre.TryGetValue(n, out b)) return b;
                long step = ChartTf * CandleOps.MinuteMs;
                long lo = Chart[0].Time - 3L * n * step - 7L * 86400000L;
                Bar[] all = CandleOps.Bars(CandleOps.Resample(CandleOps.Slice(M1, lo, Chart[0].Time), ChartTf));
                int skip = Math.Max(0, all.Length - n);
                b = new Bar[all.Length - skip];
                Array.Copy(all, skip, b, 0, b.Length);
                _pre[n] = b;
                return b;
            }
        }

        /// <summary>Vyssi TF od `startMs` (zaciatok predhistorie) do konca okna, s casmi zatvorenia.</summary>
        public Bar[] HtfBarsFrom(int minutes, long startMs, out long[] closes)
        {
            Candles part = CandleOps.Slice(M1, startMs, _toMs);
            Bar[] b = CandleOps.Bars(CandleOps.Resample(part, minutes));
            closes = new long[b.Length];
            for (int i = 0; i < b.Length; i++) closes[i] = b[i].Time + minutes * CandleOps.MinuteMs;
            return b;
        }
    }

    public static class McEmulator
    {
        /// <summary>Predhistoria grafu pred oknom - Python `WARMUP_BARS` (Freqtrade `startup_candle_count`).</summary>
        public const int WarmupBars = 300;

        private static double? EntryFill(Bar sub, LiveOrder live, bool firstMinute)
        {
            double price = live.Plan.Entry;
            bool isLong = live.Direction == Direction.Long;
            if (live.Market) return firstMinute ? sub.Open : (double?)null;
            if (live.Stop)
            {
                if (isLong)
                {
                    if (sub.Open >= price) return sub.Open;
                    return sub.High >= price ? price : (double?)null;
                }
                if (sub.Open <= price) return sub.Open;
                return sub.Low <= price ? price : (double?)null;
            }
            if (isLong)
            {
                if (sub.Open <= price) return sub.Open;
                return sub.Low <= price ? price : (double?)null;
            }
            if (sub.Open >= price) return sub.Open;
            return sub.High >= price ? price : (double?)null;
        }

        /// <summary>Zisk uzavreteho obchodu po poplatku - `tradebot.core.money.trade_money(...).net`.</summary>
        public static double NetPnl(EmuTrade t, InstrumentSpec inst, double fee)
        {
            if (!t.Closed) return 0.0;
            double pv = inst.PointValue;
            double smer = t.IsLong ? 1.0 : -1.0;
            double nOpen = t.Entry * t.Qty * pv;
            double nClose = t.Exit * t.Qty * pv;
            double gross = (t.Exit - t.Entry) * smer * t.Qty * pv;
            // Python `_fees`: bez fill v2 `fee` behu, vystup bez vlastneho = vstupu (33_A A14)
            double fo = double.IsNaN(t.FeeOpen) ? fee : t.FeeOpen;
            double fc = double.IsNaN(t.FeeClose) ? fo : t.FeeClose;
            return gross - (nOpen * fo + nClose * fc) - t.ExtraCost;
        }

        /// <summary>Python `_stop_moved`: posunul sa stop od povodneho? Po rolle je stop v mierke noveho kontraktu.</summary>
        private static bool StopMoved(double stop, EmuTrade trade)
        {
            if (trade.RollsCrossed == 0) return stop != trade.StopInitial;
            return Math.Abs(stop / trade.RollScale - trade.StopInitial) > 1e-9 * Math.Max(1.0, Math.Abs(trade.StopInitial));
        }

        /// <summary>(cena, dovod, nerozhodnutelne) alebo false. Pri SL aj TP v jednej minute berie SL.</summary>
        private static bool ExitFill(Bar sub, EmuTrade trade, double stop, double tp, out double px, out string reason, out bool amb)
        {
            bool hitSl, hitTp;
            double slPx, tpPx;
            if (trade.IsLong)
            {
                hitSl = sub.Low <= stop;
                hitTp = sub.High >= tp;
                slPx = Math.Min(stop, sub.Open);
                tpPx = Math.Max(tp, sub.Open);
            }
            else
            {
                hitSl = sub.High >= stop;
                hitTp = sub.Low <= tp;
                slPx = Math.Max(stop, sub.Open);
                tpPx = Math.Min(tp, sub.Open);
            }
            px = 0; reason = ""; amb = false;
            if (!(hitSl || hitTp)) return false;
            if (hitSl)
            {
                px = slPx;
                reason = StopMoved(stop, trade) ? "trailing_stop" : "stop_loss";
                amb = hitTp;
                return true;
            }
            px = tpPx;
            reason = "take_profit";
            return true;
        }

        /// <summary>Python `_seed_before` + `seed_engine`: seeded indikatory z 1m dat pred prvym barom grafu. S rollami
        /// (`--roll-adjust on`) z radu `RollAdjust.ScaleTo` v mierke kontraktu prveho baru (U5.2).</summary>
        private static string SeedBefore(IEngine engine, Candles m1, long firstMs, long[] rollStart, double[] rollJump)
        {
            Warmup w = engine.Warmup;
            if (w == null) return "";
            long span = 0;
            bool any = false;
            foreach (WarmupNeed n in w.Needs)
                if (n.Seeded) { any = true; span = Math.Max(span, SpanMs(n)); }
            if (!any) return "";
            Candles before = CandleOps.Slice(m1, firstMs - span, firstMs);
            if (rollStart != null && rollStart.Length > 0) before = RollAdjust.ScaleTo(before, rollStart, rollJump, firstMs);
            List<string> parts = new List<string>();
            foreach (WarmupNeed n in w.Needs)
            {
                if (!n.Seeded) continue;
                int got = 0;
                if (before.Count > 0)
                {
                    long ms = n.TfMinutes * CandleOps.MinuteMs;
                    long period = CandleOps.FloorDiv(firstMs, ms) * ms;
                    Candles part = CandleOps.Slice(before, period - SpanMs(n), firstMs);
                    Candles htf = CandleOps.Resample(part, n.TfMinutes);
                    List<Bar> closed = new List<Bar>();
                    Bar partial = null;
                    for (int i = 0; i < htf.Count; i++)
                    {
                        Bar b = new Bar(htf.Time[i], htf.Open[i], htf.High[i], htf.Low[i], htf.Close[i], htf.Volume[i]);
                        if (b.Time < period) closed.Add(b);
                        else if (b.Time == period) partial = b;
                    }
                    if (n.Bars <= 0) closed.Clear();
                    else if (closed.Count > n.Bars) closed.RemoveRange(0, closed.Count - n.Bars);
                    n.Seed(closed, partial);
                    got = closed.Count;
                }
                parts.Add(n.Name + " @" + n.TfMinutes + "m " + got + "/" + n.Bars);
            }
            return "predhistoria indikatorov z dat pred behom: " + string.Join(", ", parts.ToArray());
        }

        private static long SpanMs(WarmupNeed n)
        {
            return 2L * (n.Bars + 1) * n.TfMinutes * CandleOps.MinuteMs + WarmupMath.SeedSlackDays * 1440L * CandleOps.MinuteMs;
        }

        /// <summary>Prehra engine cez emulovaneho brokera MultiCharts. `fromMs`/`toMs`: long.MinValue/MaxValue = bez hranice.
        /// `fee` je poplatok na stranu - tu len na zisk obchodu pre denny limit vyhier.</summary>
        public static EmuResult Run(IEngine engine, Dictionary<string, object> config, Candles m1, int chartTf,
                                    long fromMs, long toMs, double fee)
        {
            return Run(engine, config, EmuData.Prepare(m1, chartTf, fromMs, toMs), fee, null);
        }

        public static EmuResult Run(IEngine engine, Dictionary<string, object> config, Candles m1, int chartTf,
                                    long fromMs, long toMs, double fee, FillV2 fill)
        {
            return Run(engine, config, EmuData.Prepare(m1, chartTf, fromMs, toMs), fee, fill);
        }

        public static EmuResult Run(IEngine engine, Dictionary<string, object> config, EmuData data, double fee)
        {
            return Run(engine, config, data, fee, null);
        }

        private static void ApplySwap(EmuTrade t, FillV2 fill)
        {
            if (fill.Cfd && fill.Swap != 0) t.ExtraCost += fill.Swap * t.Qty * fill.Nights(t.OpenMs, t.CloseMs);
        }

        /// <summary>Beh nad pripravenymi datami - hyperopt ich pripravi raz a zdiela medzi vlaknami (len citanie).
        /// `fill` = fill v2 (SMERNICA V2 §3, Python `tradebot.core.fill`); null = v1.</summary>
        public static EmuResult Run(IEngine engine, Dictionary<string, object> config, EmuData data, double fee, FillV2 fill)
        {
            return Run(engine, config, data, fee, fill, null);
        }

        /// <summary>Cas vystupu na close baru (session_end, force_exit): posledna realna minuta baru (BUG 01, 13. 12. 2026).
        /// Bar bez 1m detailu: bar.Time + step - 1 min, ohranicene koncom dat. Python `emulator._exit_minute`.</summary>
        internal static long ExitMinute(Bar bar, long? lastDetail, long step, long toMs)
        {
            if (lastDetail.HasValue) return lastDetail.Value;
            long end = toMs == long.MaxValue ? bar.Time + step : Math.Min(bar.Time + step, toMs);
            return Math.Max(bar.Time, end - CandleOps.MinuteMs);
        }

        /// <summary>`blocked` = okna [od, do) v ms bez plnenia vstupu (rolovanie, Python `tradebot.core.rolls`); kazdy
        /// prvok je dvojica {od, do}, zoradene podla zaciatku.</summary>
        public static EmuResult Run(IEngine engine, Dictionary<string, object> config, EmuData data, double fee, FillV2 fill,
                                    long[][] blocked)
        {
            return Run(engine, config, data, fee, fill, blocked, null, null);
        }

        /// <summary>`rollStart` / `rollJump` = body rollov (Python `rolls.roll_points`), null = bez back-adjustu: engine
        /// dostane `MarketContext.RollJump` na prvom bare noveho kontraktu (`RollJumps`, aj v predhistorii grafu) a
        /// predhistoria indikatorov ide z `RollAdjust.ScaleTo`. Ordery a fill ostavaju na surovom rade (U5.2); cakajuci vstup
        /// zo stareho kontraktu broker na prvom bare noveho zrusi (`RollCancelled`, U5.2 bod 5).</summary>
        public static EmuResult Run(IEngine engine, Dictionary<string, object> config, EmuData data, double fee, FillV2 fill,
                                    long[][] blocked, long[] rollStart, double[] rollJump)
        {
            if (engine.ChartTfMinutes != data.ChartTf)
                throw new ArgumentException("engine je na " + engine.ChartTfMinutes + "m, data na " + data.ChartTf + "m");
            EmuResult res = new EmuResult();
            Bar[] chart = data.Chart;
            Bar[] detail = data.Detail;
            Dictionary<long, int[]> byBar = data.ByBar;
            long step = data.ChartTf * CandleOps.MinuteMs;

            McRunner runner = new McRunner(engine, config, data.ChartTf);
            List<string> log = new List<string>();
            Bar[] pre = data.PreBars(Math.Max(WarmupBars, engine.RequiredHistory));
            bool adjusted = rollStart != null && rollStart.Length > 0;
            if (adjusted)
                log.Add("back-adjust pomerom: " + rollStart.Length + " rollov, roll_jump na prvom bare noveho kontraktu (SMERNICA V2 U5.2)");
            RollJumps jumps = null;
            if (chart.Length > 0)
            {
                string s = SeedBefore(engine, data.M1, pre.Length > 0 ? pre[0].Time : chart[0].Time, rollStart, rollJump);
                if (s.Length > 0) log.Add(s);
                if (adjusted) jumps = new RollJumps(rollStart, rollJump, pre.Length > 0 ? pre[0].Time : chart[0].Time, step);
            }
            Bar[] htfBars = new Bar[0];
            long[] htfCloses = new long[0];
            if (runner.Htf != null)
            {
                if (pre.Length > 0) htfBars = data.HtfBarsFrom(runner.Htf.TfMinutes, pre[0].Time, out htfCloses);
                else
                {
                    htfBars = data.HtfBars(runner.Htf.TfMinutes);
                    htfCloses = data.HtfCloses(runner.Htf.TfMinutes);
                }
            }
            int htfPos = 0;

            // predhistoria bez obchodov - Python `emulate` (audit N-CORE-3)
            List<double> none = new List<double>();
            foreach (Bar pb in pre)
            {
                if (htfBars.Length > 0)
                {
                    int end = UpperBound(htfCloses, pb.Time + step);
                    for (int h = htfPos; h < end; h++) runner.FeedHtf(htfBars[h]);
                    htfPos = Math.Max(htfPos, end);
                }
                runner.OnBar(pb, 0.0, 0, none, null, jumps != null ? jumps.At(pb.Time) : 1.0);
            }
            if (pre.Length > 0)
            {
                runner.ForgetOrders();
                log.Add("predhistoria grafu: " + pre.Length + " barov pred oknom (bez obchodov)");
            }
            // vynechane vstupy nad riziko z predhistorie sa nepocitaju (Python `emulate`)
            EntrySizingEngine sizing = EntrySizingEngine.Of(engine);
            int skipped0 = sizing != null ? sizing.SkippedRisk : 0, skippedOrders0 = sizing != null ? sizing.SkippedRiskOrders : 0;
            string filledId = null;

            List<EmuTrade> trades = res.Trades;
            EmuTrade open = null;
            double activeStop = 0, activeTp = 0;
            List<LiveOrder> pending = new List<LiveOrder>();
            HashSet<string> rejectedIds = new HashSet<string>(), asMarketIds = new HashSet<string>(), sent = new HashSet<string>();
            HashSet<int> rejectedWin = new HashSet<int>();
            blocked = MergeRanges(blocked);
            if (blocked.Length > 0) log.Add("rolovanie: " + blocked.Length + " okien bez vstupov (den rolovania + 1 seansa, SMERNICA V2 U5)");
            int reported = 0;
            Bar[] single = new Bar[1];
            if (fill != null && fill.Cfd && fill.Swap == 0)
                log.Add("fill v2 " + fill.Instrument + ": swap za noc nie je v konfiguracii (0) - obchody cez noc su bez neho");

            long exitMs = 0;
            for (int bi = 0; bi < chart.Length; bi++)
            {
                Bar bar = chart[bi];
                int[] range;
                Bar[] subs;
                int subStart, subCount;
                if (byBar.TryGetValue(bar.Time, out range)) { subs = detail; subStart = range[0]; subCount = range[1]; }
                else { single[0] = bar; subs = single; subStart = 0; subCount = 1; }
                exitMs = ExitMinute(bar, range != null ? detail[range[0] + range[1] - 1].Time : (long?)null, step, data.ToMs);

                double rj = jumps != null ? jumps.At(bar.Time) : 1.0;
                if (rj != 1.0 && open == null && pending.Count > 0)
                {
                    // back-adjust: vstup zadany na starom kontrakte broker pri rolle zrusi - na novom by sa vyplnil za
                    // cenu stareho (U5.2 bod 5, nalez H1); runner ho odmietne ako vstup v okne skip-roll
                    foreach (LiveOrder x in pending) runner.Reject(x.OrderId);
                    res.RollCancelled += pending.Count;
                    pending = new List<LiveOrder>();
                }
                if (rj != 1.0 && open != null)
                {
                    // back-adjust: pozicia drzi stary kontrakt; SL a TP sa na tomto bare plnia v mierke noveho radu,
                    // obchod si pamata sucin skokov a vystup zapise v mierke stareho (uloha 8 U5.2)
                    activeStop *= rj;
                    activeTp *= rj;
                    open.RollScale *= rj;
                    open.RollsCrossed++;
                }
                List<string> poslane = new List<string>();
                foreach (LiveOrder x in pending) poslane.Add(x.OrderId);

                // -- broker: vyplnenie orderov zadanych na predoslom bare
                for (int k = 0; k < subCount; k++)
                {
                    Bar sub = subs[subStart + k];
                    bool filledNow = false;
                    if (blocked.Length > 0 && open == null && pending.Count > 0)
                    {
                        int lo = 0, hi = blocked.Length;   // bisect_right podla zaciatku
                        while (lo < hi) { int mid = (lo + hi) >> 1; if (blocked[mid][0] <= sub.Time) lo = mid + 1; else hi = mid; }
                        if (lo - 1 >= 0 && sub.Time < blocked[lo - 1][1])
                        {
                            // rolovanie: vstup v okne broker zamietne a runner ho zrusi - po okne sa nevyplni (34_A A1)
                            rejectedWin.Add(lo - 1);
                            foreach (LiveOrder x in pending) { rejectedIds.Add(x.OrderId); runner.Reject(x.OrderId); }
                            pending = new List<LiveOrder>();
                        }
                    }
                    if (open == null && pending.Count > 0 && fill != null)
                    {
                        foreach (LiveOrder live in pending)
                        {
                            string kind = live.Market ? "market" : (live.Stop ? "stop" : "limit");
                            bool firstSend = k == 0 && !sent.Contains(live.OrderId);
                            bool crossed = kind == "limit" && firstSend
                                           && fill.LimitCrossed(sub.Time, sub.Open, live.Direction == Direction.Long, live.Plan.Entry);
                            double epx; bool atOpen;
                            if (!fill.Entry(sub.Time, sub.Open, sub.High, sub.Low, live.Direction == Direction.Long, kind,
                                            live.Plan.Entry, k == 0, firstSend, out epx, out atOpen))
                                continue;
                            if (crossed) asMarketIds.Add(live.OrderId);
                            open = new EmuTrade();
                            open.OrderId = live.OrderId; open.Direction = live.Direction; open.Qty = live.Plan.Qty;
                            open.Entry = epx; open.OpenMs = sub.Time; open.StopInitial = live.Plan.StopLoss;
                            open.TakeProfit = live.Plan.TakeProfit; open.Market = live.Market;
                            open.StopLast = live.Plan.StopLoss; open.MaxPrice = epx; open.MinPrice = epx;
                            open.FeeOpen = fill.SideFee(epx, kind == "limit" && !crossed);
                            activeStop = live.Plan.StopLoss;
                            activeTp = live.Plan.TakeProfit;
                            filledNow = atOpen;
                            filledId = live.OrderId;
                            pending = new List<LiveOrder>();
                            if (!filledNow && (kind == "limit" || kind == "stop"))
                            {
                                // limitka: SL po vyplneni (N-CORE-2); stop vstup: poradie v minute nepozname, SL na opacnej
                                // strane konzervativne ako zasah a minuta je nerozhodnutelna (33_A A11)
                                double xpx; bool isSl0, amb0;
                                if (fill.Exit(sub.Time, sub.Open, sub.High, sub.Low, open.IsLong, activeStop,
                                              open.IsLong ? double.PositiveInfinity : double.NegativeInfinity, out xpx, out isSl0, out amb0) && isSl0)
                                {
                                    if (kind == "stop") res.Ambiguous++;
                                    open.MaxPrice = Math.Max(open.MaxPrice, sub.High);
                                    open.MinPrice = Math.Min(open.MinPrice, sub.Low);
                                    open.Exit = xpx; open.CloseMs = sub.Time; open.Reason = "stop_loss";
                                    open.FeeClose = fill.SideFee(xpx, false);
                                    trades.Add(open);
                                    open = null;
                                }
                            }
                            break;
                        }
                    }
                    else if (open == null && pending.Count > 0)
                    {
                        foreach (LiveOrder live in pending)
                        {
                            double? px = EntryFill(sub, live, k == 0);
                            if (!px.HasValue) continue;
                            open = new EmuTrade();
                            open.OrderId = live.OrderId; open.Direction = live.Direction; open.Qty = live.Plan.Qty;
                            open.Entry = px.Value; open.OpenMs = sub.Time; open.StopInitial = live.Plan.StopLoss;
                            open.TakeProfit = live.Plan.TakeProfit; open.Market = live.Market;
                            open.StopLast = live.Plan.StopLoss; open.MaxPrice = px.Value; open.MinPrice = px.Value;
                            activeStop = live.Plan.StopLoss;
                            activeTp = live.Plan.TakeProfit;
                            filledNow = px.Value == sub.Open;   // limitka uprostred minuty: vystup az od dalsej
                            filledId = live.OrderId;
                            pending = new List<LiveOrder>();
                            if (!filledNow && !live.Market && !live.Stop)
                            {
                                // limitka vyplnena cestou ceny proti nej - stop za low/high minuty je zasah PO vyplneni (N-CORE-2)
                                bool hitSl = open.IsLong ? sub.Low <= activeStop : sub.High >= activeStop;
                                if (hitSl)
                                {
                                    open.MaxPrice = Math.Max(open.MaxPrice, sub.High);
                                    open.MinPrice = Math.Min(open.MinPrice, sub.Low);
                                    open.Exit = activeStop; open.CloseMs = sub.Time; open.Reason = "stop_loss";
                                    trades.Add(open);
                                    open = null;
                                }
                            }
                            break;
                        }
                    }
                    if (open == null) continue;
                    open.MaxPrice = Math.Max(open.MaxPrice, sub.High / open.RollScale);
                    open.MinPrice = Math.Min(open.MinPrice, sub.Low / open.RollScale);
                    if (open.OpenMs == sub.Time && !filledNow) continue;
                    if (fill != null)
                    {
                        double vpx; bool isSl, vamb;
                        if (!fill.Exit(sub.Time, sub.Open, sub.High, sub.Low, open.IsLong, activeStop, activeTp, out vpx, out isSl, out vamb)) continue;
                        vpx /= open.RollScale;
                        open.FeeClose = fill.SideFee(vpx, !isSl);
                        if (vamb) res.Ambiguous++;
                        open.Exit = vpx; open.CloseMs = sub.Time; open.StopLast = activeStop / open.RollScale;
                        open.Reason = isSl ? (StopMoved(activeStop, open) ? "trailing_stop" : "stop_loss") : "take_profit";
                        ApplySwap(open, fill);
                        trades.Add(open);
                        open = null;
                        continue;
                    }
                    double xp; string reason; bool amb;
                    if (!ExitFill(sub, open, activeStop, activeTp, out xp, out reason, out amb)) continue;
                    if (amb) res.Ambiguous++;
                    open.Exit = xp / open.RollScale; open.CloseMs = sub.Time; open.Reason = reason;
                    open.StopLast = activeStop / open.RollScale;
                    trades.Add(open);
                    open = null;
                }
                foreach (string id in poslane) sent.Add(id);

                // -- strategia na close baru; HTF bary uzavrete najneskor s tymto barom idu pred `OnBar`
                if (htfBars.Length > 0)
                {
                    int end = UpperBound(htfCloses, bar.Time + step);
                    for (int h = htfPos; h < end; h++) runner.FeedHtf(htfBars[h]);
                    htfPos = Math.Max(htfPos, end);
                }
                double position = open != null ? open.Qty * (open.IsLong ? 1.0 : -1.0) : 0.0;
                List<double> pnls = new List<double>();
                for (int t = reported; t < trades.Count; t++) pnls.Add(NetPnl(trades[t], engine.Inst, fee));
                BarOutput o = runner.OnBar(bar, position, trades.Count, pnls, filledId, rj);
                reported = trades.Count;
                if (runner.RollNotes.Count > 0) { log.AddRange(runner.RollNotes); runner.RollNotes.Clear(); }

                if (o.CloseSession && open != null)
                {
                    // cas vystupu = posledna realna minuta baru (BUG 01, ExitMinute)
                    open.Exit = bar.Close / open.RollScale; open.CloseMs = exitMs; open.Reason = "session_end";
                    open.StopLast = activeStop / open.RollScale;
                    if (fill != null)
                    {
                        // close baru; okno CFD podla poslednej minuty baru (33_A A10)
                        open.Exit = fill.Market(bar.Time + step - CandleOps.MinuteMs, bar.Close, !open.IsLong) / open.RollScale;
                        open.FeeClose = fill.SideFee(open.Exit, false);
                        ApplySwap(open, fill);
                    }
                    trades.Add(open);
                    open = null;
                }
                if (open != null && o.ExitPlan != null)
                {
                    activeStop = o.ExitStop.HasValue ? o.ExitStop.Value : o.ExitPlan.StopLoss;
                    activeTp = o.ExitPlan.TakeProfit;
                }
                pending = open == null ? new List<LiveOrder>(o.Entries) : new List<LiveOrder>();
                if (runner.Dead.Count > 0 && pending.Count > 0) pending.RemoveAll(x => runner.Dead.Contains(x.OrderId));

                if (double.IsNaN(res.FirstClose)) res.FirstClose = bar.Close;
                res.LastClose = bar.Close;
                res.Daily[CandleOps.FloorDiv(bar.Time, 86400000L) * 86400000L] = bar.Close;
            }

            if (open != null)   // koniec dat s otvorenou poziciou -> zavriet na poslednom close
            {
                // cas = posledna realna minuta posledneho spracovaneho baru, nie za koncom dat (A7)
                open.Exit = res.LastClose / open.RollScale; open.CloseMs = exitMs; open.Reason = "force_exit";
                open.StopLast = activeStop / open.RollScale;
                if (fill != null)
                {
                    open.Exit = fill.Market(chart[chart.Length - 1].Time + step - CandleOps.MinuteMs, res.LastClose, !open.IsLong)
                                / open.RollScale;
                    open.FeeClose = fill.SideFee(open.Exit, false);
                    ApplySwap(open, fill);
                }
                trades.Add(open);
            }
            res.Bars = chart.Length;
            if (chart.Length > 0) { res.FirstMs = chart[0].Time; res.LastMs = chart[chart.Length - 1].Time; }
            res.Rejected = rejectedIds.Count;
            res.LimitAsMarket = asMarketIds.Count;
            res.RollWindows = blocked.Length;
            res.RejectedWindows = rejectedWin.Count;
            if (sizing != null) { res.SkippedRisk = sizing.SkippedRisk - skipped0; res.SkippedRiskOrders = sizing.SkippedRiskOrders - skippedOrders0; }
            foreach (EmuTrade t in trades) if (t.RollsCrossed > 0) res.RollHeld++;
            log.Add("hotovo: " + trades.Count + " obchodov, nerozhodnutelnych minut " + res.Ambiguous
                    + (res.Rejected > 0 ? ", zamietnutych vstupov pri rolovani " + res.Rejected + " orderov v " + res.RejectedWindows + " oknach" : "")
                    + (res.LimitAsMarket > 0 ? ", limitiek za trhom vyplnenych ako market " + res.LimitAsMarket : "")
                    + (res.RollCancelled > 0 ? ", zrusenych vstupov na prvom bare noveho kontraktu " + res.RollCancelled : "")
                    + (res.SkippedRisk > 0 ? ", vynechanych signalov nad riziko " + res.SkippedRisk + " (" + res.SkippedRiskOrders + " orderov)" : "")
                    + (res.RollHeld > 0 ? ", obchodov drzanych cez roll " + res.RollHeld : "")
                    + (fill != null ? " (fill v2 " + fill.Instrument + ")" : ""));
            res.Log = string.Join("\n", log.ToArray());
            return res;
        }

        /// <summary>Python `rolls.merge`: zoradi a zluci prekryvajuce sa (aj dotykajuce sa) okna [od, do).</summary>
        private static long[][] MergeRanges(long[][] ranges)
        {
            if (ranges == null || ranges.Length == 0) return new long[0][];
            List<long[]> src = new List<long[]>();
            foreach (long[] r in ranges) src.Add(new long[] { r[0], r[1] });
            src.Sort((x, y) => x[0] != y[0] ? x[0].CompareTo(y[0]) : x[1].CompareTo(y[1]));
            List<long[]> outl = new List<long[]>();
            foreach (long[] r in src)
            {
                if (outl.Count > 0 && r[0] <= outl[outl.Count - 1][1])
                    outl[outl.Count - 1][1] = Math.Max(outl[outl.Count - 1][1], r[1]);
                else outl.Add(r);
            }
            return outl.ToArray();
        }

        /// <summary>Python `bisect_right`: prvy index s hodnotou &gt; x.</summary>
        private static int UpperBound(long[] a, long x)
        {
            int lo = 0, hi = a.Length;
            while (lo < hi)
            {
                int mid = (lo + hi) >> 1;
                if (a[mid] <= x) lo = mid + 1; else hi = mid;
            }
            return lo;
        }
    }
}
