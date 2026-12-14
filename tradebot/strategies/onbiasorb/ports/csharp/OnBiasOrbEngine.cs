// `OnBiasOrbEngine` - Overnight Bias ORB s jadrom v C#. Zrkadlo `tradebot/strategies/onbiasorb/engine.py`; s Python
// enginom sa porovnava bar po bare, na rovnost (ordery, kresby, koniec seansy). Casy CT (America/Chicago):
//   1. overnight range: high/low od onStartHHMM do rthHHMM,
//   2. prvy bar o rthHHMM alebo neskor: poloha jeho openu v overnight range (horna tretina = long, dolna = short,
//      stred = bez obchodu); ten bar je opening range,
//   3. signal: zavretie nad high / pod low rangu v smere biasu, ADX > adxMin, bar sa zatvara v minEntryHHMM
//      alebo neskor a pred exitHHMM, jeden obchod denne; SL = slPct % priemerneho ATR, TP = rr x SL,
//   4. casovy exit na zavreti baru, ktory sa zatvara v exitHHMM alebo neskor (pred 16:00 CT).
// Priemerny ATR je ten isty ako vo Volt Break (`TradeBot.Strategies.VoltBreakNet.SessionAvgAtr`), ADX je `Dmi` z IBSNet.
// Priemer ATR a ADX dostanu predhistoriu z dat pred behom (prehraju sa bary grafu bez obchodov). Engine je CISTY.
using System;
using System.Collections.Generic;
using System.Globalization;
using TradeBot.Core;
using TradeBot.Strategies.IbsNet;
using TradeBot.Strategies.VoltBreakNet;

namespace TradeBot.Strategies.OnBiasOrbNet
{
    [TradeBotEngine("onbiasorbnet", "Overnight Bias ORB (C# jadro)")]
    public sealed class OnBiasOrbEngine : IEngine, IConfigured
    {
        private const string Ct = "America/Chicago";
        private const string LongColor = "#10b981";
        private const string ShortColor = "#ef4444";
        private const string GrayColor = "#9ca3af";
        private const int BoxBars = 8;
        private static readonly DateTime Epoch = new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc);

        private readonly OnBiasOrbConfig _cfg;
        public object Settings { get { return _cfg; } }
        private readonly InstrumentSpec _inst;
        private readonly int _tf;
        private readonly long _stepMs;
        private readonly TimeZoneInfo _zone;
        private readonly int _onS, _rth, _ex, _minEntry;
        private readonly SessionAvgAtr _sessAtr;
        private readonly DailyAvgAtr _dailyAtr;
        private readonly Dmi _dmi;
        private readonly Warmup _warmup;
        private readonly int _requiredHistory;
        public readonly BarHistory History;

        private bool _hasPrevMin;
        private int _prevMin;
        private bool _hasPrevDay;
        private DateTime _prevDay;
        private bool _prevInOn;
        private double? _onH, _onL;
        private long? _onStartMs;
        private double? _orH, _orL;
        private int _bias;
        private bool _tradedToday;

        public OnBiasOrbEngine(Dictionary<string, object> config, InstrumentSpec inst, int chartTfMinutes)
            : this(OnBiasOrbConfig.FromDict(config), inst, chartTfMinutes)
        {
        }

        public OnBiasOrbEngine(OnBiasOrbConfig cfg, InstrumentSpec inst, int chartTfMinutes)
        {
            _cfg = cfg;
            _inst = inst;
            _tf = Math.Max(1, chartTfMinutes);
            _stepMs = _tf * 60000L;
            _zone = TimeZones.Get(Ct);
            _onS = OnBiasOrbConfig.HhmmMinutes(cfg.onStartHHMM);
            _rth = OnBiasOrbConfig.HhmmMinutes(cfg.rthHHMM);
            _ex = OnBiasOrbConfig.HhmmMinutes(cfg.exitHHMM);
            _minEntry = OnBiasOrbConfig.HhmmMinutes(cfg.minEntryHHMM);
            _sessAtr = new SessionAvgAtr(cfg.atrLen, cfg.avgLen);
            _dailyAtr = new DailyAvgAtr(cfg.atrLen, cfg.avgLen);
            _dmi = new Dmi(cfg.adxLen, cfg.adxLen);
            _warmup = new Warmup(_tf).Add("ADX " + cfg.adxLen.ToString(CultureInfo.InvariantCulture), _dmi.WarmupBars);
            _warmup.AddSeeded("ATR " + cfg.atrLen.ToString(CultureInfo.InvariantCulture) + " za " +
                              cfg.avgLen.ToString(CultureInfo.InvariantCulture) + " seáns",
                              SeedSessions(cfg) * 1380 / _tf, _tf, Seed);
            _requiredHistory = _warmup.ChartBars;
            History = new BarHistory(8, 14);
        }

        /// <summary>Rozbeh RMA, kym vaha startu neklesne pod 0,01 %, + okno priemeru + rezerva (`_seed_sessions`).</summary>
        private static int SeedSessions(OnBiasOrbConfig cfg)
        {
            int n = Math.Max(1, cfg.atrLen);
            double alpha = 1.0 / n;
            int decay = alpha >= 1.0 ? 0 : (int)Math.Ceiling(Math.Log(0.0001) / Math.Log(1.0 - alpha));
            return n + decay + cfg.avgLen + 2;
        }

        public InstrumentSpec Inst { get { return _inst; } }
        public int ChartTfMinutes { get { return _tf; } }
        public int RequiredHistory { get { return _requiredHistory; } }
        public Warmup Warmup { get { return _warmup; } }
        public IHtfFeeder CreateHtfFeeder() { return null; }
        public List<DrawCommand> FinalDrawings(Bar bar) { return new List<DrawCommand>(); }

        public Dictionary<string, double> Stats()
        {
            Dictionary<string, double> s = new Dictionary<string, double>();
            s["leverage"] = _cfg.leverage;
            return s;
        }

        private double? AvgAtr { get { return _cfg.atrSource == OnBiasOrbConfig.AtrDaily ? _dailyAtr.Value : _sessAtr.Value; } }

        private bool InOvernight(int m)
        {
            if (_onS < _rth) return _onS <= m && m < _rth;
            return m >= _onS || m < _rth;
        }

        private void Seed(IList<Bar> closed, Bar partial)
        {
            foreach (Bar b in closed)
            {
                MarketContext ctx = new MarketContext();
                ctx.InTradeWindow = true;
                OnBar(b, null, ctx);
            }
        }

        /// <summary>Prvy bar noveho kontraktu (`MarketContext.RollJump`, U5.2): historia barov, priemer ATR, DMI,
        /// nocny range a opening range krat skok. Python `OnBiasOrbEngine.roll`.</summary>
        public void Roll(double jump)
        {
            History.Roll(jump);
            _sessAtr.Roll(jump);
            _dailyAtr.Roll(jump);
            _dmi.Roll(jump);
            if (_onH.HasValue) _onH = _onH.Value * jump;
            if (_onL.HasValue) _onL = _onL.Value * jump;
            if (_orH.HasValue) _orH = _orH.Value * jump;
            if (_orL.HasValue) _orL = _orL.Value * jump;
        }

        public EngineOutput OnBar(Bar bar, HtfWindow htf, MarketContext ctx)
        {
            if (ctx == null)
            {
                ctx = new MarketContext();
                ctx.InTradeWindow = true;
            }
            OnBiasOrbConfig cfg = _cfg;
            EngineOutput o = new EngineOutput();
            if (ctx.RollJump != 1.0) Roll(ctx.RollJump);
            History.Append(bar);
            int idx = History.BarIndex;
            DateTime local = TimeZoneInfo.ConvertTimeFromUtc(Epoch.AddMilliseconds(bar.Time), _zone);
            DateTime closeLocal = TimeZoneInfo.ConvertTimeFromUtc(Epoch.AddMilliseconds(bar.Time + _stepMs), _zone);
            int barMin = local.Hour * 60 + local.Minute;
            int closeMin = closeLocal.Hour * 60 + closeLocal.Minute;
            DateTime day = local.Date;
            bool newDay = !_hasPrevDay || day != _prevDay;

            _sessAtr.Push(bar, barMin);
            _dailyAtr.Push(bar, local);
            double? adx = _dmi.Push(bar);

            bool inOn = InOvernight(barMin);
            bool rthStart = barMin >= _rth && (newDay || (_hasPrevMin && _prevMin < _rth));
            if (inOn && !_prevInOn)
            {
                _onH = bar.High;
                _onL = bar.Low;
                _onStartMs = bar.Time;
            }
            else if (inOn && _onH.HasValue)
            {
                _onH = Math.Max(_onH.Value, bar.High);
                _onL = Math.Min(_onL.Value, bar.Low);
            }

            if (rthStart)
            {
                double pos = 0.5;
                if (_onH.HasValue)
                {
                    double rng = _onH.Value - _onL.Value;
                    if (rng > 0) pos = (bar.Open - _onL.Value) / rng;
                }
                _bias = pos > 2.0 / 3.0 ? 1 : pos < 1.0 / 3.0 ? -1 : 0;
                _orH = bar.High;
                _orL = bar.Low;
                _tradedToday = false;
                o.Drawings.AddRange(DrawDay(bar));
            }

            bool afterOr = barMin >= _rth + 15 && closeMin >= _minEntry && closeMin < _ex;
            bool flat = ctx.PositionSize == 0.0;
            bool adxOk = adx.HasValue && adx.Value > cfg.adxMin;
            Direction? direction = null;
            if (afterOr && flat && !_tradedToday && adxOk && _orH.HasValue)
            {
                if (_bias == 1 && bar.Close > _orH.Value) direction = Direction.Long;
                else if (_bias == -1 && bar.Close < _orL.Value) direction = Direction.Short;
            }
            if (direction.HasValue)
            {
                TradePlan plan = Plan(bar, direction.Value);
                if (plan != null)
                {
                    _tradedToday = true;
                    bool lng = direction.Value == Direction.Long;
                    OrderIntent intent = new OrderIntent(OrderAction.Entry, "ob:" + idx.ToString(CultureInfo.InvariantCulture), idx,
                                                         "prerazenie opening rangu v smere biasu (" + (lng ? "long" : "short") + ")");
                    intent.Direction = direction.Value;
                    intent.Plan = plan;
                    intent.OrderType = OrderType.Market;
                    o.Orders.Add(intent);
                    DrawLabel label = new DrawLabel(OnBiasOrbKinds.Entry, bar.Time, lng ? bar.Low : bar.High,
                                                    lng ? "LONG" : "SHORT", "#ffffff");
                    label.Style = lng ? LabelStyles.Up : LabelStyles.Down;
                    label.Above = !lng;
                    label.BgColor = lng ? LongColor : ShortColor;
                    label.ObjId = "ob_entry." + bar.Time.ToString(CultureInfo.InvariantCulture);
                    o.Drawings.Add(label);
                    o.Drawings.Add(Box(bar, DrawKinds.TpBox, plan.TakeProfit, plan.Entry, LongColor));
                    o.Drawings.Add(Box(bar, DrawKinds.SlBox, plan.StopLoss, plan.Entry, ShortColor));
                }
            }

            if (cfg.useTimeExit && !flat && closeMin >= _ex && barMin < SessionAvgAtr.SessionEndMin)
            {
                o.CloseSession = true;
                List<string> ids = new List<string>(ctx.OpenOrderIds);
                ids.Sort(StringComparer.Ordinal);
                foreach (string orderId in ids)
                    o.Orders.Add(new OrderIntent(OrderAction.Close, orderId, idx, "časový exit"));
            }

            _hasPrevMin = true;
            _prevMin = barMin;
            _hasPrevDay = true;
            _prevDay = day;
            _prevInOn = inOn;
            return o;
        }

        private TradePlan Plan(Bar bar, Direction direction)
        {
            OnBiasOrbConfig cfg = _cfg;
            double? avg = AvgAtr;
            if (!avg.HasValue) return null;          // Pine by vstupil bez stopu; bez ATR sa tu neobchoduje
            double sl = cfg.slPct / 100.0 * avg.Value;
            if (sl < _inst.TickSize * 2) return null;
            bool lng = direction == Direction.Long;
            double entry = bar.Close;
            double stop = lng ? entry - sl : entry + sl;
            double take = lng ? entry + sl * cfg.rr : entry - sl * cfg.rr;
            double q = cfg.riskDollar > 0 ? (cfg.legacyPineSizing ? 1.0 : _inst.QtyForRisk(cfg.riskDollar, sl)) : 1.0;
            if (q <= 0) q = _inst.MinQty != 0 ? _inst.MinQty : 1.0;
            return new TradePlan(direction, _inst.RoundPrice(entry), _inst.RoundPrice(stop), _inst.RoundPrice(take), q, sl, null);
        }

        private List<DrawCommand> DrawDay(Bar bar)
        {
            List<DrawCommand> cmds = new List<DrawCommand>();
            if (!_cfg.showLevels) return cmds;
            long right = bar.Time + (_ex - _rth) * 60000L;
            string t = bar.Time.ToString(CultureInfo.InvariantCulture);
            if (_onH.HasValue && _onStartMs.HasValue)
            {
                const string color = "#14b8a6";
                DrawBox on = new DrawBox(OnBiasOrbKinds.Overnight, _onStartMs.Value, _onH.Value, bar.Time, _onL.Value, color);
                on.FillColor = color + "14";
                on.BorderWidth = 1;
                on.ObjId = "ob_on." + t;
                cmds.Add(on);
                string[] keys = { "top", "bot" };
                double[] fracs = { 2.0 / 3.0, 1.0 / 3.0 };
                for (int i = 0; i < 2; i++)
                {
                    double y = _onL.Value + (_onH.Value - _onL.Value) * fracs[i];
                    DrawLine line = new DrawLine(OnBiasOrbKinds.Thirds, _onStartMs.Value, y, right, y, GrayColor);
                    line.ObjId = "ob_" + keys[i] + "." + t;
                    cmds.Add(line);
                }
            }
            string biasColor = _bias == 1 ? LongColor : _bias == -1 ? ShortColor : GrayColor;
            DrawBox or = new DrawBox(OnBiasOrbKinds.Range, bar.Time, bar.High, right, bar.Low, "#f59e0b");
            or.FillColor = biasColor + "18";
            or.BorderWidth = 1;
            or.ObjId = "ob_or." + t;
            or.Text = _bias == 1 ? "bias LONG" : _bias == -1 ? "bias SHORT" : "bez biasu";
            cmds.Add(or);
            return cmds;
        }

        private DrawBox Box(Bar bar, string kind, double price, double entry, string color)
        {
            DrawBox box = new DrawBox(kind, bar.Time, Math.Max(entry, price), bar.Time + BoxBars * _stepMs, Math.Min(entry, price), color);
            box.FillColor = color + "40";
            box.BorderWidth = 0;
            box.ObjId = "ob" + bar.Time.ToString(CultureInfo.InvariantCulture) + "." + kind;
            return box;
        }
    }
}
