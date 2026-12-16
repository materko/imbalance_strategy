// Vstup do nativneho backtestu pre hostitelov mimo .NET (pythonnet, neskor CLI a hyperopt):
// kluc strategie, config a instrument ako JSON (tie iste, co dostava most), 1m data zo suboru
// feather. Vysledok je JSON - obchody s presnymi cenami (G17), pocet barov, nerozhodnutelne minuty.
using System;
using System.Collections.Generic;
using TradeBot.Core;

namespace TradeBot.Backtest
{
    public static class NativeBacktest
    {
        private static readonly object Gate = new object();
        private static readonly Dictionary<string, Candles> Cache = new Dictionary<string, Candles>();

        /// <summary>1m sviecky zo suboru - nacitane raz za proces (hyperopt bezi nad tymi istymi datami).</summary>
        public static Candles LoadM1(string path)
        {
            lock (Gate)
            {
                Candles c;
                if (!Cache.TryGetValue(path, out c))
                {
                    // pracovny proces zije dlho a striedaju sa v nom trhy - viac ako styri subory nedrzi
                    if (Cache.Count >= 4) { Cache.Clear(); Prepared.Clear(); PreparedOrder.Clear(); }
                    c = Feather.ReadCandles(path);
                    Cache[path] = c;
                }
                return c;
            }
        }

        public static void ClearCache() { lock (Gate) { Cache.Clear(); Prepared.Clear(); PreparedOrder.Clear(); } }

        private static readonly Dictionary<string, EmuData> Prepared = new Dictionary<string, EmuData>();
        /// <summary>Poradie pouzitia `Prepared` (najstarsie vpredu) - vyhadzuje sa po jednom, nie vsetko naraz.</summary>
        private static readonly LinkedList<string> PreparedOrder = new LinkedList<string>();
        /// <summary>Kolko pripravenych okien proces drzi (~30 MB/rok s 1m detailom, krat pocet jadier) - hyperopt
        /// s 5 oknami a 2 TF ich potrebuje 10; `TRADEBOT_NATIVE_PREPARED` to zmeni (audit N-CS-5).</summary>
        private static readonly int PreparedMax = PreparedLimit();

        private static int PreparedLimit()
        {
            int n;
            string raw = Environment.GetEnvironmentVariable("TRADEBOT_NATIVE_PREPARED");
            return int.TryParse(raw, out n) && n > 0 ? n : 12;
        }

        /// <summary>Data pre graf a okno, pripravene raz za proces (hyperopt: tie iste pre kazdu epochu;
        /// overenie: jedno na kazde referencne okno). Kluc je subor, TF a okno.</summary>
        public static EmuData PrepareCached(string m1Path, int chartTf, long fromMs, long toMs)
        {
            string key = m1Path + "|" + chartTf + "|" + fromMs + "|" + toMs;
            Candles m1 = LoadM1(m1Path);
            lock (Gate)
            {
                EmuData d;
                if (Prepared.TryGetValue(key, out d))
                {
                    PreparedOrder.Remove(key);
                    PreparedOrder.AddLast(key);
                    return d;
                }
                while (Prepared.Count >= PreparedMax && PreparedOrder.Count > 0)
                {
                    Prepared.Remove(PreparedOrder.First.Value);   // najdlhsie nepouzite okno
                    PreparedOrder.RemoveFirst();
                }
                d = EmuData.Prepare(m1, chartTf, fromMs < 0 ? long.MinValue : fromMs, toMs < 0 ? long.MaxValue : toMs);
                Prepared[key] = d;
                PreparedOrder.AddLast(key);
                return d;
            }
        }

        /// <summary>Jeden beh nad datami z `PrepareCached` - pracovny proces (`TradeBot.Host.exe`, op `backtest`).</summary>
        public static string RunCachedJson(string key, string configJson, string instrumentJson, string m1Path, int chartTf,
                                           long fromMs, long toMs, double fee)
        {
            EmuData data = PrepareCached(m1Path, chartTf, fromMs, toMs);
            Dictionary<string, object> config = Json.ParseObject(configJson);
            Dictionary<string, object> instDict = Json.ParseObject(instrumentJson);
            InstrumentSpec inst = InstrumentSpec.FromJson(instDict);
            FillV2 fill = FillV2.FromJson(Json.Get(instDict, "fill") as Dictionary<string, object>);
            long[][] blocked = Blocked(instDict);
            long[] rollStart;
            double[] rollJump;
            RollPoints(instDict, out rollStart, out rollJump);
            IEngine engine = EngineRegistry.Create(key, config, inst, chartTf);
            return ToJson(McEmulator.Run(engine, config, data, fee, fill, blocked, rollStart, rollJump));
        }

        /// <summary>`fromMs`/`toMs` &lt; 0 = bez hranice (ako prazdna strana timerange).</summary>
        public static EmuResult Run(string key, string configJson, string instrumentJson, Candles m1, int chartTf,
                                    long fromMs, long toMs, double fee)
        {
            Dictionary<string, object> config = Json.ParseObject(configJson);
            Dictionary<string, object> instDict = Json.ParseObject(instrumentJson);
            InstrumentSpec inst = InstrumentSpec.FromJson(instDict);
            FillV2 fill = FillV2.FromJson(Json.Get(instDict, "fill") as Dictionary<string, object>);
            long[][] blocked = Blocked(instDict);
            IEngine engine = EngineRegistry.Create(key, config, inst, chartTf);
            long[] rollStart;
            double[] rollJump;
            RollPoints(instDict, out rollStart, out rollJump);
            return McEmulator.Run(engine, config, EmuData.Prepare(m1, chartTf, fromMs < 0 ? long.MinValue : fromMs,
                                  toMs < 0 ? long.MaxValue : toMs), fee, fill, blocked, rollStart, rollJump);
        }

        /// <summary>Dávka behov tej istej strategie nad tymi istymi datami - kazdy config na jednom vlakne
        /// (`threads` &lt;= 0 = vsetky jadra). Data sa pripravia raz, engine ma kazdy beh vlastny. Vrati JSON
        /// vysledku na kazdy config v tom istom poradi; beh, ktory spadne, vrati `{"error": "..."}`.</summary>
        public static string[] RunBatchJson(string key, string[] configJsons, string instrumentJson, string m1Path,
                                            int chartTf, long fromMs, long toMs, double fee, int threads)
        {
            EmuData data = PrepareCached(m1Path, chartTf, fromMs, toMs);
            Dictionary<string, object> instDict = Json.ParseObject(instrumentJson);
            InstrumentSpec inst = InstrumentSpec.FromJson(instDict);
            FillV2 fill = FillV2.FromJson(Json.Get(instDict, "fill") as Dictionary<string, object>);
            long[][] blocked = Blocked(instDict);
            long[] rollStart;
            double[] rollJump;
            RollPoints(instDict, out rollStart, out rollJump);
            string[] results = new string[configJsons.Length];
            int next = -1;
            int workers = threads > 0 ? threads : Environment.ProcessorCount;
            workers = Math.Max(1, Math.Min(workers, configJsons.Length));
            System.Threading.Thread[] pool = new System.Threading.Thread[workers];
            for (int w = 0; w < workers; w++)
            {
                pool[w] = new System.Threading.Thread(delegate ()
                {
                    while (true)
                    {
                        int i = System.Threading.Interlocked.Increment(ref next);
                        if (i >= configJsons.Length) return;
                        try
                        {
                            Dictionary<string, object> config = Json.ParseObject(configJsons[i]);
                            IEngine engine = EngineRegistry.Create(key, config, inst, chartTf);
                            results[i] = ToJson(McEmulator.Run(engine, config, data, fee, fill, blocked, rollStart, rollJump));
                        }
                        catch (Exception e)
                        {
                            JsonWriter w2 = new JsonWriter();
                            w2.BeginObject().Key("error").Value(e.GetType().Name + ": " + e.Message).EndObject();
                            results[i] = w2.ToString();
                        }
                    }
                }, 64 * 1024 * 1024);
                pool[w].IsBackground = true;
                pool[w].Start();
            }
            foreach (System.Threading.Thread t in pool) t.Join();
            return results;
        }

        public static string RunFileJson(string key, string configJson, string instrumentJson, string m1Path, int chartTf,
                                         long fromMs, long toMs, double fee)
        {
            return ToJson(Run(key, configJson, instrumentJson, LoadM1(m1Path), chartTf, fromMs, toMs, fee));
        }

        /// <summary>Kluc `blocked` JSON instrumentu: [[od, do], ...] v ms (okna bez plnenia vstupu, rolovanie).</summary>
        private static long[][] Blocked(Dictionary<string, object> inst)
        {
            List<object> raw = Json.Get(inst, "blocked") as List<object>;
            if (raw == null || raw.Count == 0) return null;
            List<long[]> out_ = new List<long[]>();
            foreach (object o in raw)
            {
                List<object> p = o as List<object>;
                if (p != null && p.Count == 2) out_.Add(new long[] { Convert.ToInt64(p[0]), Convert.ToInt64(p[1]) });
            }
            out_.Sort(delegate(long[] a, long[] b) { return a[0].CompareTo(b[0]); });
            return out_.ToArray();
        }

        /// <summary>Kluc `roll_points` JSON instrumentu: [[od_ms, "skok ako 16 hex cislic bitov double"], ...] vzostupne
        /// (Python `rolls.roll_points`, `tester.native.instrument_json`); bez kluca null = bez back-adjustu (U5.2).</summary>
        private static void RollPoints(Dictionary<string, object> inst, out long[] start, out double[] jump)
        {
            start = null;
            jump = null;
            List<object> raw = Json.Get(inst, "roll_points") as List<object>;
            if (raw == null || raw.Count == 0) return;
            start = new long[raw.Count];
            jump = new double[raw.Count];
            for (int i = 0; i < raw.Count; i++)
            {
                List<object> p = raw[i] as List<object>;
                if (p == null || p.Count != 2) throw new ArgumentException("roll_points: prvok musi byt [od_ms, skok]");
                start[i] = Convert.ToInt64(p[0]);
                jump[i] = BitConverter.Int64BitsToDouble(long.Parse((string)p[1], System.Globalization.NumberStyles.HexNumber,
                                                                     System.Globalization.CultureInfo.InvariantCulture));
            }
        }

        public static string ToJson(EmuResult r)
        {
            JsonWriter w = new JsonWriter();
            w.BeginObject();
            w.Key("bars").Value(r.Bars).Key("ambiguous").Value(r.Ambiguous).Key("rejected").Value(r.Rejected)
             .Key("limit_as_market").Value(r.LimitAsMarket).Key("roll_windows").Value(r.RollWindows)
             .Key("rejected_windows").Value(r.RejectedWindows)
             .Key("roll_cancelled").Value(r.RollCancelled).Key("skipped_risk").Value(r.SkippedRisk)
             .Key("skipped_risk_orders").Value(r.SkippedRiskOrders).Key("roll_held").Value(r.RollHeld);
            w.Key("first_ms").Value(r.FirstMs).Key("last_ms").Value(r.LastMs);
            w.Key("first_close").Value(double.IsNaN(r.FirstClose) ? (double?)null : r.FirstClose);
            w.Key("last_close").Value(double.IsNaN(r.LastClose) ? (double?)null : r.LastClose);
            w.Key("log").Value(r.Log);
            w.Key("daily").BeginArray();
            foreach (KeyValuePair<long, double> d in r.Daily) w.BeginArray().Value(d.Key).Value(d.Value).EndArray();
            w.EndArray();
            w.Key("trades").BeginArray();
            foreach (EmuTrade t in r.Trades)
            {
                w.BeginObject();
                w.Key("order_id").Value(t.OrderId).Key("dir").Value((int)t.Direction).Key("qty").Value(t.Qty);
                w.Key("entry").Value(t.Entry).Key("open_ms").Value(t.OpenMs);
                w.Key("stop_initial").Value(t.StopInitial).Key("take_profit").Value(t.TakeProfit);
                w.Key("market").Value(t.Market).Key("stop_last").Value(t.StopLast);
                w.Key("exit").Value(t.Exit).Key("close_ms").Value(t.CloseMs).Key("reason").Value(t.Reason);
                w.Key("max_price").Value(t.MaxPrice).Key("min_price").Value(t.MinPrice);
                if (!double.IsNaN(t.FeeOpen)) w.Key("fee_open").Value(t.FeeOpen);
                if (!double.IsNaN(t.FeeClose)) w.Key("fee_close").Value(t.FeeClose);
                if (t.ExtraCost != 0) w.Key("extra_cost").Value(t.ExtraCost);
                w.EndObject();
            }
            w.EndArray();
            w.EndObject();
            return w.ToString();
        }
    }
}
