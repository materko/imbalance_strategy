// Konfiguracia Overnight Bias ORB (C#) - zrkadlo `tradebot/strategies/onbiasorb/config.py`.
// Nazvy poli su zhodne s JSON profilmi. Polia obalov vstupov (trendFilter, entryConfirm, entryOrderType...) cita
// `EntryLayers` v C# jadre priamo z configu - tu su ako text kvoli zhode configu s Pythonom.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using TradeBot.Core;

namespace TradeBot.Strategies.OnBiasOrbNet
{
    public sealed class OnBiasOrbConfig
    {
        public const string AtrSession = "Seansa 0:00–16:00 CT (ako vo videu)";
        public const string AtrDaily = "Denné sviečky burzy";

        // ---- obaly vstupov (C# `EntryLayers`) ---------------------------------
        public string trendFilter = "off";
        public int trendEmaLen = 200;
        public int trendTF = 0;
        public string volFilter = "off";
        public int volLookback = 100;
        public bool spikeFilter = false;
        public int spikeShortDays = 5;
        public int spikeLongDays = 60;
        public double spikeMax = 1.7;
        public string entryConfirm = "none";
        public int confirmBars = 3;
        public double confirmImbMinAtr = 0.05;
        public int confirmPbWickPct = 60;
        public int confirmPbBodyPct = 30;
        public string entryOrderType = "market";
        public int limitOffsetPct = 50;
        public int limitValidBars = 3;
        public bool limitKeepRR = true;
        // ---- velkost (obal EntrySizingEngine) ---------------------------------
        public bool fixedQty = false;
        public double qty = 1.0;
        public bool skipOverRisk = false;
        // ---- cas (CT) ---------------------------------------------------------
        public int onStartHHMM = 0;
        public int rthHHMM = 830;
        public int exitHHMM = 1430;
        public bool useTimeExit = true;
        public int minEntryHHMM = 900;
        // ---- SL / TP ----------------------------------------------------------
        public int atrLen = 14;
        public int avgLen = 15;
        public double slPct = 30.0;
        public double rr = 3.0;
        public string atrSource = "Seansa 0:00–16:00 CT (ako vo videu)";
        // ---- ADX --------------------------------------------------------------
        public int adxLen = 14;
        public double adxMin = 20.0;
        // ---- rozsirenia portu a vizualizacia ----------------------------------
        public double riskDollar = 300.0;
        public bool legacyPineSizing = false;
        public double leverage = 1.0;
        public bool showLevels = true;

        public static int HhmmMinutes(int hhmm) { return hhmm / 100 * 60 + hhmm % 100; }

        /// <summary>Profil (len odchylky od defaultov) alebo cely config z `to_dict()`; kluce s podtrznikom su metadata.</summary>
        public static OnBiasOrbConfig FromDict(Dictionary<string, object> data)
        {
            OnBiasOrbConfig cfg = new OnBiasOrbConfig();
            foreach (KeyValuePair<string, object> kv in data)
            {
                if (kv.Key.StartsWith("_", StringComparison.Ordinal)) continue;
                FieldInfo f = typeof(OnBiasOrbConfig).GetField(kv.Key, BindingFlags.Public | BindingFlags.Instance);
                if (f == null) continue;
                object raw = kv.Value;
                if (f.FieldType == typeof(bool)) f.SetValue(cfg, (bool)raw);
                else if (f.FieldType == typeof(int)) f.SetValue(cfg, Json.ToInt(raw));
                else if (f.FieldType == typeof(double)) f.SetValue(cfg, Json.ToDouble(raw));
                else f.SetValue(cfg, Convert.ToString(raw, CultureInfo.InvariantCulture));
            }
            ConfigChoice.Check("atrSource", cfg.atrSource, AtrSession, AtrDaily);
            return cfg;
        }
    }

    /// <summary>Druhy kresieb Overnight Bias ORB - retazce zhodne s `tradebot/strategies/onbiasorb/drawing.py`.</summary>
    public static class OnBiasOrbKinds
    {
        public const string Overnight = "ob_overnight";
        public const string Thirds = "ob_thirds";
        public const string Range = "ob_range";
        public const string Entry = "ob_entry";
    }
}
