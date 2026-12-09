//+------------------------------------------------------------------+
//| TradeBotEA.mqh - genericky adapter MetaTrader 5 nad C# jadrom TradeBot                              |
//|                                                                                                   |
//| Zrkadlo `tradebot/adapters/ninjatrader/TradeBotStrategy.cs`: kazdy uzavrety bar grafu ide do        |
//| engine-u (`TradeBot.dll`, staticka fasada `TradeBot.Core.StaticHost`), engine vrati JSON s ordermi, |
//| kresbami a udalostami a adapter ich vykona cez CTrade. Strategiu adapter nepozna menom - kluc mu   |
//| da sablona (`tradebot/strategies/<kľúč>/platforms/mt5/<Meno>.mq5`) cez TRADEBOT_ENGINE_KEY.                                     |
//|                                                                                                   |
//| Overene: preklad, beh v Strategy Testeri (signaly 1:1 s Testerom), kreslenie na zivom grafe.        |
//| Neoverene: zivy trh s tikmi, shorty, netting ucet (napisany; tester bezi v rezime uctu = hedging). |
//| Live telemetria (docs/LIVE.md): mimo Strategy Testera pise DLL bary, zamery, kresby, vyplnenia    |
//| a posuny SL trailingom (`order` s a:"modify")                                                       |
//| do JSONL spoolu Common\Files\TradeBot\spool\<instancia>\ (StaticHost::Spool*); agent hubu ich    |
//| posiela do webapp. Chyba spoolu EA nezhodi - zaloguje sa a obchoduje sa dalej.                    |
//| Ovladanie na dialku (docs/LIVE.md, faza 2): Common\Files\TradeBot\control\<instancia>.json         |
//| {"mode": enabled|paused|flatten, "profile": ...} - EA ho cita podla mtime kazde 2 s (OnTimer)     |
//| a pri kazdom novom bare; paused = vstupy sa neposielaju, flatten = raz zrusi vstupy a zavrie       |
//| pozicie, iny profil = novy engine, ked je strategia bez pozicie (inak caka). Chybajuci subor =     |
//| enabled + InpProfile. V Strategy Testeri sa control subor necita (beh musi byt deterministicky).    |
//| Iny obsah suboru bezaceho profilu (nove parametre pod tym istym nazvom) = ten isty profil znova.   |
//| Pamat obchodov (docs/MT5.md): stav vstupov sa pise do Common\Files\TradeBot\state\<instancia>.json |
//| a po restarte terminalu sa zladi s brokerom - pozicie so svojim magic sa prevezmu (RestoreState).  |
//| Preklada ho MetaEditor (`python -m tradebot.adapters.mt5 install` to spravi sam); v terminali musi  |
//| byt `Tools > Options > Expert Advisors > Allow DLL imports`.                                       |
//+------------------------------------------------------------------+
#property copyright "TradeBot"
#property version   "1.00"
#property strict

#include <Trade/Trade.mqh>
#include <TradeBot/TradeBotJson.mqh>
#include <TradeBot/TradeBotDraw.mqh>

#ifndef TRADEBOT_ENGINE_KEY
   #error "TRADEBOT_ENGINE_KEY: sablona strategie musi definovat kluc engine-u (napr. \"ibsnet\")"
#endif
#ifndef TRADEBOT_DEFAULT_PROFILE
   #define TRADEBOT_DEFAULT_PROFILE ""
#endif

// .NET assembly: MetaEditor si obal vygeneruje sam (build 2400+). Volania su
// `StaticHost::Metoda(...)` - verejne staticke metody s int/long/double/bool/string.
#import "TradeBot.dll"
#import

//--- vstupy (rovnake ako parametre strategie v NinjaTraderi)
input string InpProfile             = TRADEBOT_DEFAULT_PROFILE; // Profil: nazov JSON v Common\Files\TradeBot\profiles\<kluc>\ alebo cela cesta
input int    InpServerGmtOffsetMin  = 0;      // Posun casu servera brokera voci UTC v minutach (GMT+3 = 180); 0 = naživo zistí sám zo servera (aj letný čas), v testeri 0
input bool   InpServerDstNy         = true;   // Pri zistenom posune (0 vyssie): server meni letny cas s New Yorkom (FTMO GMT+2/+3) - stare bary sa prepocitaju posunom platnym v ich den
input int    InpMagic               = 20260925; // Magic number
input string InpSlot                = "";     // Slot nasadenia v id instancie (viac nasadeni tej istej strategie na symbole a TF); prazdny = bez neho
input bool   InpExportSignals       = true;   // Exportovat signaly (CSV do Common\Files\TradeBot\logs, na porovnanie s Testerom)
input bool   InpLogEvents           = false;  // Logovat prechody stavov do Experts logu
input bool   InpShowDrawings        = true;   // Kreslit objekty engine-u na graf (zony, SL/TP, vstupy...)
input bool   InpShowSessionBg       = false;  // Kreslit aj pozadie seans (Pine bgcolor)
input int    InpReplayBars          = 0;      // Kolko uzavretych barov prehrat pred startom (0 = 2 x predhistoria engine-u)
input string InpScreenshotFile      = "";     // Po prehrati predhistorie ulozit screenshot grafu (MQL5\Files\...png) - diagnostika
input bool   InpCloseAfterShot      = false;  // ...a potom terminal zavriet (davkove overenie kreslenia)
input double InpPointValueOverride  = 0;      // Hodnota bodu (1.0 ceny) za 1 lot v mene uctu; 0 = zo SymbolInfo
input bool   InpTelemetry           = true;   // Live telemetria: JSONL spool do Common\Files\TradeBot\spool (docs/LIVE.md)
input bool   InpTelemetryInTester   = false;  // ...aj v Strategy Testeri (len na overenie; inak tester spool nepise)
input bool   InpRestoreState        = true;   // Po restarte prevziat obchody spred neho (Common\Files\TradeBot\state, mimo testera)
input int    InpDeviationPts        = 50;     // Povoleny sklz market orderov v bodoch symbolu (ako exekutor; 10 = 0,1 bodu na US100.cash -> requote)
input bool   InpDailyStop           = true;   // Denny stop uctu (SMERNICA V2 U1): equity o InpDailyStopPct % pod max(balance, equity) zo zaciatku dna = zavriet vsetky pozicie a prikazy uctu, do noveho dna nic; false = vypnuty s varovanim (docs/DAILY_STOP.md)
input double InpDailyStopPct        = 4.0;    // ...pokles v % od zaciatku obchodneho dna; 0 = vypnuty (varovanie pri starte)
input string InpDailyStopZone       = "Europe/Prague"; // ...casove pasmo zaciatku dna (IANA; CME/Apex: America/New_York)
input string InpDailyStopTime       = "00:00"; // ...zaciatok obchodneho dna HH:MM v tom pasme (CME: 18:00)
input double InpMaxOpenRiskPct      = 1.5;    // Sucasne riziko uctu: sucet rizik do SL vsetkych pozicii a noveho obchodu najviac % equity, inak sa vstup neposle; 0 = vypnute (len nazivo)
input double InpPostFillTolPct      = 10.0;   // Kontrola rizika po fille: zmensit / zavriet az nad InpMaxOpenRiskPct x (1 + toto/100) - rezerva na sklz vstupu a pohyb equity (39 C3); 0 = presne, najviac 25
input string InpAccountGroups       = "";     // Ucty, ktore sa scitavaju (kontrola duplicity pri starte): skupiny loginov oddelene ';', loginy ',' - napr. 111,222;333,444

//--- stav adaptera
int              g_engine      = -1;          // handle v StaticHost
int              g_chartTfMin  = 0;
long             g_stepMs      = 0;
int              g_htfMin      = 0;
ENUM_TIMEFRAMES  g_htfPeriod   = PERIOD_CURRENT;
long             g_htfStepMs   = 0;
int              g_required    = 0;           // RequiredHistory
int              g_live        = 0;           // LiveHistory: predhistoria aj pre indikatory na vlastnom TF
int              g_chartBars   = 0;
int              g_htfBars     = 0;
datetime         g_lastChart   = 0;           // cas otvorenia posledneho SPRACOVANEHO baru grafu (server)
datetime         g_lastHtf     = 0;
long             g_firstBarMs  = 0, g_lastBarMs = 0;
int              g_maxDailyWins = 0;
int              g_export      = INVALID_HANDLE;
bool             g_spool       = false;       // live telemetria otvorena (StaticHost::SpoolOpen)
long             g_dealMs      = 0;           // cas spracuvaneho dealu v ms UTC (DEAL_TIME_MSC) - HandleDeal, SpoolFill
datetime         g_lastM1      = 0;           // cas otvorenia posledneho 1m baru v telemetrii (server), 0 = este ziadny
bool             g_hedging     = false;
bool             g_replaying   = false;       // prehravanie predhistorie pri starte (bez obchodov)
int              g_tradeAllowed = -1;         // posledny zisteny stav povolenia obchodovat (-1 = este nezistene)
CTrade           g_trade;

//--- sledovane ordery (zrkadlo `Tracked` v NinjaTrader adapteri)
struct Tracked
  {
   string   id;
   ulong    orderTicket;      // cakajuci vstup (0 = market alebo uz vyplneny)
   ulong    positionTicket;   // pozicia po vyplneni (hedging: ticket pozicie; netting: POSITION_ID dealu)
   ulong    slTicket, tpTicket;   // netting: vlastne vystupne ordery (stop + limit) s komentarom = id
   bool     filled;
   bool     isMarket;         // market vstup: medzi odoslanim a dealom sa pocita ako pozicia
   double   lots;             // objem vstupu
   double   openQty;
   int      dir;              // 1 long, -1 short
   double   entry, stopLoss, takeProfit;
   bool     hasTrail;
   double   trailActivation, trailOffset;
   double   lockAct, lockLvl;     // zamok (break-even) z planu: `la` / `ll`, 0 = bez zamku
   double   extreme;          // najlepsia cena od vstupu
   double   lastStop;
   string   ot;               // Limit / Stop / Market
   bool     parked;           // odlozeny vstup: bezi pozicia, u brokera nie je (Pine `pyramiding=0`)
   // straz pozicie (audit N-LIVE-3, N-LIVE-4) - len v pamati, po restarte od nuly
   double   sbid, sask;       // kurz pri odoslani vstupu (SMERNICA V2 U2) - do `fill` ako sb/sa/st
   long     sms;
   double   cbid, cask;       // kurz pri odoslani trhoveho zatvorenia
   long     cms;
   datetime noStopFirst;      // od kedy pozicia nema SL bez prerusenia (V2 U1.3: po 5 s zavriet trhom)
   ulong    closeTicket;      // trhove zatvorenie (netting: order "close:<id>")
   bool     closing;          // zatvara sa trhom (close, koniec seansy, flatten); pri neuspechu znova z OnTimer
   int      closeFails;
   datetime closeRetryAt;
   bool     protect;          // zatvorenie nepreslo MaxCloseAttempts-krat: medzi pokusmi stoja SL/TP znova
   int      slFails;          // kolko pokusov polozit chybajuci SL zlyhalo
   datetime noStopSince;      // od kedy pozicia nema SL (0 = ma)
   bool     cancelWanted;     // cakajuci vstup sa nepodarilo zrusit - OnTimer to skusa znova
   datetime goneSince;        // od kedy pozicia / cakajuci vstup u brokera chyba bez dealu (0 = je tam) - ReconcileBroker
   bool     exitsStale;       // netting: SL/TP stoja so starym objemom (zrusenie pred novou dvojicou nepreslo) - M-LIVE-5
   bool     resumeClose;      // zo stavu: pred restartom sa zatvarala trhom - po prevzati sa zatvaranie dokonci
  };
const int GoneGraceSec     = 10;  // pozicia / order u brokera chyba: tolko sekund sa caka na deal, potom sa zladi z historie
const int ConnectSettleSec = 30;  // po pripojeni sa pozicie chvilu synchronizuju - dovtedy sa "chyba" neposudzuje
const int NoStopGraceSec   = 2;   // pozicia bez SL: po tolkych sekundach sa polozi znova
const int MaxExitAttempts  = 3;   // ...najviac tolkokrat, potom sa zavrie trhom
const int MaxCloseAttempts = 3;   // po tolkych neuspesnych zatvoreniach trhom stoja SL/TP medzi pokusmi znova

void ResetGuard(Tracked &t)
  {
   t.closeTicket = 0; t.closing = false; t.closeFails = 0; t.closeRetryAt = 0; t.protect = false;
   t.slFails = 0; t.noStopSince = 0; t.cancelWanted = false; t.goneSince = 0; t.exitsStale = false; t.resumeClose = false;
   t.noStopFirst = 0; t.sbid = 0; t.sask = 0; t.sms = 0; t.cbid = 0; t.cask = 0; t.cms = 0;
  }
Tracked g_orders[];

//--- ovladanie na dialku (docs/LIVE.md, faza 2): Common\Files\TradeBot\control\<instancia>.json
string g_instance       = "";          // id instancie = adresar spoolu (StaticHost::SpoolInstance / InstanceId)
string g_controlPath    = "";          // relativne k Common\Files (FILE_COMMON)
string g_mode           = "enabled";   // enabled / paused / flatten
string g_profile        = "";          // profil, z ktoreho bezi engine (nazov alebo cesta ako v InpProfile / control)
string g_pendingProfile = "";          // zmena profilu, ktora caka, kym bude strategia flat
long   g_controlMtime   = -2;          // posledne videne FILE_MODIFY_DATE (-1 = subor nie je)
long   g_controlSize    = -2;
bool   g_controlOn      = false;       // len mimo Strategy Testera
string g_profileText    = "";          // config, z ktoreho bezi engine - iny obsah suboru profilu = nove parametre
long   g_profileMtime   = -2;          // FILE_MODIFY_DATE suboru profilu pri poslednom citani
bool   g_shotDone       = false;       // screenshot (InpScreenshotFile) uz bol - timer je od toho spolocny
bool   g_suppressLogged = false;       // "vstup potlaceny" sa loguje raz na zmenu rezimu

//--- denny limit vyhier (Pine `dailyWinsCount`): vyhra = obchod zavrety na SL/TP so ziskom > 0 voci planovanemu
//--- vstupu; zavretie enginom (close, koniec seansy) sa nepocita. `seen` = stav na konci predosleho baru,
//--- presne ako v NinjaTrader adapteri (engine sa pyta na zaciatku baru).
long   g_winsDay = 0;      int g_winsCount = 0;
long   g_winsSeenDay = 0;  int g_winsSeen = 0;
long   g_limitLoggedDay = 0;
int    g_staleLogged = 0;

//--- pamat obchodov cez restart terminalu (docs/MT5.md, "Restart terminalu s otvorenymi obchodmi"): mimo Strategy
//--- Testera sa stav adaptera (sledovane vstupy, plan, trailing, denny limit) pise pri kazdej zmene do suboru
//--- Common\Files\TradeBot\state\<instancia>.json; po starte sa zladi s tym, co je naozaj u brokera (RestoreState).
bool   g_stateOn   = false;
string g_stateText = "";      // naposledy zapisany obsah - nezmeneny sa neprepisuje
bool   g_stateWarned = false;
//--- Zladenie s brokerom ma zmysel az po pripojeni: pred nim terminal pozicie "nema" a stav by sa zahodil ako
//--- zavrety (audit M-LIVE-4; exekutor to robi rovnako). Kym caka, stav sa neprepisuje a vstupy sa neposielaju.
bool     g_restorePending = false;
datetime g_connectedSince = 0;   // od kedy je terminal pripojeny k brokerovi (cas PC; 0 = nie je)

bool BrokerReady() { return TerminalInfoInteger(TERMINAL_CONNECTED) && AccountInfoInteger(ACCOUNT_LOGIN) != 0; }

//+------------------------------------------------------------------+
//| Pomocne                                                          |
//+------------------------------------------------------------------+
string Num(double v) { return StringFormat("%.17g", v); }

//| Posun casu servera voci UTC v sekundach. Vstup InpServerGmtOffsetMin != 0 plati napevno; pri 0 sa naživo     |
//| zisti zo servera (TimeTradeServer - TimeGMT, zaokruhlene na 15 min) a prepocita sa kazdych 5 s v OnTimer,  |
//| takze zmenu letneho casu brokera (GMT+2 <-> GMT+3) EA chyti sam - deje sa cez vikend, ked trh nebezi.      |
//| (20. 10. 2026: NOA a TKS na FTMO boli nasadene s 0 a mali cas sviecok o 3 h posunuty -> zla seansa NY.)   |
//| Zisteny posun plati pre DNESOK. Bary spred zmeny letneho casu (predhistoria, doplnenie 1m do telemetrie,  |
//| obnova stavu, kresby) maju posun svojho dna: pri InpServerDstNy = posun dnes + (posun NY v den baru -       |
//| posun NY dnes). (3. 11. 2026: po prechode FTMO GMT+3 -> GMT+2 prehral EA bary spred 1. 11. o hodinu        |
//| neskor, NOA pocitala pasmo 15 dni z 8:30-15:00 NY namiesto 9:30-16:00 NY.)                                 |
int g_gmtOffsetSec = 0;
int g_nyNowSec = 0;      // posun New Yorku voci UTC v case zistenia g_gmtOffsetSec (par sa meni spolu)

/// Nta nedela mesiaca o `hourUtc` UTC (sekundy UTC).
long NthSundayUtc(int year, int mon, int nth, int hourUtc)
  {
   MqlDateTime d; ZeroMemory(d);
   d.year = year; d.mon = mon; d.day = 1;
   datetime first = StructToTime(d);
   TimeToStruct(first, d);                                   // day_of_week: 0 = nedela
   int day = 1 + (7 - d.day_of_week) % 7 + 7 * (nth - 1);
   return (long)first + (long)(day - 1) * 86400 + (long)hourUtc * 3600;
  }
/// Posun New Yorku voci UTC v sekundach: letny cas od 2. nedele marca do 1. nedele novembra, oboje o 2:00 miestneho.
int NyOffsetSec(long utcSec)
  {
   MqlDateTime d; TimeToStruct((datetime)utcSec, d);
   bool dst = utcSec >= NthSundayUtc(d.year, 3, 2, 7) && utcSec < NthSundayUtc(d.year, 11, 1, 6);
   return dst ? -4 * 3600 : -5 * 3600;
  }
bool OffsetFollowsNy() { return InpServerDstNy && InpServerGmtOffsetMin == 0 && !MQLInfoInteger(MQL_TESTER); }
/// Posun servera voci UTC v danom okamihu (UTC).
int OffsetAtUtc(long utcSec)
  {
   if(!OffsetFollowsNy()) return g_gmtOffsetSec;
   return g_gmtOffsetSec + NyOffsetSec(utcSec) - g_nyNowSec;
  }

int DetectGmtOffsetSec()
  {
   if(InpServerGmtOffsetMin != 0) return InpServerGmtOffsetMin * 60;
   if(MQLInfoInteger(MQL_TESTER)) return 0;   // v testeri TimeGMT nepozna skutocny posun brokera
   long diff = (long)TimeTradeServer() - (long)TimeGMT();
   return (int)(MathRound(diff / 900.0) * 900);
  }
void RefreshGmtOffset()
  {
   int sec = DetectGmtOffsetSec();
   // posun NY sa berie spolu s posunom servera: cez vikend zmeny (trh stoji) sa moze jeden zmenit skor
   int ny = MQLInfoInteger(MQL_TESTER) ? 0 : NyOffsetSec((long)TimeGMT());
   if(sec != g_gmtOffsetSec)
      Print("TradeBot: posun casu servera voci UTC ", g_gmtOffsetSec / 60, " -> ", sec / 60, " min",
            InpServerGmtOffsetMin != 0 ? " (vstup)" : " (zistene zo servera)",
            OffsetFollowsNy() ? StringFormat(", NY UTC%+d h, starsie bary podla letneho casu NY", ny / 3600) : "");
   g_gmtOffsetSec = sec;
   g_nyNowSec = ny;
  }
/// Cas servera -> ms UTC. Prvy odhad UTC dnesnym posunom, potom posun platny v ten okamih (zmeny su cez vikend,
/// takze odhad o hodinu vedla den zmeny neprekroci, kym trh bezi).
long ToMs(datetime serverTime)
  {
   long t = (long)serverTime;
   return (t - (long)OffsetAtUtc(t - (long)g_gmtOffsetSec)) * 1000;
  }
datetime FromMs(long ms) { long utc = ms / 1000; return (datetime)(utc + (long)OffsetAtUtc(utc)); }

long UtcDay(long ms)
  {
   MqlDateTime d; TimeToStruct((datetime)(ms / 1000), d);
   return (long)d.year * 10000 + d.mon * 100 + d.day;
  }

bool HasRealVolume()
  {
   MqlRates r[];
   if(CopyRates(_Symbol, PERIOD_CURRENT, 1, 50, r) <= 0) return false;
   for(int i = 0; i < ArraySize(r); i++) if(r[i].real_volume > 0) return true;
   return false;
  }

double BarVolume(const MqlRates &r, bool real) { return real ? (double)r.real_volume : (double)r.tick_volume; }

ENUM_TIMEFRAMES PeriodOfMinutes(int minutes)
  {
   switch(minutes)
     {
      case 1: return PERIOD_M1;   case 2: return PERIOD_M2;   case 3: return PERIOD_M3;   case 4: return PERIOD_M4;
      case 5: return PERIOD_M5;   case 6: return PERIOD_M6;   case 10: return PERIOD_M10; case 12: return PERIOD_M12;
      case 15: return PERIOD_M15; case 20: return PERIOD_M20; case 30: return PERIOD_M30; case 60: return PERIOD_H1;
      case 120: return PERIOD_H2; case 180: return PERIOD_H3; case 240: return PERIOD_H4; case 360: return PERIOD_H6;
      case 480: return PERIOD_H8; case 720: return PERIOD_H12; case 1440: return PERIOD_D1; case 10080: return PERIOD_W1;
     }
   return PERIOD_CURRENT;
  }

string EngineError(string where)
  {
   string e = StaticHost::LastError();
   return "TradeBot " + TRADEBOT_ENGINE_KEY + ": " + where + ": " + e;
  }

datetime g_engineFailNoted = 0;   // kedy sa chyba enginu naposledy hlasila hubu (cas PC)
int      g_engineFails     = 0;   // kolko ich bolo od posledneho hlasenia

/// Chyba enginu pocas behu (OnBar, FeedHtf, EodDue): do Experts logu vzdy, do hubu ako `note error` s tlmenim
/// (prva hned, dalsie raz za 15 min s poctom) - bar je uz spracovany, takze strazca feedu mlci a bez hlasenia
/// by strategia ticho prestala obchodovat (audit M-LIVE-8).
void EngineFail(string where)
  {
   string msg = EngineError(where);
   g_engineFails++;
   if(g_replaying || MQLInfoInteger(MQL_TESTER)) { Print(msg); return; }
   datetime now = TimeLocal();
   if(g_engineFailNoted != 0 && now - g_engineFailNoted < 15 * 60) { Print(msg); return; }
   Report("error", msg + (g_engineFails > 1 ? " (" + IntegerToString(g_engineFails) + "x od posledneho hlasenia)" : "")
          + " - bar sa neobchodoval, trailing a zatvorenie na bare stoja");
   g_engineFailNoted = now;
   g_engineFails = 0;
  }

//+------------------------------------------------------------------+
//| Profil a instrument                                              |
//+------------------------------------------------------------------+
// Vsetko cita a pise cez FILE_COMMON (%APPDATA%\MetaQuotes\Terminal\Common\Files): Strategy Tester bezi
// v agentovi s vlastnym prazdnym MQL5\Files, terminalove Files tam nie su - Common je spolocne obom.
string ReadTextFile(string path)
  {
   // zdielane citanie: control subor prepisuje agent (tmp + rename) aj pocas behu EA
   int h = FileOpen(path, FILE_READ | FILE_BIN | FILE_COMMON | FILE_SHARE_READ | FILE_SHARE_WRITE);
   if(h == INVALID_HANDLE) return "";
   uchar bytes[];
   int n = (int)FileSize(h);
   ArrayResize(bytes, n);
   FileReadArray(h, bytes, 0, n);
   FileClose(h);
   return CharArrayToString(bytes, 0, n, CP_UTF8);
  }

/// Profil ako nazov (`multicharts_mnq_3m`) alebo cesta - z InpProfile aj z control suboru (rovnake pravidla).
string ResolveProfilePath(string spec)
  {
   // vsetko je relativne k Common\Files (sandbox FileOpen s FILE_COMMON); cela cesta sa berie tak, ako je
   if(StringFind(spec, "\\") >= 0 || StringFind(spec, "/") >= 0) return spec;
   string name = spec;
   if(StringLen(name) < 5 || StringSubstr(name, StringLen(name) - 5) != ".json") name += ".json";
   return "TradeBot\\profiles\\" + TRADEBOT_ENGINE_KEY + "\\" + name;
  }

string InstrumentJson(bool realVolume)
  {
   double tick = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);   // za 1 lot, v mene uctu
   double pointValue = InpPointValueOverride > 0 ? InpPointValueOverride : (tick > 0 ? tickValue / tick : 0);
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double minQty = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   return StringFormat("{\"symbol\":\"%s\",\"venue\":\"mt5\",\"tick_size\":%s,\"point_value\":%s,"
                       "\"qty_step\":%s,\"min_qty\":%s,\"has_real_volume\":%s}",
                       _Symbol, Num(tick), Num(pointValue), Num(step), Num(minQty), realVolume ? "true" : "false");
  }

//+------------------------------------------------------------------+
//| Export signalov - ten isty tvar ako NinjaTrader (`tester.ninjatrader compare`)                     |
//+------------------------------------------------------------------+
void OpenExport()
  {
   string stamp = TimeToString(TimeLocal(), TIME_DATE | TIME_MINUTES);
   StringReplace(stamp, ":", "");
   StringReplace(stamp, ".", "");
   StringReplace(stamp, " ", "-");
   string sym = _Symbol;
   StringReplace(sym, ".", "");
   string name = StringFormat("TradeBot\\logs\\%s_%s_%dm_%s_%d.csv", TRADEBOT_ENGINE_KEY, sym, g_chartTfMin, stamp, (int)GetTickCount());
   g_export = FileOpen(name, FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(g_export == INVALID_HANDLE) { Print("TradeBot: export sa neda otvorit: ", name, " (", GetLastError(), ")"); return; }
   FileWriteString(g_export, "kind;bar_open_ms;id;a;b;entry;sl;tp;qty;ready;text\n");
  }

void ExportOrders(long barMs, CJson *out, bool ready)
  {
   if(g_export == INVALID_HANDLE || out == NULL) return;
   CJson *orders = out.Find("o");
   for(int i = 0; orders != NULL && i < orders.Size(); i++)
     {
      CJson *o = orders.At(i);
      string a = o.Str("a");
      string action = a == "entry" ? "Entry" : (a == "cancel" ? "Cancel" : "Close");
      CJson *p = o.Find("p");
      string plan = p == NULL ? ";;;" : Num(p.Dbl("e")) + ";" + Num(p.Dbl("sl")) + ";" + Num(p.Dbl("tp")) + ";" + Num(p.Dbl("q"));
      FileWriteString(g_export, StringFormat("order;%I64d;%s;%s;%s;%s;%s;%s\n", barMs, o.Str("id"), action, o.Str("ot"),
                                             plan, ready ? "1" : "0", o.Str("r")));
     }
   CJson *events = out.Find("e");
   for(int i = 0; events != NULL && i < events.Size(); i++)
     {
      CJson *e = events.At(i);
      string reason = e.Str("r");
      StringReplace(reason, ";", ",");
      StringReplace(reason, "\n", " ");
      FileWriteString(g_export, StringFormat("event;%I64d;%d;%d;%d;;;;;;%s\n", barMs, (int)e.Dbl("z"), (int)e.Dbl("f"),
                                             (int)e.Dbl("to"), reason));
     }
  }

/// Vyplnenie u brokera (zrkadlo `ExportFill` v NinjaTrader adapteri): `in` = vstup, `out` = vystup; cas dealu v ms UTC.
void ExportFill(datetime dealTime, string id, bool entry, string exitName, double price, double volume)
  {
   if(g_export == INVALID_HANDLE) return;
   FileWriteString(g_export, StringFormat("fill;%I64d;%s;%s;%s;%s;;;%s;%s;\n", ToMs(dealTime), id, entry ? "in" : "out", exitName,
                                          Num(price), Num(volume), g_replaying || MQLInfoInteger(MQL_TESTER) ? "0" : "1"));
   if(!MQLInfoInteger(MQL_TESTER)) FileFlush(g_export);
  }

void CloseExport()
  {
   if(g_export == INVALID_HANDLE) return;
   FileWriteString(g_export, StringFormat("stat;0;adapter_chart_bars;%d;;;;;;;\n", g_chartBars));
   FileWriteString(g_export, StringFormat("stat;0;adapter_htf_bars;%d;;;;;;;\n", g_htfBars));
   FileWriteString(g_export, StringFormat("stat;0;adapter_first_bar_ms;%I64d;;;;;;;\n", g_firstBarMs));
   FileWriteString(g_export, StringFormat("stat;0;adapter_last_bar_ms;%I64d;;;;;;;\n", g_lastBarMs));
   if(g_engine > 0)
     {
      CJson *stats = JsonParse(StaticHost::Stats(g_engine));
      for(int i = 0; stats != NULL && i < stats.Size(); i++)
         FileWriteString(g_export, StringFormat("stat;0;%s;%s;;;;;;;\n", stats.At(i).key, Num(stats.At(i).num)));
      delete stats;
     }
   FileClose(g_export);
   g_export = INVALID_HANDLE;
  }

//+------------------------------------------------------------------+
//| Zivotny cyklus                                                   |
//+------------------------------------------------------------------+
int OnInit()
  {
   if(PeriodSeconds() % 60 != 0)
     { Print("TradeBot: strategia bezi len na minutovom grafe (limity su v baroch)"); return INIT_PARAMETERS_INCORRECT; }
   g_chartTfMin = PeriodSeconds() / 60;
   g_stepMs = (long)g_chartTfMin * 60000;
   RefreshGmtOffset();   // pred predhistoriou: casy barov idu do engine-u v UTC
   g_hedging = AccountInfoInteger(ACCOUNT_MARGIN_MODE) == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;

   if(StaticHost::Version() != 8)
     { Print("TradeBot: ina verzia fasady TradeBot.dll (cakam 8, docs/MT5.md), preinstaluj: python -m tradebot.adapters.mt5 install"); return INIT_FAILED; }
   if(DailyStopOn() && StaticHost::DailyStopText(DailyStopDir(), DailyStopAccount(), InpDailyStopPct, InpDailyStopZone, InpDailyStopTime) == "")
     { Print("TradeBot: denny stop - zle nastavenie: ", StaticHost::LastError()); return INIT_PARAMETERS_INCORRECT; }

   // Ovladanie na dialku: id instancie je zname este pred engine-om (rovnake polia ako spool), control subor
   // moze uz pri starte urcit rezim a profil - chybajuci subor = enabled + InpProfile (docs/LIVE.md, faza 2).
   g_controlOn = MQLInfoInteger(MQL_TESTER) == 0;
   g_instance = StaticHost::InstanceIdSlot("mt5", AccountId(), _Symbol, g_chartTfMin, TRADEBOT_ENGINE_KEY, InpSlot);
   g_controlPath = "TradeBot\\control\\" + g_instance + ".json";
   g_profile = InpProfile;
   string source = "default";
   if(g_controlOn)
     {
      g_controlMtime = FileGetInteger(g_controlPath, FILE_MODIFY_DATE, true);
      g_controlSize = g_controlMtime < 0 ? -1 : FileGetInteger(g_controlPath, FILE_SIZE, true);
      string mode, profile;
      if(g_controlMtime >= 0 && ReadControl(mode, profile) > 0)
        {
         g_mode = mode;
         if(profile != "") g_profile = profile;
         source = "control";
        }
     }

   string profilePath = ResolveProfilePath(g_profile);
   string config;
   int h = CreateEngine(profilePath, config);
   if(h <= 0) return INIT_FAILED;
   AdoptEngine(h);
   RememberProfile(profilePath, config);

   g_trade.SetExpertMagicNumber(InpMagic);
   g_trade.SetTypeFillingBySymbol(_Symbol);
   g_trade.SetDeviationInPoints(InpDeviationPts);

   if(InpExportSignals) OpenExport();
   OpenSpool(g_profile);
   PrintEngineInfo(profilePath);
   if(!DailyStopOn())
     {
      string off = "TradeBot: POZOR, denny stop uctu je vypnuty (InpDailyStop / InpDailyStopPct 0) - ucet nema poistku -4 % (SMERNICA V2 U1)";
      Report("warn", off);
      SpoolGuard("off", off, -1, -1);
     }
   if(StaticHost::RiskTolerance(InpPostFillTolPct) != InpPostFillTolPct)
      Report("warn", StringFormat("TradeBot: InpPostFillTolPct %.1f je mimo 0-25 %% - jadro pouzije %.1f (39 C11)",
                                  InpPostFillTolPct, StaticHost::RiskTolerance(InpPostFillTolPct)));
   if(!DupCheck())
     {
      string dup = "TradeBot: " + TRADEBOT_ENGINE_KEY + " s profilom " + g_profile + " uz bezi na ucte skupiny " + AccountGroup()
                   + " (" + DupOtherOwner() + ") - start odmietnuty, ucty sa scitavaju (SMERNICA V2 U1.4)";
      Report("error", dup);
      SpoolGuard("duplicate", dup, -1, -1);
      return INIT_FAILED;
     }
   if(g_gmtOffsetSec == 0)
      Print("TradeBot: POZOR, posun servera voci UTC je 0 - seansy engine-u su v UTC/pasme profilu, skontroluj InpServerGmtOffsetMin");

   if(InpShowDrawings) ObjectsDeleteAll(0, TB_OBJ_PREFIX);   // zvysky z predoslej instancie EA
   if(InpScreenshotFile != "") { ChartSetInteger(0, CHART_SCALE, 2); ChartSetInteger(0, CHART_SHOW_GRID, false); }   // pred kreslenim: pozadia popiskov sa pocitaju z mierky
   ReplayHistory();
   SpoolMinutes();
   // od teraz kazdy riadok spoolu hned na disk (nazivo); tester si flushuje po davkach
   if(g_spool && !MQLInfoInteger(MQL_TESTER) && StaticHost::SpoolRealtime(g_engine, true) < 0) Print(EngineError("SpoolRealtime"));
   SpoolControl(g_mode, g_profile, source);
   // obchody spred restartu (az po predhistorii - ta sa prehrava bez obchodov a s prazdnym zoznamom vstupov)
   g_stateOn = g_controlOn;
   if(g_stateOn && InpRestoreState)
     {
      if(MQLInfoInteger(MQL_TESTER) || BrokerReady()) RestoreState();
      else
        {
         // terminal sa este neprihlasil (start s EA na grafe): zladenie spravi OnTimer po pripojeni
         g_restorePending = true;
         Print("TradeBot: cakam na pripojenie k brokerovi - obchody spred restartu sa zladia potom, nove vstupy dovtedy stoja");
        }
     }
   // rezim flatten z control suboru plati aj na prevzate pozicie (pred prevzatim nebolo co zatvorit - audit N-LIVE-9)
   if(g_mode == "flatten" && ArraySize(g_orders) > 0) { Print("TradeBot control: flatten po prevzati obchodov"); Flatten("tb_flatten"); }
   SaveState();
   SpoolBrokerPosition();
   if(g_controlOn)
      Print("TradeBot control: instancia ", g_instance, ", subor Common\\Files\\", g_controlPath, g_controlMtime >= 0 ? " (existuje)" : " (nie je)",
            ", rezim ", g_mode, " (", source, ")", g_mode == "enabled" ? "" : " - nove vstupy sa neposielaju");
   // jeden spolocny timer: screenshot raz (graf sa musi najprv vykreslit), control subor kazde 2 s
   // (jeden FileGetInteger na tik; pokyn z webapp = heartbeat agenta 3 s + tento interval)
   if(g_controlOn || InpScreenshotFile != "") EventSetTimer(2);
   return INIT_SUCCEEDED;
  }

string AccountId() { return IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)) + "-" + AccountInfoString(ACCOUNT_SERVER); }

string StatePath() { return "TradeBot\\state\\" + g_instance + ".json"; }

/// Engine z profilu (config JSON z Common\Files, instrument zo SymbolInfo): handle > 0, alebo -1 (dovod v logu).
/// `config` = precitany obsah profilu (pre `CheckProfileFile`).
int CreateEngine(string profilePath, string &config)
  {
   config = ReadTextFile(profilePath);
   if(config == "") { Print("TradeBot: profil sa nenasiel: Common\\Files\\", profilePath, " (", GetLastError(), ")"); return -1; }
   int h = StaticHost::Create(TRADEBOT_ENGINE_KEY, config, InstrumentJson(HasRealVolume()), g_chartTfMin);
   if(h <= 0) { Print(EngineError("Create")); return -1; }
   int htfMin = StaticHost::HtfTfMinutes(h);
   if(htfMin > 0 && PeriodOfMinutes(htfMin) == PERIOD_CURRENT)
     { Print("TradeBot: informativny TF ", htfMin, "m MetaTrader nepozna (zvol iny zoneDetectionTF)"); StaticHost::Destroy(h); return -1; }
   return h;
  }

/// Prevezme engine: co adapter potrebuje vediet na kazdom bare (predhistoria, HTF, denny limit).
void AdoptEngine(int h)
  {
   g_engine = h;
   g_required = StaticHost::RequiredHistory(h);
   g_live = StaticHost::LiveHistory(h);
   g_htfMin = StaticHost::HtfTfMinutes(h);
   g_htfPeriod = g_htfMin > 0 ? PeriodOfMinutes(g_htfMin) : PERIOD_CURRENT;
   g_htfStepMs = (long)g_htfMin * 60000;
   CJson *stats = JsonParse(StaticHost::Stats(h));
   g_maxDailyWins = stats != NULL && stats.Find("max_daily_wins") != NULL ? (int)stats.Dbl("max_daily_wins") : 0;
   delete stats;
  }

void PrintEngineInfo(string profilePath)
  {
   Print("TradeBot ", TRADEBOT_ENGINE_KEY, ": TF ", g_chartTfMin, "m, predhistoria ", g_required, " barov, HTF ", g_htfMin,
         "m, tick ", SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE), ", ucet ", g_hedging ? "hedging" : "netting",
         ", server UTC", g_gmtOffsetSec >= 0 ? "+" : "", g_gmtOffsetSec / 3600.0, "h", InpServerGmtOffsetMin != 0 ? "" : " (zistene)", ", profil ", profilePath);
  }

//+------------------------------------------------------------------+
//| Ovladanie na dialku (docs/LIVE.md, faza 2): control subor podla mtime                              |
//+------------------------------------------------------------------+
/// Precita control subor: 1 = platny (`mode`, `profile`), 0 = neda sa otvorit, -1 = neplatny (zalogovane).
int ReadControl(string &mode, string &profile)
  {
   string text = ReadTextFile(g_controlPath);
   if(text == "") return 0;
   CJson *root = JsonParse(text);
   if(root == NULL || root.type != JSON_OBJECT)
     { if(root != NULL) delete root; Print("TradeBot control: neplatny JSON v Common\\Files\\", g_controlPath, " - ostava rezim ", g_mode); return -1; }
   mode = root.Str("mode");
   profile = root.Str("profile");
   delete root;
   if(mode == "") mode = "enabled";
   if(mode != "enabled" && mode != "paused" && mode != "flatten")
     { Print("TradeBot control: neznamy rezim '", mode, "' v Common\\Files\\", g_controlPath, " - ostava rezim ", g_mode); return -1; }
   return 1;
  }

/// Kazdych 5 s (OnTimer) a pri kazdom novom bare: zmena mtime/velkosti = precitat a aplikovat; inak len skusit
/// cakajucu zmenu profilu. Nezavisi od barov - funguje aj so zavretym trhom.
void CheckControl()
  {
   if(!g_controlOn || g_engine <= 0) return;
   CheckProfileFile();
   long mtime = FileGetInteger(g_controlPath, FILE_MODIFY_DATE, true);   // -1 = subor nie je
   long size = mtime < 0 ? -1 : FileGetInteger(g_controlPath, FILE_SIZE, true);
   if(mtime == g_controlMtime && size == g_controlSize) { RetryPendingProfile(); return; }
   if(mtime < 0)
     {
      // subor zmizol = enabled + profil zo vstupu EA (docs/LIVE.md)
      g_controlMtime = mtime; g_controlSize = size;
      Print("TradeBot control: subor Common\\Files\\", g_controlPath, " zmizol - enabled + InpProfile");
      ApplyControl("enabled", InpProfile, "default");
      return;
     }
   string mode, profile;
   int r = ReadControl(mode, profile);
   if(r == 0) return;   // prave sa prepisuje (tmp + rename) - skusi sa o 5 s
   g_controlMtime = mtime; g_controlSize = size;
   if(r < 0) return;    // neplatny obsah: ostava posledny rezim, zalogovane raz (mtime si pamatame)
   ApplyControl(mode, profile, "control");
  }

/// Aplikuje rezim a profil; kazda aplikovana zmena ide do spoolu ako `control` (mode, profile, source).
void ApplyControl(string mode, string profile, string source)
  {
   bool modeChanged = mode != g_mode;
   g_mode = mode;
   if(modeChanged)
     {
      g_suppressLogged = false;
      Print("TradeBot control: rezim ", mode, " (", source, ")", mode == "enabled" ? " - obchoduje sa normalne" : " - nove vstupy sa neposielaju");
     }
   if(mode == "flatten")
     {
      // raz: zrusit cakajuce vstupy a zavriet pozicie (dealy pridu cez OnTradeTransaction), dalej ako paused
      int pending = 0, open = 0;
      for(int i = 0; i < ArraySize(g_orders); i++) { if(g_orders[i].filled && g_orders[i].openQty > 0) open++; else pending++; }
      Flatten("tb_flatten");
      Print("TradeBot control: flatten - zrusenych ", pending, " cakajucich vstupov, zatvara sa ", open, " pozicii");
     }
   string want = profile == "" ? g_profile : profile;
   if(ResolveProfilePath(want) != ResolveProfilePath(g_profile))
     {
      if(!IsFlat())
        {
         g_pendingProfile = want;
         Print("TradeBot control: profil ", want, " caka, kym bude strategia bez pozicie a cakajucich vstupov (bezi ", g_profile, ")");
         SpoolControl(g_mode, want, "pending");
         return;
        }
      g_pendingProfile = "";
      RebuildEngine(want);   // pri chybe bezi dalej stary profil (zalogovane)
     }
   // naspat na bezici profil rusi cakajucu zmenu - nie vsak cakajuce nove parametre toho isteho (CheckProfileFile)
   else if(ResolveProfilePath(g_pendingProfile) != ResolveProfilePath(g_profile)) g_pendingProfile = "";
   SpoolControl(g_mode, g_profile, source);
   SaveState();
  }

/// Cakajuca zmena profilu (po deale, po bare, z timera): aplikuje sa, len co je strategia flat.
void RetryPendingProfile()
  {
   if(g_pendingProfile == "" || !IsFlat()) return;
   string want = g_pendingProfile;
   g_pendingProfile = "";
   if(RebuildEngine(want)) SpoolControl(g_mode, g_profile, "control");
  }

/// Subor profilu, z ktoreho bezi engine (zrkadlo NinjaTrader `ProfileCheck`): driver hubu pri rovnakom nazve
/// profilu prepise len `profiles\<kluc>\<profil>.json`, nazov v control subore sa nemeni. Kontroluje sa podla
/// mtime spolu s control suborom; iny obsah = ten isty profil sa prepne znova (novy engine, prehratie predhistorie,
/// nova session spoolu), ked je strategia flat - inak caka ako kazda zmena profilu. Terminal sa nerestartuje.
void CheckProfileFile()
  {
   if(g_pendingProfile != "") return;   // caka zmena - ta engine postavi aj tak nanovo
   string path = ResolveProfilePath(g_profile);
   long mtime = FileGetInteger(path, FILE_MODIFY_DATE, true);
   if(mtime < 0 || mtime == g_profileMtime) return;   // subor zmizol: bezi dalej, co je nacitane
   string text = ReadTextFile(path);
   if(text == "") return;   // prave sa prepisuje (tmp + rename) - skusi sa znova
   g_profileMtime = mtime;
   if(text == g_profileText) return;
   Print("TradeBot control: profil ", g_profile, " ma nove parametre (Common\\Files\\", path, ") - novy engine, ked bude strategia flat");
   g_pendingProfile = g_profile;
   if(!IsFlat()) { SpoolControl(g_mode, g_profile, "pending"); return; }
   RetryPendingProfile();
  }

void RememberProfile(string path, string config)
  {
   g_profileText = config;
   g_profileMtime = FileGetInteger(path, FILE_MODIFY_DATE, true);
  }

/// Bez pozicie a bez cakajucich vstupov u brokera (odlozene vstupy u brokera nie su - novy engine ich nepozna).
bool IsFlat()
  {
   if(g_restorePending) return false;   // co je u brokera, sa este nevie
   for(int i = 0; i < ArraySize(g_orders); i++)
     {
      if(g_orders[i].filled && g_orders[i].openQty > 0) return false;
      if(!g_orders[i].filled && !g_orders[i].parked && (g_orders[i].orderTicket > 0 || g_orders[i].isMarket)) return false;
     }
   return true;
  }

/// Zmena profilu: novy engine z noveho profilu, stary zahodit (spool zavriet s dovodom "profile"), stav adaptera
/// od nuly a predhistoriu prehrat znova - engine je deterministicky, vysledok je ako cerstvy start (docs/LIVE.md).
bool RebuildEngine(string spec)
  {
   string path = ResolveProfilePath(spec);
   string config;
   int h = CreateEngine(path, config);
   if(h <= 0) { Print("TradeBot control: profil ", spec, " sa neda nacitat - bezi dalej ", g_profile); return false; }
   RememberProfile(path, config);
   if(g_spool && StaticHost::SpoolClose(g_engine, "profile") < 0) Print(EngineError("SpoolClose"));
   g_spool = false;
   CloseExport();
   StaticHost::Destroy(g_engine);
   ArrayResize(g_orders, 0);
   g_winsDay = 0; g_winsCount = 0; g_winsSeenDay = 0; g_winsSeen = 0; g_limitLoggedDay = 0; g_staleLogged = 0;
   g_chartBars = 0; g_htfBars = 0; g_lastChart = 0; g_lastHtf = 0; g_firstBarMs = 0; g_lastBarMs = 0; g_lastM1 = 0;
   g_profile = spec;
   AdoptEngine(h);
   if(InpExportSignals) OpenExport();
   OpenSpool(spec);
   PrintEngineInfo(path);
   if(InpShowDrawings) ObjectsDeleteAll(0, TB_OBJ_PREFIX);
   ReplayHistory();
   SpoolMinutes();
   if(g_spool && !MQLInfoInteger(MQL_TESTER) && StaticHost::SpoolRealtime(g_engine, true) < 0) Print(EngineError("SpoolRealtime"));
   Print("TradeBot control: profil zmeneny na ", spec, " (Common\\Files\\", path, "), engine postaveny nanovo, predhistoria prehrana");
   SaveState();
   return true;
  }

bool g_spoolErr = false;   // posledne volanie spoolu zlyhalo - DLL ho po 30 s otvori znova (LiveSpool.Reopen)

/// Chyba telemetrie: vypise sa raz; volania idu dalej, aby sa spool po obnoveni znova zapisoval (audit N-LIVE-19).
void SpoolErr(string where)
  {
   if(g_spoolErr) return;
   g_spoolErr = true;
   Print(EngineError(where + " (telemetria prerusena, skusi sa znova o 30 s)"));
  }

void SpoolOk()
  {
   if(!g_spoolErr) return;
   g_spoolErr = false;
   Print("TradeBot: live telemetria znova bezi");
  }

void SpoolControl(string mode, string profile, string source)
  {
   if(!g_spool) return;
   if(StaticHost::SpoolControl(g_engine, mode, profile, source) < 0) SpoolErr("SpoolControl");
  }

//+------------------------------------------------------------------+
//| Live telemetria (docs/LIVE.md): DLL pise priamo na disk, nie cez MQL sandbox                        |
//+------------------------------------------------------------------+
/// `profile` = nazov profilu tak, ako ho pozna hub/driver (`deployment.profile`, InpProfile alebo control
/// subor) - nie rozriesena cesta; NinjaTrader posiela to iste, takze `hello.profile` sa da porovnat.
void OpenSpool(string profile)
  {
   bool tester = MQLInfoInteger(MQL_TESTER) != 0;
   if(!InpTelemetry || (tester && !InpTelemetryInTester)) return;
   string root = TerminalInfoString(TERMINAL_COMMONDATA_PATH) + "\\Files\\TradeBot\\spool";
   if(StaticHost::SpoolOpenSlot(g_engine, root, "mt5", AccountId(), _Symbol, profile, tester, InpSlot) < 0)
     { Print(EngineError("SpoolOpen (telemetria vypnuta)")); return; }
   g_spool = true;
   // id instancie zo spoolu je smerodajne (to iste, co InstanceId - control subor sa hlada podla neho)
   string instance = StaticHost::SpoolInstance(g_engine);
   if(instance != "" && instance != g_instance)
     { g_instance = instance; g_controlPath = "TradeBot\\control\\" + g_instance + ".json"; }
   Print("TradeBot: live telemetria -> ", StaticHost::SpoolPath(g_engine));
  }

/// Cas servera v ms (DEAL_TIME_MSC, MqlTick.time_msc) -> ms UTC.
long MscToMs(long msc) { return ToMs((datetime)(msc / 1000)) + msc % 1000; }

/// Cas dealu v ms UTC: DEAL_TIME_MSC, bez neho sekundy z DEAL_TIME. Deal musi byt v historii (HistoryDealSelect...).
long DealMs(ulong deal)
  {
   long msc = HistoryDealGetInteger(deal, DEAL_TIME_MSC);
   return msc > 0 ? MscToMs(msc) : ToMs((datetime)HistoryDealGetInteger(deal, DEAL_TIME));
  }

/// Posledny tik symbolu do spoolu (bid, ask, time_msc) - spool ho prilozi k dalsim `order` a `fill` riadkom.
/// `live` = false (fill prevzaty z historie, prehravanie) kurz zabudne: kurz z teraz by k nemu nepatril.
void SpoolQuote(bool live)
  {
   if(!g_spool) return;
   MqlTick tick;
   bool ok = live && !g_replaying && SymbolInfoTick(_Symbol, tick) && tick.bid > 0 && tick.ask > 0;
   long ms = !ok ? 0 : (tick.time_msc > 0 ? MscToMs(tick.time_msc) : ToMs(tick.time));
   if(StaticHost::SpoolQuote(g_engine, ok ? tick.bid : 0, ok ? tick.ask : 0, ms) < 0) SpoolErr("SpoolQuote");
  }

/// `execMs` = cas dealu v ms (DealMs); 0 = z `dealTime`, a ked prave bezi HandleDeal s dealom tej istej sekundy,
/// jeho DEAL_TIME_MSC (Reduce a CloseOpposite cas v ms neposuvaju). Kurz ide len k fillu, ktory prave prisiel.
string g_fillKind = "";   // typ prikazu dealu, ktory prave spracuva HandleDeal (market/limit/stop/sl/tp)
double g_fillReq  = 0;    // poziadana cena (ORDER_PRICE_OPEN orderu dealu)

void SpoolFill(datetime dealTime, string id, bool entry, string exitName, double price, double volume, bool ready,
               long execMs = 0, bool liveQuote = false)
  {
   if(!g_spool) return;
   long ms = execMs;
   if(ms <= 0) { ms = ToMs(dealTime); if(g_dealMs > 0 && g_dealMs / 1000 == ms / 1000) { ms = g_dealMs; liveQuote = true; } }
   SpoolQuote(liveQuote);
   string kind = g_dealMs > 0 ? g_fillKind : "";
   double req = g_dealMs > 0 ? g_fillReq : 0;
   if(!entry && exitName == "Stop loss") kind = "sl";
   else if(!entry && exitName == "Profit target") kind = "tp";
   double sb = 0, sa = 0;
   long st = 0;
   int k = FindOrder(id);
   if(k >= 0 && entry) { sb = g_orders[k].sbid; sa = g_orders[k].sask; st = g_orders[k].sms; }
   else if(k >= 0 && kind != "sl" && kind != "tp") { sb = g_orders[k].cbid; sa = g_orders[k].cask; st = g_orders[k].cms; }
   if(StaticHost::SpoolFillEx(g_engine, ms, id, entry, exitName, price, volume, ready, kind, req, sb, sa, st) < 0)
     SpoolErr("SpoolFill");
  }

/// Typ prikazu dealu (SMERNICA V2 U2): sl / tp podla dovodu, inak podla typu orderu.
string DealKind(ulong deal, ulong order)
  {
   ENUM_DEAL_REASON reason = (ENUM_DEAL_REASON)HistoryDealGetInteger(deal, DEAL_REASON);
   if(reason == DEAL_REASON_SL) return "sl";
   if(reason == DEAL_REASON_TP) return "tp";
   if(order == 0 || !HistoryOrderSelect(order)) return "";
   ENUM_ORDER_TYPE ot = (ENUM_ORDER_TYPE)HistoryOrderGetInteger(order, ORDER_TYPE);
   if(ot == ORDER_TYPE_BUY || ot == ORDER_TYPE_SELL) return "market";
   if(ot == ORDER_TYPE_BUY_LIMIT || ot == ORDER_TYPE_SELL_LIMIT) return "limit";
   return "stop";
  }

double DealReq(ulong order)
  {
   if(order == 0 || !HistoryOrderSelect(order)) return 0;
   double p = HistoryOrderGetDouble(order, ORDER_PRICE_OPEN);
   return p > 0 ? p : 0;
  }

/// Pozicia u brokera do pingu `hb`: pozicie s magic tohto EA na symbole (netto loty, vazena priemerna cena).
/// Spool zapise len zmenu - webapp z nej vidi, ci pozicia u brokera naozaj je, nie len odhad z fillov.
void SpoolBrokerPosition()
  {
   if(!g_spool) return;
   double qty = 0, value = 0, volume = 0;
   for(int p = 0; p < PositionsTotal(); p++)
     {
      ulong ticket = PositionGetTicket(p);
      if(ticket == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      double v = PositionGetDouble(POSITION_VOLUME);
      qty += PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? v : -v;
      value += v * PositionGetDouble(POSITION_PRICE_OPEN);
      volume += v;
     }
   if(StaticHost::SpoolBroker(g_engine, qty, volume > 0 ? value / volume : 0.0, "magic") < 0)
     SpoolErr("SpoolBroker");
   else SpoolOk();
  }

/// Posun SL/TP pracujuceho orderu adapterom (trailing): riadok `order` s `a:"modify"`; 0 = nemenene (null).
void SpoolModify(long barMs, string id, double sl, double tp, string reason, bool ready)
  {
   if(!g_spool) return;
   if(StaticHost::SpoolModify(g_engine, barMs, id, sl, tp, reason, ready) < 0)
     SpoolErr("SpoolModify");
  }

/// Spolocny timer (2 s): screenshot raz po vykresleni grafu, control subor pri kazdom tiku timera.
void OnTimer()
  {
   if(InpScreenshotFile != "" && !g_shotDone)
     {
      g_shotDone = true;
      TakeScreenshot();
      if(InpCloseAfterShot) return;
     }
   CheckTradeAllowed();
   if(!MQLInfoInteger(MQL_TESTER)) RefreshGmtOffset();
   if(g_engine > 0) SpoolBrokerPosition();
   if(g_engine > 0) DailyStopCheck();
   if(g_engine > 0) RiskSync();
   DupRefresh();
   if(g_engine > 0 && g_controlOn)
     {
      if(!BrokerReady()) g_connectedSince = 0;
      else if(g_connectedSince == 0) g_connectedSince = TimeLocal();
      if(g_restorePending && g_connectedSince > 0 && TimeLocal() - g_connectedSince >= 4) FinishRestore();
      RetryGuards();
      ReconcileBroker();
      EodByClock();
      FeedWatch();
     }
   if(g_controlOn) CheckControl();
   else EventKillTimer();
  }

bool     g_dailyStopped = false;  // denny stop uctu: ucet je dnes zastaveny (nove vstupy sa neposielaju)
long     g_dailyStopStartMs = 0;  // zaciatok obchodneho dna (UTC ms), pre ktory sa uz zaklad hlasil
string   g_dailyStopDay = "";     // obchodny den, v ktorom sa zastavenie uz hlasilo

/// Stav denneho stopu je za ucet spolocny (docs/DAILY_STOP.md): subor v Common\Files\TradeBot\state; v testeri
/// len v pamati, aby opakovany beh toho isteho obdobia nenasiel zastavenie z predosleho.
string DailyStopDir()
  {
   if(MQLInfoInteger(MQL_TESTER)) return "";
   return TerminalInfoString(TERMINAL_COMMONDATA_PATH) + "\\Files\\TradeBot\\state";
  }

string DailyStopAccount() { return "mt5-" + AccountId(); }

bool DailyStopOn() { return InpDailyStop && InpDailyStopPct > 0; }

/// Riadok `account_guard` do telemetrie (SMERNICA V2 U1.6); `value`/`limit` < 0 = bez cisla.
void SpoolGuard(string what, string text, double value, double limit)
  {
   if(!g_spool) return;
   if(StaticHost::SpoolGuard(g_engine, what, text, value, limit) < 0) SpoolErr("SpoolGuard");
  }

CTrade   g_sweep;                 // zatvaranie cudzich pozicii uctu pri dennom stope (vlastny filling podla symbolu)

/// Denny stop: zavriet VSETKY pozicie uctu a zrusit vsetky cakajuce prikazy - vsetky symboly a instancie, nielen
/// vlastne (SMERNICA V2 U1). Vlastne sledovane ordery zatvara `Flatten`, ostatne tu; najviac raz za 2 s.
void FlattenAccount()
  {
   // raz za 5 s na ucet v celom terminali (vsetky EA aj exekutor) - inak by dva zatvaracie prikazy poziciu otocili
   if(StaticHost::DailyStopSweepDue(DailyStopDir(), DailyStopAccount(), InpDailyStopPct, InpDailyStopZone, InpDailyStopTime, (long)TimeGMT() * 1000) != 1) return;
   for(int p = PositionsTotal() - 1; p >= 0; p--)
     {
      ulong ticket = PositionGetTicket(p);
      if(ticket == 0) continue;
      string sym = PositionGetString(POSITION_SYMBOL);
      if(PositionGetInteger(POSITION_MAGIC) == InpMagic && sym == _Symbol) continue;
      g_sweep.SetTypeFillingBySymbol(sym);
      g_sweep.SetDeviationInPoints(InpDeviationPts);
      if(!g_sweep.PositionClose(ticket))
         Print("TradeBot: denny stop - pozicia ", ticket, " ", sym, " sa nezavrela: ", g_sweep.ResultRetcode(), " ", g_sweep.ResultRetcodeDescription());
     }
   for(int o = OrdersTotal() - 1; o >= 0; o--)
     {
      ulong ticket = OrderGetTicket(o);
      if(ticket == 0) continue;
      if(OrderGetInteger(ORDER_MAGIC) == InpMagic && OrderGetString(ORDER_SYMBOL) == _Symbol) continue;
      if(!g_sweep.OrderDelete(ticket))
         Print("TradeBot: denny stop - prikaz ", ticket, " sa nezrusil: ", g_sweep.ResultRetcode(), " ", g_sweep.ResultRetcodeDescription());
     }
  }

/// Balance uctu k zaciatku obchodneho dna (32 A4): dnesna balance - zisk, komisie, swap a poplatky dealov dna
/// (obchody, komisie, poplatky, swap) od zaciatku dna; vklady / vybery dna v nej ostavaju (39 C2). -1 = nevie (historia sa nenacitala).
double DayStartBalance(long nowMs)
  {
   long startMs = StaticHost::DailyStopDayStartMs(InpDailyStopPct, InpDailyStopZone, InpDailyStopTime, nowMs);
   if(startMs <= 0) return -1;
   // cas servera zaciatku dna: od casu servera teraz odratat, kolko ubehlo od zaciatku dna (bez posunu servera)
   datetime fromSrv = TimeCurrent() - (datetime)((nowMs - startMs) / 1000);
   if(!HistorySelect(fromSrv, TimeCurrent() + 3600)) return -1;
   double sum = 0;
   for(int k = 0; k < HistoryDealsTotal(); k++)
     {
      ulong d = HistoryDealGetTicket(k);
      if(d == 0) continue;
      if((datetime)HistoryDealGetInteger(d, DEAL_TIME) < fromSrv) continue;
      // vysledok dna (39 C2): obchodne dealy aj samostatne komisie, poplatky, swap / urok, dane (DEAL_TYPE_COMMISSION*,
      // CHARGE, INTEREST ...); vklad / vyber / credit / bonus nie su zisk ani strata dna - balance ich uz obsahuje,
      // takze zaklad = zostatok k zaciatku dna + dnesne vklady - vybery (vyber nespusti stop, vklad ho neuvolni)
      ENUM_DEAL_TYPE dt = (ENUM_DEAL_TYPE)HistoryDealGetInteger(d, DEAL_TYPE);
      if(dt == DEAL_TYPE_BALANCE || dt == DEAL_TYPE_CREDIT || dt == DEAL_TYPE_BONUS) continue;
      sum += HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_COMMISSION)
             + HistoryDealGetDouble(d, DEAL_SWAP) + HistoryDealGetDouble(d, DEAL_FEE);
     }
   return AccountInfoDouble(ACCOUNT_BALANCE) - sum;
  }

/// Raz za obchodny den: odkial je zaklad dna; neskore prve pozorovanie bez historie = varovanie `account_guard`.
void DailyStopBaseNote(long nowMs)
  {
   long startMs = StaticHost::DailyStopDayStartMs(InpDailyStopPct, InpDailyStopZone, InpDailyStopTime, nowMs);
   string src = StaticHost::DailyStopBaseSource(DailyStopDir(), DailyStopAccount(), InpDailyStopPct, InpDailyStopZone, InpDailyStopTime);
   if(src == "" || startMs == g_dailyStopStartMs) return;
   g_dailyStopStartMs = startMs;
   string text = StaticHost::DailyStopText(DailyStopDir(), DailyStopAccount(), InpDailyStopPct, InpDailyStopZone, InpDailyStopTime);
   if(src == "late")
     {
      Report("warn", "TradeBot: " + text);
      SpoolGuard("base_late", text, AccountInfoDouble(ACCOUNT_EQUITY), -1);
     }
   else if(src == "history") SpoolGuard("base_history", text, AccountInfoDouble(ACCOUNT_EQUITY), -1);
  }

/// Denny stop uctu (InpDailyStop, InpDailyStopPct > 0): equity a balance uctu idu do jadra na kazdom tiku a
/// v OnTimer; ked je ucet dnes zastaveny (aj inou instanciou), zavrie sa vsetko uctu a nove vstupy sa neposielaju.
void DailyStopCheck()
  {
   if(!DailyStopOn()) { g_dailyStopped = false; return; }
   long nowMs = (long)TimeGMT() * 1000;
   double equity = AccountInfoDouble(ACCOUNT_EQUITY), balance = AccountInfoDouble(ACCOUNT_BALANCE);
   // balance k zaciatku dna z historie dealov len kym dnesny zaklad nie je (raz za den, nie na kazdom tiku) - 32 A4
   bool fresh = StaticHost::DailyStopBaseSource(DailyStopDir(), DailyStopAccount(), InpDailyStopPct, InpDailyStopZone, InpDailyStopTime) == ""
                || StaticHost::DailyStopDayStartMs(InpDailyStopPct, InpDailyStopZone, InpDailyStopTime, nowMs) != g_dailyStopStartMs;
   double dayStart = fresh && !MQLInfoInteger(MQL_TESTER) ? DayStartBalance(nowMs) : -1;
   int r = StaticHost::DailyStopCheckDay(DailyStopDir(), DailyStopAccount(), InpDailyStopPct, InpDailyStopZone, InpDailyStopTime, nowMs, equity, balance, dayStart);
   if(r < 0) { EngineFail("DailyStopCheck"); return; }
   if(fresh) DailyStopBaseNote(nowMs);
   bool was = g_dailyStopped;
   g_dailyStopped = r == 1;
   if(!g_dailyStopped) return;
   string text = StaticHost::DailyStopText(DailyStopDir(), DailyStopAccount(), InpDailyStopPct, InpDailyStopZone, InpDailyStopTime);
   string day = TimeToString(TimeGMT(), TIME_DATE);
   if(!was && g_dailyStopDay != day)
     {
      g_dailyStopDay = day;
      Report("warn", "TradeBot: " + text + " - zatvaram vsetky pozicie a rusim vsetky prikazy uctu");
      SpoolGuard("daily_stop", text, equity, -1);
     }
   bool work = false;
   for(int i = 0; i < ArraySize(g_orders); i++)
      if((g_orders[i].filled && g_orders[i].openQty > 0 && !g_orders[i].closing) || (!g_orders[i].filled && (g_orders[i].orderTicket > 0 || g_orders[i].parked))) work = true;
   if(work) Flatten("tb_daily_stop");
   if(!MQLInfoInteger(MQL_TESTER)) FlattenAccount();
  }

//--- sucasne riziko uctu (SMERNICA V2 U1.2)

/// Hodnota 1,0 ceny za 1 lot v mene uctu.
double ValuePerPoint(string sym)
  {
   if(sym == _Symbol && InpPointValueOverride > 0) return InpPointValueOverride;
   double tv = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_VALUE_LOSS), ts = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_SIZE);
   if(tv <= 0) tv = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_VALUE);
   return ts > 0 ? tv / ts : 0;
  }

/// SL vybranej pozicie u brokera: POSITION_SL, v nettingu (SL je samostatny stop order) najvzdialenejsi cakajuci
/// stop opacnym smerom na symbole - prisnejsi odhad. 0 = pozicia nema SL.
double SelectedPositionStop()
  {
   double sl = PositionGetDouble(POSITION_SL);
   if(sl > 0) return sl;
   string sym = PositionGetString(POSITION_SYMBOL);
   bool isLong = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY;
   double open = PositionGetDouble(POSITION_PRICE_OPEN), best = 0;
   for(int o = 0; o < OrdersTotal(); o++)
     {
      ulong ticket = OrderGetTicket(o);
      if(ticket == 0 || OrderGetString(ORDER_SYMBOL) != sym) continue;
      if((ENUM_ORDER_TYPE)OrderGetInteger(ORDER_TYPE) != (isLong ? ORDER_TYPE_SELL_STOP : ORDER_TYPE_BUY_STOP)) continue;
      double p = OrderGetDouble(ORDER_PRICE_OPEN);
      if(best == 0 || MathAbs(open - p) > MathAbs(open - best)) best = p;
     }
   return best;
  }

/// Sucet rizik do SL vsetkych pozicii uctu; -1 = niektora nema SL.
double OpenRisk()
  {
   double sum = 0;
   for(int p = 0; p < PositionsTotal(); p++)
     {
      if(PositionGetTicket(p) == 0) continue;
      string sym = PositionGetString(POSITION_SYMBOL);
      double open = PositionGetDouble(POSITION_PRICE_OPEN), vol = PositionGetDouble(POSITION_VOLUME);
      double r = StaticHost::PositionRisk(open, SelectedPositionStop(), vol, ValuePerPoint(sym));
      if(r < 0) return -1;
      sum += r;
     }
   return sum;
  }

string RiskKey(string id) { return g_instance + "|" + id; }

/// Riziko vstupu do planovaneho SL v mene uctu; -1 = bez SL.
double EntryRisk(const Tracked &t)
  {
   double entry = t.ot == "Market" ? SymbolInfoDouble(_Symbol, t.dir > 0 ? SYMBOL_ASK : SYMBOL_BID) : Tick(t.entry);
   return StaticHost::PositionRisk(entry, Tick(t.lastStop), t.lots, ValuePerPoint(_Symbol));
  }

/// "" = vstup smie ist, inak dovod (kontrola len nazivo - backtest v Strategy Testeri ostava ako Tester). Sucet:
/// otvorene pozicie uctu + cakajuce vstupy vsetkych instancii TradeBotu na ucte (rezervacie, 32 A2) + tento vstup.
string RiskVerdict(const Tracked &t)
  {
   if(InpMaxOpenRiskPct <= 0 || MQLInfoInteger(MQL_TESTER)) return "";
   double open = OpenRisk();
   double pend = StaticHost::RiskPending(DailyStopDir(), DailyStopAccount(), RiskKey(t.id), (long)TimeGMT() * 1000);
   double sum = open < 0 || pend < 0 ? -1 : open + pend;
   return StaticHost::OpenRiskVerdict(sum, EntryRisk(t), AccountInfoDouble(ACCOUNT_EQUITY), InpMaxOpenRiskPct);
  }

string g_riskKeys[];   // rezervacie rizika cakajucich vstupov tejto instancie

/// Kazdu sekundu: rezervacie rizika = nevyplnene vstupy u brokera (aj odoslany market bez dealu); ostatne prec.
void RiskSync()
  {
   if(InpMaxOpenRiskPct <= 0 || MQLInfoInteger(MQL_TESTER)) return;
   long nowMs = (long)TimeGMT() * 1000;
   string keep[];
   for(int i = 0; i < ArraySize(g_orders); i++)
     {
      if(g_orders[i].filled || (g_orders[i].orderTicket == 0 && !g_orders[i].isMarket) || g_orders[i].parked) continue;
      string key = RiskKey(g_orders[i].id);
      StaticHost::RiskReserve(DailyStopDir(), DailyStopAccount(), key, EntryRisk(g_orders[i]), nowMs);
      int n = ArraySize(keep); ArrayResize(keep, n + 1); keep[n] = key;
     }
   for(int k = 0; k < ArraySize(g_riskKeys); k++)
     {
      bool still = false;
      for(int j = 0; j < ArraySize(keep); j++) if(keep[j] == g_riskKeys[k]) { still = true; break; }
      if(!still) StaticHost::RiskRelease(DailyStopDir(), DailyStopAccount(), g_riskKeys[k]);
     }
   ArrayResize(g_riskKeys, ArraySize(keep));
   for(int j = 0; j < ArraySize(keep); j++) g_riskKeys[j] = keep[j];
  }

/// Sucet znamych rizik pozicii uctu okrem vlastnej pozicie `idx` (hedging: jej ticket; netting: z pozicie symbolu
/// len objem nad vlastnym - ine instancie na tom istom symbole sa ratatu, 39 C8); pozicie bez SL sa vynechaju (tie
/// zavrie strazca SL do 5 s).
double OpenRiskOthers(int idx)
  {
   double sum = 0;
   for(int p = 0; p < PositionsTotal(); p++)
     {
      ulong ticket = PositionGetTicket(p);
      if(ticket == 0) continue;
      string sym = PositionGetString(POSITION_SYMBOL);
      if(g_hedging && ticket == g_orders[idx].positionTicket) continue;
      double vol = PositionGetDouble(POSITION_VOLUME);
      // netting: pozicia symbolu je spolocna - ine instancie na tom istom symbole = jej objem nad vlastnym (39 C8)
      if(!g_hedging && sym == _Symbol) vol = MathMax(0, vol - g_orders[idx].openQty);
      if(vol <= 0) continue;
      double r = StaticHost::PositionRisk(PositionGetDouble(POSITION_PRICE_OPEN), SelectedPositionStop(), vol, ValuePerPoint(sym));
      if(r > 0) sum += r;
     }
   return sum;
  }

/// Po fille (32 A2): rezervacia prec a znova kontrola rizika uctu - cakajuce vstupy viacerych instancii sa mohli
/// vyplnit naraz. Nad limit = poziciu zmensit (hedging) alebo zavriet (netting / pod minimum lotu), `account_guard risk`.
void PostFillRisk(int idx, double price)
  {
   if(MQLInfoInteger(MQL_TESTER) || g_replaying) return;
   StaticHost::RiskRelease(DailyStopDir(), DailyStopAccount(), RiskKey(g_orders[idx].id));
   if(InpMaxOpenRiskPct <= 0 || g_orders[idx].lastStop <= 0 || g_orders[idx].openQty <= 0) return;
   double perLot = MathAbs(price - Tick(g_orders[idx].lastStop)) * ValuePerPoint(_Symbol);
   if(perLot <= 0) return;
   double equity = AccountInfoDouble(ACCOUNT_EQUITY), others = OpenRiskOthers(idx), vol = g_orders[idx].openQty;
   double keep = StaticHost::RiskAllowedVolume(others, perLot, vol, equity, InpMaxOpenRiskPct, InpPostFillTolPct,
                                               SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP), SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN));
   if(keep >= vol - 1e-9) return;
   if(!g_hedging) keep = 0;   // netting: SL/TP su samostatne ordery na cely objem - zmensenie by ich rozbilo
   double limit = equity * InpMaxOpenRiskPct / 100.0;
   string text = StringFormat("po fille %s: riziko uctu %.2f (ostatne %.2f + tento %.2f) > %.2f %% equity = %.2f - %s",
                              g_orders[idx].id, others + perLot * vol, others, perLot * vol, InpMaxOpenRiskPct, limit,
                              keep > 0 ? StringFormat("zmensujem z %.2f na %.2f lotu", vol, keep) : "zatvaram");
   Report("error", "TradeBot: " + text + " (InpMaxOpenRiskPct, SMERNICA V2 U1.2)");
   SpoolGuard("risk", text, others + perLot * vol, limit);
   if(keep <= 0) { ClosePosition(idx); return; }
   if(!g_trade.PositionClosePartial(g_orders[idx].positionTicket, vol - keep) || !Sent())
     {
      Report("error", "TradeBot: zmensenie " + g_orders[idx].id + " zlyhalo (" + IntegerToString(g_trade.ResultRetcode()) + ") - zatvaram celu");
      ClosePosition(idx);
     }
  }

/// Kurz symbolu teraz (bid, ask, cas v ms UTC) - k odoslaniu prikazu (V2 U2).
void CaptureQuote(double &bid, double &ask, long &ms)
  {
   MqlTick k;
   if(!SymbolInfoTick(_Symbol, k) || k.bid <= 0 || k.ask <= 0) { bid = 0; ask = 0; ms = 0; return; }
   bid = k.bid; ask = k.ask; ms = k.time_msc > 0 ? MscToMs(k.time_msc) : ToMs(k.time);
  }

/// Posledny prikaz `g_trade` broker odmietol: riadok `reject` s kodom, cenou a kurzom (V2 U2.6).
void SpoolRejectLast(string id, double price)
  {
   if(!g_spool) return;
   SpoolQuote(true);
   if(StaticHost::SpoolReject(g_engine, (long)TimeGMT() * 1000, id, IntegerToString(g_trade.ResultRetcode()), price,
                              g_trade.ResultRetcodeDescription()) < 0) SpoolErr("SpoolReject");
  }

//--- duplicita (SMERNICA V2 U1.4): ta ista strategia s tym istym profilom na dvoch uctoch, ktore sa scitavaju

string g_dupFile  = "";     // "on" = zamok je nas (subor drzi jadro v Common\Files\TradeBot\state)
string g_dupGroup = "";
string g_dupProfile = "";
string g_dupOther = "";     // kto zamok drzi, ked je start odmietnuty
datetime g_dupRefreshAt = 0;

/// Skupina uctu: skupina z InpAccountGroups, v ktorej je login; inak samotny ucet.
string AccountGroup()
  {
   string login = IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN));
   string groups[];
   int n = StringSplit(InpAccountGroups, ';', groups);
   for(int i = 0; i < n; i++)
     {
      string ids[];
      int m = StringSplit(groups[i], ',', ids);
      for(int j = 0; j < m; j++)
        {
         StringTrimLeft(ids[j]); StringTrimRight(ids[j]);
         if(ids[j] == login) { string g = groups[i]; StringReplace(g, " ", ""); return "grp-" + g; }
        }
     }
   return AccountId();
  }

/// Vlastnik zamku: ucet a terminal. Ten isty ucet v tom istom terminali (iny slot, restart) duplicitou nie je.
string DupOwner() { return AccountId() + "|" + TerminalInfoString(TERMINAL_DATA_PATH); }

/// Pri starte: zamok skupiny uctov pre kluc strategie a profil (v jadre, atomicky - 32 A20). false = drzi ho iny ucet
/// / terminal skupiny. Medzi strojmi kontroluje to iste hub pri nasadeni (`sum_group` uctu, docs/DAILY_STOP.md).
bool DupCheck()
  {
   if(MQLInfoInteger(MQL_TESTER)) return true;
   g_dupGroup = AccountGroup();
   g_dupProfile = g_profile;
   string other = StaticHost::DupClaim(DailyStopDir(), g_dupGroup, TRADEBOT_ENGINE_KEY, g_dupProfile, DupOwner(), (long)TimeGMT() * 1000);
   if(other == "") { g_dupFile = "on"; g_dupRefreshAt = TimeLocal() + 30; return true; }
   if(StringGetCharacter(other, 0) == '!')
     {
      Report("warn", "TradeBot: zamok duplicity sa nedal overit (" + StringSubstr(other, 1) + ") - start pokracuje");
      return true;
     }
   g_dupOther = other;
   return false;
  }

string DupOtherOwner() { return g_dupOther; }

void DupRefresh()
  {
   if(g_dupFile == "" || TimeLocal() < g_dupRefreshAt) return;
   g_dupRefreshAt = TimeLocal() + 30;
   if(StaticHost::DupRefresh(DailyStopDir(), g_dupGroup, TRADEBOT_ENGINE_KEY, g_dupProfile, DupOwner(), (long)TimeGMT() * 1000) == 0)
     {
      string text = "TradeBot: zamok duplicity " + TRADEBOT_ENGINE_KEY + " / " + g_dupProfile + " prevzal iny ucet skupiny " + g_dupGroup
                    + " (tento terminal ho dlhsie neobnovil) - skontroluj, ci nebezia dve kopie (SMERNICA V2 U1.4)";
      Report("error", text);
      SpoolGuard("duplicate", text, -1, -1);
     }
  }

/// Pri ukonceni: zamok prec, ak je nas (iny slot toho isteho uctu ho do 30 s zapise znova).
void DupRelease()
  {
   if(g_dupFile == "") return;
   StaticHost::DupRelease(DailyStopDir(), g_dupGroup, TRADEBOT_ENGINE_KEY, g_dupProfile, DupOwner());
   g_dupFile = "";
  }

bool     g_feedStale = false;   // strazca feedu: bary pocas seansy neprichadzaju
datetime g_feedNoted = 0;       // kedy sa to naposledy hlasilo (cas PC)
long     g_eodClockDay = 0;     // den (UTC), v ktorom sa uz zatvaralo podla hodin - hlasi sa raz

/// Engine s koncom dna (EOD) chce byt od 15:58:30 NY flat aj bez baru (OnTick bez tikov, zamrznuty feed) -
/// zatvorenie podla hodin cez fasadu (audit N-LIVE-7). Bezne uz zatvoril bar 15:57.
void EodByClock()
  {
   long nowMs = (long)TimeGMT() * 1000;
   int due = StaticHost::EodDue(g_engine, nowMs);
   if(due < 0) EngineFail("EodDue");
   if(due != 1) return;
   bool work = false;
   for(int i = 0; i < ArraySize(g_orders); i++)
      if((g_orders[i].filled && g_orders[i].openQty > 0 && !g_orders[i].closing) || (!g_orders[i].filled && g_orders[i].orderTicket > 0)) work = true;
   if(!work) return;
   long day = UtcDay(nowMs);
   if(g_eodClockDay != day)
     {
      g_eodClockDay = day;
      Report("warn", "TradeBot: EOD podla hodin - bar pred 15:59 NY neprisiel (posledny " + TimeToString(g_lastChart, TIME_DATE | TIME_MINUTES)
             + " server), zatvaram a rusim cakajuce vstupy");
     }
   Flatten("tb_session_end");
  }

/// Zaciatok useku obchodnej seansy symbolu (SymbolInfoSessionTrade), v ktorom je cas servera; 0 = mimo seansy.
datetime SegmentStart(datetime server)
  {
   MqlDateTime dt;
   TimeToStruct(server, dt);
   int secs = dt.hour * 3600 + dt.min * 60 + dt.sec;
   datetime sec = (datetime)secs, from, to;
   for(uint k = 0; SymbolInfoSessionTrade(_Symbol, (ENUM_DAY_OF_WEEK)dt.day_of_week, k, from, to); k++)
      if(sec >= from && (sec < to || to == 0)) return server - secs + from;
   return 0;
  }

bool InTradeSession(datetime server) { return SegmentStart(server) > 0; }

/// Kedy sa zacala suvisla seansa, v ktorej je cas servera (0 = mimo seansy). Useky, ktore na seba nadvazuju
/// (aj cez polnoc), sa spajaju - 24h trh nezacina kazdu polnoc; po dennej prestavke (FTMO indexy 23:50-01:05)
/// je to cas znovuotvorenia.
datetime SessionStart(datetime server)
  {
   datetime start = 0, t = server;
   for(int guard = 0; guard < 16; guard++)
     {
      datetime from = SegmentStart(t);
      if(from == 0) break;
      start = from;
      t = from - 1;
     }
   return start;
  }

/// Odkedy sa na bar caka: koniec baru, alebo znovuotvorenie trhu, ak bar zavrel pred prestavkou - cas mimo
/// seansy nie je oneskorenie feedu (bar pred prestavkou sa zatvori az prvym tikom po nej).
datetime WaitingSince(datetime barEnd, datetime server)
  {
   datetime open = SessionStart(server);
   return open > barEnd ? open : barEnd;
  }

/// Pocas seansy musi kazdy TF prist bar; ked posledny spracovany je starsi nez 2 TF + 1 min (cas mimo seansy
/// sa nerata), feed je mrtvy - `note error` (webapp, Telegram), znova kazdych 15 min, kym bary nezacnu chodit
/// (audit N-LIVE-7).
void FeedWatch()
  {
   if(g_lastChart == 0) return;
   datetime server = TimeTradeServer();
   bool late = server > WaitingSince(g_lastChart + PeriodSeconds(), server) + PeriodSeconds() + 60;
   if(!late)
     {
      if(g_feedStale) { g_feedStale = false; Report("info", "TradeBot: bary znova chodia (posledny " + TimeToString(g_lastChart, TIME_DATE | TIME_MINUTES) + " server)"); }
      return;
     }
   if(!InTradeSession(server)) return;
   if(g_feedStale && TimeLocal() - g_feedNoted < 15 * 60) return;
   g_feedStale = true;
   g_feedNoted = TimeLocal();
   Report("error", StringFormat("TradeBot: pocas seansy neprisiel bar %d min (posledny %s server) - feed alebo pripojenie, trailing a zatvorenie na bare stoja",
                                (int)((server - WaitingSince(g_lastChart + PeriodSeconds(), server)) / 60), TimeToString(g_lastChart, TIME_DATE | TIME_MINUTES)));
  }

void TakeScreenshot()
  {
   ChartRedraw(0);
   bool ok = ChartScreenShot(0, InpScreenshotFile, 1800, 900, ALIGN_RIGHT);
   Print("TradeBot: screenshot ", InpScreenshotFile, ok ? " ulozeny" : " zlyhal", " (", GetLastError(), "), objektov ", ObjectsTotalPrefix());
   DumpObjects(InpScreenshotFile + ".objects.csv");
   if(InpCloseAfterShot) TerminalClose(ok ? 0 : 1);
  }

/// Diagnostika kreslenia: zoznam objektov engine-u na grafe (typ, casy, ceny, farba, text).
void DumpObjects(string path)
  {
   int h = FileOpen(path, FILE_WRITE | FILE_TXT | FILE_ANSI);
   if(h == INVALID_HANDLE) return;
   FileWriteString(h, "name;type;t1;p1;t2;p2;color;fill;back;text\n");
   int total = ObjectsTotal(0, -1, -1);
   for(int i = 0; i < total; i++)
     {
      string name = ObjectName(0, i, -1, -1);
      if(StringFind(name, TB_OBJ_PREFIX) != 0) continue;
      FileWriteString(h, StringFormat("%s;%d;%s;%s;%s;%s;%s;%d;%d;%s\n", name, (int)ObjectGetInteger(0, name, OBJPROP_TYPE),
                      TimeToString((datetime)ObjectGetInteger(0, name, OBJPROP_TIME, 0), TIME_DATE | TIME_MINUTES),
                      DoubleToString(ObjectGetDouble(0, name, OBJPROP_PRICE, 0), 2),
                      TimeToString((datetime)ObjectGetInteger(0, name, OBJPROP_TIME, 1), TIME_DATE | TIME_MINUTES),
                      DoubleToString(ObjectGetDouble(0, name, OBJPROP_PRICE, 1), 2),
                      ColorToString((color)ObjectGetInteger(0, name, OBJPROP_COLOR)),
                      (int)ObjectGetInteger(0, name, OBJPROP_FILL), (int)ObjectGetInteger(0, name, OBJPROP_BACK),
                      ObjectGetString(0, name, OBJPROP_TEXT)));
     }
   FileClose(h);
  }

void OnDeinit(const int reason)
  {
   EventKillTimer();
   DupRelease();
   for(int k = 0; k < ArraySize(g_riskKeys); k++) StaticHost::RiskRelease(DailyStopDir(), DailyStopAccount(), g_riskKeys[k]);
   ArrayResize(g_riskKeys, 0);
   // Cakajuce vstupy (GTC) bez EA nesmu ostat u brokera: v nettingu by sa vyplnili bez SL/TP a bez sledovania
   // (audit N-LIVE-5). Pri restarte by ich RestoreState aj tak zrusil a platny vstup engine posle znova;
   // SL/TP otvorenych pozicii ostavaju - chrania ich aj bez EA. Zmena uctu: tickety su z ineho uctu.
   if(g_engine > 0 && g_controlOn && reason != REASON_ACCOUNT)
     {
      int left = 0, filledLate = 0;
      for(int i = ArraySize(g_orders) - 1; i >= 0; i--)
         if(!g_orders[i].filled && g_orders[i].orderTicket > 0)
           {
            int state = EntryCancelState(g_orders[i].orderTicket);
            if(state > 0) RemoveOrder(i);
            else if(state < 0) filledLate++;   // ostava v stave: RestoreState poziciu po starte prevezme
            else left++;
           }
      if(left > 0) Report("error", "TradeBot: pri odchode EA sa " + IntegerToString(left) + " cakajucich vstupov nedalo zrusit - over ich v terminali");
      if(filledLate > 0) Report("error", "TradeBot: pri odchode EA sa " + IntegerToString(filledLate) + " vstupov vyplnilo tesne pred zrusenim - pozicie over v terminali, EA ich prevezme po starte");
     }
   if(g_engine > 0) SaveState();
   if(g_engine > 0)
      Print("TradeBot ", TRADEBOT_ENGINE_KEY, ": spracovanych ", g_chartBars, " barov grafu (",
            TimeToString(FromMs(g_firstBarMs), TIME_DATE | TIME_MINUTES), " - ", TimeToString(FromMs(g_lastBarMs), TIME_DATE | TIME_MINUTES),
            " server), ", g_htfBars, " barov informativneho TF",
            g_chartBars < g_required * 2 ? " - PRILIS MALO DAT: skontroluj obdobie a historiu symbolu" : "");
   if(g_engine > 0 && InpShowDrawings && MQLInfoInteger(MQL_TESTER) && g_chartBars > 0) RenderFinal(g_lastRates);
   CloseExport();
   if(g_engine > 0 && g_spool && StaticHost::SpoolClose(g_engine, "deinit") < 0) Print(EngineError("SpoolClose"));
   g_spool = false;
   if(g_engine > 0) StaticHost::Destroy(g_engine);
   g_engine = -1;
  }

//+------------------------------------------------------------------+
//| Predhistoria: uzavrete bary spred startu idu do engine-u bez obchodovania (ready = false)          |
//+------------------------------------------------------------------+

void ReplayHistory()
  {
   // indikatory na vlastnom TF (filter trendu, ADX) sa nesieju - rozbehnu sa na tejto predhistorii (g_live)
   int want = InpReplayBars > 0 ? InpReplayBars : MathMax(MathMax(g_required * 2, g_live + 5), 50);
   g_replaying = true;
   MqlRates chart[];
   int n = CopyRates(_Symbol, PERIOD_CURRENT, 1, want, chart);   // index 1 = posledny uzavrety; pole je od najstarsieho
   if(n <= 0) { Print("TradeBot: CopyRates bez dat (", GetLastError(), ") - engine zacne bez predhistorie"); return; }
   datetime from = chart[0].time;
   if(g_htfMin > 0)
     {
      MqlRates htf[];
      int m = CopyRates(_Symbol, g_htfPeriod, from - (datetime)(g_htfMin * 60 * 8), TimeCurrent(), htf);
      int j = 0;
      for(int i = 0; i < n; i++)
        {
         // HTF bary uzavrete najneskor s otvorenim tohto baru grafu idu pred nim
         while(j < m && (long)htf[j].time + g_htfMin * 60 <= (long)chart[i].time) FeedHtf(htf[j++]);
         ProcessChartBar(chart[i]);
        }
     }
   else
      for(int i = 0; i < n; i++) ProcessChartBar(chart[i]);
   MqlRates last = chart[n - 1];
   g_replaying = false;
   Print("TradeBot: predhistoria ", n, " barov grafu prehrana (", g_htfBars, " HTF); posledny bar ",
         TimeToString(last.time, TIME_DATE | TIME_MINUTES), " tick_volume=", last.tick_volume, " real_volume=", last.real_volume,
         last.real_volume > 0 ? "" : " - POZOR: bez realneho objemu (tester generuje tiky), objemove filtre nesedia s Testerom");
   if(InpShowDrawings && !MQLInfoInteger(MQL_TESTER))
     {
      RenderFinal(last);
      ChartRedraw(0);
      Print("TradeBot: na grafe je ", ObjectsTotalPrefix(), " objektov engine-u");
     }
   PreflightNotes();
  }

/// Kontrola pred zivym startom (`IPreflight` enginu cez fasadu): co engine vie, ze ho o chvilu ticho vypne
/// (kalendar sprav konci), ide do hubu ako `note warn` hned pri starte. V Strategy Testeri nie.
void PreflightNotes()
  {
   if(MQLInfoInteger(MQL_TESTER)) return;
   string text = StaticHost::Preflight(g_engine, (long)TimeGMT() * 1000);
   if(text == "") return;
   string lines[];
   int n = StringSplit(text, '\n', lines);
   for(int i = 0; i < n; i++)
      if(lines[i] != "") Report("warn", "TradeBot: kontrola pred startom: " + lines[i]);
  }

//+------------------------------------------------------------------+
//| Tik: novy bar grafu = predchadzajuci sa uzavrel                                                   |
//+------------------------------------------------------------------+
void OnTick()
  {
   if(g_engine <= 0) return;
   DailyStopCheck();
   TrackSpread();
   SpoolMinutes();
   SpoolBrokerPosition();
   datetime open0 = iTime(_Symbol, PERIOD_CURRENT, 0);
   if(open0 == 0 || open0 <= g_lastChart) return;
   // Vsetko uzavrete od posledneho spracovaneho baru (bezne jeden bar; po vypadku tikov viac). Berie sa
   // podla INDEXU od 1 (posledny uzavrety): CopyRates s casovym rozsahom vracia aj prave otvoreny bar
   // (v testeri overene 25. 9. 2026 - bar s jednym tikom by isiel do engine-u ako uzavrety).
   MqlRates chart[];
   int k = g_lastChart == 0 ? 1 : (int)MathMin(1000, (open0 - g_lastChart) / PeriodSeconds());
   int n = CopyRates(_Symbol, PERIOD_CURRENT, 1, k, chart);
   for(int i = 0; i < n; i++)
     {
      if(chart[i].time <= g_lastChart || chart[i].time >= open0) continue;
      if(g_htfMin > 0)
        {
         // HTF bary uzavrete najneskor s OTVORENIM tohto baru grafu (rovnake pravidlo ako predhistoria
         // a test parity fasady); ten, co sa uzavrie s jeho zatvorenim, ide pred dalsim barom
         datetime htfOpen0 = iTime(_Symbol, g_htfPeriod, 0);
         MqlRates htf[];
         int m = CopyRates(_Symbol, g_htfPeriod, g_lastHtf + (datetime)(g_htfMin * 60), chart[i].time, htf);
         for(int j = 0; j < m; j++)
            if(htf[j].time > g_lastHtf && htf[j].time < htfOpen0 && (long)htf[j].time + g_htfMin * 60 <= (long)chart[i].time)
               FeedHtf(htf[j]);
        }
      ProcessChartBar(chart[i]);
     }
   // novy bar = aj kontrola control suboru (a cakajucej zmeny profilu); timer to robi kazdych 5 s bez ohladu na bary
   if(n > 0) CheckControl();
  }

MqlRates g_lastRates;   // posledny spracovany bar grafu - pre FinalDrawings

//+------------------------------------------------------------------+
//| 1m bary symbolu do telemetrie (`m1`, docs/LIVE.md) - nezavisle od TF grafu; sklad zivych sviecok   |
//| (data_live) z nich sklada graf a simulaciu ziveho obdobia s 1m detailom. Prvy raz aj 3 dni spat.   |
//+------------------------------------------------------------------+
// spread z tikov po minutach (ask - bid v cene): bezaca minuta a posledna uzavreta - k nej ide do `m1` `spa`/`spx`
datetime g_spMin = 0, g_spPrevMin = 0;
double   g_spSum = 0, g_spMax = 0, g_spPrevAvg = 0, g_spPrevMax = 0;
int      g_spN = 0;

void TrackSpread()
  {
   MqlTick t;
   if(!SymbolInfoTick(_Symbol, t) || t.bid <= 0 || t.ask <= 0 || t.ask < t.bid) return;
   datetime minute = (datetime)((long)t.time / 60 * 60);
   if(minute != g_spMin)
     {
      g_spPrevMin = g_spMin; g_spPrevAvg = g_spN > 0 ? g_spSum / g_spN : 0; g_spPrevMax = g_spMax;
      g_spMin = minute; g_spSum = 0; g_spMax = 0; g_spN = 0;
     }
   double s = t.ask - t.bid;
   g_spSum += s; g_spN++;
   if(s > g_spMax) g_spMax = s;
  }

void SpoolMinutes()
  {
   if(!g_spool) return;
   datetime open0 = iTime(_Symbol, PERIOD_M1, 0);
   if(open0 == 0 || open0 - 60 <= g_lastM1) return;   // posledny uzavrety 1m bar uz v telemetrii je
   int k = g_lastM1 == 0 ? 4320 : (int)MathMin(4320, (open0 - g_lastM1) / 60);   // LiveSpool.MinuteBackfill
   MqlRates m[];
   int n = CopyRates(_Symbol, PERIOD_M1, 1, k, m);   // index 1 = posledny uzavrety; pole je od najstarsieho
   for(int i = 0; i < n; i++)
     {
      if(m[i].time <= g_lastM1 || m[i].time >= open0) continue;
      bool real = m[i].real_volume > 0;
      // spread sviecky od brokera (v bodoch -> v cene) a z tikov, ked tu minutu EA videlo cele (nie po starte)
      bool ticks = m[i].time == g_spPrevMin && g_spPrevAvg > 0;
      if(StaticHost::SpoolMinuteSpread(g_engine, ToMs(m[i].time), m[i].open, m[i].high, m[i].low, m[i].close, BarVolume(m[i], real),
                                       m[i].spread * _Point, ticks ? g_spPrevAvg : 0, ticks ? g_spPrevMax : 0) < 0)
        { SpoolErr("SpoolMinute"); return; }
      g_lastM1 = m[i].time;
     }
  }

void FeedHtf(const MqlRates &r)
  {
   if(r.time <= g_lastHtf) return;
   bool real = r.real_volume > 0;
   if(StaticHost::FeedHtf(g_engine, ToMs(r.time), r.open, r.high, r.low, r.close, BarVolume(r, real)) < 0)
      EngineFail("FeedHtf");
   g_lastHtf = r.time;
   g_htfBars++;
  }

void ProcessChartBar(const MqlRates &r)
  {
   long barMs = ToMs(r.time);
   g_lastRates = r;
   if(g_chartBars++ == 0) g_firstBarMs = barMs;
   g_lastBarMs = barMs;
   g_lastChart = r.time;

   UpdateTrailing(r);

   double positionSize = 0;
   string openIds = "";
   for(int i = 0; i < ArraySize(g_orders); i++)
     {
      if(g_orders[i].filled && g_orders[i].openQty > 0)
        {
         positionSize += g_orders[i].dir * g_orders[i].openQty;
         openIds += (openIds == "" ? "" : ",") + g_orders[i].id;
        }
      // market vstup, ktory uz odisiel, ale deal este neprisiel, sa pocita ako pozicia (inak by engine
      // po bare vstup zrusil a poslal dalsi - viď NinjaTrader adapter, 25. 9. 2026: 20 orderov naraz)
      else if(!g_orders[i].filled && !g_orders[i].parked && g_orders[i].isMarket) positionSize += g_orders[i].dir * g_orders[i].lots;
     }
   long day = UtcDay(barMs);
   bool dailyLimit = g_maxDailyWins > 0 && g_winsSeenDay == day && g_winsSeen >= g_maxDailyWins;
   if(dailyLimit && InpLogEvents && g_limitLoggedDay != day)
     { g_limitLoggedDay = day; Print("DENNY LIMIT ", g_winsSeen, "/", g_maxDailyWins, " vyhier - dnes uz bez vstupov (", TimeToString(r.time, TIME_DATE | TIME_MINUTES), ")"); }

   bool real = r.real_volume > 0;
   string json = StaticHost::OnBar(g_engine, barMs, r.open, r.high, r.low, r.close, BarVolume(r, real),
                                                   positionSize, dailyLimit, openIds);
   if(json == "") { EngineFail("OnBar"); return; }
   CJson *out = JsonParse(json);
   if(out == NULL) { Print("TradeBot: nespracovatelny JSON z engine-u: ", StringSubstr(json, 0, 200)); EngineFail("OnBar (JSON)"); return; }

   // Signal z baru bez celej predhistorie vstup neurobi (engine si ho odpise sam timeoutom).
   bool ready = !g_replaying && g_chartBars >= g_required;
   // Nazivo: bar, ktory prisiel s velkym oneskorenim (vypadok spojenia, davka barov naraz), sa neobchoduje.
   // Bar pred dennou prestavkou sa zatvori az prvym tikom po nej - cas mimo seansy sa do oneskorenia nerata
   // (ako v backteste: vstup z neho ide na otvorenie po prestavke).
   long waited = (long)TimeCurrent() - (long)WaitingSince(r.time + PeriodSeconds(), TimeCurrent());
   if(ready && !MQLInfoInteger(MQL_TESTER) && waited > 2 * PeriodSeconds())
     {
      ready = false;
      if(g_staleLogged++ < 5)
        {
         string stale = "TradeBot: bar " + TimeToString(r.time, TIME_MINUTES) + " prisiel neskoro ("
                      + IntegerToString((long)waited) + " s) - bez vstupu";
         Print(stale);
         if(g_spool) StaticHost::SpoolNote(g_engine, "warn", stale);
        }
     }
   ExportOrders(barMs, out, ready);
   SpoolQuote(ready);   // bid/ask pri odoslani zamerov (order riadky)
   if(g_spool && StaticHost::SpoolBar(g_engine, ready) < 0)
     SpoolErr("SpoolBar");

   CJson *orders = out.Find("o");
   for(int i = 0; orders != NULL && i < orders.Size(); i++) Apply(orders.At(i), ready);
   if(out.Bool("cs")) Flatten("tb_session_end");

   if(InpLogEvents)
     {
      CJson *events = out.Find("e");
      for(int i = 0; events != NULL && i < events.Size(); i++)
        {
         CJson *e = events.At(i);
         Print(TimeToString(r.time, TIME_DATE | TIME_MINUTES), " zona ", (int)e.Dbl("z"), ": ", (int)e.Dbl("f"), " -> ", (int)e.Dbl("to"), " ", e.Str("r"));
        }
     }
   if(InpShowDrawings)
     {
      CJson *drawings = out.Find("d");
      for(int i = 0; drawings != NULL && i < drawings.Size(); i++) Render(drawings.At(i));
      // Pine `barstate.islast`: co sa kresli az na poslednom bare (S/R zhluky, Elliott) - nazivo na kazdom
      // bare (objekty maju stale id, prekreslia sa); v testeri az na konci behu (OnDeinit)
      if(!g_replaying && !MQLInfoInteger(MQL_TESTER)) RenderFinal(r);
     }
   delete out;

   // stav denneho limitu na zaciatku dalsieho baru = stav na konci tohto
   if(g_winsDay == day) { g_winsSeenDay = day; g_winsSeen = g_winsCount; }
   if(!g_replaying) SaveState();
  }

//+------------------------------------------------------------------+
//| Ordery                                                           |
//+------------------------------------------------------------------+
double Tick(double price)
  {
   double t = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   return t > 0 ? MathRound(price / t) * t : price;
  }

double Lots(double qty)
  {
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double minQty = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double lots = step > 0 ? MathFloor(qty / step + 1e-9) * step : qty;
   return MathMax(minQty, NormalizeDouble(lots, 8));
  }

int FindOrder(string id)
  {
   for(int i = 0; i < ArraySize(g_orders); i++) if(g_orders[i].id == id) return i;
   return -1;
  }

/// Vstup podla ticketu orderu dealu: cakajuci vstup, vlastny SL/TP (netting) alebo trhove zatvorenie (`viaClose`).
int FindByDealOrder(ulong order, bool &viaClose)
  {
   if(order == 0) return -1;
   for(int i = 0; i < ArraySize(g_orders); i++)
     {
      if(!g_orders[i].filled && g_orders[i].orderTicket == order) return i;
      if(g_orders[i].filled && (g_orders[i].slTicket == order || g_orders[i].tpTicket == order)) return i;
      if(g_orders[i].filled && g_orders[i].closeTicket == order) { viaClose = true; return i; }
     }
   return -1;
  }

void RemoveOrder(int idx)
  {
   int n = ArraySize(g_orders);
   for(int i = idx; i < n - 1; i++) g_orders[i] = g_orders[i + 1];
   ArrayResize(g_orders, n - 1);
  }

void Apply(CJson *intent, bool ready)
  {
   string action = intent.Str("a");
   string id = intent.Str("id");
   int idx = FindOrder(id);

   if(action == "entry")
     {
      CJson *p = intent.Find("p");
      if(!ready || p == NULL) return;
      // stav spred restartu este nie je zladeny s brokerom: novy vstup by mohol pyramidovat na poziciu, o ktorej
      // EA zatial nevie (audit M-LIVE-4) - engine si ho odpise timeoutom ako pri !ready
      if(g_restorePending) { if(InpLogEvents) Print("ENTRY ", id, " potlaceny - cakam na pripojenie k brokerovi"); return; }
      // paused / flatten (control subor): vstup sa brokerovi neposle, engine si ho odpise timeoutom ako pri !ready
      if(g_mode != "enabled")
        {
         if(!g_suppressLogged)
           { g_suppressLogged = true; Print("TradeBot control: ENTRY ", id, " potlaceny - rezim ", g_mode, " (dalsie potlacene vstupy sa do zmeny rezimu neloguju)"); }
         return;
        }
      // denny stop uctu: do zaciatku noveho dna sa vstup neposle, engine si ho odpise timeoutom ako pri pauze
      if(g_dailyStopped)
        {
         if(InpLogEvents) Print("ENTRY ", id, " potlaceny - denny stop uctu");
         SpoolGuard("blocked", "vstup " + id + " neodoslany - denny stop uctu", AccountInfoDouble(ACCOUNT_EQUITY), -1);
         return;
        }
      // Ten isty vstup este drzi poziciu: Pine by druhy `strategy.entry` s rovnakym id ignoroval.
      if(idx >= 0 && g_orders[idx].filled && g_orders[idx].openQty > 0) return;
      if(idx >= 0)
        {
         // rovnake meno este caka u brokera (re-entry bez CANCEL) - stiahni ho, novy plan ho nahradi
         CancelEntry(idx);
         if(FindOrder(id) >= 0) return;   // stary sa zrusit nedal - novy by mal to iste meno
        }

      Tracked t;
      t.id = id; t.orderTicket = 0; t.positionTicket = 0; t.slTicket = 0; t.tpTicket = 0; t.filled = false; t.openQty = 0;
      t.ot = intent.Str("ot"); t.isMarket = t.ot == "Market"; t.lots = 0; t.parked = false;
      ResetGuard(t);
      t.dir = (int)p.Dbl("dir");
      t.entry = p.Dbl("e"); t.stopLoss = p.Dbl("sl"); t.takeProfit = p.Dbl("tp");
      CJson *tr = p.Find("tr");
      t.hasTrail = tr != NULL;
      t.trailActivation = tr != NULL ? tr.Dbl("ap") : 0;
      t.trailOffset = tr != NULL ? tr.Dbl("op") : 0;
      t.lockAct = tr != NULL ? tr.Dbl("la") : 0;
      t.lockLvl = tr != NULL ? tr.Dbl("ll") : 0;
      t.extreme = t.entry; t.lastStop = t.stopLoss;

      t.lots = Lots(p.Dbl("q"));
      // Jedna pozicia naraz (Pine `pyramiding=0`, MultiCharts, Freqtrade `max_open_trades=1`, simulator
      // `scan_trades`): kym pozicia bezi, vstup caka mimo brokera a posle sa, az ked skonci - ak ho engine
      // medzitym nezrusi. Rovnako NinjaTrader adapter (25. 9. 2026 otvoril druhy long popri prvom).
      if(HasOpenPosition())
        {
         t.parked = true;
         if(InpLogEvents) Print("ENTRY ", id, " odlozeny - bezi pozicia");
        }
      else if(!SendEntry(t)) return;
      // vyplnenie (aj market) zaeviduje az deal v OnTradeTransaction - inak by sa objem pocital dvakrat
      int n = ArraySize(g_orders);
      ArrayResize(g_orders, n + 1);
      g_orders[n] = t;
      return;
     }

   if(idx < 0) return;
   if(action == "cancel")
     {
      if(!g_orders[idx].filled) CancelEntry(idx);
      if(InpLogEvents) Print("CANCEL ", id, " (", intent.Str("r"), ")");
     }
   else if(action == "close")
     {
      if(g_orders[idx].filled && g_orders[idx].openQty > 0) ClosePosition(idx);
      if(InpLogEvents) Print("CLOSE ", id, " (", intent.Str("r"), ")");
     }
  }

/// Hlasenie do Experts logu aj do live telemetrie (`note`), aby ho videl hub a webapp.
void Report(string level, string msg)
  {
   Print(msg);
   if(g_spool) StaticHost::SpoolNote(g_engine, level, msg);
  }

/// Nazivo sleduje, ci terminal a EA smu obchodovat (tlacidlo Algo Trading, povolenie EA, ucet); kazdu zmenu
/// nahlasi. Bez neho broker vstupy odmietne s 10027 a hub by videl len signaly bez fillov.
void CheckTradeAllowed()
  {
   if(MQLInfoInteger(MQL_TESTER)) return;
   bool terminal = TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) != 0;
   bool ea = MQLInfoInteger(MQL_TRADE_ALLOWED) != 0;
   bool account = AccountInfoInteger(ACCOUNT_TRADE_EXPERT) != 0;
   int now = terminal && ea && account ? 1 : 0;
   if(now == g_tradeAllowed) return;
   g_tradeAllowed = now;
   if(now == 1)
      Report("info", "TradeBot: obchodovanie povolene (Algo Trading zapnute)");
   else
      Report("error", StringFormat("TradeBot: obchodovanie VYPNUTE - vstupy budu odmietnute (terminal Algo Trading %s, povolenie EA %s, ucet %s)",
                                   terminal ? "ano" : "NIE", ea ? "ano" : "NIE", account ? "ano" : "NIE"));
  }

bool Sent()
  {
   return g_trade.ResultRetcode() == TRADE_RETCODE_DONE || g_trade.ResultRetcode() == TRADE_RETCODE_PLACED;
  }

/// Posle vstup brokerovi; `orderTicket` = cakajuci order (market: ticket orderu, deal pride v OnTradeTransaction).
bool SendEntry(Tracked &t)
  {
   double price = Tick(t.entry);
   string risk = RiskVerdict(t);
   if(risk != "")
     {
      Report("error", "TradeBot: vstup " + t.id + " neodoslany - " + risk + " (InpMaxOpenRiskPct, SMERNICA V2 U1.2)");
      SpoolGuard("risk", "vstup " + t.id + ": " + risk, -1, AccountInfoDouble(ACCOUNT_EQUITY) * InpMaxOpenRiskPct / 100.0);
      return false;
     }
   CaptureQuote(t.sbid, t.sask, t.sms);
   // hedging: SL/TP na pozicii (kazdy vstup ma vlastnu); netting: pozicia je jedna na symbol, SL/TP by boli
   // spolocne - vystupy su preto vlastne pending ordery s komentarom = id (PlaceExits po vyplneni)
   double sl = g_hedging ? Tick(t.lastStop) : 0, tp = g_hedging ? Tick(t.takeProfit) : 0;
   bool isLong = t.dir > 0;
   bool ok;
   if(t.ot == "Market")
      ok = isLong ? g_trade.Buy(t.lots, _Symbol, 0, sl, tp, t.id) : g_trade.Sell(t.lots, _Symbol, 0, sl, tp, t.id);
   else if(t.ot == "Stop")
      ok = isLong ? g_trade.BuyStop(t.lots, price, _Symbol, sl, tp, ORDER_TIME_GTC, 0, t.id)
                  : g_trade.SellStop(t.lots, price, _Symbol, sl, tp, ORDER_TIME_GTC, 0, t.id);
   else
      ok = isLong ? g_trade.BuyLimit(t.lots, price, _Symbol, sl, tp, ORDER_TIME_GTC, 0, t.id)
                  : g_trade.SellLimit(t.lots, price, _Symbol, sl, tp, ORDER_TIME_GTC, 0, t.id);
   if(!ok || !Sent())
     {
      Report("error", "TradeBot: vstup " + t.id + " odmietnuty: " + IntegerToString(g_trade.ResultRetcode()) + " " + g_trade.ResultRetcodeDescription());
      SpoolRejectLast(t.id, t.ot == "Market" ? 0 : price);
      return false;
     }
   t.orderTicket = g_trade.ResultOrder();
   if(InpMaxOpenRiskPct > 0 && !MQLInfoInteger(MQL_TESTER))
      StaticHost::RiskReserve(DailyStopDir(), DailyStopAccount(), RiskKey(t.id), EntryRisk(t), (long)TimeGMT() * 1000);
   if(InpLogEvents) Print("ENTRY ", t.id, " ", t.ot, " @", t.entry, " SL ", t.stopLoss, " TP ", t.takeProfit, " lots ", t.lots);
   return true;
  }

/// Bezi pozicia: vyplneny vstup s otvorenym objemom, alebo odoslany market vstup bez dealu.
/// Sleduje EA otvorenu poziciu s tymto identifikatorom (ticket pozicie z dealu vstupu)?
bool OwnsPosition(ulong positionId)
  {
   if(positionId == 0) return false;
   for(int i = 0; i < ArraySize(g_orders); i++)
      if(g_orders[i].filled && g_orders[i].openQty > 0 && g_orders[i].positionTicket == positionId) return true;
   return false;
  }

bool HasOpenPosition()
  {
   for(int i = 0; i < ArraySize(g_orders); i++)
     {
      if(g_orders[i].filled && g_orders[i].openQty > 0) return true;
      if(!g_orders[i].filled && !g_orders[i].parked && g_orders[i].isMarket) return true;
     }
   return false;
  }

/// Vstup sa vyplnil: ostatne cakajuce vstupy stiahni od brokera a odloz (engine o nich stale vie).
void ParkOthers(int filled)
  {
   for(int i = 0; i < ArraySize(g_orders); i++)
     {
      if(i == filled || g_orders[i].filled || g_orders[i].parked || g_orders[i].isMarket) continue;
      if(g_orders[i].orderTicket > 0 && !g_trade.OrderDelete(g_orders[i].orderTicket))
        { Print("TradeBot: odlozenie ", g_orders[i].id, " zlyhalo: ", g_trade.ResultRetcode()); continue; }
      g_orders[i].orderTicket = 0;
      g_orders[i].parked = true;
      if(InpLogEvents) Print("ENTRY ", g_orders[i].id, " odlozeny - vyplnil sa ", g_orders[filled].id);
     }
  }

/// Pozicia skoncila: odlozene vstupy znova k brokerovi.
void ReleaseParked()
  {
   if(HasOpenPosition()) return;
   for(int i = ArraySize(g_orders) - 1; i >= 0; i--)
     {
      if(!g_orders[i].parked) continue;
      g_orders[i].parked = false;
      // paused / flatten: odlozeny vstup sa uz neposle (engine si ho odpise timeoutom)
      if(g_mode != "enabled") { if(InpLogEvents) Print("ENTRY ", g_orders[i].id, " odlozeny sa neposle - rezim ", g_mode); RemoveOrder(i); continue; }
      if(g_dailyStopped)
        {
         if(InpLogEvents) Print("ENTRY ", g_orders[i].id, " odlozeny sa neposle - denny stop uctu");
         SpoolGuard("blocked", "odlozeny vstup " + g_orders[i].id + " neodoslany - denny stop uctu", AccountInfoDouble(ACCOUNT_EQUITY), -1);
         RemoveOrder(i);
         continue;
        }
      if(!SendEntry(g_orders[i])) RemoveOrder(i);
     }
  }

/// Netting: vystupy vstupu ako vlastne pending ordery (SL = stop, TP = limit) opacneho smeru s komentarom = id.
/// Vyplnenie jedneho zrusi druhy (OCO robi adapter v OnTradeTransaction).
void PlaceExits(int i)
  {
   if(g_hedging || g_orders[i].openQty <= 0) return;
   bool isLong = g_orders[i].dir > 0;
   double vol = g_orders[i].openQty, sl = Tick(g_orders[i].lastStop), tp = Tick(g_orders[i].takeProfit);
   string id = g_orders[i].id;
   // Dvojica uz stoji (druha ciastocna vypln vstupu): najprv ju zrusit, inak by novy ticket prepisal stary a
   // osirely stop by ostal GTC u brokera a neskor otvoril opacnu poziciu (audit M-LIVE-5). Co sa zrusit nedalo,
   // ostava sledovane so starym objemom a RetryGuards to skusi znova (`exitsStale`).
   bool hadSl = g_orders[i].slTicket > 0, hadTp = g_orders[i].tpTicket > 0;
   CancelExits(i);
   g_orders[i].exitsStale = g_orders[i].slTicket > 0 || g_orders[i].tpTicket > 0;
   if(g_orders[i].exitsStale)
      Report("error", "TradeBot: SL/TP vstupu " + id + " sa nepodarilo zrusit pred polozenim s novym objemom "
             + DoubleToString(vol, 2) + " - stary ostava, skusam znova");
   if(g_orders[i].slTicket == 0)
     {
      if(isLong ? g_trade.SellStop(vol, sl, _Symbol, 0, 0, ORDER_TIME_GTC, 0, id) : g_trade.BuyStop(vol, sl, _Symbol, 0, 0, ORDER_TIME_GTC, 0, id))
         if(Sent()) g_orders[i].slTicket = g_trade.ResultOrder();
      if(g_orders[i].slTicket == 0) { Report("error", "TradeBot: SL order " + id + " odmietnuty: " + IntegerToString(g_trade.ResultRetcode()) + " " + g_trade.ResultRetcodeDescription()); SpoolRejectLast(id, sl); }
     }
   if(g_orders[i].tpTicket == 0)
     {
      if(isLong ? g_trade.SellLimit(vol, tp, _Symbol, 0, 0, ORDER_TIME_GTC, 0, id) : g_trade.BuyLimit(vol, tp, _Symbol, 0, 0, ORDER_TIME_GTC, 0, id))
         if(Sent()) g_orders[i].tpTicket = g_trade.ResultOrder();
      if(g_orders[i].tpTicket == 0) { Report("error", "TradeBot: TP order " + id + " odmietnuty: " + IntegerToString(g_trade.ResultRetcode()) + " " + g_trade.ResultRetcodeDescription()); SpoolRejectLast(id, tp); }
     }
   if((hadSl || hadTp) && !g_orders[i].exitsStale && InpLogEvents) Print("SL/TP ", id, " polozene znova s objemom ", DoubleToString(vol, 2));
  }

/// Pending order je u brokera prec: zruseny teraz, alebo uz nie je medzi cakajucimi (vyplneny / zruseny inde).
bool DeleteOrGone(ulong ticket)
  {
   if(ticket == 0) return true;
   if(g_trade.OrderDelete(ticket)) return true;
   return !OrderSelect(ticket);
  }

/// Zrusi SL/TP vstupu; `false` = niektory u brokera ostal (zatvorenie trhom v nettingu by potom mohlo otvorit opacnu poziciu).
bool CancelExits(int i)
  {
   bool ok = true;
   if(g_orders[i].slTicket > 0) { if(DeleteOrGone(g_orders[i].slTicket)) g_orders[i].slTicket = 0; else ok = false; }
   if(g_orders[i].tpTicket > 0) { if(DeleteOrGone(g_orders[i].tpTicket)) g_orders[i].tpTicket = 0; else ok = false; }
   return ok;
  }

/// Pokus o zrusenie cakajuceho VSTUPU: 1 = u brokera prec bez vyplnenia, 0 = stale stoji (zrusenie neprislo),
/// -1 = medzi cakajucimi uz nie je a vyplnil sa (aj ciastocne) alebo sa to este neda zistit. Na rozdiel od
/// `DeleteOrGone` (SL/TP) sa vyplneny vstup NESMIE brat ako zmiznuty: jeho deal este caka vo fronte a pozicia by
/// ostala bez sledovania - v nettingu bez SL/TP (audit M-LIVE-3; to iste v exekutore routing K1).
int EntryCancelState(ulong ticket)
  {
   if(ticket == 0) return 1;
   if(g_trade.OrderDelete(ticket)) return 1;
   if(OrderSelect(ticket)) return 0;
   if(!HistoryOrderSelect(ticket)) return -1;   // v historii este nie je - radsej sledovat dalej
   ENUM_ORDER_STATE st = (ENUM_ORDER_STATE)HistoryOrderGetInteger(ticket, ORDER_STATE);
   if(st != ORDER_STATE_CANCELED && st != ORDER_STATE_REJECTED && st != ORDER_STATE_EXPIRED) return -1;
   // zruseny az po ciastocnom vyplneni: cast je u brokera ako pozicia
   if(HistoryOrderGetDouble(ticket, ORDER_VOLUME_CURRENT) < HistoryOrderGetDouble(ticket, ORDER_VOLUME_INITIAL) - 1e-9) return -1;
   return 1;
  }

/// Zrusi cakajuci vstup u brokera a prestane ho sledovat. Ked zrusenie neprejde a order tam stale je, alebo sa
/// medzitym vyplnil, ostava sledovany (`cancelWanted`): OnTimer to skusa znova a vyplneny zavrie hned (RetryGuards).
void CancelEntry(int idx)
  {
   ulong ticket = g_orders[idx].orderTicket;
   int state = EntryCancelState(ticket);
   if(state > 0) { RemoveOrder(idx); return; }
   if(state < 0)
     {
      if(!g_orders[idx].cancelWanted)
         Report("warn", "TradeBot: vstup " + g_orders[idx].id + " sa vyplnil tesne pred zrusenim - po prichode dealu ho zatvaram");
      g_orders[idx].cancelWanted = true;
      return;
     }
   if(!g_orders[idx].cancelWanted)
      Report("error", "TradeBot: cakajuci vstup " + g_orders[idx].id + " sa neda zrusit: " + IntegerToString(g_trade.ResultRetcode())
             + " " + g_trade.ResultRetcodeDescription() + " - skusam znova");
   g_orders[idx].cancelWanted = true;
  }

/// Zavretie vstupu enginom (close, koniec seansy, flatten) - nepocita sa ako vyhra. Neuspech (REQUOTE, MARKET_CLOSED,
/// TRADE_DISABLED...) sa nahlasi a OnTimer to skusa znova s odstupom 2, 4, 8 ... 60 s; v nettingu po MaxCloseAttempts
/// neuspechoch stoja medzi pokusmi SL/TP znova - pozicia cez noc bez stopu nesmie ostat (audit N-LIVE-3).
void ClosePosition(int idx)
  {
   // zatvorenie uz bezi a jeho deal este neprisiel (OnTradeTransaction ide az po tomto handleri): engine na tom
   // istom bare posle CLOSE aj koniec seansy (NOA CloseAll) - druhy pokus by v hedgingu dostal 10036 a v nettingu
   // by opacny market order z este nezmenenej pozicie otvoril opacnu poziciu. Opakovanie riadi `closeRetryAt`.
   if(g_orders[idx].closing && TimeLocal() < g_orders[idx].closeRetryAt) return;
   g_orders[idx].closing = true;
   g_orders[idx].protect = false;
   CaptureQuote(g_orders[idx].cbid, g_orders[idx].cask, g_orders[idx].cms);
   bool ok;
   string why = "";
   if(g_hedging)
     {
      if(g_orders[idx].positionTicket == 0) return;
      if(!PositionSelectByTicket(g_orders[idx].positionTicket)) return;   // uz zavreta - deal pride v OnTradeTransaction
      ok = g_trade.PositionClose(g_orders[idx].positionTicket) && Sent();
     }
   else
     {
      // netting: najprv SL/TP prec, potom opacny market order s komentarom "close:<id>" zavrie prave tolko z netto pozicie
      if(!CancelExits(idx)) { ok = false; why = "SL/TP sa nedaju zrusit"; }
      else
        {
         double vol = MathMin(g_orders[idx].openQty, PositionSelect(_Symbol) ? PositionGetDouble(POSITION_VOLUME) : 0);
         if(vol <= 0) { g_orders[idx].openQty = 0; return; }
         string comment = "close:" + g_orders[idx].id;
         ok = (g_orders[idx].dir > 0 ? g_trade.Sell(vol, _Symbol, 0, 0, 0, comment) : g_trade.Buy(vol, _Symbol, 0, 0, 0, comment)) && Sent();
         if(ok) g_orders[idx].closeTicket = g_trade.ResultOrder();
        }
     }
   if(ok)
     {
      // deal pride hned (Reduce -> RemoveOrder); keby nie, OnTimer skusi znova - objem sa berie z pozicie
      g_orders[idx].closeRetryAt = TimeLocal() + 10;
      return;
     }
   if(g_hedging && g_trade.ResultRetcode() == TRADE_RETCODE_POSITION_CLOSED)
     {
      // suboj s SL/TP u brokera: pozicia sa zavrela medzi kontrolou v terminali a prichodom poziadavky na server.
      // Nie je to neuspech - vystup pride ako deal (Reduce), inak ho po GoneGraceSec dohlada ReconcileBroker.
      g_orders[idx].closeRetryAt = TimeLocal() + 10;
      Report("warn", "TradeBot: market close " + g_orders[idx].id + " nema co zatvorit - pozicia u brokera uz je zavreta"
             + ClosedBy(g_orders[idx].positionTicket));
      return;
     }
   if(why == "") { why = IntegerToString(g_trade.ResultRetcode()) + " " + g_trade.ResultRetcodeDescription(); SpoolRejectLast(g_orders[idx].id, 0); }
   g_orders[idx].closeFails++;
   int wait = (int)MathMin(60, 1 << (int)MathMin(6, g_orders[idx].closeFails));
   g_orders[idx].closeRetryAt = TimeLocal() + wait;
   bool protect = !g_hedging && g_orders[idx].closeFails >= MaxCloseAttempts;
   if(protect) { g_orders[idx].protect = true; g_orders[idx].slFails = 0; g_orders[idx].noStopSince = 0; }
   Report("error", StringFormat("TradeBot: zatvorenie %s odmietnute: %s (%d. neuspech, dalsi pokus o %d s%s)", g_orders[idx].id, why,
                                g_orders[idx].closeFails, wait, protect ? ", medzitym SL/TP znova" : ""));
  }

/// Koniec poslednej seansy dna: zrus cakajuce vstupy a zavri, co ostalo otvorene.
void Flatten(string signal)
  {
   for(int i = ArraySize(g_orders) - 1; i >= 0; i--)
     {
      if(!g_orders[i].filled) CancelEntry(i);
      else if(g_orders[i].openQty > 0) ClosePosition(i);
     }
  }

/// Netting: SL vstupu u brokera nestoji (odmietnuty, zruseny zvonka) - `true`; vyplneny SL/TP sa nepocita (deal pride).
bool StopMissing(int i)
  {
   ulong sl = g_orders[i].slTicket;
   if(sl > 0)
     {
      if(OrderSelect(sl)) return false;
      if(HistoryOrderSelect(sl))
        {
         ENUM_ORDER_STATE st = (ENUM_ORDER_STATE)HistoryOrderGetInteger(sl, ORDER_STATE);
         if(st == ORDER_STATE_FILLED || st == ORDER_STATE_PARTIAL) return false;
        }
      g_orders[i].slTicket = 0;
     }
   ulong tp = g_orders[i].tpTicket;
   if(tp > 0 && !OrderSelect(tp) && HistoryOrderSelect(tp)
      && (ENUM_ORDER_STATE)HistoryOrderGetInteger(tp, ORDER_STATE) == ORDER_STATE_FILLED) return false;   // TP sa vyplnil
   return true;
  }

/// Kazdy tik timera (2 s, len nazivo): pozicia nesmie ostat bez stopu, odmietnute zatvorenie a nezruseny vstup
/// sa skusaju znova (audit N-LIVE-3, N-LIVE-4).
void RetryGuards()
  {
   datetime now = TimeLocal();
   for(int i = ArraySize(g_orders) - 1; i >= 0; i--)
     {
      if(i >= ArraySize(g_orders)) continue;
      if(!g_orders[i].filled)
        {
         if(g_orders[i].cancelWanted) CancelEntry(i);
         continue;
        }
      if(g_orders[i].openQty <= 0) continue;
      if(g_orders[i].cancelWanted && !g_orders[i].closing)
        {
         Report("warn", "TradeBot: vstup " + g_orders[i].id + " sa vyplnil, hoci mal byt zruseny - zatvaram");
         g_orders[i].cancelWanted = false;
         ClosePosition(i);
         continue;
        }
      if(g_orders[i].closing && !g_orders[i].protect)
        {
         if(now >= g_orders[i].closeRetryAt) ClosePosition(i);
         continue;
        }
      if(g_orders[i].exitsStale && !g_orders[i].closing) PlaceExits(i);
      GuardStop(i, now);
      if(i < ArraySize(g_orders) && g_orders[i].closing && g_orders[i].protect && now >= g_orders[i].closeRetryAt) ClosePosition(i);
     }
  }

/// Odlozene zladenie stavu spred restartu (OnInit bez pripojenia) - to iste, co OnInit robi pri pripojenom terminali.
void FinishRestore()
  {
   g_restorePending = false;
   RestoreState();
   if(g_mode == "flatten" && ArraySize(g_orders) > 0) { Print("TradeBot control: flatten po prevzati obchodov"); Flatten("tb_flatten"); }
   SaveState();
   Print("TradeBot: pripojeny k brokerovi - stav spred restartu zladeny, ", ArraySize(g_orders), " sledovanych obchodov");
  }

/// Sledovana pozicia u brokera uz nie je a deal o zatvoreni neprisiel (stratena transakcia, vypadok): hedging dohlada
/// vystupy v historii (spool, denny limit vyhier), netting zrusi jej SL/TP. Bez toho by fantomova pozicia natrvalo
/// blokovala nove vstupy aj zmenu profilu (audit M-LIVE-7).
void ClosedAway(int i)
  {
   Tracked t = g_orders[i];
   int found = g_hedging ? ReportClosedAway(t) : 0;
   if(!g_hedging) CancelExits(i);
   Report("warn", "TradeBot: pozicia " + t.id + " u brokera uz nie je a deal o zatvoreni neprisiel - prestava sa sledovat ("
          + (found > 0 ? "vystup dohladany v historii" : "vystup len v historii uctu") + ")");
   RemoveOrder(i);
  }

/// Cakajuci vstup medzi ordermi brokera uz nie je a deal neprisiel: podla historie sa bud prestane sledovat
/// (zruseny / odmietnuty / expirovany bez vyplnenia), alebo sa prevezme ako vyplneny - a ak mal byt zruseny,
/// RetryGuards ho hned zavrie (audit M-LIVE-3, M-LIVE-7).
void EntryAway(int i)
  {
   ulong ticket = g_orders[i].orderTicket;
   string id = g_orders[i].id;
   if(!HistoryOrderSelect(ticket)) return;   // v historii este nie je - posudi sa o GoneGraceSec znova
   ENUM_ORDER_STATE st = (ENUM_ORDER_STATE)HistoryOrderGetInteger(ticket, ORDER_STATE);
   double filledVol = HistoryOrderGetDouble(ticket, ORDER_VOLUME_INITIAL) - HistoryOrderGetDouble(ticket, ORDER_VOLUME_CURRENT);
   ulong posId = (ulong)HistoryOrderGetInteger(ticket, ORDER_POSITION_ID);
   if(filledVol <= 1e-9 && st != ORDER_STATE_FILLED && st != ORDER_STATE_PARTIAL)
     {
      Report("warn", "TradeBot: cakajuci vstup " + id + " u brokera uz nie je (" + EnumToString(st) + ") - prestava sa sledovat");
      RemoveOrder(i);
      return;
     }
   // cena, objem a cas vstupu z dealov orderu; ked sa nenajdu, z planu
   double vol = 0, value = 0;
   datetime when = 0;
   long whenMs = 0;
   if(posId > 0 && HistorySelectByPosition(posId))
      for(int k = 0; k < HistoryDealsTotal(); k++)
        {
         ulong d = HistoryDealGetTicket(k);
         if((ulong)HistoryDealGetInteger(d, DEAL_ORDER) != ticket) continue;
         double v = HistoryDealGetDouble(d, DEAL_VOLUME);
         vol += v;
         value += v * HistoryDealGetDouble(d, DEAL_PRICE);
         if(when == 0) { when = (datetime)HistoryDealGetInteger(d, DEAL_TIME); whenMs = DealMs(d); }
        }
   if(vol <= 1e-9) { vol = filledVol > 1e-9 ? filledVol : g_orders[i].lots; value = vol * g_orders[i].entry; when = TimeCurrent(); }
   double price = value / vol;
   g_orders[i].filled = true;
   g_orders[i].parked = false;
   g_orders[i].orderTicket = 0;
   g_orders[i].positionTicket = posId;
   g_orders[i].openQty = vol;
   ExportFill(when, id, true, "", price, vol);
   SpoolFill(when, id, true, "", price, vol, true, whenMs);
   Report("error", "TradeBot: vstup " + id + " sa vyplnil (" + DoubleToString(vol, 2) + " @" + DoubleToString(price, _Digits)
          + ") a deal neprisiel - prevzaty z historie");
   bool open;
   if(g_hedging) open = posId > 0 && PositionSelectByTicket(posId);
   else open = PositionSelect(_Symbol) && (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1) == g_orders[i].dir;
   if(!open) { ClosedAway(i); return; }
   g_orders[i].openQty = MathMin(vol, PositionGetDouble(POSITION_VOLUME));
   PlaceExits(i);    // netting; v hedgingu ma SL/TP pozicia z orderu
   ParkOthers(i);
  }

/// Hedging: pozicia s tymto identifikatorom u brokera je. Najprv podla ticketu; broker, ktory poziciu pri rollovere
/// znovu otvara, jej da novy ticket a identifikator necha - taka sa za zavretu brat nesmie.
bool HedgePositionAlive(ulong id)
  {
   if(PositionSelectByTicket(id)) return true;
   for(int p = 0; p < PositionsTotal(); p++)
     {
      if(PositionGetTicket(p) == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol) continue;
      if((ulong)PositionGetInteger(POSITION_IDENTIFIER) == id) return true;
     }
   return false;
  }

/// Kazdy tik timera (nazivo): co EA sleduje, musi u brokera naozaj byt. Posudzuje sa len pri stabilnom spojeni
/// a az po `GoneGraceSec` - deal o zatvoreni ci vyplneni bezne pride do zlomku sekundy (audit M-LIVE-7).
void ReconcileBroker()
  {
   datetime now = TimeLocal();
   bool steady = !g_restorePending && g_connectedSince > 0 && now - g_connectedSince >= ConnectSettleSec;
   bool changed = false;
   for(int i = ArraySize(g_orders) - 1; i >= 0; i--)
     {
      if(i >= ArraySize(g_orders)) continue;
      if(!steady) { g_orders[i].goneSince = 0; continue; }
      bool gone = false;
      if(g_orders[i].filled)
        {
         if(g_orders[i].openQty <= 0) continue;
         if(g_hedging) gone = g_orders[i].positionTicket > 0 && !HedgePositionAlive(g_orders[i].positionTicket);
         else gone = !PositionSelect(_Symbol) || (PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1) != g_orders[i].dir;
        }
      else gone = g_orders[i].orderTicket > 0 && !OrderSelect(g_orders[i].orderTicket);
      if(!gone) { g_orders[i].goneSince = 0; continue; }
      if(g_orders[i].goneSince == 0) { g_orders[i].goneSince = now; continue; }
      if(now - g_orders[i].goneSince < GoneGraceSec) continue;
      g_orders[i].goneSince = 0;
      if(g_orders[i].filled) ClosedAway(i); else EntryAway(i);
      changed = true;
     }
   if(!changed) return;
   ReleaseParked();
   RetryPendingProfile();
   SaveState();
  }

/// Pozicia bez SL: polozit znova (netting: SL + TP ako pri vyplneni; hedging: SL/TP na poziciu), po MaxExitAttempts
/// neuspechoch zavriet trhom.
void GuardStop(int i, datetime now)
  {
   bool missing;
   if(g_hedging)
     {
      if(g_orders[i].positionTicket == 0 || !PositionSelectByTicket(g_orders[i].positionTicket)) return;
      missing = PositionGetDouble(POSITION_SL) <= 0 && g_orders[i].lastStop > 0;
     }
   else missing = PositionSelect(_Symbol) && StopMissing(i);
   if(!missing) { g_orders[i].noStopSince = 0; g_orders[i].slFails = 0; g_orders[i].noStopFirst = 0; return; }
   if(g_orders[i].noStopFirst == 0) g_orders[i].noStopFirst = now;
   if(StaticHost::StopOverdue((long)g_orders[i].noStopFirst * 1000, (long)now * 1000, false) == 1 && !g_orders[i].closing)
     {
      string why = "pozicia " + g_orders[i].id + " je bez SL u brokera " + IntegerToString((int)(now - g_orders[i].noStopFirst)) + " s - zatvaram trhom (SMERNICA V2 U1.3)";
      Report("error", "TradeBot: " + why);
      SpoolGuard("no_sl", why, -1, -1);
      ClosePosition(i);
      return;
     }
   if(g_orders[i].noStopSince == 0) { g_orders[i].noStopSince = now; if(!g_orders[i].protect) return; }
   if(!g_orders[i].protect && now - g_orders[i].noStopSince < NoStopGraceSec) return;
   if(g_orders[i].slFails >= MaxExitAttempts)
     {
      if(g_orders[i].closing) return;   // uz sa zatvara trhom
      Report("error", "TradeBot: pozicia " + g_orders[i].id + " je bez SL a polozit ho " + IntegerToString(g_orders[i].slFails) + "x zlyhalo - zatvaram trhom");
      ClosePosition(i);
      return;
     }
   g_orders[i].slFails++;
   g_orders[i].noStopSince = now;
   Report("warn", "TradeBot: pozicia " + g_orders[i].id + " nema SL - pokladam ho znova (pokus " + IntegerToString(g_orders[i].slFails) + ")");
   if(g_hedging)
     {
      if(!g_trade.PositionModify(g_orders[i].positionTicket, Tick(g_orders[i].lastStop), Tick(g_orders[i].takeProfit)) || !Sent())
         Report("error", "TradeBot: SL na pozicii " + g_orders[i].id + " odmietnuty: " + IntegerToString(g_trade.ResultRetcode()) + " " + g_trade.ResultRetcodeDescription());
      return;
     }
   // TP z neuplnej dvojice prec, aby po novej dvojici nestali dva
   if(g_orders[i].tpTicket > 0 && DeleteOrGone(g_orders[i].tpTicket)) g_orders[i].tpTicket = 0;
   if(g_orders[i].tpTicket > 0) return;   // TP sa zrusit nedal - skusi sa o tik
   PlaceExits(i);
  }

/// Trailing z planu obchodu (`TradePlan.Trailing`) - posuva sa na zatvoreni baru grafu, nikdy spat.
void UpdateTrailing(const MqlRates &r)
  {
   for(int i = 0; i < ArraySize(g_orders); i++)
     {
      if(!g_orders[i].filled || g_orders[i].openQty <= 0 || !g_orders[i].hasTrail) continue;
      bool isLong = g_orders[i].dir > 0;
      double best = isLong ? MathMax(g_orders[i].extreme, r.high) : MathMin(g_orders[i].extreme, r.low);
      g_orders[i].extreme = best;
      double stop, base = g_orders[i].stopLoss;
      // zamok (break-even) - Python / C# `TrailingPlan.stop_price`: najprv zamok, potom trailing
      if(g_orders[i].lockAct > 0 && (isLong ? best - g_orders[i].entry : g_orders[i].entry - best) >= g_orders[i].lockAct)
         base = isLong ? MathMax(base, g_orders[i].entry + g_orders[i].lockLvl) : MathMin(base, g_orders[i].entry - g_orders[i].lockLvl);
      if(isLong)
         stop = best - g_orders[i].entry < g_orders[i].trailActivation ? base
                : MathMax(base, best - g_orders[i].trailOffset);
      else
         stop = g_orders[i].entry - best < g_orders[i].trailActivation ? base
                : MathMin(base, best + g_orders[i].trailOffset);
      bool better = isLong ? stop > g_orders[i].lastStop : stop < g_orders[i].lastStop;
      if(!better) continue;
      bool moved = false, target = false;
      if(g_hedging) { target = g_orders[i].positionTicket > 0; if(target) moved = g_trade.PositionModify(g_orders[i].positionTicket, Tick(stop), Tick(g_orders[i].takeProfit)); }
      else { target = g_orders[i].slTicket > 0; if(target) moved = g_trade.OrderModify(g_orders[i].slTicket, Tick(stop), 0, 0, ORDER_TIME_GTC, 0, 0); }
      // neuspesny posun: lastStop ostava stara, aby sa skusil na dalsom bare znova (audit N-LIVE-10); bez SL ho
      // s novou cenou polozi RetryGuards
      if(target && !moved)
        {
         Report("warn", "TradeBot: posun SL " + g_orders[i].id + " na " + DoubleToString(Tick(stop), _Digits) + " odmietnuty: "
                + IntegerToString(g_trade.ResultRetcode()) + " " + g_trade.ResultRetcodeDescription());
         continue;
        }
      g_orders[i].lastStop = stop;
      // kazdy uspesny posun stopu ide do spoolu ako order/modify, aby webapp videla trailing (docs/LIVE.md)
      if(moved) SpoolModify(ToMs(r.time), g_orders[i].id, Tick(stop), 0, "trailing", !g_replaying && !MQLInfoInteger(MQL_TESTER));
     }
  }

//+------------------------------------------------------------------+
//| Vyplnenia: co sa stalo s nasimi ordermi (zrkadlo OnExecutionUpdate v NinjaTraderi)                 |
//+------------------------------------------------------------------+
void CountWin(int i, double exitPrice, datetime dealTime) { CountWinOf(g_orders[i], exitPrice, dealTime); }

void CountWinOf(const Tracked &t, double exitPrice, datetime dealTime)
  {
   // Pine `dailyWinsCount`: vyhra = zisk voci PLANOVANEMU vstupu > 0 (ako NinjaTrader adapter)
   double move = t.dir > 0 ? exitPrice - t.entry : t.entry - exitPrice;
   if(move <= 0) return;
   long day = UtcDay(ToMs(dealTime));
   if(g_winsDay != day) { g_winsDay = day; g_winsCount = 0; }
   g_winsCount++;
   if(InpLogEvents) Print("VYHRA ", t.id, " @", exitPrice, " (", g_winsCount, ". dnes)");
  }

/// Meno vystupu do fillu (export, spool, hub, Telegram) - SL a TP rovnako ako NinjaTrader; "close" = market
/// zatvorenie enginom (signal, koniec seansy, flatten) alebo opacnym vstupom.
string ExitNameOf(ENUM_DEAL_REASON reason)
  {
   if(reason == DEAL_REASON_SL) return "Stop loss";
   if(reason == DEAL_REASON_TP) return "Profit target";
   if(reason == DEAL_REASON_SO) return "margin call";   // nie "stop out" - live dashboard by z "stop" urobil stop_loss
   if(reason == DEAL_REASON_CLIENT || reason == DEAL_REASON_MOBILE || reason == DEAL_REASON_WEB) return "manual";
   return "close";
  }

bool IsSlTp(string exitName) { return exitName == "Stop loss" || exitName == "Profit target"; }

/// Hedging: ako skoncila zavreta pozicia podla historie - " (Stop loss @20012.5)", alebo "" ked tam deal este nie je.
string ClosedBy(ulong positionId)
  {
   if(positionId == 0 || !HistorySelectByPosition(positionId)) return "";
   string by = "";
   for(int k = 0; k < HistoryDealsTotal(); k++)
     {
      ulong d = HistoryDealGetTicket(k);
      ENUM_DEAL_ENTRY entry = (ENUM_DEAL_ENTRY)HistoryDealGetInteger(d, DEAL_ENTRY);
      if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_OUT_BY) continue;
      by = " (" + ExitNameOf((ENUM_DEAL_REASON)HistoryDealGetInteger(d, DEAL_REASON)) + " @"
           + DoubleToString(HistoryDealGetDouble(d, DEAL_PRICE), _Digits) + ")";
     }
   return by;
  }

/// SL/TP do hlasenia vstupu: stoji u brokera, poslal sa a broker ho nema, alebo sa neposiela (plan ho nema -
/// vystup riesi engine market orderom).
string BrokerStop(string name, double price, bool wanted)
  {
   if(price > 0) return name + " " + DoubleToString(price, _Digits) + " u brokera";
   return wanted ? name + " poslany, ale u brokera CHYBA" : name + " sa brokerovi neposiela (plan bez " + name + ")";
  }

/// Po vyplneni vstupu: aky order to bol (market / limit / stop na cene) a ci u brokera naozaj stoji SL a TP -
/// hedging ich ma na pozicii (z orderu), netting ako samostatne ordery (PlaceExits). Chybajuci je warn.
void ReportEntry(int idx, double price, double volume)
  {
   double sl = 0, tp = 0;
   if(g_hedging)
     {
      if(g_orders[idx].positionTicket > 0 && PositionSelectByTicket(g_orders[idx].positionTicket))
        { sl = PositionGetDouble(POSITION_SL); tp = PositionGetDouble(POSITION_TP); }
     }
   else
     {
      if(g_orders[idx].slTicket > 0) sl = OrderSelect(g_orders[idx].slTicket) ? OrderGetDouble(ORDER_PRICE_OPEN) : Tick(g_orders[idx].stopLoss);
      if(g_orders[idx].tpTicket > 0) tp = OrderSelect(g_orders[idx].tpTicket) ? OrderGetDouble(ORDER_PRICE_OPEN) : Tick(g_orders[idx].takeProfit);
     }
   bool slWanted = g_orders[idx].stopLoss > 0, tpWanted = g_orders[idx].takeProfit > 0;
   string kind = g_orders[idx].isMarket ? "market" : g_orders[idx].ot + " " + DoubleToString(Tick(g_orders[idx].entry), _Digits);
   bool missing = (slWanted && sl <= 0) || (tpWanted && tp <= 0);
   Report(missing ? "warn" : "info",
          StringFormat("TradeBot: vstup %s %s %s vyplneny %s @%s - %s, %s", g_orders[idx].id,
                       g_orders[idx].dir > 0 ? "LONG" : "SHORT", kind, DoubleToString(volume, 2), DoubleToString(price, _Digits),
                       BrokerStop("SL", sl, slWanted), BrokerStop("TP", tp, tpWanted)));
  }

/// Uzavretie casti/celeho vstupu; SL/TP sa pocita do denneho limitu vyhier.
void Reduce(int i, double volume, double price, datetime dealTime, string exitName)
  {
   bool win = IsSlTp(exitName);
   ExportFill(dealTime, g_orders[i].id, false, exitName, price, volume);
   SpoolFill(dealTime, g_orders[i].id, false, exitName, price, volume, !g_replaying && !MQLInfoInteger(MQL_TESTER));
   g_orders[i].openQty = MathMax(0.0, g_orders[i].openQty - volume);
   if(g_orders[i].openQty > 0) return;
   CancelExits(i);
   if(win) CountWin(i, price, dealTime);
   RemoveOrder(i);
  }

/// Netting: vstup opacneho smeru najprv zavrie vsetko otvorene v opacnom smere (deal OUT/INOUT).
/// Vrati objem, ktory sa tym zavrel.
double CloseOpposite(int dir, double volume, double price, datetime dealTime)
  {
   double closed = 0;
   for(int i = ArraySize(g_orders) - 1; i >= 0 && volume - closed > 1e-9; i--)
     {
      if(!g_orders[i].filled || g_orders[i].openQty <= 0 || g_orders[i].dir == dir) continue;
      double part = MathMin(g_orders[i].openQty, volume - closed);
      closed += part;
      Reduce(i, part, price, dealTime, "close");   // zavretie opacnym vstupom nie je SL/TP
     }
   return closed;
  }

void OnTradeTransaction(const MqlTradeTransaction &trans, const MqlTradeRequest &request, const MqlTradeResult &result)
  {
   if(trans.type != TRADE_TRANSACTION_DEAL_ADD) return;
   g_dealMs = HistoryDealSelect(trans.deal) ? DealMs(trans.deal) : 0;
   HandleDeal(trans);
   g_dealMs = 0;
   g_fillKind = "";
   g_fillReq = 0;
   // az po celom deale: pri netting obrate CloseOpposite na chvilu nechava poziciu nulovu
   ReleaseParked();
   // zmena profilu, ktora cakala na flat (control subor)
   RetryPendingProfile();
   SaveState();
  }

void HandleDeal(const MqlTradeTransaction &trans)
  {
   if(!HistoryDealSelect(trans.deal)) return;
   string comment = HistoryDealGetString(trans.deal, DEAL_COMMENT);
   ENUM_DEAL_ENTRY entry = (ENUM_DEAL_ENTRY)HistoryDealGetInteger(trans.deal, DEAL_ENTRY);
   ENUM_DEAL_REASON reason = (ENUM_DEAL_REASON)HistoryDealGetInteger(trans.deal, DEAL_REASON);
   ENUM_DEAL_TYPE type = (ENUM_DEAL_TYPE)HistoryDealGetInteger(trans.deal, DEAL_TYPE);
   double volume = HistoryDealGetDouble(trans.deal, DEAL_VOLUME);
   double price = HistoryDealGetDouble(trans.deal, DEAL_PRICE);
   datetime dealTime = (datetime)HistoryDealGetInteger(trans.deal, DEAL_TIME);
   ulong positionId = (ulong)HistoryDealGetInteger(trans.deal, DEAL_POSITION_ID);
   // Cudzi magic (rucne zavretie v terminali ma magic 0) sa berie len ako VYSTUP z pozicie, ktoru EA sleduje -
   // inak by EA verilo fantomovej pozicii, novy vstup by cakal navzdy a zmena profilu tiez (audit N-LIVE-21)
   if(HistoryDealGetInteger(trans.deal, DEAL_MAGIC) != InpMagic
      && !((entry == DEAL_ENTRY_OUT || entry == DEAL_ENTRY_OUT_BY) && OwnsPosition(positionId))) return;
   int dealDir = type == DEAL_TYPE_BUY ? 1 : (type == DEAL_TYPE_SELL ? -1 : 0);
   if(dealDir == 0) return;

   ulong dealOrder = (ulong)HistoryDealGetInteger(trans.deal, DEAL_ORDER);
   g_fillKind = DealKind(trans.deal, dealOrder);
   g_fillReq = DealReq(dealOrder);
   if(!HistoryDealSelect(trans.deal)) return;   // HistoryOrderSelect mohol vyber zmenit - deal znova
   int idx = FindOrder(comment);
   bool viaClose = false;
   if(idx < 0 && StringFind(comment, "close:") == 0) { idx = FindOrder(StringSubstr(comment, 6)); viaClose = idx >= 0; }
   // komentar broker zmenil alebo orezal (FTMO dopisuje [sl]/[tp]) - podla ticketu orderu (audit N-LIVE-6)
   if(idx < 0) idx = FindByDealOrder(dealOrder, viaClose);
   bool isEntryDeal = idx >= 0 && !g_orders[idx].filled;
   string myId = idx >= 0 ? g_orders[idx].id : "";

   if(isEntryDeal || entry == DEAL_ENTRY_IN || entry == DEAL_ENTRY_INOUT)
     {
      // netting: vstup proti otvorenej pozicii ju najprv zavrie (OUT = cely, INOUT = cast a zvysok otvori)
      double closed = g_hedging ? 0 : CloseOpposite(dealDir, volume, price, dealTime);
      idx = myId != "" ? FindOrder(myId) : -1;   // CloseOpposite mohol pole preusporiadat
      if(idx < 0) return;
      comment = myId;
      g_orders[idx].filled = true;
      g_orders[idx].parked = false;
      g_orders[idx].openQty += volume - closed;
      g_orders[idx].positionTicket = positionId;
      ExportFill(dealTime, comment, true, "", price, volume - closed);
      SpoolFill(dealTime, comment, true, "", price, volume - closed, !g_replaying && !MQLInfoInteger(MQL_TESTER));
      if(g_orders[idx].openQty > 0)
        {
         PlaceExits(idx);
         if(!g_replaying && !MQLInfoInteger(MQL_TESTER)) ReportEntry(idx, price, volume - closed);
         ParkOthers(idx);
         PostFillRisk(idx, price);
        }
      else RemoveOrder(idx);
      return;
     }

   // vystup
   if(g_hedging)
     {
      for(int i = 0; i < ArraySize(g_orders); i++)
         if(g_orders[i].filled && g_orders[i].openQty > 0 && g_orders[i].positionTicket == positionId)
           { Reduce(i, volume, price, dealTime, ExitNameOf(reason)); return; }
      return;
     }
   // nas SL/TP order (komentar = id) / "close:<id>"; netting SL/TP su EA ordery (reason EXPERT) - rozhodne ticket
   if(idx >= 0)
     {
      Reduce(idx, volume, price, dealTime, viaClose ? "close" : (dealOrder > 0 && dealOrder == g_orders[idx].tpTicket ? "Profit target" : "Stop loss"));
      return;
     }
   if(StringFind(comment, "close:") == 0) return;
   // cudzie zavretie netto pozicie (rucne, stop-out): odpise sa z otvorenych vstupov v smere pozicie
   double left = volume;
   for(int i = ArraySize(g_orders) - 1; i >= 0 && left > 1e-9; i--)
     {
      if(!g_orders[i].filled || g_orders[i].openQty <= 0 || g_orders[i].dir == dealDir) continue;
      double part = MathMin(g_orders[i].openQty, left);
      left -= part;
      Reduce(i, part, price, dealTime, ExitNameOf(reason));
     }
  }

//+------------------------------------------------------------------+
//| Pamat obchodov cez restart terminalu (docs/MT5.md, "Restart terminalu s otvorenymi obchodmi")       |
//+------------------------------------------------------------------+
// Driver hubu terminal restartuje pri kazdej zmene grafov uctu, terminal moze spadnut a Windows sa restartuje.
// Bez pamate by EA po starte o svojich poziciach nevedelo (bez trailingu, bez zavretia na konci seansy) a cakajuci
// vstup by sa mohol vyplnit bez neho. Stav sa preto pise mimo Strategy Testera pri kazdej zmene a po starte sa
// zladi s brokerom: otvorene pozicie so svojim magic sa prevezmu (aj tie, co sa vyplnili pocas vypadku), co sa
// medzitym zavrelo, sa dohlada v historii (fill do spoolu, denny limit vyhier), a cakajuce vstupy sa zrusia -
// engine po predhistorii o nich nevie a pripadny platny vstup posle znova.

string JsonStr(string s)
  {
   string v = s;
   StringReplace(v, "\\", "\\\\");
   StringReplace(v, "\"", "\\\"");
   return "\"" + v + "\"";
  }
string JsonBool(bool b) { return b ? "true" : "false"; }
/// Tickety ako retazce: JSON cislo by v double nad 2^53 stratilo presnost.
string JsonTicket(ulong v) { return "\"" + IntegerToString((long)v) + "\""; }
ulong  TicketOf(CJson *o, string k) { return (ulong)StringToInteger(o.Str(k)); }

string TrackedJson(const Tracked &t)
  {
   return "{\"id\":" + JsonStr(t.id) + ",\"ot\":" + JsonStr(t.ot) + ",\"order\":" + JsonTicket(t.orderTicket)
          + ",\"position\":" + JsonTicket(t.positionTicket) + ",\"sl_order\":" + JsonTicket(t.slTicket)
          + ",\"tp_order\":" + JsonTicket(t.tpTicket) + ",\"filled\":" + JsonBool(t.filled) + ",\"market\":" + JsonBool(t.isMarket)
          + ",\"parked\":" + JsonBool(t.parked) + ",\"lots\":" + Num(t.lots) + ",\"open_qty\":" + Num(t.openQty)
          + ",\"dir\":" + IntegerToString(t.dir) + ",\"entry\":" + Num(t.entry) + ",\"sl\":" + Num(t.stopLoss)
          + ",\"tp\":" + Num(t.takeProfit) + ",\"trail\":" + JsonBool(t.hasTrail) + ",\"trail_act\":" + Num(t.trailActivation)
          + ",\"trail_off\":" + Num(t.trailOffset) + ",\"lock_act\":" + Num(t.lockAct) + ",\"lock_lvl\":" + Num(t.lockLvl) + ",\"extreme\":" + Num(t.extreme) + ",\"last_stop\":" + Num(t.lastStop)
          + ",\"closing\":" + JsonBool(t.filled && t.closing) + "}";
  }

void TrackedFrom(CJson *o, Tracked &t)
  {
   t.id = o.Str("id"); t.ot = o.Str("ot"); t.orderTicket = TicketOf(o, "order"); t.positionTicket = TicketOf(o, "position");
   t.slTicket = TicketOf(o, "sl_order"); t.tpTicket = TicketOf(o, "tp_order"); t.filled = o.Bool("filled");
   t.isMarket = o.Bool("market"); t.parked = o.Bool("parked"); t.lots = o.Dbl("lots"); t.openQty = o.Dbl("open_qty");
   t.dir = (int)o.Dbl("dir"); t.entry = o.Dbl("entry"); t.stopLoss = o.Dbl("sl"); t.takeProfit = o.Dbl("tp");
   t.hasTrail = o.Bool("trail"); t.trailActivation = o.Dbl("trail_act"); t.trailOffset = o.Dbl("trail_off");
   t.lockAct = o.Dbl("lock_act"); t.lockLvl = o.Dbl("lock_lvl");
   t.extreme = o.Dbl("extreme"); t.lastStop = o.Dbl("last_stop");
   ResetGuard(t);
   t.resumeClose = o.Bool("closing");   // zatvaranie prerusene restartom - RestoreState ho dokonci
  }

/// Obsah stavu: bez casu zapisu, aby sa nezmeneny stav neprepisoval (`bar_ms` sa meni s kazdym barom - trailing
/// po starte dobehne bary, ktore pocas vypadku chybali).
string StateJson()
  {
   string s = "{\"v\":1,\"instance\":" + JsonStr(g_instance) + ",\"magic\":" + IntegerToString((long)InpMagic)
              + ",\"symbol\":" + JsonStr(_Symbol) + ",\"profile\":" + JsonStr(g_profile) + ",\"bar_ms\":" + IntegerToString(g_lastBarMs)
              + ",\"wins_day\":" + IntegerToString(g_winsDay) + ",\"wins\":" + IntegerToString(g_winsCount)
              + ",\"wins_seen_day\":" + IntegerToString(g_winsSeenDay) + ",\"wins_seen\":" + IntegerToString(g_winsSeen) + ",\"orders\":[";
   for(int i = 0; i < ArraySize(g_orders); i++) s += (i > 0 ? "," : "") + TrackedJson(g_orders[i]);
   return s + "]}";
  }

/// Zapise stav, ked sa zmenil (atomicky: tmp + presun). Chyba EA nezhodi - zaloguje sa raz.
void SaveState()
  {
   if(!g_stateOn || g_replaying || g_restorePending) return;   // pred zladenim by prazdny stav prepisal obchody spred restartu
   string text = StateJson();
   if(text == g_stateText) return;
   string path = StatePath(), tmp = path + ".tmp";
   FolderCreate("TradeBot\\state", FILE_COMMON);
   int h = FileOpen(tmp, FILE_WRITE | FILE_BIN | FILE_COMMON);
   bool ok = h != INVALID_HANDLE;
   if(ok)
     {
      uchar bytes[];
      int n = StringToCharArray(text, bytes, 0, WHOLE_ARRAY, CP_UTF8) - 1;   // bez koncovej nuly
      ok = FileWriteArray(h, bytes, 0, n) == (uint)n;
      FileClose(h);
      ok = ok && FileMove(tmp, FILE_COMMON, path, FILE_REWRITE | FILE_COMMON);
     }
   if(ok) { g_stateText = text; g_stateWarned = false; return; }
   if(!g_stateWarned)
     {
      g_stateWarned = true;
      string msg = "TradeBot: stav obchodov sa neda zapisat do Common\\Files\\" + path + " (" + IntegerToString(GetLastError())
                   + ") - po restarte terminalu ich EA neprevezme";
      Print(msg);
      if(g_spool) StaticHost::SpoolNote(g_engine, "warn", msg);
     }
  }

void AppendOrder(const Tracked &t)
  {
   int n = ArraySize(g_orders);
   ArrayResize(g_orders, n + 1);
   g_orders[n] = t;
  }

/// Pozicia s magic tohto EA, ktoru stav nepozna (stav chyba, alebo je starsi): prevezme sa s planom z pozicie
/// (vstup = otvaracia cena, SL/TP z pozicie), bez trailingu.
void PlanFromPosition(Tracked &t, ulong ticket)
  {
   string comment = PositionGetString(POSITION_COMMENT);
   t.id = comment != "" ? comment : "tb_adopt_" + IntegerToString((long)ticket);
   t.ot = "Market"; t.orderTicket = 0; t.slTicket = 0; t.tpTicket = 0; t.isMarket = true; t.parked = false;
   ResetGuard(t);
   t.dir = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
   t.entry = PositionGetDouble(POSITION_PRICE_OPEN);
   t.stopLoss = PositionGetDouble(POSITION_SL); t.takeProfit = PositionGetDouble(POSITION_TP);
   t.hasTrail = false; t.trailActivation = 0; t.trailOffset = 0; t.lockAct = 0; t.lockLvl = 0; t.extreme = t.entry; t.lastStop = t.stopLoss;
   t.lots = PositionGetDouble(POSITION_VOLUME);
  }

/// Hedging: vyplneny vstup zo stavu, ktoreho pozicia pocas vypadku skoncila - vystupy z historie do exportu
/// a spoolu, SL/TP so ziskom sa zarata do denneho limitu (ako `Reduce`).
int ReportClosedAway(const Tracked &t)
  {
   if(t.positionTicket == 0 || !HistorySelectByPosition(t.positionTicket)) return 0;
   int n = 0;
   for(int k = 0; k < HistoryDealsTotal(); k++)
     {
      ulong d = HistoryDealGetTicket(k);
      ENUM_DEAL_ENTRY entry = (ENUM_DEAL_ENTRY)HistoryDealGetInteger(d, DEAL_ENTRY);
      if(entry != DEAL_ENTRY_OUT && entry != DEAL_ENTRY_OUT_BY) continue;
      string exitName = ExitNameOf((ENUM_DEAL_REASON)HistoryDealGetInteger(d, DEAL_REASON));
      bool win = IsSlTp(exitName);
      double price = HistoryDealGetDouble(d, DEAL_PRICE), volume = HistoryDealGetDouble(d, DEAL_VOLUME);
      datetime when = (datetime)HistoryDealGetInteger(d, DEAL_TIME);
      ExportFill(when, t.id, false, exitName, price, volume);
      SpoolFill(when, t.id, false, exitName, price, volume, true, DealMs(d));
      if(win) CountWinOf(t, price, when);
      n++;
     }
   return n;
  }

/// Trailing: najlepsia cena z barov, ktore pocas vypadku presli (od posledneho spracovaneho baru zo stavu).
void CatchUpExtreme(Tracked &t, long savedBarMs)
  {
   if(!t.hasTrail || savedBarMs <= 0) return;
   MqlRates bars[];
   int n = CopyRates(_Symbol, PERIOD_CURRENT, FromMs(savedBarMs) + PeriodSeconds(), g_lastChart, bars);
   for(int i = 0; i < n; i++)
      t.extreme = t.dir > 0 ? MathMax(t.extreme, bars[i].high) : MathMin(t.extreme, bars[i].low);
  }

/// Po predhistorii: stav spred restartu zladit s brokerom. Zdroj pravdy je broker; stav dava plan (SL, TP,
/// trailing, planovany vstup pre denny limit), ktory u brokera nie je.
void RestoreState()
  {
   string path = StatePath();
   string text = ReadTextFile(path);
   CJson *root = text == "" ? NULL : JsonParse(text);
   Tracked saved[];
   long savedBarMs = 0;
   if(root != NULL && root.type == JSON_OBJECT)
     {
      if((long)root.Dbl("magic") != (long)InpMagic)
         Print("TradeBot: stav Common\\Files\\", path, " je z ineho magic (", (long)root.Dbl("magic"), ") - neprebera sa");
      else
        {
         savedBarMs = (long)root.Dbl("bar_ms");
         g_winsDay = (long)root.Dbl("wins_day"); g_winsCount = (int)root.Dbl("wins");
         g_winsSeenDay = (long)root.Dbl("wins_seen_day"); g_winsSeen = (int)root.Dbl("wins_seen");
         CJson *arr = root.Find("orders");
         for(int i = 0; arr != NULL && i < arr.Size(); i++)
           {
            int n = ArraySize(saved);
            ArrayResize(saved, n + 1);
            TrackedFrom(arr.At(i), saved[n]);
           }
        }
     }
   else if(text != "") Print("TradeBot: stav Common\\Files\\", path, " sa neda precitat - obchody sa preberu len od brokera");
   if(root != NULL) delete root;

   bool used[];
   ArrayResize(used, ArraySize(saved));
   ArrayInitialize(used, false);
   int adopted = 0, unknown = 0, closedAway = 0, cancelled = 0;

   if(g_hedging)
     {
      // 1. otvorene pozicie tohto EA: podla ticketu pozicie, vyplneny cakajuci vstup podla ticketu orderu
      //    (POSITION_IDENTIFIER = ticket otvaracieho orderu), inak podla komentara (= id vstupu)
      for(int p = 0; p < PositionsTotal(); p++)
        {
         ulong ticket = PositionGetTicket(p);
         if(ticket == 0 || PositionGetString(POSITION_SYMBOL) != _Symbol || PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
         ulong ident = (ulong)PositionGetInteger(POSITION_IDENTIFIER);
         string comment = PositionGetString(POSITION_COMMENT);
         int k = -1;
         for(int i = 0; i < ArraySize(saved) && k < 0; i++)
            if(!used[i] && saved[i].filled && saved[i].positionTicket == ticket) k = i;
         for(int i = 0; i < ArraySize(saved) && k < 0; i++)
            if(!used[i] && !saved[i].filled && ((saved[i].orderTicket > 0 && saved[i].orderTicket == ident) || saved[i].id == comment)) k = i;
         Tracked t;
         if(k >= 0)
           {
            t = saved[k];
            used[k] = true;
            if(!t.filled) { t.extreme = t.entry; t.lastStop = t.stopLoss; }   // vyplnil sa pocas vypadku
            CatchUpExtreme(t, savedBarMs);
           }
         else { PlanFromPosition(t, ticket); unknown++; }
         t.filled = true; t.parked = false; t.orderTicket = 0; t.positionTicket = ticket;
         t.openQty = PositionGetDouble(POSITION_VOLUME);
         double sl = PositionGetDouble(POSITION_SL);
         if(sl > 0) t.lastStop = sl;   // broker je zdroj pravdy (trailing pred restartom, rucny posun)
         AppendOrder(t);
         adopted++;
        }
      // 2. vyplnene vstupy zo stavu, ktorych pozicia medzitym skoncila
      for(int i = 0; i < ArraySize(saved); i++)
         if(!used[i] && saved[i].filled && saved[i].openQty > 0) { used[i] = true; ReportClosedAway(saved[i]); closedAway++; }
      // 3. cakajuce ordery tohto EA: v hedgingu su to len vstupy - zrusit (engine o nich po predhistorii nevie)
      for(int o = OrdersTotal() - 1; o >= 0; o--)
        {
         ulong ticket = OrderGetTicket(o);
         if(ticket == 0 || OrderGetString(ORDER_SYMBOL) != _Symbol || OrderGetInteger(ORDER_MAGIC) != InpMagic) continue;
         if(g_trade.OrderDelete(ticket)) cancelled++;
         else Print("TradeBot: cakajuci vstup ", OrderGetString(ORDER_COMMENT), " (ticket ", ticket, ") sa neda zrusit: ", g_trade.ResultRetcode());
        }
     }
   else
     {
      // netting: pozicia je jedna na symbol - vyplnene vstupy zo stavu sa prevezmu, kym na to netto pozicia staci
      double left = 0;
      int posDir = 0;
      if(PositionSelect(_Symbol))
        {
         left = PositionGetDouble(POSITION_VOLUME);
         posDir = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
        }
      for(int i = 0; i < ArraySize(saved); i++)
        {
         if(!saved[i].filled || saved[i].openQty <= 0) continue;
         used[i] = true;
         if(saved[i].dir != posDir || left <= 1e-9)
           { closedAway++; SpoolNoteState("vstup " + saved[i].id + " pocas vypadku skoncil (netting - vystup len v historii uctu)"); continue; }
         Tracked t;
         t = saved[i];
         t.openQty = MathMin(t.openQty, left);
         left -= t.openQty;
         CatchUpExtreme(t, savedBarMs);
         AppendOrder(t);
         adopted++;
        }
      // cakajuce ordery: vystupy prevzatych vstupov (SL/TP s komentarom = id) ostanu, ostatne (vstupy) sa zrusia
      for(int o = OrdersTotal() - 1; o >= 0; o--)
        {
         ulong ticket = OrderGetTicket(o);
         if(ticket == 0 || OrderGetString(ORDER_SYMBOL) != _Symbol || OrderGetInteger(ORDER_MAGIC) != InpMagic) continue;
         bool isExit = false;
         for(int i = 0; i < ArraySize(g_orders) && !isExit; i++) isExit = g_orders[i].slTicket == ticket || g_orders[i].tpTicket == ticket;
         if(isExit) continue;
         if(g_trade.OrderDelete(ticket)) cancelled++;
        }
      // vystup, ktory u brokera chyba, sa polozi znova (oba, aby boli s rovnakym objemom)
      for(int i = 0; i < ArraySize(g_orders); i++)
        {
         if((g_orders[i].slTicket > 0 && OrderSelect(g_orders[i].slTicket)) && (g_orders[i].tpTicket > 0 && OrderSelect(g_orders[i].tpTicket))) continue;
         CancelExits(i);
         PlaceExits(i);
        }
      if(left > 1e-9 && posDir != 0)
         SpoolNoteState("netto pozicia " + DoubleToString(left, 2) + " lotov na " + _Symbol + " nepatri ziadnemu vstupu zo stavu - EA ju nesleduje");
     }
   // zatvaranie, ktore restart prerusil: engine o pozicii po predhistorii nevie a znova by ju nezavrel
   for(int i = ArraySize(g_orders) - 1; i >= 0; i--)
     {
      if(i >= ArraySize(g_orders) || !g_orders[i].resumeClose) continue;
      g_orders[i].resumeClose = false;
      if(!g_orders[i].filled || g_orders[i].openQty <= 0) continue;
      Report("warn", "TradeBot: vstup " + g_orders[i].id + " sa pred restartom zatvaral - zatvaranie pokracuje");
      ClosePosition(i);
     }
   // zvysok stavu (cakajuce, odlozene, market bez dealu) zanika s restartom
   int dropped = 0;
   for(int i = 0; i < ArraySize(saved); i++) if(!used[i]) dropped++;

   if(adopted + closedAway + cancelled + dropped + unknown == 0) return;
   string msg = StringFormat("po restarte prevzatych %d pozicii (%d bez stavu, len z pozicie), %d skoncilo pocas vypadku, "
                             "%d cakajucich vstupov zrusenych u brokera, %d zo stavu zahodenych", adopted, unknown, closedAway, cancelled, dropped);
   SpoolNoteState(msg);
  }

void SpoolNoteState(string msg)
  {
   Print("TradeBot: ", msg);
   if(g_spool && StaticHost::SpoolNote(g_engine, "info", msg) < 0) Print(EngineError("SpoolNote"));
  }

//+------------------------------------------------------------------+
//| Kresby: DrawCommand -> objekty grafu (TradeBotDraw.mqh)                                            |
//+------------------------------------------------------------------+
datetime TbFromMs(long ms) { return FromMs(ms); }   // X objektu = cas otvorenia baru, ako ho dava engine

void Render(CJson *cmd)
  {
   if(cmd.Str("t") == "bg" && cmd.Str("k") == "session" && !InpShowSessionBg) return;
   TbDraw(cmd);
  }

/// Kresby patriace na posledny bar (Pine `barstate.islast`).
void RenderFinal(const MqlRates &r)
  {
   bool real = r.real_volume > 0;
   string json = StaticHost::FinalDrawings(g_engine, ToMs(r.time), r.open, r.high, r.low, r.close, BarVolume(r, real));
   if(json == "") { Print(EngineError("FinalDrawings")); return; }
   CJson *arr = JsonParse(json);
   for(int i = 0; arr != NULL && i < arr.Size(); i++) Render(arr.At(i));
   delete arr;
  }
