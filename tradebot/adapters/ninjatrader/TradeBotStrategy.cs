// Adapter NinjaTrader 8 nad C# jadrom TradeBota - genericka NinjaScript strategia.
//
// Vie spustit KAZDU strategiu, ktorej jadro je v C# (trieda s `[TradeBotEngine("kluc")]` nad
// `TradeBot.Core.IEngine`); konkretnu strategiu nepozna menom. Strategia pre graf je tenky potomok,
// ktory povie len kluc enginu (sablony v `tradebot/strategies/<kľúč>/platforms/ninjatrader/`, napr. `IBSNet.cs`).
//
// Delba prace je rovnaka ako vo Freqtrade a MultiCharts adapteri:
//   engine  - na kazdom UZAVRETOM bare grafu povie, co chce (ENTRY / CANCEL / CLOSE, kresby),
//   adapter - povie enginu, co sa deje u brokera (pozicia, vyplnene ordery, denny limit vyhier)
//             a jeho zamery premeni na NinjaTrader ordery (managed approach).
//
// Cas: engine pracuje s casom OTVORENIA baru v ms UTC; NinjaTrader znackuje bar casom ZATVORENIA
// v pasme z Tools > Options > General. Prepocet je na jednom mieste (`BarOpenMs`).
//
// Live telemetria (docs/LIVE.md): mimo Strategy Analyzera pise adapter bary, zamery, kresby a vyplnenia
// do JSONL spoolu `Documents\NinjaTrader 8\TradeBot\spool\<instancia>\` (`TB.LiveSpool`); agent hubu
// ho odtial posiela do webapp. Chyba spoolu strategiu nezhodi - vypise sa raz do Output a obchoduje sa dalej.
//
// Ovladanie na dialku (docs/LIVE.md, faza 2): `Documents\NinjaTrader 8\TradeBot\control\<instancia>.json`
// s `mode` (enabled / paused / flatten) a `profile`. Subor sa cita podla mtime kazde 2 s
// (System.Timers.Timer -> TriggerCustomEvent, nech praca bezi vo vlakne strategie) a pri kazdom bare.
// Zmena profilu sa aplikuje, az ked je strategia flat; novy engine NEMA predhistoriu (NinjaTrader
// strategii historiu znova neprehra) a informativny TF sa zmenit neda (seria je pridana v Configure).
#region Using declarations
using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.ComponentModel.DataAnnotations;
using System.Globalization;
using System.IO;
using System.Windows;
using System.Windows.Media;
using NinjaTrader.Cbi;
using NinjaTrader.Data;
using NinjaTrader.Gui;
using NinjaTrader.Gui.Tools;
using NinjaTrader.NinjaScript;
using NinjaTrader.NinjaScript.DrawingTools;
using TB = TradeBot.Core;
#endregion

namespace NinjaTrader.NinjaScript.Strategies
{
    public abstract class TradeBotStrategy : Strategy
    {
        /// <summary>Kluc C# enginu - `[TradeBotEngine("...")]` na triede strategie v jadre.</summary>
        protected abstract string EngineKey { get; }

        /// <summary>Profil, ked pouzivatel ziadny nezada (nazov suboru bez .json v adresari profilov).</summary>
        protected virtual string DefaultProfile { get { return ""; } }

        private sealed class Tracked
        {
            public TB.OrderIntent Intent;
            public Order Entry;
            public bool Filled;
            public int OpenQty;
            /// <summary>najlepsia cena od vyplnenia (vstup trailingu)</summary>
            public double? Extreme;
            public double LastStop;
            /// <summary>Kontrola rizika po fille uz poslala zatvorenie (39 C10) a na kolko kontraktov - dalsi ciastocny
            /// fill posle von len svoj prirastok, nie znova cely objem.</summary>
            public bool RiskClosing;
            public int RiskClosedQty;
            /// <summary>Risk close: pozicia je zavreta, zaznam caka na zrusenie / vyplnenie zvysku vstupu (39 C12).</summary>
            public bool AwaitEntryEnd;
            /// <summary>Den (UTC), v ktorom pocas risk close vyplnil TP so ziskom - vyhra sa zarata raz pri skonceni
            /// obchodu, hoci posledny vystup je tb_close (39 C1, kolo 5).</summary>
            public string TpWinDay;
            /// <summary>Odlozeny vstup: engine ho chce, ale bezi pozicia, takze u brokera nie je (Pine `pyramiding=0`).</summary>
            public bool Parked;
            /// <summary>Od kedy pozicia nema zivy SL (UTC; V2 U1.3: po 5 s zavriet trhom).</summary>
            public DateTime NoStopFirst;
            /// <summary>Kurz pri odoslani vstupu a trhoveho zatvorenia (V2 U2) - do `fill` ako sb/sa/st.</summary>
            public double SendBid, SendAsk, CloseBid, CloseAsk;
            public long SendQuoteMs, CloseQuoteMs;
        }

        private static readonly DateTime Epoch = new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc);

        private TB.IEngine _engine;
        private TB.IHtfFeeder _htf;
        private int _htfSeries = -1;
        /// <summary>Seria, na ktoru sa posielaju ordery (0 = graf, inak jemna seria na plnenie).</summary>
        private int _fillSeries;
        private int _chartTfMinutes;
        private long _stepMs;
        private int _maxDailyWins;
        private readonly Dictionary<string, Tracked> _orders = new Dictionary<string, Tracked>();
        private int _staleLogged;
        /// <summary>UTC den -> pocet obchodov zavretych v zisku (Pine `dailyWinsCount`).</summary>
        private readonly Dictionary<string, int> _dailyWins = new Dictionary<string, int>();
        /// <summary>To iste, ako to bolo na konci predosleho baru - limit plati az od DALSIEHO baru.</summary>
        private readonly Dictionary<string, int> _dailyWinsSeen = new Dictionary<string, int>();
        private TB.DrawRegistry _registry = new TB.DrawRegistry();
        private readonly Dictionary<string, Brush> _brushes = new Dictionary<string, Brush>();
        private StreamWriter _export;
        private Dictionary<string, object> _config;
        private TB.LiveSpool _spool;
        private bool _spoolErrorPrinted;
        // diagnostika behu: kolko barov adapter naozaj dostal (malo barov = ziadne zony, ziadne ordery)
        private int _chartBars, _htfBars;
        private long _firstBarMs, _lastBarMs;
        /// <summary>Bary grafu, ktore dostal AKTUALNY engine - po vymene profilu zacina od nuly (bez predhistorie).</summary>
        private int _engineBars;

        // ovladanie cez control subor (docs/LIVE.md, faza 2)
        private string _controlPath;
        private DateTime _controlMtime = DateTime.MinValue;
        private bool _controlSeen;
        private string _controlMode = "enabled";
        /// <summary>Profil, z ktoreho je postaveny aktualny engine (nazov alebo cesta, ako v parametri).</summary>
        private string _controlProfile;
        /// <summary>Profil z control suboru, ktory caka, kym bude strategia flat.</summary>
        private string _pendingProfile;
        private bool _pendingLogged;
        private int _controlEvents;
        private System.Timers.Timer _controlTimer;
        private bool _controlTickQueued;
        private bool _brokerErrLogged;   // chyba pozicie uctu do telemetrie sa vypise raz
        /// <summary>Denny stop uctu (docs/DAILY_STOP.md); null = vypnuty alebo Strategy Analyzer.</summary>
        private TB.DailyStopRule _dailyStopRule;
        private TB.DailyStop _dailyStop;
        /// <summary>Ucet je dnes zastaveny - nove vstupy sa neposielaju, otvorene sa zatvoria.</summary>
        private bool _dailyStopped;
        private DateTime _dailyStopFlattenAt = DateTime.MinValue;

        // ------------------------------------------------------------------ //
        // Parametre strategie v NinjaTraderi
        // ------------------------------------------------------------------ //

        [NinjaScriptProperty]
        [Display(Name = "Profil", Description = "Nazov profilu (JSON v Documents\\NinjaTrader 8\\TradeBot\\profiles) alebo cela cesta k suboru. Prazdne = predvoleny profil strategie.", GroupName = "TradeBot", Order = 1)]
        public string Profile { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Kreslit objekty", Description = "Zony, TP/SL boxy, stitky a ciary z enginu.", GroupName = "TradeBot", Order = 2)]
        public bool ShowDrawings { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Kreslit pozadie seans", Description = "Pas pozadia na kazdom bare seansy - na dlhej historii spomaluje graf.", GroupName = "TradeBot", Order = 3)]
        public bool ShowSessionBackground { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Vypisovat udalosti", Description = "Prechody stavov a ordery do okna Output.", GroupName = "TradeBot", Order = 4)]
        public bool LogEvents { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Exportovat signaly", Description = "Zamery enginu (ENTRY/CANCEL/CLOSE) a prechody stavov do CSV v Documents/NinjaTrader 8/TradeBot/logs - na porovnanie s behom v Testeri.", GroupName = "TradeBot", Order = 5)]
        public bool ExportSignals { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Live telemetria", Description = "Bary, zamery enginu, kresby a vyplnenia do JSONL spoolu v Documents\\NinjaTrader 8\\TradeBot\\spool (docs/LIVE.md) - agent hubu ich posiela do webapp, karta Live. V Strategy Analyzeri sa nepise.", GroupName = "TradeBot", Order = 7)]
        public bool LiveTelemetry { get; set; }

        [NinjaScriptProperty]
        [Range(0, 60)]
        [Display(Name = "Detail plnenia (min)", Description = "Ordery sa plnia na barovej serii s tymto poctom minut (1 = ako --timeframe-detail 1m v Testeri). NinjaTrader volbu Order fill resolution = High pre strategie s viac seriami nepovoli, preto si jemnu seriu pridava strategia sama; v Strategy Analyzeri nechaj Standard. 0 = plnit na baroch grafu.", GroupName = "TradeBot", Order = 6)]
        public int FillDetailMinutes { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Denny stop uctu", Description = "Ked equity uctu (NetLiquidation, s otvorenymi obchodmi) klesne o zadane % pod equity zo zaciatku obchodneho dna, strategia zavrie a zrusi vsetko svoje a do noveho dna neposle ziadny vstup. Stav je spolocny pre vsetky strategie na ucte (docs/DAILY_STOP.md). Len nazivo, nie v Strategy Analyzeri.", GroupName = "Denny stop", Order = 1)]
        public bool DailyStop { get; set; }

        [NinjaScriptProperty]
        [Range(0.01, 99.99)]
        [Display(Name = "Denny stop (%)", Description = "Pokles equity uctu v % od zaciatku obchodneho dna.", GroupName = "Denny stop", Order = 2)]
        public double DailyStopPct { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Pasmo zaciatku dna", Description = "Casove pasmo IANA, v ktorom zacina obchodny den (America/New_York = CME; Europe/Prague = FTMO).", GroupName = "Denny stop", Order = 3)]
        public string DailyStopZone { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Zaciatok dna (HH:MM)", Description = "Kedy v tom pasme zacina novy obchodny den (18:00 = CME, 00:00 = FTMO).", GroupName = "Denny stop", Order = 4)]
        public string DailyStopTime { get; set; }

        [NinjaScriptProperty]
        [Range(0, 100)]
        [Display(Name = "Max. sucasne riziko (%)", Description = "Sucet rizik do SL vsetkych pozicii uctu a noveho obchodu najviac toto % equity, inak sa vstup neposle (SMERNICA V2 U1.2). 0 = vypnute. Len nazivo.", GroupName = "Denny stop", Order = 5)]
        public double MaxOpenRiskPct { get; set; }

        [Range(0, 25)]
        [Display(Name = "Tolerancia po fille (% limitu)", Description = "Kontrola rizika po fille zavrie poziciu az nad Max. sucasne riziko x (1 + toto/100) - rezerva na sklz vstupu a pohyb equity (39 C3). Predvolene 10, najviac 25.", GroupName = "Denny stop", Order = 7)]
        public double PostFillTolPct { get; set; }

        [NinjaScriptProperty]
        [Display(Name = "Skupiny uctov", Description = "Ucty, ktore sa scitavaju (kontrola duplicity pri starte): skupiny nazvov uctov oddelene ';', ucty ',' - napr. APEX1,APEX2;TDF1,TDF2. Ta ista strategia s tym istym profilom na dvoch uctoch skupiny sa nespusti (SMERNICA V2 U1.4).", GroupName = "Denny stop", Order = 6)]
        public string AccountGroups { get; set; }

        // ------------------------------------------------------------------ //

        public static string ProfilesDir
        {
            get { return Path.Combine(NinjaTrader.Core.Globals.UserDataDir, "TradeBot", "profiles"); }
        }

        public static string SpoolDir
        {
            get { return Path.Combine(NinjaTrader.Core.Globals.UserDataDir, "TradeBot", "spool"); }
        }

        public static string ControlDir
        {
            get { return Path.Combine(NinjaTrader.Core.Globals.UserDataDir, "TradeBot", "control"); }
        }

        /// <summary>Profil z parametrov strategie (nazov alebo cesta); prazdne = ziadny profil.</summary>
        private string ParameterProfile
        {
            get { return string.IsNullOrEmpty(Profile) ? DefaultProfile : Profile; }
        }

        /// <summary>Profil sa cita raz (Configure aj DataLoaded ho potrebuju, spool ho pise do `hello`).</summary>
        private Dictionary<string, object> Config()
        {
            if (_config == null) _config = LoadConfig();
            return _config;
        }

        /// <summary>Chyba spoolu strategiu nezhodi: vypise sa raz a spool je dalej no-op.</summary>
        private void SpoolCheck()
        {
            if (_spool == null || !_spool.Broken || _spoolErrorPrinted) return;
            _spoolErrorPrinted = true;
            Print("TradeBot " + EngineKey + ": live telemetria vypnuta - " + _spool.LastError);
        }

        private static string ResolveProfilePath(string name)
        {
            if (string.IsNullOrEmpty(name)) return null;
            if (File.Exists(name)) return name;
            string path = Path.Combine(ProfilesDir, name.EndsWith(".json", StringComparison.OrdinalIgnoreCase) ? name : name + ".json");
            if (!File.Exists(path)) throw new FileNotFoundException("TradeBot: profil '" + name + "' sa nenasiel (hladal som aj " + path + ")");
            return path;
        }

        private static Dictionary<string, object> LoadConfig(string name)
        {
            string path = ResolveProfilePath(name);
            if (path == null) return new Dictionary<string, object>();
            return TB.Json.ParseObject(File.ReadAllText(path));
        }

        private Dictionary<string, object> LoadConfig()
        {
            return LoadConfig(ParameterProfile);
        }

        private TB.InstrumentSpec InstrumentSpec()
        {
            MasterInstrument mi = Instrument.MasterInstrument;
            return new TB.InstrumentSpec(mi.Name, "ninjatrader", mi.TickSize, mi.PointValue, 1.0, 1.0, true);
        }

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Description = "TradeBot - strategia s jadrom v C# (" + EngineKey + ")";
                Calculate = Calculate.OnBarClose;
                EntriesPerDirection = 10;
                EntryHandling = EntryHandling.UniqueEntries;
                IsExitOnSessionCloseStrategy = false;
                IsInstantiatedOnEachOptimizationIteration = true;
                StartBehavior = StartBehavior.WaitUntilFlat;
                TraceOrders = false;
                BarsRequiredToTrade = 1;
                Profile = "";
                ShowDrawings = true;
                ShowSessionBackground = false;
                LogEvents = false;
                ExportSignals = false;
                LiveTelemetry = true;
                FillDetailMinutes = 1;
                DailyStop = true;     // SMERNICA V2 U1: -4 % od 00:00 Europe/Prague, vypnutie len vedome (varovanie pri starte)
                MaxOpenRiskPct = TB.AccountGuard.DefaultMaxOpenRiskPct;
                PostFillTolPct = TB.AccountGuard.DefaultPostFillTolerancePct;
                AccountGroups = "";
                DailyStopPct = TB.DailyStopRule.DefaultPct;
                DailyStopZone = TB.DailyStopRule.DefaultZone;
                DailyStopTime = TB.DailyStopRule.DefaultTime;
            }
            else if (State == State.Configure)
            {
                // Informativny TF sa musi pridat uz tu, kde instrument ani TF grafu este nie su spolahlivo
                // k dispozicii - na zistenie TF staci engine nad zastupnym instrumentom a 1m grafom (kazdy
                // TF je nasobkom 1m); ostry engine vznikne v DataLoaded.
                TB.EngineRegistry.Reset();
                TB.IEngine probe = TB.EngineRegistry.Create(EngineKey, Config(),
                    new TB.InstrumentSpec("probe", "ninjatrader", 0.01, 1.0, 1.0, 1.0, true), 1);
                TB.IHtfFeeder feeder = probe.CreateHtfFeeder();
                int next = 1;
                if (feeder != null)
                {
                    AddDataSeries(BarsPeriodType.Minute, feeder.TfMinutes);
                    _htfSeries = next++;
                }
                // Jemna seria na plnenie orderov - NinjaTrader nahrada za `Order fill resolution = High`,
                // ktoru pre strategie s viac seriami nepovoli. Order poslany na tuto seriu sa plni jej barmi.
                _fillSeries = 0;
                if (FillDetailMinutes > 0)
                {
                    AddDataSeries(BarsPeriodType.Minute, FillDetailMinutes);
                    _fillSeries = next++;
                }
            }
            else if (State == State.DataLoaded)
            {
                if (BarsArray[0].BarsPeriod.BarsPeriodType != BarsPeriodType.Minute)
                    throw new InvalidOperationException("TradeBot: strategia bezi len na minutovom grafe (limity su v baroch)");
                _chartTfMinutes = BarsArray[0].BarsPeriod.Value;
                if (FillDetailMinutes >= _chartTfMinutes) _fillSeries = 0; // jemnejsie nez graf to nie je
                _stepMs = _chartTfMinutes * 60000L;
                _engine = TB.EngineRegistry.Create(EngineKey, Config(), InstrumentSpec(), _chartTfMinutes);
                _htf = _htfSeries >= 0 ? _engine.CreateHtfFeeder() : null;
                Dictionary<string, double> stats = _engine.Stats();
                double wins;
                _maxDailyWins = stats != null && stats.TryGetValue("max_daily_wins", out wins) ? (int)wins : 0;
                if (ExportSignals) OpenExport();
                _controlProfile = ParameterProfile;
                if (LiveTelemetry && !IsInStrategyAnalyzer)
                {
                    _spool = new TB.LiveSpool(SpoolDir, "ninjatrader", Account != null ? Account.Name : "",
                                              Instrument.MasterInstrument.Name, _chartTfMinutes, EngineKey,
                                              ParameterProfile, false, Config(), InstrumentSpec());
                    SpoolCheck();
                    if (!_spool.Broken) Print("TradeBot " + EngineKey + ": live telemetria -> " + _spool.Path);
                }
                Print("TradeBot " + EngineKey + ": TF " + _chartTfMinutes + "m, predhistoria " + _engine.RequiredHistory
                      + " barov (" + (_engine.Warmup != null ? _engine.Warmup.Describe() : "") + "), tick " + Instrument.MasterInstrument.TickSize
                      + ", bod " + Instrument.MasterInstrument.PointValue);
                // politika zlucenia (U5.2 bod 9): pri "Merge non back adjusted" ma rad skok rollu bez RollJump. NinjaScript
                // dava len politiku master instrumentu; globalnu z Tools > Options (UseGlobalSettings) necita. Priznak
                // roll_adjusted je len v Python StrategySpec, preto varovanie pre kazdy engine.
                MergePolicy policy = Instrument.MasterInstrument.MergePolicy;
                if (policy == MergePolicy.MergeNonBackAdjusted)
                {
                    string merge = "TradeBot " + EngineKey + ": POZOR, " + Instrument.FullName + " ma politiku zlucenia Merge non back adjusted"
                                   + " - rad ma skok rollu bez RollJump; nastav Do not merge alebo Merge back adjusted (U5.2)";
                    Print(merge);
                    if (!IsInStrategyAnalyzer) Log(merge, LogLevel.Warning);   // optimalizacia: DataLoaded v kazdej iteracii
                }
                else if (policy == MergePolicy.UseGlobalSettings)
                    Print("TradeBot " + EngineKey + ": " + Instrument.FullName + " berie politiku zlucenia z Tools > Options > Market data"
                          + " - over, ze nie je Merge non back adjusted (U5.2)");
                // control subor: v Strategy Analyzeri sa neovlada nic; nazivo sa precita hned (pred prvym barom
                // je vymena profilu zadarmo - engine este nic nevidel, historia grafu sa prehra do noveho)
                if (!IsInStrategyAnalyzer) ControlInit();
                if (DailyStop && !IsInStrategyAnalyzer)
                {
                    // zle nastavenie = chyba pri starte, nie ticho bez poistky
                    _dailyStopRule = new TB.DailyStopRule(DailyStopPct, DailyStopZone, DailyStopTime);
                    _dailyStop = TB.DailyStop.For(Path.Combine(NinjaTrader.Core.Globals.UserDataDir, "TradeBot", "state"),
                                                  "nt-" + (Account != null ? Account.Name : ""), _dailyStopRule);
                    Print("TradeBot " + EngineKey + ": denny stop uctu " + _dailyStopRule.Describe() + " (" + _dailyStop.Path + ")");
                }
                else if (!IsInStrategyAnalyzer)
                    Print("TradeBot " + EngineKey + ": POZOR, denny stop uctu je vypnuty - ucet nema poistku -4 % (SMERNICA V2 U1)");
                if (!IsInStrategyAnalyzer && TB.AccountGuard.ClampTolerance(PostFillTolPct) != PostFillTolPct)
                    Print("TradeBot " + EngineKey + ": POZOR, Tolerancia po fille " + PostFillTolPct.ToString(CultureInfo.InvariantCulture)
                          + " je mimo 0-25 % - jadro pouzije " + TB.AccountGuard.ClampTolerance(PostFillTolPct).ToString(CultureInfo.InvariantCulture) + " (39 C11)");
                if (!IsInStrategyAnalyzer && Account != null)
                {
                    // duplicita: ta ista strategia s tym istym profilom na inom ucte skupiny - start sa odmietne
                    string group = TB.AccountGuard.GroupOf(Account.Name, "nt-" + Account.Name, AccountGroups);
                    _dupPath = TB.DupLock.PathOf(Path.Combine(NinjaTrader.Core.Globals.UserDataDir, "TradeBot", "state"), group, EngineKey, Profile ?? "");
                    string other;
                    if (!TB.DupLock.Claim(_dupPath, DupOwner(), NowUtcMs(), out other))
                    {
                        _dupPath = null;
                        throw new InvalidOperationException(EngineKey + " s profilom " + Profile + " uz bezi na ucte skupiny " + group + " (" + other
                                                            + ") - start odmietnuty, ucty sa scitavaju (SMERNICA V2 U1.4)");
                    }
                    _dupRefreshAt = DateTime.UtcNow.AddSeconds(30);
                }
            }
            else if (State == State.Realtime)
            {
                // historicke Order objekty v realnom case neplatia - NinjaTrader da ich nastupcov
                foreach (Tracked t in _orders.Values)
                    if (t.Entry != null) t.Entry = GetRealtimeOrder(t.Entry);
                if (_spool != null) { _spool.Realtime = true; SpoolCheck(); }
                SpoolBroker();
                ControlStartTimer();
            }
            else if (State == State.Terminated)
            {
                ControlStopTimer();
                if (_dupPath != null) { TB.DupLock.Release(_dupPath, DupOwner()); _dupPath = null; }
                if (_engine != null)
                    Print("TradeBot " + EngineKey + ": spracovanych " + _chartBars + " barov grafu ("
                          + Epoch.AddMilliseconds(_firstBarMs).ToString("yyyy-MM-dd HH:mm", CultureInfo.InvariantCulture) + " - "
                          + Epoch.AddMilliseconds(_lastBarMs).ToString("yyyy-MM-dd HH:mm", CultureInfo.InvariantCulture) + " UTC), "
                          + _htfBars + " barov informativneho TF"
                          + (_chartBars < _engine.RequiredHistory * 2 ? " - PRILIS MALO DAT: skontroluj obdobie, import a Merge policy (Tools > Options > Market data)" : ""));
                CloseExport();
                CloseSpool();
            }
        }

        /// <summary>`stat` (Engine.Stats() + pocitadla adaptera ako v CSV exporte) a `bye`.</summary>
        private void CloseSpool()
        {
            if (_spool == null) return;
            Dictionary<string, double> stats = new Dictionary<string, double>();
            stats["adapter_chart_bars"] = _chartBars;
            stats["adapter_htf_bars"] = _htfBars;
            stats["adapter_first_bar_ms"] = _firstBarMs;
            stats["adapter_last_bar_ms"] = _lastBarMs;
            if (_engine != null)
            {
                Dictionary<string, double> engineStats = _engine.Stats();
                if (engineStats != null)
                    foreach (KeyValuePair<string, double> kv in engineStats) stats[kv.Key] = kv.Value;
            }
            _spool.Stats(stats);
            _spool.Close("terminated");
            SpoolCheck();
            _spool = null;
        }

        private void SpoolFill(DateTime time, string id, bool entry, string exitName, double price, int quantity)
        {
            SpoolFill(time, id, entry, exitName, price, quantity, "", 0, 0, 0, 0);
        }

        private void SpoolFill(DateTime time, string id, bool entry, string exitName, double price, int quantity,
                               string kind, double req, double sendBid, double sendAsk, long sendMs)
        {
            if (_spool == null) return;
            long ms = ToMs(time);
            // kurz len k fillu, ktory prave prisiel (nie k prehravanym z historie)
            SpoolQuote(Math.Abs(ToMs(NinjaTrader.Core.Globals.Now) - ms) <= 5000);
            _spool.Fill(ms, id, entry, exitName, price, quantity, State == State.Realtime, kind, req, sendBid, sendAsk, sendMs);
            SpoolCheck();
        }

        /// <summary>Posledny bid/ask primarnej serie do spoolu (`LiveSpool.Quote`) - spool ho prilozi k `order` a `fill`
        /// riadkom (spread a sklz pri odoslani aj plneni, docs/LIVE.md). Mimo realtime alebo `live` = false ho zabudne.
        /// Cas kurzu je cas platformy teraz: GetCurrentBid/Ask cas kotacie nedava.</summary>
        private string _dupPath;
        private DateTime _dupRefreshAt;
        private bool _dailyStopOffNoted;

        private string DupOwner() { return "nt-" + (Account != null ? Account.Name : "") + "|" + Environment.MachineName + "|" + NinjaTrader.Core.Globals.UserDataDir; }

        private static long NowUtcMs() { return (long)Math.Round((DateTime.UtcNow - Epoch).TotalMilliseconds); }

        /// <summary>Ochrana uctu do spoolu (`account_guard`, V2 U1.6).</summary>
        private void Guard(string what, string text, double value, double limit)
        {
            if (_spool == null) return;
            _spool.Guard(what, text, value, limit);
            SpoolCheck();
        }

        private void QuoteNow(out double bid, out double ask, out long ms)
        {
            bid = 0; ask = 0; ms = 0;
            if (State != State.Realtime) return;
            try { bid = GetCurrentBid(); ask = GetCurrentAsk(); ms = ToMs(NinjaTrader.Core.Globals.Now); }
            catch (Exception) { bid = 0; ask = 0; ms = 0; }
            if (!(bid > 0 && ask > 0)) { bid = 0; ask = 0; ms = 0; }
        }

        private static string KindOf(Order o)
        {
            if (o == null) return "";
            if (o.OrderType == OrderType.Market) return "market";
            if (o.OrderType == OrderType.Limit) return "limit";
            return "stop";
        }

        private static double ReqOf(Order o)
        {
            if (o == null) return 0;
            if (o.OrderType == OrderType.Limit) return o.LimitPrice;
            if (o.OrderType == OrderType.StopMarket || o.OrderType == OrderType.StopLimit) return o.StopPrice;
            return 0;
        }

        private static bool Alive(Order o)
        {
            if (o == null) return false;
            OrderState s = o.OrderState;
            return s == OrderState.Accepted || s == OrderState.Working || s == OrderState.Submitted || s == OrderState.ChangePending
                   || s == OrderState.ChangeSubmitted || s == OrderState.Initialized || s == OrderState.TriggerPending;
        }

        /// <summary>SL pozicie: najvzdialenejsi zivy stop order opacnym smerom na ucte a instrumente; 0 = bez SL.</summary>
        private double PositionStop(Instrument inst, bool isLong, double avgPrice)
        {
            double best = 0;
            lock (Account.Orders)
                foreach (Order o in Account.Orders)
                {
                    if (!Alive(o) || o.Instrument == null || o.Instrument.FullName != inst.FullName) continue;
                    if (o.OrderType != OrderType.StopMarket && o.OrderType != OrderType.StopLimit) continue;
                    if (isLong ? o.OrderAction != OrderAction.Sell : o.OrderAction != OrderAction.BuyToCover) continue;
                    if (best == 0 || Math.Abs(avgPrice - o.StopPrice) > Math.Abs(avgPrice - best)) best = o.StopPrice;
                }
            return best;
        }

        private double OpenRisk()
        {
            double sum = 0;
            List<Position> positions = new List<Position>();
            lock (Account.Positions) positions.AddRange(Account.Positions);
            foreach (Position p in positions)
            {
                if (p.Instrument == null || p.MarketPosition == MarketPosition.Flat || p.Quantity == 0) continue;
                bool isLong = p.MarketPosition == MarketPosition.Long;
                double r = TB.AccountGuard.PositionRisk(p.AveragePrice, PositionStop(p.Instrument, isLong, p.AveragePrice), p.Quantity,
                                                        p.Instrument.MasterInstrument.PointValue);
                if (double.IsNaN(r)) return double.NaN;
                sum += r;
            }
            return sum;
        }

        /// <summary>"" = vstup smie ist (V2 U1.2, len nazivo); inak dovod.</summary>
        private string RiskVerdict(TB.OrderIntent intent, int qty)
        {
            if (State != State.Realtime || MaxOpenRiskPct <= 0 || Account == null) return "";
            TB.TradePlan plan = intent.Plan;
            double entry = intent.OrderType == TB.OrderType.Market ? Close[0] : Tick(plan.Entry);
            double add = TB.AccountGuard.PositionRisk(entry, Tick(plan.StopLoss), qty, Instrument.MasterInstrument.PointValue);
            // otvorene pozicie + cakajuce vstupy vsetkych instancii na ucte (rezervacie, namietka 32 A2)
            double pend = TB.AccountGuard.PendingRisk(StateDir(), "nt-" + Account.Name, RiskKey(intent.OrderId), NowUtcMs());
            return TB.AccountGuard.RiskVerdict(OpenRisk() + pend, add, Account.Get(AccountItem.NetLiquidation, Account.Denomination), MaxOpenRiskPct);
        }

        private static string StateDir() { return Path.Combine(NinjaTrader.Core.Globals.UserDataDir, "TradeBot", "state"); }
        private string RiskKey(string id) { return "ntchart-" + EngineKey + "-" + (Account != null ? Account.Name : "") + "-" + Instrument.FullName + "|" + id; }
        private readonly HashSet<string> _riskKeys = new HashSet<string>();

        /// <summary>Risk close, pocas ktoreho vyplnil TP so ziskom: vyhra dna raz pri skonceni obchodu (39 C1, kolo 5).</summary>
        private void CountTpWin(Tracked t)
        {
            if (t.TpWinDay == null) return;
            int wins;
            _dailyWins.TryGetValue(t.TpWinDay, out wins);
            _dailyWins[t.TpWinDay] = wins + 1;
            t.TpWinDay = null;
        }

        /// <summary>Vstupny order este pracuje u brokera (nie je vyplneny, zruseny ani odmietnuty).</summary>
        private static bool EntryWorking(Tracked t)
        {
            return t.Entry != null && t.Entry.OrderState != OrderState.Filled && t.Entry.OrderState != OrderState.Cancelled
                   && t.Entry.OrderState != OrderState.Rejected;
        }

        /// <summary>Kazde 2 s nazivo: rezervacie rizika = nevyplnene vstupy; ostatne prec (32 A2).</summary>
        private void RiskSync()
        {
            if (State != State.Realtime || MaxOpenRiskPct <= 0 || Account == null) return;
            HashSet<string> keep = new HashSet<string>();
            foreach (KeyValuePair<string, Tracked> kv in _orders)
            {
                Tracked t = kv.Value;
                if (t.Filled || t.Parked || t.Entry == null || t.Intent == null || t.Intent.Plan == null) continue;
                if (t.Entry.OrderState == OrderState.Cancelled || t.Entry.OrderState == OrderState.Rejected || t.Entry.OrderState == OrderState.Filled) continue;
                string key = RiskKey(kv.Key);
                double entry = t.Intent.OrderType == TB.OrderType.Market ? Close[0] : Tick(t.Intent.Plan.Entry);
                TB.AccountGuard.Reserve(StateDir(), "nt-" + Account.Name, key,
                                        TB.AccountGuard.PositionRisk(entry, Tick(t.Intent.Plan.StopLoss), t.Entry.Quantity, Instrument.MasterInstrument.PointValue), NowUtcMs());
                keep.Add(key);
            }
            foreach (string key in _riskKeys)
                if (!keep.Contains(key)) TB.AccountGuard.Release(StateDir(), "nt-" + Account.Name, key);
            _riskKeys.Clear();
            foreach (string key in keep) _riskKeys.Add(key);
        }

        /// <summary>Po fille vstupu (32 A2): rezervacia prec, znova riziko uctu = ostatne pozicie so SL (bez tohto
        /// instrumentu) + tato; nad limit = zavriet trhom, `account_guard risk`.</summary>
        private void PostFillRisk(string id, Tracked t, double price)
        {
            if (Account == null) return;
            TB.AccountGuard.Release(StateDir(), "nt-" + Account.Name, RiskKey(id));
            _riskKeys.Remove(RiskKey(id));
            if (State != State.Realtime || MaxOpenRiskPct <= 0 || t.OpenQty <= 0) return;
            if (t.RiskClosing)
            {
                // dalsi ciastocny fill po zatvoreni: znova cele aktualne OpenQty pod tym istym menom tb_close - managed
                // rezim pracujuci exit nahradi vacsim, prirastok by ho naopak zmensil (39 C10)
                if (t.OpenQty <= t.RiskClosedQty) return;
                t.RiskClosedQty = t.OpenQty;
                if (t.Intent.Plan.Direction == TB.Direction.Long) ExitLong(_fillSeries, t.OpenQty, "tb_close", id);
                else ExitShort(_fillSeries, t.OpenQty, "tb_close", id);
                return;
            }
            double mine = TB.AccountGuard.PositionRisk(price, Tick(t.LastStop), t.OpenQty, Instrument.MasterInstrument.PointValue);
            if (double.IsNaN(mine) || mine <= 0) return;
            double others = 0;
            List<Position> positions = new List<Position>();
            lock (Account.Positions) positions.AddRange(Account.Positions);
            foreach (Position p in positions)
            {
                if (p.Instrument == null || p.MarketPosition == MarketPosition.Flat || p.Quantity == 0) continue;
                // pozicia uctu na vlastnom instrumente je spolocna s inymi instanciami - tie = objem nad vlastnym (39 C8)
                int q = p.Instrument.FullName == Instrument.FullName ? Math.Max(0, p.Quantity - t.OpenQty) : p.Quantity;
                if (q <= 0) continue;
                bool isLong = p.MarketPosition == MarketPosition.Long;
                double r = TB.AccountGuard.PositionRisk(p.AveragePrice, PositionStop(p.Instrument, isLong, p.AveragePrice), q,
                                                        p.Instrument.MasterInstrument.PointValue);
                if (!double.IsNaN(r)) others += r;
            }
            double equity = Account.Get(AccountItem.NetLiquidation, Account.Denomination);
            if (TB.AccountGuard.AllowedVolume(others, mine / t.OpenQty, t.OpenQty, equity, MaxOpenRiskPct, PostFillTolPct, 1, 1) >= t.OpenQty) return;
            double limit = equity * MaxOpenRiskPct / 100.0;
            string text = "po fille " + id + ": riziko uctu " + (others + mine).ToString("0.00", CultureInfo.InvariantCulture) + " (ostatne "
                          + others.ToString("0.00", CultureInfo.InvariantCulture) + " + tento " + mine.ToString("0.00", CultureInfo.InvariantCulture)
                          + ") > " + MaxOpenRiskPct.ToString("0.##", CultureInfo.InvariantCulture) + " % equity = "
                          + limit.ToString("0.00", CultureInfo.InvariantCulture) + " - zatvaram (SMERNICA V2 U1.2)";
            ControlLog("error", text);
            Guard("risk", text, others + mine, limit);
            // zvysok vstupu (ciastocny fill) uz nechceme; co sa este vyplni, zatvori vetva RiskClosing vyssie (cele OpenQty)
            t.RiskClosing = true;
            t.RiskClosedQty = t.OpenQty;
            if (t.Entry != null && t.Entry.OrderState != OrderState.Filled && t.Entry.OrderState != OrderState.Cancelled)
                CancelOrder(t.Entry);
            QuoteNow(out t.CloseBid, out t.CloseAsk, out t.CloseQuoteMs);
            if (t.Intent.Plan.Direction == TB.Direction.Long) ExitLong(_fillSeries, t.OpenQty, "tb_close", id);
            else ExitShort(_fillSeries, t.OpenQty, "tb_close", id);
        }

        /// <summary>Kazde 2 s nazivo: vlastna pozicia bez ziveho SL dlhsie ako 5 s -> von trhom (V2 U1.3).</summary>
        private void StopGuard()
        {
            DateTime now = DateTime.UtcNow;
            foreach (KeyValuePair<string, Tracked> kv in new List<KeyValuePair<string, Tracked>>(_orders))
            {
                Tracked t = kv.Value;
                if (!t.Filled || t.OpenQty <= 0) { t.NoStopFirst = DateTime.MinValue; continue; }
                bool hasStop = false;
                foreach (Order o in Orders)
                    if (Alive(o) && o.FromEntrySignal == kv.Key && (o.OrderType == OrderType.StopMarket || o.OrderType == OrderType.StopLimit))
                        hasStop = true;
                if (hasStop) { t.NoStopFirst = DateTime.MinValue; continue; }
                if (t.NoStopFirst == DateTime.MinValue) { t.NoStopFirst = now; continue; }
                if (!TB.AccountGuard.StopOverdue((long)(t.NoStopFirst - Epoch).TotalMilliseconds, (long)(now - Epoch).TotalMilliseconds, false)) continue;
                string why = "pozicia " + kv.Key + " je bez SL u brokera " + (int)(now - t.NoStopFirst).TotalSeconds + " s - zatvaram trhom (SMERNICA V2 U1.3)";
                ControlLog("error", why);
                Guard("no_sl", why, double.NaN, double.NaN);
                t.NoStopFirst = now;   // dalsi pokus najskor o 5 s
                QuoteNow(out t.CloseBid, out t.CloseAsk, out t.CloseQuoteMs);
                if (t.Intent.Plan.Direction == TB.Direction.Long) ExitLong(_fillSeries, t.OpenQty, "tb_close", kv.Key);
                else ExitShort(_fillSeries, t.OpenQty, "tb_close", kv.Key);
            }
        }

        /// <summary>Denny stop: vsetky pozicie a prikazy uctu prec (vsetky instrumenty, V2 U1) - az po
        /// `DailyStop.SweepDelayMs` od zastavenia, najviac raz za `SweepMs` v NinjaTraderi; vlastne zatvara `Flatten`.</summary>
        private void FlattenAccount()
        {
            Dictionary<string, Instrument> insts = new Dictionary<string, Instrument>();
            lock (Account.Positions)
                foreach (Position p in Account.Positions)
                    if (p.Instrument != null && p.MarketPosition != MarketPosition.Flat) insts[p.Instrument.FullName] = p.Instrument;
            lock (Account.Orders)
                foreach (Order o in Account.Orders)
                    if (Alive(o) && o.Instrument != null) insts[o.Instrument.FullName] = o.Instrument;
            if (insts.Count == 0) return;
            try
            {
                Account.Flatten(new List<Instrument>(insts.Values));
                ControlLog("warn", "denny stop: flatten uctu " + Account.Name + " (" + string.Join(", ", new List<string>(insts.Keys).ToArray()) + ")");
            }
            catch (Exception e) { ControlLog("error", "denny stop: flatten uctu zlyhal - " + e.Message); }
        }

        private void SpoolQuote(bool live)
        {
            if (_spool == null) return;
            double bid = 0, ask = 0;
            long ms = 0;
            if (live && State == State.Realtime)
            {
                try { bid = GetCurrentBid(); ask = GetCurrentAsk(); ms = ToMs(NinjaTrader.Core.Globals.Now); }
                catch (Exception) { bid = 0; ask = 0; }
            }
            _spool.Quote(bid, ask, ms);
        }

        // ------------------------------------------------------------------ //
        // Ovladanie cez control subor (docs/LIVE.md, faza 2)
        //   {"mode": "enabled"|"paused"|"flatten", "profile": "<nazov alebo cesta>", "updated": ms, "by": "..."}
        // ------------------------------------------------------------------ //

        /// <summary>Id instancie = adresar spoolu; bez telemetrie sa spocita rovnako (`LiveSpool.InstanceId`).</summary>
        private string InstanceId()
        {
            if (_spool != null) return _spool.Instance;
            return TB.LiveSpool.InstanceId("ninjatrader", Account != null ? Account.Name : "",
                                           Instrument.MasterInstrument.Name, _chartTfMinutes, EngineKey);
        }

        private void ControlLog(string level, string text)
        {
            Print("TradeBot " + EngineKey + " control: " + text);
            if (_spool != null) { _spool.Note(level, "control: " + text); SpoolCheck(); }
        }

        private void ControlEvent(string source)
        {
            _controlEvents++;
            Print("TradeBot " + EngineKey + " control: rezim " + _controlMode + ", profil '" + (_controlProfile ?? "") + "' (" + source + ")");
            if (_spool != null) { _spool.Control(_controlMode, _controlProfile ?? "", source); SpoolCheck(); }
        }

        /// <summary>DataLoaded: subor sa precita hned; ked chyba, plati `enabled` + profil z parametrov (`default`).</summary>
        private void ControlInit()
        {
            try
            {
                _controlPath = Path.Combine(ControlDir, InstanceId() + ".json");
                Print("TradeBot " + EngineKey + ": control subor " + _controlPath);
                bool exists = ControlCheck();
                // stav pri starte sa hlasi vzdy - aj ked subor ziada presne to, co uz bezi
                if (_controlEvents == 0) ControlEvent(exists ? "control" : "default");
            }
            catch (Exception e) { ControlLog("error", "init zlyhal - " + e.Message); }
        }

        /// <summary>Kazde 2 s: timer len zaradi udalost, praca bezi vo vlakne strategie (TriggerCustomEvent).</summary>
        private void ControlStartTimer()
        {
            if (_controlPath == null || _controlTimer != null) return;
            try
            {
                _controlTimer = new System.Timers.Timer(2000);   // pokyn z webapp = heartbeat agenta (3 s) + tento interval
                _controlTimer.AutoReset = true;
                _controlTimer.Elapsed += OnControlTimer;
                _controlTimer.Start();
            }
            catch (Exception e) { ControlLog("error", "timer zlyhal - " + e.Message); }
        }

        private void ControlStopTimer()
        {
            if (_controlTimer == null) return;
            try
            {
                _controlTimer.Stop();
                _controlTimer.Elapsed -= OnControlTimer;
                _controlTimer.Dispose();
            }
            catch (Exception) { }
            _controlTimer = null;
        }

        private void OnControlTimer(object sender, System.Timers.ElapsedEventArgs e)
        {
            try
            {
                if (State != State.Realtime || _controlTickQueued) return;
                _controlTickQueued = true;
                TriggerCustomEvent(ControlTick, null);
            }
            catch (Exception) { _controlTickQueued = false; }
        }

        private void ControlTick(object state)
        {
            _controlTickQueued = false;
            if (State != State.Realtime || _engine == null) return;
            ControlCheck();
            SpoolBroker();
            try { DailyStopCheck(); }
            catch (Exception e) { Print("TradeBot " + EngineKey + ": denny stop - " + e.Message); }
            try { StopGuard(); }
            catch (Exception e) { Print("TradeBot " + EngineKey + ": strazca SL - " + e.Message); }
            try { RiskSync(); }
            catch (Exception e) { Print("TradeBot " + EngineKey + ": rezervacie rizika - " + e.Message); }
            if (_dupPath != null && DateTime.UtcNow >= _dupRefreshAt)
            {
                _dupRefreshAt = DateTime.UtcNow.AddSeconds(30);
                TB.DupLock.Refresh(_dupPath, DupOwner(), NowUtcMs());
            }
        }

        /// <summary>
        /// Denny stop uctu (docs/DAILY_STOP.md), kazde 2 s nazivo: equity uctu do jadra; ked je ucet dnes zastaveny
        /// (aj inou strategiou), zavri a zrus vsetko svoje a nove vstupy neposielaj. Zatvaranie sa opakuje najviac
        /// raz za minutu, kym je pozicia otvorena (managed ExitLong/ExitShort by sa inak posielal kazde 2 s).
        /// </summary>
        private string _dailyStopBaseDay = "";

        /// <summary>Zostatok k zaciatku dna pre neskory start (32 A4, 39 C6): NinjaTrader dava denny realizovany P&amp;L
        /// uctu (`AccountItem.RealizedProfitLoss`), ktory broker / NinjaTrader nuluje na konci obchodneho dna CME
        /// (17:00 Chicago = 18:00 New York). Len pre pravidlo s tou istou hranicou dna je CashValue - RealizedProfitLoss
        /// zostatok k zaciatku dna; pre 00:00 Praha (FTMO) by mal iny den - vtedy NaN a varovanie `base_late`.
        /// Kym zaklad dna nie je, inak NaN. Nevierohodna hodnota (&lt;= 0, alebo realizovany P&amp;L nad polovicu
        /// zostatku) = NaN.</summary>
        private double NtDayStartBalance(double balance)
        {
            if (_dailyStop.BaseSource.Length > 0 || Account == null || !(balance > 0)) return double.NaN;
            bool cmeDay = (_dailyStopRule.Zone == "America/New_York" && _dailyStopRule.ResetMin == 18 * 60)
                          || (_dailyStopRule.Zone == "America/Chicago" && _dailyStopRule.ResetMin == 17 * 60);
            if (!cmeDay) return double.NaN;
            double realized = Account.Get(AccountItem.RealizedProfitLoss, Account.Denomination);
            if (double.IsNaN(realized) || Math.Abs(realized) > balance / 2) return double.NaN;
            double start = balance - realized;
            return start > 0 ? start : double.NaN;
        }

        private void DailyStopCheck()
        {
            if (Account == null) return;
            if (_dailyStop == null)
            {
                if (!_dailyStopOffNoted && _spool != null)
                {
                    _dailyStopOffNoted = true;
                    Guard("off", "denny stop uctu " + Account.Name + " je vypnuty - ucet nema poistku -4 % (SMERNICA V2 U1)", double.NaN, double.NaN);
                }
                return;
            }
            long nowMs = (long)Math.Round((DateTime.UtcNow - Epoch).TotalMilliseconds);
            double equity = Account.Get(AccountItem.NetLiquidation, Account.Denomination);
            double balance = Account.Get(AccountItem.CashValue, Account.Denomination);
            bool was = _dailyStopped;
            _dailyStopped = _dailyStop.Check(_dailyStopRule, nowMs, equity, balance, NtDayStartBalance(balance));
            if (_dailyStop.Day != _dailyStopBaseDay && _dailyStop.BaseSource.Length > 0)
            {
                // NinjaTrader historiu dealov k zaciatku dna nedava - neskory prvy pohlad = varovanie (32 A4)
                _dailyStopBaseDay = _dailyStop.Day;
                if (_dailyStop.BaseSource == "late")
                {
                    ControlLog("warn", _dailyStop.Text(_dailyStopRule));
                    Guard("base_late", _dailyStop.Text(_dailyStopRule), equity, double.NaN);
                }
            }
            if (!_dailyStopped)
            {
                if (was) ControlLog("info", "denny stop: novy obchodny den - vstupy znova povolene");
                return;
            }
            if (!was)
            {
                ControlLog("warn", _dailyStop.Text(_dailyStopRule) + " - zatvaram a rusim vsetko na ucte");
                Guard("daily_stop", _dailyStop.Text(_dailyStopRule), equity, double.NaN);
                _dailyStopFlattenAt = DateTime.MinValue;
            }
            if (_dailyStop.SweepDue(nowMs)) FlattenAccount();
            bool pending = false;
            foreach (Tracked t in _orders.Values) if (!t.Filled) pending = true;
            if (!pending && !HasOpenPosition()) return;
            if ((DateTime.UtcNow - _dailyStopFlattenAt).TotalSeconds < 60 && !pending) return;
            _dailyStopFlattenAt = DateTime.UtcNow;
            Flatten("tb_daily_stop");
        }

        /// <summary>Pozicia uctu na instrumente do pingu `hb` (docs/LIVE.md) - webapp z nej vidi, ci pozicia u brokera
        /// naozaj je (`account`: cely ucet, aj ine strategie na tom istom instrumente). Spool zapise len zmenu.</summary>
        private void SpoolBroker()
        {
            if (_spool == null || Account == null || State != State.Realtime) return;
            int qty = 0;
            double price = 0;
            try
            {
                lock (Account.Positions)
                    foreach (Position p in Account.Positions)
                        if (p.Instrument != null && p.Instrument.FullName == Instrument.FullName && p.MarketPosition != MarketPosition.Flat)
                        {
                            qty = p.MarketPosition == MarketPosition.Long ? p.Quantity : -p.Quantity;
                            price = p.AveragePrice;
                            break;
                        }
            }
            catch (Exception e)
            {
                if (!_brokerErrLogged) { _brokerErrLogged = true; Print("TradeBot " + EngineKey + ": pozicia uctu do telemetrie - " + e.Message); }
                return;
            }
            _spool.Broker(qty, price, "account");
            SpoolCheck();
        }

        /// <summary>Precita subor, ked sa zmenil (mtime), a skusi cakajucu vymenu profilu. Vracia true, ked subor existuje.</summary>
        private bool ControlCheck()
        {
            if (_controlPath == null) return false;
            try
            {
                if (!File.Exists(_controlPath))
                {
                    if (_controlSeen)
                    {
                        // subor zmizol = spat na predvolene: enabled + profil z parametrov
                        _controlSeen = false;
                        _controlMtime = DateTime.MinValue;
                        ControlApply("enabled", ParameterProfile, "default");
                    }
                    return false;
                }
                DateTime mtime = File.GetLastWriteTimeUtc(_controlPath);
                if (mtime != _controlMtime)
                {
                    _controlMtime = mtime;
                    _controlSeen = true;
                    Dictionary<string, object> d = TB.Json.ParseObject(File.ReadAllText(_controlPath));
                    string mode = TB.Json.GetString(d, "mode", "enabled");
                    string profile = TB.Json.GetString(d, "profile", "");
                    if (mode != "enabled" && mode != "paused" && mode != "flatten")
                    {
                        ControlLog("error", "neznamy mode '" + mode + "' v " + _controlPath + " - ignorujem");
                        return true;
                    }
                    ControlApply(mode, string.IsNullOrEmpty(profile) ? _controlProfile : profile, "control");
                }
                else if (_pendingProfile != null)
                {
                    // vymena cakala na flat: prebehla (true) alebo bola odmietnuta (pending zmizol) -> potvrd stav
                    bool ok = TrySwitchProfile();
                    if (ok || _pendingProfile == null) ControlEvent("control");
                }
                return true;
            }
            catch (Exception e)
            {
                ControlLog("error", "citanie " + _controlPath + " zlyhalo - " + e.Message);
                return true;
            }
        }

        private void ControlApply(string mode, string profile, string source)
        {
            bool changed = false;
            if (mode != _controlMode)
            {
                string before = _controlMode;
                _controlMode = mode;
                changed = true;
                if (mode == "flatten")
                {
                    // raz zrusi cakajuce vstupy a zavrie poziciu; dalej sa sprava ako paused
                    Flatten("tb_flatten");
                    if (LogEvents) Print("FLATTEN (control)");
                }
                else if (mode == "enabled" && before != "enabled")
                    ReleaseParked();
            }
            string wanted = profile ?? "";
            if (wanted != (_controlProfile ?? ""))
            {
                _pendingProfile = wanted;
                _pendingLogged = false;
                bool ok = TrySwitchProfile();
                if (!ok && _pendingProfile != null)
                {
                    // caka na flat (udalost `pending` je napisana); zmenu rezimu potvrd hned
                    if (changed) ControlEvent(source);
                    return;
                }
                changed = true;   // vymenene, alebo odmietnute - v oboch pripadoch potvrd, co bezi
            }
            if (changed || source == "default") ControlEvent(source);
        }

        private bool IsFlat()
        {
            return _orders.Count == 0 && Position.MarketPosition == MarketPosition.Flat;
        }

        /// <summary>Vymena profilu, ked je strategia flat. true = novy engine bezi; false = caka
        /// (`_pendingProfile` ostava) alebo odmietnute (`_pendingProfile` je null, chyba je v logu).</summary>
        private bool TrySwitchProfile()
        {
            string wanted = _pendingProfile;
            if (wanted == null) return false;
            if (!IsFlat())
            {
                if (!_pendingLogged)
                {
                    _pendingLogged = true;
                    Print("TradeBot " + EngineKey + " control: profil '" + wanted + "' caka, kym bude strategia flat");
                    if (_spool != null) { _spool.Control(_controlMode, wanted, "pending"); SpoolCheck(); }
                }
                return false;
            }
            _pendingProfile = null;
            try
            {
                Dictionary<string, object> cfg = LoadConfig(wanted);
                TB.IEngine fresh = TB.EngineRegistry.Create(EngineKey, cfg, InstrumentSpec(), _chartTfMinutes);
                TB.IHtfFeeder feeder = fresh.CreateHtfFeeder();
                int oldTf = _htf != null ? _htf.TfMinutes : 0;
                int newTf = feeder != null ? feeder.TfMinutes : 0;
                if (oldTf != newTf)
                {
                    // seria informativneho TF je pridana v Configure zo stareho profilu a za behu sa zmenit neda
                    ControlLog("error", "profil '" + wanted + "' chce informativny TF " + newTf + "m, graf ma " + oldTf
                               + "m - vymena odmietnuta, bezi dalej '" + _controlProfile + "' (vypni a zapni strategiu)");
                    return false;
                }
                _engine = fresh;
                _htf = feeder;
                _config = cfg;
                _engineBars = 0;
                _orders.Clear();
                _dailyWins.Clear();
                _dailyWinsSeen.Clear();
                Dictionary<string, double> stats = _engine.Stats();
                double wins;
                _maxDailyWins = stats != null && stats.TryGetValue("max_daily_wins", out wins) ? (int)wins : 0;
                if (ShowDrawings && ChartControl != null)
                {
                    try { RemoveDrawObjects(); } catch (Exception) { }
                    _registry = new TB.DrawRegistry();
                }
                _controlProfile = wanted;
                Print("TradeBot " + EngineKey + " control: novy engine z profilu '" + wanted + "', predhistoria " + _engine.RequiredHistory
                      + " barov" + (_chartBars > 0 ? " - BEZ PREDHISTORIE (NinjaTrader historiu znova neprehra), obchoduje az po "
                      + _engine.RequiredHistory + " novych baroch" : ""));
                if (_chartBars > 0 && _spool != null)
                    _spool.Note("warn", "control: engine z profilu '" + wanted + "' bez predhistorie - caka " + _engine.RequiredHistory + " barov");
                return true;
            }
            catch (Exception e)
            {
                ControlLog("error", "profil '" + wanted + "' sa nenacital - " + e.Message + "; bezi dalej '" + _controlProfile + "'");
                return false;
            }
        }

        // ------------------------------------------------------------------ //
        // Export signalov - na porovnanie s behom v Testeri (`python -m tester.ninjatrader compare`)
        // ------------------------------------------------------------------ //

        public static string LogsDir
        {
            get { return Path.Combine(NinjaTrader.Core.Globals.UserDataDir, "TradeBot", "logs"); }
        }

        private void OpenExport()
        {
            Directory.CreateDirectory(LogsDir);
            string name = EngineKey + "_" + Instrument.FullName.Replace(' ', '_').Replace('/', '_') + "_" + _chartTfMinutes + "m_"
                        + DateTime.Now.ToString("yyyyMMdd-HHmmss", CultureInfo.InvariantCulture) + "_" + GetHashCode().ToString("x") + ".csv";
            _export = new StreamWriter(Path.Combine(LogsDir, name), false, new System.Text.UTF8Encoding(false));
            _export.WriteLine("kind;bar_open_ms;id;a;b;entry;sl;tp;qty;ready;text");
        }

        private void CloseExport()
        {
            if (_export == null) return;
            try
            {
                _export.WriteLine("stat;0;adapter_chart_bars;" + _chartBars + ";;;;;;;");
                _export.WriteLine("stat;0;adapter_htf_bars;" + _htfBars + ";;;;;;;");
                _export.WriteLine("stat;0;adapter_first_bar_ms;" + _firstBarMs + ";;;;;;;");
                _export.WriteLine("stat;0;adapter_last_bar_ms;" + _lastBarMs + ";;;;;;;");
                if (_engine != null)
                    foreach (KeyValuePair<string, double> kv in _engine.Stats())
                        _export.WriteLine("stat;0;" + kv.Key + ";" + Num(kv.Value) + ";;;;;;;");
                _export.Dispose();
            }
            catch (Exception) { }
            _export = null;
        }

        private static string Num(double v) { return v.ToString("R", CultureInfo.InvariantCulture); }

        private void Export(TB.Bar bar, TB.EngineOutput output, bool ready)
        {
            if (_export == null) return;
            foreach (TB.OrderIntent i in output.Orders)
            {
                TB.TradePlan p = i.Plan;
                _export.WriteLine("order;" + bar.Time + ";" + i.OrderId + ";" + i.Action + ";" + i.OrderType + ";"
                    + (p != null ? Num(p.Entry) + ";" + Num(p.StopLoss) + ";" + Num(p.TakeProfit) + ";" + Num(p.Qty) : ";;;")
                    + ";" + (ready ? "1" : "0") + ";" + i.Reason);
            }
            foreach (TB.StateEvent e in output.Events)
                _export.WriteLine("event;" + bar.Time + ";" + e.ZoneUid + ";" + e.FromState + ";" + e.ToState + ";;;;;;"
                                  + e.Reason.Replace(';', ',').Replace('\n', ' '));
            // nazivo hned na disk - inak subor zaostava o hodiny (buffer) a porovnanie pocas dna nevidi posledne bary
            if (State == State.Realtime) _export.Flush();
        }

        /// <summary>Vyplnenie u brokera: `in` = vstup, `out` = vystup (b = meno vystupneho orderu); cas = cas exekucie v ms UTC.</summary>
        private void ExportFill(DateTime time, string id, bool entry, string exitName, double price, int quantity)
        {
            if (_export == null) return;
            _export.WriteLine("fill;" + ToMs(time) + ";" + id + ";" + (entry ? "in" : "out") + ";" + exitName + ";"
                              + Num(price) + ";;;" + quantity + ";" + (State == State.Realtime ? "1" : "0") + ";");
            if (State == State.Realtime) _export.Flush();
        }

        // ------------------------------------------------------------------ //
        // Cas
        // ------------------------------------------------------------------ //

        private static TimeZoneInfo PlatformZone { get { return NinjaTrader.Core.Globals.GeneralOptions.TimeZoneInfo; } }

        private static long ToMs(DateTime platformTime)
        {
            DateTime utc = TimeZoneInfo.ConvertTimeToUtc(DateTime.SpecifyKind(platformTime, DateTimeKind.Unspecified), PlatformZone);
            return (long)Math.Round((utc - Epoch).TotalMilliseconds);
        }

        private static DateTime FromMs(long ms)
        {
            return TimeZoneInfo.ConvertTimeFromUtc(Epoch.AddMilliseconds(ms), PlatformZone);
        }

        /// <summary>Cas OTVORENIA baru v ms UTC - NinjaTrader znackuje minutovy bar casom zatvorenia.</summary>
        private long BarOpenMs(int series, long tfMs)
        {
            return ToMs(Times[series][0]) - tfMs;
        }

        /// <summary>1m bar symbolu do telemetrie (`m1`, docs/LIVE.md) z jemnej serie na plnenie (alebo z 1m grafu);
        /// z historie grafu len poslednych `MinuteBackfill` minut - viac sklad zivych sviecok nepotrebuje.</summary>
        private void SpoolMinute(int series)
        {
            if (_spool == null) return;
            long open = BarOpenMs(series, 60000L);
            if (State == State.Historical && ToMs(NinjaTrader.Core.Globals.Now) - open > TB.LiveSpool.MinuteBackfill * 60000L) return;
            _spool.Minute(open, Opens[series][0], Highs[series][0], Lows[series][0], Closes[series][0], Volumes[series][0]);
            SpoolCheck();
        }

        private static string UtcDay(long ms)
        {
            return Epoch.AddMilliseconds(ms).ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
        }

        // ------------------------------------------------------------------ //
        // Bar
        // ------------------------------------------------------------------ //

        private DateTime _guardNoted = DateTime.MinValue;

        /// <summary>
        /// Vynimka vo vstupnom bode strategie (engine, kreslenie, spool) NinjaTrader strategiu vypne a managed approach
        /// pri vypnuti zrusi SetStopLoss/SetProfitTarget - pozicia by ostala bez stopu (audit N-LIVE-8). Nazivo sa
        /// preto vynimka zachyti a nahlasi (`note error`, najviac raz za minutu) a strategia bezi dalej; v historii
        /// (Strategy Analyzer, predhistoria) sa neprehltne - tam ma byt chyba vidiet a porovnanie nesmie ticho pokracovat.
        /// `true` = zachytena.
        /// </summary>
        private bool Guarded(string where, Exception e)
        {
            if (State != State.Realtime) return false;
            Print("TradeBot " + EngineKey + ": " + where + " - " + e);
            if ((DateTime.UtcNow - _guardNoted).TotalSeconds < 60) return true;
            _guardNoted = DateTime.UtcNow;
            try { if (_spool != null) { _spool.Note("error", where + " zlyhal - " + e.Message + " (strategia bezi dalej, tento krok sa nevykonal)"); SpoolCheck(); } }
            catch (Exception) { }
            return true;
        }

        protected override void OnBarUpdate()
        {
            try { BarUpdate(); }
            catch (Exception e) { if (!Guarded("OnBarUpdate", e)) throw; }
        }

        private void BarUpdate()
        {
            if (_engine == null) return;

            if (BarsInProgress == _htfSeries && _htf != null)
            {
                long htfMs = _htf.TfMinutes * 60000L;
                _htfBars++;
                _htf.Feed(new TB.Bar(BarOpenMs(_htfSeries, htfMs), Opens[_htfSeries][0], Highs[_htfSeries][0],
                                     Lows[_htfSeries][0], Closes[_htfSeries][0], Volumes[_htfSeries][0]));
                return;
            }
            if (BarsInProgress == _fillSeries && _fillSeries > 0 && FillDetailMinutes == 1) { SpoolMinute(_fillSeries); return; }
            if (BarsInProgress != 0) return;
            if (_chartTfMinutes == 1) SpoolMinute(0);

            TB.Bar bar = new TB.Bar(BarOpenMs(0, _stepMs), Open[0], High[0], Low[0], Close[0], Volume[0]);
            if (_chartBars++ == 0) _firstBarMs = bar.Time;
            _lastBarMs = bar.Time;
            ControlCheck();   // moze vymenit _engine (profil), ked je strategia flat
            _engineBars++;

            UpdateTrailing(bar);

            TB.MarketContext ctx = new TB.MarketContext();
            ctx.PositionSize = Position.MarketPosition == MarketPosition.Long ? Position.Quantity
                             : (Position.MarketPosition == MarketPosition.Short ? -Position.Quantity : 0);
            // Market vstup, ktory uz odisiel, ale fill este neprisiel (nazivo je asynchronny; pri davke
            // oneskorenych barov pride az po nich), sa pocita ako pozicia - inak engine vidi 0, po bare
            // vstup "zrusi" a posle dalsi: 25. 9. 2026 tak ORB poslal 20 market orderov v jednej sekunde.
            foreach (KeyValuePair<string, Tracked> kv in _orders)
            {
                Tracked p = kv.Value;
                if (p.Filled || p.Parked || p.Intent.OrderType != TB.OrderType.Market || p.Intent.Plan == null) continue;
                if (p.Entry != null && (p.Entry.OrderState == OrderState.Cancelled || p.Entry.OrderState == OrderState.Rejected)) continue;
                ctx.PositionSize += (p.Intent.Plan.Direction == TB.Direction.Long ? 1 : -1) * Math.Max(1, Math.Round(p.Intent.Plan.Qty));
            }
            string day = UtcDay(bar.Time);
            int winsSeen;
            ctx.DailyWinLimitReached = _maxDailyWins > 0 && _dailyWinsSeen.TryGetValue(day, out winsSeen) && winsSeen >= _maxDailyWins;
            foreach (KeyValuePair<string, Tracked> kv in _orders)
                if (kv.Value.Filled && kv.Value.OpenQty > 0) ctx.OpenOrderIds.Add(kv.Key);

            TB.HtfWindow window = _htf != null ? _htf.WindowFor(bar.Time) : null;
            TB.EngineOutput output = _engine.OnBar(bar, window, ctx);

            // Signal z baru bez celej predhistorie vstup neurobi (engine si ho odpise sam timeoutom).
            // Po vymene profilu za behu ma novy engine len bary od vymeny (`_engineBars`), nie cely graf.
            bool ready = CurrentBars[0] >= _engine.RequiredHistory && _engineBars > _engine.RequiredHistory;
            // Nazivo: bar, ktory prisiel s velkym oneskorenim (vypadok dat, davka barov naraz), sa
            // neobchoduje - signal je stary a fill by bol uplne inde.
            if (State == State.Realtime && (NinjaTrader.Core.Globals.Now - Times[0][0]).TotalSeconds > 2 * _chartTfMinutes * 60)
            {
                ready = false;
                if (_staleLogged++ < 5)
                {
                    string stale = "TradeBot " + EngineKey + ": bar " + Times[0][0].ToString("HH:mm", CultureInfo.InvariantCulture)
                                 + " prisiel neskoro (" + (int)(NinjaTrader.Core.Globals.Now - Times[0][0]).TotalSeconds + " s) - bez vstupu";
                    Print(stale);
                    if (_spool != null) _spool.Note("warn", stale);
                }
            }
            Export(bar, output, ready);
            SpoolQuote(ready);   // bid/ask pri odoslani zamerov (order riadky)
            if (_spool != null) { _spool.Bar(bar, output, ready, ctx.MarketBias); SpoolCheck(); }
            foreach (TB.OrderIntent intent in output.Orders) Apply(intent, ready);
            if (output.CloseSession) Flatten("tb_session_end");

            if (LogEvents)
                foreach (TB.StateEvent e in output.Events)
                    Print(Times[0][0].ToString("yyyy-MM-dd HH:mm", CultureInfo.InvariantCulture) + " zona " + e.ZoneUid + ": "
                          + e.FromState + " -> " + e.ToState + " " + e.Reason);

            bool paint = ShowDrawings && ChartControl != null;
            if (paint)
                foreach (TB.DrawCommand cmd in output.Drawings) Render(cmd);
            // Pine `barstate.islast`: co sa kresli az na poslednom bare (S/R zhluky, Elliott) -
            // na konci historie a potom na kazdom bare nazivo (objekty maju stale id, prekreslia sa)
            if ((paint || _spool != null) && (State == State.Realtime || CurrentBars[0] >= BarsArray[0].Count - 2))
            {
                List<TB.DrawCommand> finals = _engine.FinalDrawings(bar);
                if (paint)
                    foreach (TB.DrawCommand cmd in finals) Render(cmd);
                if (_spool != null) { _spool.FinalDrawings(bar, finals); SpoolCheck(); }
            }

            int winsNow;
            if (_dailyWins.TryGetValue(day, out winsNow)) _dailyWinsSeen[day] = winsNow;
        }

        // ------------------------------------------------------------------ //
        // Ordery
        // ------------------------------------------------------------------ //

        private double Tick(double price) { return Instrument.MasterInstrument.RoundToTickSize(price); }

        private void Apply(TB.OrderIntent intent, bool ready)
        {
            Tracked t;
            if (intent.Action == TB.OrderAction.Entry)
            {
                if (!ready || intent.Plan == null) return;
                // paused / flatten: novy vstup sa brokerovi neposle; engine si ho odpise timeoutom ako nevyplneny
                if (_controlMode != "enabled")
                {
                    if (LogEvents) Print("ENTRY " + intent.OrderId + " zahodeny - rezim " + _controlMode);
                    return;
                }
                // denny stop uctu: do noveho obchodneho dna sa vstup neposle, engine si ho odpise ako pri pauze
                if (_dailyStopped)
                {
                    if (LogEvents) Print("ENTRY " + intent.OrderId + " zahodeny - denny stop uctu");
                    Guard("blocked", "vstup " + intent.OrderId + " neodoslany - denny stop uctu", double.NaN, double.NaN);
                    return;
                }
                // Ten isty vstup este drzi poziciu (engine po re-entry pouzije rovnake meno): Pine by druhy
                // `strategy.entry` s rovnakym id pri otvorenej pozicii ignoroval - pozicia dobehne na svojom SL/TP.
                if (_orders.TryGetValue(intent.OrderId, out t) && t.Filled && t.OpenQty > 0) return;
                // risk close s rovnakym menom este caka na zrusenie zvysku vstupu (39 C12): novy vstup by prepisal
                // zaznam a neskory fill stareho orderu by ostal nesledovany - vstup sa odmietne
                if (t != null && t.AwaitEntryEnd)
                {
                    ControlLog("warn", "vstup " + intent.OrderId + " neodoslany - zvysok predosleho vstupu s tym istym menom sa este rusi (risk close)");
                    return;
                }
                Tracked previous = t;
                t = new Tracked();
                t.Intent = intent;
                t.LastStop = intent.Plan.StopLoss;
                _orders[intent.OrderId] = t;

                // Jedna pozicia naraz (Pine `pyramiding=0`, MultiCharts, Freqtrade `max_open_trades=1`,
                // simulator `scan_trades`): kym pozicia bezi, vstup caka mimo brokera a posle sa, az ked
                // skonci - ak ho engine medzitym nezrusi. 25. 9. 2026 NT inak otvoril druhy long popri prvom.
                if (HasOpenPosition())
                {
                    t.Parked = true;
                    // rovnake meno este caka u brokera (re-entry bez CANCEL) - stiahni ho, inak by sa vyplnil
                    if (previous != null && !previous.Filled && previous.Entry != null) CancelOrder(previous.Entry);
                    if (LogEvents) Print("ENTRY " + intent.OrderId + " odlozeny - bezi pozicia");
                    return;
                }
                Submit(intent.OrderId, t);
                return;
            }

            if (!_orders.TryGetValue(intent.OrderId, out t)) return;

            if (intent.Action == TB.OrderAction.Cancel)
            {
                if (!t.Filled)
                {
                    if (t.Entry != null) CancelOrder(t.Entry);
                    _orders.Remove(intent.OrderId);
                }
                if (LogEvents) Print("CANCEL " + intent.OrderId + " (" + intent.Reason + ")");
            }
            else if (intent.Action == TB.OrderAction.Close)
            {
                if (t.Filled && t.OpenQty > 0)
                {
                    QuoteNow(out t.CloseBid, out t.CloseAsk, out t.CloseQuoteMs);
                    if (t.Intent.Plan.Direction == TB.Direction.Long) ExitLong(_fillSeries, t.OpenQty, "tb_close", intent.OrderId);
                    else ExitShort(_fillSeries, t.OpenQty, "tb_close", intent.OrderId);
                }
                if (LogEvents) Print("CLOSE " + intent.OrderId + " (" + intent.Reason + ")");
            }
        }

        private void Submit(string id, Tracked t)
        {
            TB.OrderIntent intent = t.Intent;
            TB.TradePlan plan = intent.Plan;
            int qty = (int)Math.Max(1, Math.Round(plan.Qty));
            string risk = RiskVerdict(intent, qty);
            if (risk.Length > 0)
            {
                ControlLog("error", "vstup " + id + " neposlany - " + risk + " (Max. sucasne riziko, SMERNICA V2 U1.2)");
                Guard("risk", "vstup " + id + ": " + risk, double.NaN, Account.Get(AccountItem.NetLiquidation, Account.Denomination) * MaxOpenRiskPct / 100.0);
                _orders.Remove(id);
                return;
            }
            QuoteNow(out t.SendBid, out t.SendAsk, out t.SendQuoteMs);

            // SL a TP sa viazu na meno vstupu a musia byt nastavene PRED vstupom
            SetStopLoss(id, CalculationMode.Price, Tick(t.LastStop), false);
            SetProfitTarget(id, CalculationMode.Price, Tick(plan.TakeProfit));

            bool isLong = plan.Direction == TB.Direction.Long;
            Order order;
            if (intent.OrderType == TB.OrderType.Market)
                order = isLong ? EnterLong(_fillSeries, qty, id) : EnterShort(_fillSeries, qty, id);
            else if (intent.OrderType == TB.OrderType.Stop)
                order = isLong ? EnterLongStopMarket(_fillSeries, true, qty, Tick(plan.Entry), id)
                               : EnterShortStopMarket(_fillSeries, true, qty, Tick(plan.Entry), id);
            else
                order = isLong ? EnterLongLimit(_fillSeries, true, qty, Tick(plan.Entry), id)
                               : EnterShortLimit(_fillSeries, true, qty, Tick(plan.Entry), id);
            if (order != null) t.Entry = order;
            if (State == State.Realtime && MaxOpenRiskPct > 0 && Account != null)
            {
                double px = intent.OrderType == TB.OrderType.Market ? Close[0] : Tick(plan.Entry);
                TB.AccountGuard.Reserve(StateDir(), "nt-" + Account.Name, RiskKey(id),
                                        TB.AccountGuard.PositionRisk(px, Tick(plan.StopLoss), qty, Instrument.MasterInstrument.PointValue), NowUtcMs());
                _riskKeys.Add(RiskKey(id));
            }
            if (LogEvents)
                Print("ENTRY " + id + " " + intent.OrderType + " @" + plan.Entry + " SL " + plan.StopLoss + " TP " + plan.TakeProfit + " qty " + qty);
        }

        /// <summary>Bezi pozicia: vyplneny vstup s otvorenym objemom, alebo odoslany market vstup bez fillu.</summary>
        private bool HasOpenPosition()
        {
            foreach (KeyValuePair<string, Tracked> kv in _orders)
            {
                Tracked t = kv.Value;
                if (t.Filled && t.OpenQty > 0) return true;
                if (!t.Filled && !t.Parked && t.Entry != null && t.Intent.OrderType == TB.OrderType.Market
                    && t.Entry.OrderState != OrderState.Cancelled && t.Entry.OrderState != OrderState.Rejected) return true;
            }
            return false;
        }

        /// <summary>Vstup sa vyplnil: ostatne cakajuce vstupy stiahni od brokera a odloz (engine o nich stale vie).</summary>
        private void ParkOthers(string filledId)
        {
            foreach (KeyValuePair<string, Tracked> kv in _orders)
            {
                Tracked t = kv.Value;
                if (kv.Key == filledId || t.Filled || t.Parked) continue;
                t.Parked = true;
                if (t.Entry != null) CancelOrder(t.Entry);
                if (LogEvents) Print("ENTRY " + kv.Key + " odlozeny - vyplnil sa " + filledId);
            }
        }

        /// <summary>Pozicia skoncila: odlozene vstupy znova k brokerovi (az ked NT potvrdil zrusenie stareho orderu).</summary>
        private void ReleaseParked()
        {
            // pauza: odlozene vstupy ostanu odlozene, poslu sa az po navrate do `enabled` (alebo ich engine zrusi)
            if (HasOpenPosition() || _controlMode != "enabled" || _dailyStopped) return;
            foreach (KeyValuePair<string, Tracked> kv in new List<KeyValuePair<string, Tracked>>(_orders))
            {
                Tracked t = kv.Value;
                if (!t.Parked || t.Entry != null) continue;
                t.Parked = false;
                Submit(kv.Key, t);
            }
        }

        /// <summary>Koniec poslednej seansy dna: zrus cakajuce vstupy a zavri, co ostalo otvorene.</summary>
        private void Flatten(string signal)
        {
            foreach (KeyValuePair<string, Tracked> kv in new List<KeyValuePair<string, Tracked>>(_orders))
            {
                Tracked t = kv.Value;
                if (!t.Filled)
                {
                    if (t.Entry != null) CancelOrder(t.Entry);
                    _orders.Remove(kv.Key);
                }
                else if (t.OpenQty > 0)
                {
                    QuoteNow(out t.CloseBid, out t.CloseAsk, out t.CloseQuoteMs);
                    if (t.Intent.Plan.Direction == TB.Direction.Long) ExitLong(_fillSeries, t.OpenQty, signal, kv.Key);
                    else ExitShort(_fillSeries, t.OpenQty, signal, kv.Key);
                }
            }
        }

        /// <summary>Trailing z planu obchodu (`TradePlan.Trailing`) - posuva sa na zatvoreni baru grafu.</summary>
        private void UpdateTrailing(TB.Bar bar)
        {
            foreach (KeyValuePair<string, Tracked> kv in _orders)
            {
                Tracked t = kv.Value;
                TB.TradePlan plan = t.Intent.Plan;
                if (!t.Filled || t.OpenQty <= 0 || plan == null || plan.Trailing == null) continue;
                bool isLong = plan.Direction == TB.Direction.Long;
                double prev = t.Extreme.HasValue ? t.Extreme.Value : plan.Entry;
                double best = isLong ? Math.Max(prev, bar.High) : Math.Min(prev, bar.Low);
                t.Extreme = best;
                double stop = plan.Trailing.StopPrice(plan.Direction, plan.Entry, plan.StopLoss, best);
                bool better = isLong ? stop > t.LastStop : stop < t.LastStop;
                if (!better) continue;
                t.LastStop = stop;
                SetStopLoss(kv.Key, CalculationMode.Price, Tick(stop), false);
                // kazdy posun stopu ide do spoolu ako order/modify, aby webapp videla trailing (docs/LIVE.md)
                if (_spool != null) { _spool.Modify(bar.Time, kv.Key, Tick(stop), null, "trailing", State == State.Realtime); SpoolCheck(); }
            }
        }

        protected override void OnOrderUpdate(Order order, double limitPrice, double stopPrice, int quantity, int filled,
                                              double averageFillPrice, OrderState orderState, DateTime time, ErrorCode error, string comment)
        {
            try
            {
                if (orderState == OrderState.Rejected && _spool != null && order != null)
                {
                    SpoolQuote(true);
                    _spool.Reject(NowUtcMs(), order.Name, error.ToString(), ReqOf(order), comment ?? "");
                    SpoolCheck();
                }
                OrderUpdate(order, orderState);
            }
            catch (Exception e) { if (!Guarded("OnOrderUpdate", e)) throw; }
        }

        private void OrderUpdate(Order order, OrderState orderState)
        {
            Tracked t;
            if (order == null || !_orders.TryGetValue(order.Name, out t)) return;
            // neskora sprava o starom orderi s tym istym menom (zruseny pri odlozeni) - novy nechaj tak
            if (t.Entry != null && !ReferenceEquals(t.Entry, order)) return;
            t.Entry = order;
            if (t.AwaitEntryEnd && t.OpenQty <= 0 && (orderState == OrderState.Cancelled || orderState == OrderState.Rejected))
            {
                // risk close (39 C12): zvysok vstupu je zruseny a pozicia je zavreta - az teraz zabudnut. Filled sa tu
                // nezabuda: OnOrderUpdate(Filled) chodi pred OnExecutionUpdate posledneho fillu - ten zvysok pripocita,
                // PostFillRisk ho posle von a zaznam zmaze vystupna vetva (vstup uz nepracuje)
                _orders.Remove(order.Name);
                ReleaseParked();
                CountTpWin(t);
                return;
            }
            if ((orderState == OrderState.Cancelled || orderState == OrderState.Rejected) && !t.Filled)
            {
                if (t.Parked && orderState == OrderState.Cancelled)
                {
                    // odlozeny vstup: order je od brokera stiahnuty, vstup caka na koniec pozicie
                    t.Entry = null;
                    ReleaseParked();
                }
                else
                    _orders.Remove(order.Name);
            }
        }

        protected override void OnExecutionUpdate(Execution execution, string executionId, double price, int quantity,
                                                  MarketPosition marketPosition, string orderId, DateTime time)
        {
            try { ExecutionUpdate(execution, price, quantity, time); }
            catch (Exception e) { if (!Guarded("OnExecutionUpdate", e)) throw; }
        }

        private void ExecutionUpdate(Execution execution, double price, int quantity, DateTime time)
        {
            if (execution == null || execution.Order == null) return;
            Order order = execution.Order;
            Tracked t;

            // vyplnenie vstupu: podla objektu orderu, nie len mena (39 C1, kolo 5) - order s tym istym menom, ktory
            // zaznam nevlastni (stary zruseny pri odlozeni), nie je tento vstup
            if (_orders.TryGetValue(order.Name, out t) && t.Entry != null && !ReferenceEquals(t.Entry, order))
            {
                ControlLog("error", "fill orderu " + order.Name + " x" + quantity + " @" + price.ToString(CultureInfo.InvariantCulture)
                           + ", ktory zaznam vstupu nevlastni - skontroluj poziciu uctu");
                return;
            }
            if (t != null)
            {
                // vyplnenie vstupu
                t.Filled = true;
                t.Parked = false;
                t.OpenQty += quantity;
                ExportFill(time, order.Name, true, "", price, quantity);
                SpoolFill(time, order.Name, true, "", price, quantity, KindOf(order), ReqOf(order), t.SendBid, t.SendAsk, t.SendQuoteMs);
                ParkOthers(order.Name);
                PostFillRisk(order.Name, t, price);
                return;
            }

            string entryName = order.FromEntrySignal;
            if (string.IsNullOrEmpty(entryName) || !_orders.TryGetValue(entryName, out t)) return;

            ExportFill(time, entryName, false, order.Name, price, quantity);
            bool slTp = order.Name == "Stop loss" || order.Name == "Profit target";
            SpoolFill(time, entryName, false, order.Name, price, quantity, order.Name == "Stop loss" ? "sl" : (order.Name == "Profit target" ? "tp" : KindOf(order)),
                      ReqOf(order), slTp ? 0 : t.CloseBid, slTp ? 0 : t.CloseAsk, slTp ? 0 : t.CloseQuoteMs);
            t.OpenQty -= quantity;
            // risk close (39 C10): vyplneny vystup uz nie je „na ceste von“ - dalsi ciastocny fill vstupu sa potom
            // porovna so zvyskom a zvysok OpenQty odide znova, kontrakt neostane otvoreny
            if (t.RiskClosing) t.RiskClosedQty = Math.Max(0, t.RiskClosedQty - quantity);
            if (t.RiskClosing && order.Name == "Profit target" && t.TpWinDay == null)
            {
                TB.TradePlan p0 = t.Intent.Plan;
                if ((p0.Direction == TB.Direction.Long ? price - p0.Entry : p0.Entry - price) > 0) t.TpWinDay = UtcDay(ToMs(time));
            }
            if (t.OpenQty > 0) return;
            if (t.RiskClosing && EntryWorking(t))
            {
                // risk close (39 C12): pozicia je von, ale zvysok vstupu sa este nezrusil - zaznam ostava, aby neskory
                // fill zvysku bol sledovany (PostFillRisk ho zavrie, strazca SL ho vidi); prec az po potvrdeni
                // zrusenia / vyplnenia vstupu v OrderUpdate (ako `_dying` v AddOne)
                t.AwaitEntryEnd = true;
                return;
            }
            _orders.Remove(entryName);
            ReleaseParked();

            // Pine `dailyWinsCount`: vyhra = uzavrety obchod so ziskom > 0. Zavretie koncom seansy sa nepocita.
            if (order.Name == "tb_session_end" || order.Name == "tb_close") { CountTpWin(t); return; }
            TB.TradePlan plan = t.Intent.Plan;
            double move = plan.Direction == TB.Direction.Long ? price - plan.Entry : plan.Entry - price;
            if (move > 0)
            {
                string day = UtcDay(ToMs(time));
                int wins;
                _dailyWins.TryGetValue(day, out wins);
                _dailyWins[day] = wins + 1;
            }
        }

        // ------------------------------------------------------------------ //
        // Kresby
        // ------------------------------------------------------------------ //

        private Brush BrushOf(string hex, out int opacity)
        {
            // "#rrggbb" alebo "#rrggbbaa" (Pine `color.new` -> alfa)
            opacity = 100;
            if (string.IsNullOrEmpty(hex)) return Brushes.Transparent;
            string rgb = hex.Length >= 7 ? hex.Substring(0, 7) : hex;
            if (hex.Length == 9)
                opacity = (int)Math.Round(int.Parse(hex.Substring(7, 2), NumberStyles.HexNumber, CultureInfo.InvariantCulture) / 255.0 * 100);
            Brush brush;
            if (_brushes.TryGetValue(rgb, out brush)) return brush;
            Color c = Color.FromRgb(byte.Parse(rgb.Substring(1, 2), NumberStyles.HexNumber, CultureInfo.InvariantCulture),
                                    byte.Parse(rgb.Substring(3, 2), NumberStyles.HexNumber, CultureInfo.InvariantCulture),
                                    byte.Parse(rgb.Substring(5, 2), NumberStyles.HexNumber, CultureInfo.InvariantCulture));
            brush = new SolidColorBrush(c);
            brush.Freeze();
            _brushes[rgb] = brush;
            return brush;
        }

        /// <summary>X suradnica: engine dava cas otvorenia baru, NinjaTrader kresli bar na case zatvorenia.</summary>
        private DateTime X(long ms) { return FromMs(ms + _stepMs); }

        private void Render(TB.DrawCommand cmd)
        {
            TB.DrawCommand target = _registry.Apply(cmd);
            if (target == null) return;
            if (cmd is TB.DrawDelete)
            {
                RemoveDrawObject(target.ObjId);
                return;
            }
            Paint(target);
        }

        private void Paint(TB.DrawCommand o)
        {
            int opacity, fillOpacity;
            TB.DrawBox box = o as TB.DrawBox;
            if (box != null)
            {
                Brush border = BrushOf(box.BorderColor, out opacity);
                Brush fill = BrushOf(box.FillColor, out fillOpacity);
                if (opacity == 0 || box.BorderWidth == 0) border = Brushes.Transparent;
                Draw.Rectangle(this, box.ObjId, false, X(box.X1Ms), box.Y1, X(box.X2Ms), box.Y2, border, fill,
                               box.FillColor == null ? 0 : fillOpacity);
                return;
            }
            TB.DrawLine line = o as TB.DrawLine;
            if (line != null)
            {
                DashStyleHelper dash = line.Style == TB.LineStyles.Dotted ? DashStyleHelper.Dot
                                     : (line.Style == TB.LineStyles.Dashed ? DashStyleHelper.Dash : DashStyleHelper.Solid);
                Draw.Line(this, line.ObjId, false, X(line.X1Ms), line.Y1, X(line.X2Ms), line.Y2, BrushOf(line.Color, out opacity), dash, line.Width);
                return;
            }
            TB.DrawLabel label = o as TB.DrawLabel;
            if (label != null)
            {
                Brush text = BrushOf(label.Color, out opacity);
                Brush bg = BrushOf(label.BgColor, out fillOpacity);
                Draw.Text(this, label.ObjId, false, label.Text, X(label.XMs), label.Y, label.Above ? 12 : -12, text,
                          new SimpleFont("Arial", 10), TextAlignment.Center, Brushes.Transparent, bg, label.BgColor == null ? 0 : fillOpacity);
                return;
            }
            TB.DrawBg band = o as TB.DrawBg;
            if (band != null)
            {
                if (band.Kind == TB.DrawKinds.Session && !ShowSessionBackground) return;
                Brush brush = BrushOf(band.Color, out opacity);
                Draw.RegionHighlightX(this, band.ObjId, X(band.X1Ms), X(band.X2Ms), Brushes.Transparent, brush, opacity);
            }
        }
    }
}
