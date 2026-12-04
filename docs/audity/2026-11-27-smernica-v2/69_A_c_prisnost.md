# 69_A — Prokurátor: trezor C zo sviečok NinjaTradera (2A), prísnosť smernice (bod 3), menšie diery (bod 4)

*4. 12. 2026, agent A. Len čítanie a lacné dotazy (porovnanie feather súborov, `vaults.json`, `mirror.sqlite`,
index behov). Nič sa nemenilo ani nespúšťalo. Súbežný krok 10 (C) som nečítal ani nemenil.*

## 0. Blokéry (najprv)

| # | blokér | dôkaz | dôsledok |
|---|---|---|---|
| **X1** | **MES↔ES ani MGC nemajú dnes žiadny prekryv NT s Databentom.** ES Databento končí 2026-10-19 23:59, MES 1m začína 2026-10-23 07:51 (3m od 10-21 01:39). MGC Databento končí 2026-09-16, MGC NT od 2026-10-23. | `data/live/candles/ninjatrader/*`, `data/archive/tester/databento/futures/*_USD-1m.2026.feather` | Podmienku 2A „po kontrole proti Databentu“ dnes spĺňa **len MNQ**. ES a MGC C z NT sa bez nového importu Databenta (= sťahovanie, rozhoduje používateľ) overiť nedajú. |
| **X2** | **Prekryv MNQ je 2026-10-22 16:36 – 2026-11-09 23:59 (≈ 13 seáns, 16 347 minút)**, nie „10–11/2026“. | to isté | Na kalibráciu tolerancií málo, na jednu kontrolu zdroja stačí. |
| **X3** | **Po c_from (2026-11-27) nemáme lokálne žiadnu NT 1m sviečku.** `data/live` MNQ končí 2026-11-19 07:01, MES/MGC 2026-10-30; lokálny `mirror.sqlite` má po 11-27 len MT5 (US100.cash, XAUUSD do 11-27 09:22). | `mirror.sqlite` (`events kind='m1'`, bt ≥ 1795737600000) | Treba overiť na hube, či NT od 19. 11. vôbec zapisuje (P4 Tradeify „posledný signál 19. 11.“). Ak nie, C z NT je dnes prázdne. |
| **X4** | MYM, 6E, BTC nemajú NT ani iný zdroj C (BTC by bol Binance perp = sťahovanie). | `data/live/candles/ninjatrader/` = MES, MGC, MNQ | `c_from` pre všetky trhy je v poriadku zapísať, ale C reálne vzniká len pre MNQ (a ES/MGC po X1). |
| **X5** | Trezor C sa podľa kódu otvára **raz na hypotézu** (`_opened_in`, `_refuse_reopen` v `tester/register.py` ~r. 1340) a obdobie C je `c_from – 9999-12-31` (`periods`). | `tester/register.py:198–202, 1332–1345` | Otvorenie po mesiaci C spáli C natrvalo (⏳ a koniec). Legacy potrebuje C ≥ 2 roky. Pred prvým otvorením C treba pravidlo konca okna (A3). |

## 1. Rozhodnutie 2A — C aj zo sviečok NinjaTradera po kontrole proti Databentu

### 1.1 Čo som zmeral (MNQ, prekryv 2026-10-22 – 2026-11-09)

- **Čas:** NT `date` = otvorenie minúty v UTC, rovnako ako Databento. Zhoda close pri posune 0: 99,1 %, pri ±1 min: 1,2 %. Posun hodín nie je.
- **Chýbajúce minúty:** NT nemá 537 minút, ktoré Databento má — všetky 2026-11-01 23:00 – 11-02 07:57 UTC (NT nebežal, nedeľné otvorenie). Minúty navyše v NT: 0.
- **OHLC:** zhoda na tick O 99,1 %, H 99,9 %, L 99,9 %, C 99,1 %. Odchýlka > 2 ticky v 78 minútach (0,48 %), > 4 ticky v 27 (0,17 %), max 196 tickov (low 2026-11-04 15:53), close 120 tickov (11-05 20:27).
  Typ 1: 1–2 ticky na hranici minúty (tik priradený inej minúte) — neškodné. Typ 2: NT má v minúte **~2× objem a širší rozsah** (10-26 13:13, 10-27 01:42, 11-05 01:18, 11-06 16:45 …) — NT tam započítal obchody, ktoré front-month Databenta nemá (pravdepodobne iný kontrakt/spread leg alebo zdvojenie po reconnecte). Typ 3: **čiastočný bar po štarte** (11-02 07:57, objem 1 vs 593) — `livedata._merge_candles` drží prvý zapísaný bar („čo už v súbore je, vyhráva“), takže čiastočný bar prebije úplný.
- **Objem:** medián pomeru 1,00; |rozdiel| > 10 % v 22 minútach (0,13 %).
- Denný medián rozdielu close: 0 tickov všetkých 15 dní (žiadny posun kontraktu ani back-adjust).

### 1.2 Zmena smernice (nový zápis, nie prepis podpísaného textu)

`docs/SMERNICA_TESTOVANIA.md` §1, odrážka r. 126–127 nahradiť a pridať datovaný zápis do §9:

> **C dopĺňať z rovnakého zdroja ako L:** Databento mesačne cez `bento_import`, BTC len z Binance perp.
> **Zmena 4. 12. 2026 (2A, súhlas používateľa 4. 12. 2026, `69_A`…`71_C`):** C futures sa smie dopĺňať aj 1m sviečkami
> NinjaTradera (`data/live/candles/ninjatrader/<sym>/1m-*.feather`), **len pre symbol, ktorý prešiel kontrolou proti
> Databentu** (§1 „Kontrola zdroja C“) a len pre ten istý kontrakt (MNQ za MNQ; MES za ES až po vlastnej kontrole MES↔ES).
> Databento má prednosť všade, kde je. Sviečky MT5 (CFD) sa na trezor nepoužívajú. `c_from` = 2026-11-27 pre všetky trhy.

Nová podsekcia **„Kontrola zdroja C“** (tolerancie nižšie) a do §9 bod 11 s dátumom. Hlavička smernice („Verzia z 27. 11.“) dostane riadok „Zmeny: 4. 12. 2026 — 2A“.

### 1.3 Tolerancie kontroly NT vs Databento (návrh, kalibrované na X2)

Kontrola beží **po seansách** (Globex 22:00/23:00 – 21:00 UTC podľa DST, CME kalendár) na celom prekryve; seansa prejde, ak:

| veličina | pravidlo | nameraná hodnota MNQ |
|---|---|---|
| čas | podiel close zhodných na tick pri posune 0 ≥ 97 % **a** > 10× vyšší než pri ±1 min | 99,1 % vs 1,2 % |
| posun ceny / kontrakt | medián podpísaného Δclose seansy = 0 tickov (|·| ≤ 0,5 ticku) | 0 vo všetkých 15 dňoch |
| O a C | zhoda na tick ≥ 98 % minút | 99,1 % |
| H a L | zhoda na tick ≥ 99 % minút | 99,9 % |
| hrubé chyby | minúty s max |ΔOHLC| > 4 ticky ≤ 0,3 %; žiadna > 0,5 % ceny (≈ 100+ tickov MNQ) **bez** zhody objemu | 0,17 %; 2 minúty > 100 tickov → **tieto seansy neprejdú** |
| H/L seansy | |Δ high/low seansy| ≤ 2 ticky | dopočítať |
| chýbajúce minúty | NT ≥ 99 % minút Databenta v jadre 13:30–20:00 UTC a ≥ 95 % v celej seanse (prah §1 kvality dát) | 11-02 pod prahom |
| objem | medián pomeru 0,95–1,05 a ≥ 99 % minút s |Δ| ≤ 10 % | 1,00; 99,87 % |

**Symbol prejde**, keď ≥ 90 % seáns prekryvu prejde a prekryv má ≥ 10 seáns. MNQ podľa môjho odhadu prejde (zlyhajú ~2–3 seansy: 11-02 pre chýbajúce minúty, 11-04 a 11-05 pre hrubé chyby).
**MES↔ES** (iná kniha príkazov, objem ~1/10): vlastné tolerancie, objem sa neporovnáva a **stratégie s absolútnym objemom na ES z MES nejdú** (relatívny rvol áno). Dnes 0 prekryvu → MES nesmie ísť do C ES (X1).

**Čistenie NT sviečok pre C (aj mimo prekryvu):** vyhodiť prvú a poslednú minútu každého súvislého úseku (čiastočný bar),
minúty so skokom a návratom (§1 zlé tiky, ≤ 0,5 %), a pri zápise dvoch inštancií na ten istý bar brať bar s **väčším objemom**, nie prvý.

### 1.4 Čo sa stane pri nezhode

- **Seansa neprejde (prekryv):** zaznamená sa v správe kontroly; nie je to dôvod zamietnuť symbol, kým platí 90 %.
- **Symbol neprejde:** NT sa pre ten trh na C nepoužije, C trhu = len Databento (dnes prázdne). Opakovaná kontrola až na novom prekryve (nie úpravou tolerancií po pohľade — tolerancie sa commitnú pred prvou kontrolou).
- **Mimo prekryvu (vlastné C po c_from):** deň s pokrytím pod prahom (jadro < 99 % alebo seansa < 95 %) alebo s hrubou chybou = **diera**: v ten deň žiadny vstup a pri stratégiách s `prior_session` ani nasledujúcu seansu (rovnaký mechanizmus ako `skipRoll`, `tradebot/core/rolls.py`). Počet dier sa zapíše; **> 10 % seáns C v dierach → C najviac ⏳**.
- **Neskorší Databento za tie isté mesiace** (ak ho používateľ niekedy stiahne): C sa prepočíta z Databenta; ak sa PF líši o > 0,05 alebo stav, výsledok sa nahradí a zapíše udalosť `c_source_mismatch`.

### 1.5 Kód (B)

1. **`tester/c_source.py` (nový)** — `validate(symbol, nt_symbol, *, start, end) -> dict` (porovnanie po seansách podľa 1.3), `clean_nt(df) -> (df, holes)` (1.3 čistenie), `c_minutes(market, start, end) -> (df, meta)` = Databento, kde je, inak NT po čistení; meta = podiel NT, diery, hash súborov. Cesty len cez `tradebot/core/paths.py` (`LIVE_DIR`, archív). Zlučovať **cez `tester.livesim.combined_minutes`** (už existuje, `PLATFORM_SOURCE = {"ninjatrader": "databento"}`), nie novou funkciou.
2. **`tester/livedata.py::_merge_candles`** — pri duplicite brať väčší objem (dnes vyhráva starší zápis). Zmena správania pre webapp „Živé behy“ — test.
3. **`tester/register.py`** — `vaults.json` trh: `c_from` (2026-11-27), `c_sources: {"MNQ": {"ninjatrader": {"validated": "2026-12-..", "overlap": [...], "report": "tester/register/c_source/MNQ-2026-12-04.json", "sha": "...", "tolerances": "v1"}}}`. `open_vault(…, "C")` odmietne trh bez `c_sources` aj bez Databenta v okne. `periods()["C"]` dostane **koniec** (A3).
4. **Behy na C** (`cli run --hypothesis … --vault C`, `check_run_request`, hub `/api/jobs`) — dáta cez `c_minutes`; `run.json` nesie `data_source` (`databento`/`ninjatrader`/`mix`), `nt_share`, zoznam dier; `vault_result` v `<hypotéza>.jsonl` ich prevezme. `tester/vault.py::evaluate` dostane `holes_share` (> 10 % → ⏳).
5. **Rolovanie v C z NT:** NT sviečky nenesú kontrakt (stĺpce len OHLCV, symbol „MNQ“) → do udalosti `m1` / `instances` pridať `contract` (`Instrument.FullName`, `tradebot/adapters/ninjatrader/TradeBotLiveInstance.cs`) a z neho odvodiť deň rollu do `rolls.json` C; kým nie je, roll z CME kalendára (A6).
6. **C# netreba** (dáta, nie logika). MT5 nemeniť.

### 1.6 Testy

- `tester/tests/test_c_source.py`: (a) syntetický prekryv identický → prejde; posun 1 min → čas zlyhá; posun +1 tick všetkých cien → „kontrakt“ zlyhá; 2 % chýbajúcich minút jadra → seansa zlyhá; (b) čiastočný prvý bar sa vyhodí; (c) diera dňa → žiadny vstup v ten deň a nasledujúcu seansu pri `prior_session`; (d) MT5 symbol na C sa odmietne; (e) `open_vault C` bez `c_sources` sa odmietne; (f) **zlatý test na skutočnom prekryve MNQ** (malý výrez feather, ~2 dni, s jednou hrubou chybou a 11-02) — počty seáns, ktoré prejdú, napevno.
- `test_livedata`: duplicita baru → väčší objem.
- `test_register`: `c_from` + koniec okna; `vault_result` s `data_source`.

### 1.7 Námietky k 2A

- **A1 (X1, X3):** 2A dnes pomôže len MNQ, a ani to nie je isté, kým sa neoverí, že NT po 19. 11. zapisuje. **B:** ako prvý krok lacný dotaz na hub (`tester.livedata.load_candles("ninjatrader", "MNQ", start_ms=c_from)`), výsledok do správy; pre ES navrhnúť používateľovi, aby NT zapisoval **priamo ES 1m** (dáta bez obchodovania, nie sťahovanie) — MES↔ES je iná kniha.
- **A2 (bias zdroja):** NT sviečky sú z jedného PC a feedu; vypadnutie počítača vyrobí diery práve v rušných dňoch (reštarty, aktualizácie). Diery nie sú náhodné. **B:** diera = deň bez vstupov (1.4), podiel dier do výsledku; C s > 10 % dier ⏳.
- **A3 (C bez konca, otvorenie raz):** prvé otvorenie C spáli okno. **B:** hlavička hypotézy musí pred commitom uviesť **dátum vyhodnotenia C** (napr. `c_from + 2 roky` pre legacy) a `open_vault C` pred týmto dátumom sa odmietne; obdobie C pri behu = `c_from … dátum vyhodnotenia`. Priebežné pozeranie bez otvorenia = `--peek` (spálenie, +1 do k).
- **A4 (c_from spätne):** 2026-11-27 je o ≥ 7 dní skôr než commit. Index behov nemá žiadny beh s koncom ≥ 20261127 (overené), ale `gl_state`/`hyper_state` z Mac mini v repe nie sú a IBS EZ 11 bol „ladený na živom novembri“. **B:** pred commitom `c_from` overiť aj stavy automatu a živé ladenia; ak niečo videlo ≥ 11-27, posunúť `c_from` na deň commitu (rodine `ibsentry` najmenej).
- **A5 (zmena podpísanej smernice):** nesmie prepísať text 27. 11.; nový zápis s dátumom 4. 12. a odkazom na súhlas. Tolerancie (1.3) sa commitnú **pred** prvou kontrolou, inak sa dajú doladiť na výsledok.
- **A6 (roll v C):** ďalší roll MNQ/MES ~ 2026-12-11 padne do C. NT rolluje podľa vlastného kalendára, Databento podľa objemu; bez stĺpca kontraktu nevieme, kedy NT prepol. **B:** do vyriešenia (1.5 bod 5) okno `skipRoll` na C rozšíriť na ± 1 obchodný deň okolo CME dňa rollu; rozdiel close NT pred a po prepnutí (~0,9 %) navyše deteguje „návrat na predošlý kontrakt“ (`tester.rolls_check`).
- **A7 (zhoda nie je nezávislosť):** kontrola potvrdí zapisovač, nie budúce mesiace. **B:** pre každý mesiac C po c_from lacná krížová kontrola proti MT5 CFD (US100.cash pre MNQ): korelácia denných výnosov ≥ 0,98 a |Δ denného výnosu| ≤ 0,3 % — len ako poplach, CFD sa na C nepoužije.

## 2. Bod 3 — je smernica príliš prísna?

### 2.1 (a) Potrebný PF podľa počtu obchodov (overené proti `tester.register.t_req` a k z `vaults.json`)

Model: R z dvoch výsledkov (+RR / −1), t = priemer/σ·√n (`tester.vault.t_stats`, t z obchodov). Prvé číslo RR 0,5 / RR 1 / RR 2.
k z `vaults.json` (k0 B): MNQ 164, MGC 159, BTC 157, MYM 156, 6E 154, ES 11. Pre C je k0 = 0 a rastie s otváraním (odhad k ≈ 5 pri krátkom zozname).

| trezor (t_req) | 150 | 200 | 300 | 500 | 1 000 | 1 500 |
|---|---|---|---|---|---|---|
| MNQ/MYM/BTC/6E/MGC, k≈160 (3,61) | 1,85/1,79/1,85 | 1,71/1,66/1,71 | 1,55/**1,51**/1,55 | 1,41/1,38/1,41 | 1,27/1,26/1,27 | 1,22/**1,20**/1,22 |
| to isté, ekon. dôvod (3,31) | 1,76/1,71/1,76 | 1,64/1,59/1,64 | 1,50/1,46/1,50 | 1,37/1,34/1,37 | 1,25/1,23/1,25 | 1,20/1,19/1,20 |
| ES 2010–14, k=11 (2,84) | 1,63/1,58/1,63 | 1,53/1,49/1,53 | 1,41/1,39/1,41 | 1,31/1,29/1,31 | 1,21/1,20/1,21 | 1,17/1,16/1,17 |
| C, k≈5 (2,58) | 1,56/1,52/1,56 | 1,47/1,44/1,47 | 1,37/1,34/1,37 | 1,28/1,26/1,28 | 1,19/1,18/1,19 | 1,15/1,14/1,15 |

Čísla z MacBooku (Nasdaq 300 → 1,51, 1 500 → 1,20) **sedia** (RR 1, k 164). Smernica r. ~385 má tú istú tabuľku v skratke — v poriadku.

**Sila (pravdepodobnosť, že stratégia so skutočným PF prejde t ≥ t_req), RR 1:**

| skutočný PF | k≈160: n 200 / 300 / 500 / 1000 | ES k=11 | C k≈5 |
|---|---|---|---|
| 1,15 | 0,00 / 0,01 / 0,02 / 0,08 | 0,03 / 0,05 / 0,10 / 0,26 | 0,06 / 0,09 / 0,15 / 0,36 |
| 1,25 | 0,02 / 0,05 / 0,13 / 0,47 | 0,10 / 0,18 / 0,37 / 0,76 | 0,16 / 0,26 / 0,47 / 0,83 |
| 1,35 | 0,07 / 0,16 / 0,40 / 0,88 | 0,24 / 0,41 / 0,70 / 0,97 | 0,33 / 0,51 / 0,78 / 0,99 |
| 1,50 | 0,23 / 0,47 / 0,83 / 1,00 | 0,52 / 0,76 / 0,96 / 1,00 | 0,62 / 0,83 / 0,98 / 1,00 |

**Záver A:** prísnosť nie je v prahu t, ale v **k ≈ 160** a v ~290 obchodoch trezoru. Pri reálnom skutočnom PF 1,2–1,3 a 300 obchodoch prejde na MNQ 5–16 % dobrých stratégií — trezor MNQ/MYM/BTC/6E/MGC je prakticky **len filter extrémov**. Uvoľniť t je zlé (falošné ✅); dá sa legitímne znížiť k alebo zvýšiť n:

- **A8 (k0 nadsadené):** k0 B obsahuje **všetky kľúče registra** aj kópie iných trhov (`fibomgc`, `tksbtc`, `spravyeur` … v k MNQ), hoci na MNQ nikdy nebežali. Smernica to vedome zvolila („prísne“, §9 bod 7), ale je to horný odhad, nie počet hypotéz. Pri ~60 rodinách t_req 3,34 namiesto 3,61 → pri 300 obch PF 1,47 namiesto 1,51. **Malý zisk, nemeniť** bez rozhodnutia používateľa; ak, tak len k = rodiny, ktoré na trhu bežali (`family_root`, krok 10), nikdy menej.
- **A9 (C pre legacy):** ak C otvorí ~60 rodín s kópiami, k C vyskočí na 100+ a C bude rovnako nepriechodné ako B. **Návrh pre používateľa:** pred c_from-commitom **predregistrovať krátky zoznam (≤ 10 kľúčov)**, ktoré jediné smú otvoriť C v prvých 2 rokoch → k C ≤ 10, t_req ≤ 2,81 (PF ≈ 1,38 pri 300). To je najväčšia legitímna páka.
- **A10 (model PF):** tabuľka platí pre binárne R; časové výstupy, čiastočné výbery a t = min(t obchodov, t mesačné) dávajú v praxi **vyšší** potrebný PF. Tabuľku vo webapp počítať z rozdelenia R konkrétnej stratégie (L), nie z modelu.

### 2.2 (b) Umelá stratégia so známou výhodou — celá cesta L → trezor

Cieľ: dokázať, že reťaz (register, hlavička, hľadanie na L, WF, DSR/PBO, otvorenie trezoru, `vault.evaluate`, `overfit status`) **nezahodí** skutočný edge.

- **Dáta:** syntetický nástroj `synth_edge` (nie v `INSTRUMENTS` produkcie — len v teste, dočasný archív cez prepínač ciest v `tradebot/core/paths.py`, env), 1m náhodná prechádzka s GARCH volatilitou, US seansou a medzerami víkendov, 2015–2026, rozdelenie §1 ako ES (L 10,7 r, B 4,6 r).
- **Zasadený edge:** po baroch 3m s IBS < 0,15 v jadre seansy drift ďalších 30 min +0,15 ATR — nastavené tak, aby demo stratégia (`demo_breakout` alebo nový testovací engine v `tester/tests/fixtures/`) s RR 1 mala **skutočný PF po fill v2 ≈ 1,35 a ~120 obch/rok** (≈ 550 v B → sila ~0,8 pri k=11).
- **Cesta:** `register new` (tmp root), hlavička, hľadanie 30 konfigurácií na L (`native_hyperopt` mriežka), plató, WF, otvorenie B, `tester.vault`, `overfit status`. Očakávanie: ✅ alebo 🟡 (MC, 8c chýba → 🟡 je OK); ❌ = chyba reťaze. 10 semien; prejsť musí ≥ 6/10 (zodpovedá sile ~0,8 s rezervou).
- **Kontrola kalibrácie:** ten istý engine na dátach **bez** edge (rovnaké semená) → nesmie prejsť nikdy (0/10).

### 2.3 (c) Náhodné stratégie — miera falošných ✅

Dve úrovne (lacná a drahá):

1. **Úroveň `evaluate` (sekundy, CI):** 20 000 náhodných „trezorov“ obchodov s nulovým edge **po nákladoch ≈ 0** a s nepríjemnými vlastnosťami: (i) i.i.d. RR 1, (ii) zhluky (AR(1) ρ 0,3 v R, 3 obchody v dni), (iii) vysoký WR a šikmosť (RR 0,3, WR 77 %, občasný gap −3R), (iv) tučné chvosty (t-rozdelenie ν=3). Pre k = 1, 11, 160: podiel ✅/🟡 musí byť ≤ 0,025/k × 1,5 (binomická rezerva; pri k=1 ≤ 3,75 %). Pri (ii) overí, že t = min(t, t mesačné)/HAC naozaj drží α; pri (iii) prirážku +0,3.
2. **Úroveň celej cesty (drahá, raz):** 50 náhodných stratégií (vstup podľa semena, RR 0,5–2, SL v ATR) na syntetike bez edge cez hľadanie 300 konfigurácií na L a otvorenie B → ✅ 0/50, 🟡 ≤ 2/50. Tu sa ukáže, či rozpočet 300, DSR, PBO a haircut nepustia víťaza výberu.

**Testy:** `tester/tests/test_vault_power.py` (2.1 tabuľka napevno ± 0,01 voči `t_req`, 2.3/1 so semenom, ~10 s), `tester/tests/test_pipeline_synth.py` označený `@pytest.mark.slow` (2.2 a 2.3/2, mimo bežného pytest a lintu CI).

**A11:** test (b)/(c) na celej ceste zapisuje do registra, trezorov a `.git` denníka zámkov (commit `2c1835ae0`) — musí bežať v **úplne izolovanom tmp root** (aj `vaults.json`, denník, `runs/`, index), inak spáli skutočné trezory. **B:** každý zápis registra cez `root=` parameter (už existuje); test na začiatku overí, že `REPO/tester/register/` sa nezmenil (hash pred/po).

## 3. Bod 4 — menšie diery (POKRACOVANIE §7–8)

| # | diera | stav (overené) | návrh pre B / používateľa |
|---|---|---|---|
| **A12** | **Skoky rolovania** | `rolls.json`: dátumy **sú** všade; `jump` chýba MYM 31/31, MGC 84/84, 6E 67/67, MNQ 2/31 (vrátane 2026-09-15), ES 1/67. `skipRoll` teda funguje (stačí dátum), chýba len back-adjust indikátorov cez dni (§1 bod 2). | Bez sťahovania: ponechať `skipRoll` predvolene zapnutý (už je). Odhad skoku zo série (gap v minúte rollu) **nepoužívať** — mieša pohyb trhu a skok. Stratégie s indikátormi cez dni na MYM/MGC/6E zapísať v hlavičke „bez back-adjustu“; ak ich výsledok stojí na dňoch rollu (podiel zisku v ±2 dňoch rollu > 15 %), najviac ⏳. Pre C: skok z NT pri ďalšom rolle (NT vie čítať oba kontrakty naživo, nie je to sťahovanie — rozhoduje používateľ). Test: `test_rolls` — jump None nesmie ticho dať 1,0. |
| **A13** | **Spread CFD** | tabuľka fill v2 US100.cash „M medián 1,4, n=20“; `mirror.sqlite` m1 nesie `sp/spa/spx` (MT5) a fills `bid/ask/spr` (US100 184, US500 16, XAU 16 fillov). BTCUSD CFD vylúčené. | Skript `tester.cfd_spread` (lacný, z mirroru): medián a p90 `spa` po pásmach (seansa, mimo, NY open, ±5 min správ) a ≥ 20 seáns na symbol; porovnanie s `fill_v2.json`; odchýlka > 0,5 S → prepočet krokov 3–11 (pravidlo §3 už je). Zmenu tabuľky schvaľuje používateľ. Kým US500 a XAU nemajú ≥ 20 seáns, CFD najviac 🟡 (platí). |
| **A14** | **Sklz z malých vzoriek** | NT fills: MNQ 87, MES 9, MGC 6; „NT M medián 1, p75 5“. Medián z 6–9 fillov je šum; p75 5 tickov pri MNQ je 2,5× tabuľky. | Sklz brať **p75 (nie medián) po type príkazu** (stop/market/čas) a minimálne n = 30 na typ a nástroj; pod 30 platí odhad O. Ak p75 nameraného > 1,5× tabuľky pri n ≥ 30 → prepočet. Zápis do `fill_v2.json` s `n` a dátumom (komentár), test, že `n < 30` hodnotu neprepíše. Krok 9 (2× náklad, PF ≥ 1,05) zostáva ako poistka; pri MNQ zvážiť 3× náklad, kým n < 30. |
| **A15** | **Krok 11 len pre propky** | krok 11 je napísaný pre pravidlá účtu prop firmy; vlastný (neprop) účet nemá zmluvné limity → „neznáme pravidlo = stratégia na účet nejde“ by ho vylúčil. | Doplniť do smernice (nový zápis): vlastný účet = pravidlá účtu definuje používateľ v registri (denný −4 % už platí, celkový limit voliteľný, DD typ „statický od vkladu“); MC kroku 11 beží s nimi. Kód: `register` udalosť `account_rules` s `kind: prop|own`. |
| **A16** | **Čo keď nič neprejde** | smernica nehovorí; tlak bude uvoľniť prahy po pohľade na trezor. | Zapísať vopred (nový zápis): (1) prahy, k a dĺžky sa po otvorení trezoru **nemenia**; zmena len dátumovaným zápisom, ktorý platí pre trezory otvorené **po** ňom; (2) cesty bez uvoľnenia: viac dát (NQ/YM/GC 2010+, SI, 6B — rozhoduje používateľ; dá ES-schému a čistý trezor), krátky zoznam pre C (A9), demo 🟡 s malou veľkosťou; (3) „nič neprejde“ je platný výsledok a zapíše sa do registra (`verdict`). |
| **A17** | **Nezávislosť A/B/C** | A, B, C sú ten istý model, C číta texty A a B a súhlasí s ich rámcom; chyby rámca (napr. spoločný predpoklad) neodhalí nikto. | (1) C dostáva **diff + smernicu + testy**, nie texty A/B; námietky A porovná až po vlastnom nálezne; (2) každá kontrola C musí obsahovať aspoň jeden **vlastný spustiteľný dôkaz** (test alebo dotaz), nie len čítanie; (3) zmeny smernice, k a trezorov podpisuje používateľ (už platí); (4) raz za mesiac náhodný audit: C dostane zasadenú chybu (mutácia v `vault.py`/`register.py`) a musí ju nájsť — mutačný test `pytest` (napr. vypnutý HAC, k = 1) je lacnejší a nezávislý od modelu: `test_vault_mutations.py`. |

## 4. Odhad práce a CPU

| časť | práca (B) | CPU |
|---|---|---|
| 2A: `c_source.py`, merge väčší objem, `vaults.json` c_from/c_sources/koniec C, run.json/vault_result, testy | 1–1,5 dňa | kontrola MNQ ~5 s; testy ~20 s |
| 2A: kontrakt v udalosti NT (C#) + roll z neho | 0,5 dňa + preklad C# a parita | zanedbateľné |
| smernica: zápis 2A, A3, A9, A15, A16 | 2 h | — |
| 3a/3c-1: `test_vault_power.py` | 2–3 h | ~10 s |
| 3b/3c-2: syntetika, testovací engine, izolovaný register, slow test | 1,5–2 dni | (b) 10 semien × (hľadanie 30 konf. na L 10,7 r + B) ≈ 10 × ~25 min = **~4 h na 1 jadre**; (c) 50 × 300 konf. ≈ **~60–80 h jadra** → hub (bez MacBookov), `--plan-total`; alebo zmenšiť na 100 konf. a L 3 r (~10 h) |
| A13 spread, A14 sklz | 0,5 dňa | sekundy (mirror) |

## 5. Zhrnutie (≤ 15 riadkov)

1. **2A dnes funguje len pre MNQ:** MES↔ES aj MGC nemajú s Databentom žiadny prekryv (X1); prekryv MNQ je len 10-22 – 11-09.
2. **Po c_from 2026-11-27 nemáme lokálne žiadnu NT 1m sviečku** (MNQ končí 11-19) — overiť na hube, inak je C prázdne (X3).
3. Zmeraný prekryv MNQ: čas sedí (posun 0), OHLC na tick 99,1–99,9 %, 0,17 % minút > 4 ticky (max 196), 537 chýbajúcich minút (NT nebežal), čiastočný bar po štarte prebije úplný (`_merge_candles`).
4. Tolerancie: posun 0, medián Δclose 0, O/C ≥ 98 %, H/L ≥ 99 %, > 4 ticky ≤ 0,3 %, pokrytie jadra ≥ 99 % / seansy ≥ 95 %, objem 0,95–1,05; symbol prejde pri ≥ 90 % z ≥ 10 seáns.
5. Pri nezhode: deň = diera (bez vstupov ako skipRoll), > 10 % dier → ⏳; v registri `c_sources` + `data_source`, `nt_share` vo `vault_result`.
6. Smernica: nový datovaný zápis 4. 12. (nie prepis), tolerancie commitnúť pred prvou kontrolou (A5).
7. **A3:** C sa otvára raz a nemá koniec — bez dátumu vyhodnotenia v hlavičke sa C spáli po mesiaci.
8. **A4:** c_from je spätne o 7+ dní; index behov čistý, ale stavy automatu a „IBS EZ 11 ladená na novembri“ treba overiť.
9. PF tabuľka z MacBooku sedí (k 164, 300 → 1,51; 1 500 → 1,20); sila pri skutočnom PF 1,25 a 300 obch je na MNQ len 5 %.
10. Prísnosť je v k ≈ 160 a n ≈ 290, nie v prahu; legitímna páka = krátky predregistrovaný zoznam pre C (k ≤ 10, A9).
11. Testy: `test_vault_power` (lacný, falošné ✅ pri zhlukoch/šikmosti), syntetika so zasadeným edge (≥ 6/10) a bez (0/10), 50 náhodných na celej ceste (~60–80 h jadra → hub) v izolovanom registri (A11).
12. Roll: dátumy sú, chýbajú len skoky (MYM/MGC/6E všetky); skipRoll stačí, odhad skoku zo série nie.
13. Sklz: p75 a n ≥ 30 na typ príkazu (MES 9, MGC 6 fillov je šum); spread CFD zmerať z `mirror.sqlite`.
14. Krok 11 doplniť pre vlastné účty; „nič neprejde“ = platný výsledok, prahy sa po otvorení nemenia.
15. A/B/C: C bez textov A/B, vlastný spustiteľný dôkaz, mutačné testy ako nezávislá kontrola.
