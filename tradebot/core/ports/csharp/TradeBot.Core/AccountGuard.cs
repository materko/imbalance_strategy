// Ochrana uctu pred vstupom (SMERNICA V2 U1, docs/DAILY_STOP.md): sucet rizik do SL vsetkych otvorenych pozicii
// uctu a noveho obchodu najviac `MaxOpenRiskPct` % equity (predvolene 1,5) a pozicia bez SL u brokera dlhsie nez
// `NoStopGraceMs` od fillu sa zavrie. Pocitanie je tu, aby MT5 EA, exekutor aj NinjaTrader dali to iste (fasada
// `StaticHost.OpenRisk*`). Adapter dodava cisla z uctu - pozicie aj ine nez vlastne.
//
// Jazyk je zamerne C# 5 a len BCL.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;

namespace TradeBot.Core
{
    public static class AccountGuard
    {
        public const double DefaultMaxOpenRiskPct = 1.5;
        /// <summary>Pozicia bez SL u brokera sa po tomto case od fillu zavrie trhom (V2 U1.3).</summary>
        public const long NoStopGraceMs = 5000;

        /// <summary>Riziko jednej pozicie do SL v mene uctu: |vstup - SL| x objem x hodnota bodu (za 1,0 ceny a 1 lot).
        /// SL &lt;= 0 (pozicia bez SL) = NaN - riziko nie je zname.</summary>
        public static double PositionRisk(double entry, double stop, double volume, double valuePerPoint)
        {
            if (!(stop > 0) || !(entry > 0) || double.IsNaN(volume) || double.IsNaN(valuePerPoint)) return double.NaN;
            return Math.Abs(entry - stop) * Math.Abs(volume) * Math.Abs(valuePerPoint);
        }

        /// <summary>"" = vstup smie ist; inak dovod odmietnutia. `openRisk` = sucet rizik otvorenych pozicii uctu
        /// (NaN = niektora nema SL), `newRisk` = riziko noveho obchodu. `maxPct` &lt;= 0 kontrolu vypina.</summary>
        public static string RiskVerdict(double openRisk, double newRisk, double equity, double maxPct)
        {
            if (!(maxPct > 0)) return "";
            CultureInfo ci = CultureInfo.InvariantCulture;
            if (!(equity > 0)) return "equity uctu nie je znama";
            if (double.IsNaN(openRisk)) return "otvorena pozicia bez SL u brokera - riziko uctu nie je zname";
            if (double.IsNaN(newRisk)) return "novy obchod nema SL";
            double limit = equity * maxPct / 100.0;
            double total = openRisk + newRisk;
            if (total > limit + 1e-9)
                return "sucasne riziko " + total.ToString("0.00", ci) + " (otvorene " + openRisk.ToString("0.00", ci)
                       + " + nove " + newRisk.ToString("0.00", ci) + ") > " + maxPct.ToString("0.##", ci) + " % equity = "
                       + limit.ToString("0.00", ci);
            return "";
        }

        /// <summary>Tolerancia kontroly po fille v % limitu (39 C3): pozicia sa zmensi / zavrie az nad
        /// `maxPct` x (1 + tolerancia/100), teda pri 1,5 % az nad 1,65 % equity. Pred odoslanim plati presny limit;
        /// po fille riziko narastie aj bez chyby - sklz stop / market vstupu (1-2 ticky pri SL 20 tickov = +5-10 %) a
        /// pokles equity z otvorenej straty inych pozicii medzi odoslanim a fillom. Skutocny dvojity fill (dva vstupy
        /// po ~1 %) je +33 % a viac, ten tolerancia nezakryje.</summary>
        public const double DefaultPostFillTolerancePct = 10.0;
        /// <summary>Najvyssia tolerancia (39 C11): vyssia sa oreze na 25 % (1,5 % -&gt; najviac 1,875 % equity) - viac
        /// by uz zakryvalo dvojity fill. Adaptery pri vyssom nastaveni varuju pri starte.</summary>
        public const double MaxPostFillTolerancePct = 25.0;

        /// <summary>Tolerancia orezana na 0..`MaxPostFillTolerancePct` (NaN = predvolena).</summary>
        public static double ClampTolerance(double tolerancePct)
        {
            if (double.IsNaN(tolerancePct)) return DefaultPostFillTolerancePct;
            return tolerancePct < 0 ? 0 : (tolerancePct > MaxPostFillTolerancePct ? MaxPostFillTolerancePct : tolerancePct);
        }

        /// <summary>Po fille (V2 U1.2, namietka 32 A2): kolko z objemu `volume` smie ostat otvorene. Kym sucet
        /// `openRisk` (ostatne otvorene pozicie uctu, bez tejto) a rizika tejto pozicie (`riskPerUnit` za 1 lot /
        /// kontrakt) nepresiahne `maxPct` % equity o viac nez `tolerancePct` % limitu, ostava cely objem; inak sa
        /// zmensi tak, aby sedel presny limit. Zaokruhli nadol na `step`; pod `minVolume` = 0 (zavriet celu).
        /// `maxPct` &lt;= 0, neznama equity alebo riziko = `volume` (nic sa nemeni - poziciu bez SL riesi
        /// `StopOverdue`).</summary>
        public static double AllowedVolume(double openRisk, double riskPerUnit, double volume, double equity, double maxPct,
                                           double tolerancePct, double step, double minVolume)
        {
            if (!(maxPct > 0) || !(equity > 0) || !(riskPerUnit > 0) || !(volume > 0)) return volume;
            if (double.IsNaN(openRisk) || openRisk < 0) openRisk = 0;
            tolerancePct = ClampTolerance(tolerancePct);
            double limit = equity * maxPct / 100.0;
            if (openRisk + riskPerUnit * volume <= limit * (1.0 + tolerancePct / 100.0) + 1e-9) return volume;
            double room = limit - openRisk;
            if (room <= 0) return 0;
            double v = room / riskPerUnit;
            if (step > 0) v = Math.Floor(v / step + 1e-9) * step;
            if (v > volume) v = volume;
            if (minVolume > 0 && v < minVolume - 1e-12) return 0;
            return v < 0 ? 0 : v;
        }

        /// <summary>`AllowedVolume` s predvolenou toleranciou `DefaultPostFillTolerancePct`.</summary>
        public static double AllowedVolume(double openRisk, double riskPerUnit, double volume, double equity, double maxPct,
                                           double step, double minVolume)
        {
            return AllowedVolume(openRisk, riskPerUnit, volume, equity, maxPct, DefaultPostFillTolerancePct, step, minVolume);
        }

        // -- cakajuce vstupy uctu (namietka 32 A2) ------------------------------------------------------------ //
        //
        // Riziko vstupu, ktory este nie je pozicia (limit / stop u brokera, odoslany market bez dealu), broker v SL
        // nemusi mat (netting: SL je samostatny order az po fille; NinjaTrader: stop az po fille). Kazda instancia
        // ho preto pred odoslanim rezervuje tu a obnovuje, kym vstup caka; po fille / zruseni ho uvolni. Rezervacie
        // su za ucet spolocne v procese (vsetky EA terminalu, instancie NinjaTradera) a v subore
        // `<stateDir>/risk_<ucet>.json` pre ine procesy (vlastny terminal) - neobnovena rezervacia (pad) po
        // `PendingFreshMs` neplati. Rucne cakajuce prikazy mimo TradeBotu sa nerataju (docs/DAILY_STOP.md).

        public static long PendingFreshMs = 120000;
        private static readonly object PendGate = new object();
        private static readonly Dictionary<string, Dictionary<string, double[]>> Pending =
            new Dictionary<string, Dictionary<string, double[]>>(StringComparer.OrdinalIgnoreCase);

        private static string PendPath(string stateDir, string account)
        {
            StringBuilder sb = new StringBuilder();
            foreach (char c in account ?? "") sb.Append(char.IsLetterOrDigit(c) || c == '-' || c == '.' ? c : '-');
            return string.IsNullOrEmpty(stateDir) ? "mem:" + sb : System.IO.Path.Combine(stateDir, "risk_" + sb + ".json");
        }

        private static Dictionary<string, double[]> PendLoad(string path, long nowMs)
        {
            Dictionary<string, double[]> m;
            if (!Pending.TryGetValue(path, out m)) { m = new Dictionary<string, double[]>(StringComparer.Ordinal); Pending[path] = m; }
            if (!path.StartsWith("mem:", StringComparison.Ordinal))
            {
                try
                {
                    if (File.Exists(path))
                    {
                        Dictionary<string, object> d = Json.ParseObject(File.ReadAllText(path, Encoding.UTF8));
                        foreach (KeyValuePair<string, object> kv in d)
                        {
                            List<object> a = kv.Value as List<object>;
                            if (a == null || a.Count < 2) continue;
                            double risk = Convert.ToDouble(a[0], CultureInfo.InvariantCulture);
                            double ms = Convert.ToDouble(a[1], CultureInfo.InvariantCulture);
                            double[] mine;
                            if (!m.TryGetValue(kv.Key, out mine) || mine[1] < ms) m[kv.Key] = new double[] { risk, ms };
                        }
                    }
                }
                catch (Exception) { }   // rozpisany subor - plati pamat
            }
            if (nowMs == long.MinValue) return m;
            List<string> stale = new List<string>();
            foreach (KeyValuePair<string, double[]> kv in m)
                if (nowMs - (long)kv.Value[1] > PendingFreshMs) stale.Add(kv.Key);
            foreach (string k in stale) m.Remove(k);
            return m;
        }

        private static void PendSave(string path, Dictionary<string, double[]> m)
        {
            if (path.StartsWith("mem:", StringComparison.Ordinal)) return;
            JsonWriter w = new JsonWriter();
            w.BeginObject();
            foreach (KeyValuePair<string, double[]> kv in m)
                w.Key(kv.Key).BeginArray().Value(kv.Value[0]).Value((long)kv.Value[1]).EndArray();
            w.EndObject();
            try
            {
                string dir = System.IO.Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                Bridge.AtomicWrite(path, w.ToString());
            }
            catch (Exception) { }
        }

        /// <summary>Rezervovat / obnovit riziko cakajuceho vstupu `key` (instancia + id vstupu). `risk` NaN alebo
        /// &lt; 0 = vstup bez SL (pocita sa ako nezname riziko).</summary>
        public static void Reserve(string stateDir, string account, string key, double risk, long nowMs)
        {
            lock (PendGate)
            {
                string path = PendPath(stateDir, account);
                Dictionary<string, double[]> m = PendLoad(path, nowMs);
                m[key] = new double[] { double.IsNaN(risk) ? -1 : risk, nowMs };
                PendSave(path, m);
            }
        }

        public static void Release(string stateDir, string account, string key)
        {
            lock (PendGate)
            {
                string path = PendPath(stateDir, account);
                Dictionary<string, double[]> m = PendLoad(path, long.MinValue);   // bez zahadzovania starych
                if (m.Remove(key)) PendSave(path, m);
            }
        }

        /// <summary>Sucet rezervovanych rizik cakajucich vstupov uctu okrem `exceptKey`; NaN = niektory nema SL.</summary>
        public static double PendingRisk(string stateDir, string account, string exceptKey, long nowMs)
        {
            lock (PendGate)
            {
                double sum = 0;
                foreach (KeyValuePair<string, double[]> kv in PendLoad(PendPath(stateDir, account), nowMs))
                {
                    if (kv.Key == exceptKey) continue;
                    if (kv.Value[0] < 0) return double.NaN;
                    sum += kv.Value[0];
                }
                return sum;
            }
        }

        /// <summary>Testy: zabudnut rezervacie v pamati.</summary>
        public static void ResetPending()
        {
            lock (PendGate) Pending.Clear();
        }

        /// <summary>Pozicia bez SL u brokera od `fillMs` je v `nowMs` po lehote - treba ju zavriet trhom.</summary>
        public static bool StopOverdue(long fillMs, long nowMs, bool hasStop)
        {
            return !hasStop && fillMs > 0 && nowMs - fillMs >= NoStopGraceMs;
        }

        /// <summary>Skupina uctov, ktore sa scitavaju (V2 U1.4): `groups` = skupiny loginov oddelene ';', loginy ','
        /// (napr. "111,222;333,444"). Login v niektorej skupine -> "grp-" + ta skupina bez medzier, inak `account`.</summary>
        public static string GroupOf(string login, string account, string groups)
        {
            if (!string.IsNullOrEmpty(groups) && !string.IsNullOrEmpty(login))
                foreach (string g in groups.Split(';'))
                    foreach (string id in g.Split(','))
                        if (id.Trim() == login.Trim()) return "grp-" + g.Replace(" ", "");
            return account ?? "";
        }
    }

    /// <summary>
    /// Zamok duplicity (SMERNICA V2 U1.4): ten isty kluc strategie s tym istym profilom smie bezat len na jednom
    /// ucte skupiny uctov, ktore sa scitavaju. Subor `dup_&lt;skupina&gt;_&lt;kluc&gt;_&lt;profil&gt;.txt` v adresari
    /// stavu nesie vlastnika (ucet + proces/terminal) a cas poslednej obnovy; zamok starsi ako `FreshMs` (pad bez
    /// uvolnenia) neplati. Ten isty vlastnik (iny slot, restart) duplicitou nie je.
    /// </summary>
    public static class DupLock
    {
        public static long FreshMs = 120000;
        /// <summary>Rozpisany zamok (iny start medzi vytvorenim a zapisom): tolkokrat po `WritingWaitMs` skusit znova.</summary>
        public static int WritingRetries = 3;
        public static int WritingWaitMs = 50;

        public static string PathOf(string stateDir, string group, string key, string profile)
        {
            return System.IO.Path.Combine(stateDir, "dup_" + Safe(group) + "_" + Safe(key) + "_" + Safe(profile) + ".txt");
        }

        private static string Safe(string text)
        {
            StringBuilder sb = new StringBuilder();
            foreach (char c in text ?? "") sb.Append(char.IsLetterOrDigit(c) || c == '-' || c == '.' || c == ',' ? c : '-');
            return sb.ToString();
        }

        /// <summary>true = zamok je nas (zapisany); false = drzi ho iny vlastnik, `other` = kto. Bez preteku (namietka
        /// 32 A20): novy zamok vznika atomicky (`FileMode.CreateNew` - zo dvoch sucasnych startov vyhra jeden), stary
        /// (pad bez uvolnenia) sa najprv zmaze a znova vytvara atomicky. Necitatelny zamok mladsi ako `FreshMs`
        /// (prave sa zapisuje) blokuje, starsi sa prevezme.</summary>
        public static bool Claim(string path, string owner, long nowMs, out string other)
        {
            other = "";
            string dir = System.IO.Path.GetDirectoryName(path);
            try { if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir); }
            catch (Exception) { }
            int writing = 0;
            for (int attempt = 0; attempt < 3 + WritingRetries; attempt++)
            {
                if (TryCreate(path, owner, nowMs)) return true;
                string who; long ms;
                if (!Read(path, out who, out ms))
                {
                    if (!File.Exists(path)) continue;   // medzitym uvolneny - skusit vytvorit znova
                    // prazdny / rozpisany zamok: iny start je medzi CreateNew a zapisom (39 C5) - chvilu pockat
                    if (writing++ < WritingRetries) { System.Threading.Thread.Sleep(WritingWaitMs); continue; }
                    DateTime mtime;
                    try { mtime = File.GetLastWriteTimeUtc(path); }
                    catch (Exception) { continue; }
                    long age = nowMs - (long)(mtime - new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalMilliseconds;
                    if (age < FreshMs) { other = "(zamok sa prave zapisuje)"; return false; }
                    TryDelete(path);
                    continue;
                }
                if (who == owner) { Refresh(path, owner, nowMs); return true; }
                if (nowMs - ms < FreshMs) { other = who; return false; }
                TryDelete(path);   // stary zamok - zmazat a vytvorit atomicky (z dvoch preberajucich vyhra jeden)
            }
            other = "(zamok sa nepodarilo ziskat)";
            return false;
        }

        private static bool TryCreate(string path, string owner, long nowMs)
        {
            try
            {
                using (FileStream fs = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.Read))
                {
                    byte[] b = Encoding.UTF8.GetBytes(owner + "\n" + nowMs.ToString(CultureInfo.InvariantCulture) + "\n");
                    fs.Write(b, 0, b.Length);
                }
                return true;
            }
            catch (IOException) { return false; }
            catch (UnauthorizedAccessException) { return false; }
        }

        private static bool Read(string path, out string who, out long ms)
        {
            who = ""; ms = 0;
            try
            {
                string[] lines = File.ReadAllText(path, Encoding.UTF8).Split('\n');
                who = lines.Length > 0 ? lines[0].Trim() : "";
                return who.Length > 0 && lines.Length > 1
                       && long.TryParse(lines[1].Trim(), NumberStyles.Integer, CultureInfo.InvariantCulture, out ms);
            }
            catch (Exception) { return false; }
        }

        private static void TryDelete(string path)
        {
            try { File.Delete(path); }
            catch (Exception) { }
        }

        /// <summary>Obnovit cas zamku, ktory je nas; zamok, ktory medzitym prevzal iny (nas bol stary), sa neprepise
        /// - false.</summary>
        public static bool Refresh(string path, string owner, long nowMs)
        {
            string who; long ms;
            if (Read(path, out who, out ms) && who != owner && nowMs - ms < FreshMs) return false;
            try
            {
                string dir = System.IO.Path.GetDirectoryName(path);
                if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
                Bridge.AtomicWrite(path, owner + "\n" + nowMs.ToString(CultureInfo.InvariantCulture) + "\n");
                return true;
            }
            catch (Exception) { return false; }
        }

        /// <summary>Uvolnit, ak je zamok nas.</summary>
        public static void Release(string path, string owner)
        {
            try
            {
                if (!File.Exists(path)) return;
                string[] lines = File.ReadAllText(path, Encoding.UTF8).Split('\n');
                if (lines.Length > 0 && lines[0].Trim() == owner) File.Delete(path);
            }
            catch (Exception) { }
        }
    }
}
