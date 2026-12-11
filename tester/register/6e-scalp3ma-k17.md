# Hypotéza `6e-scalp3ma-k17`

*Štvrté kolo podľa §17/§18 (rozhodnutie používateľa 10. 12. 2026: každá stratégia odznova, bez rodín). Riziko testu 1000 $ na obchod (§17). Mriežka, väzby, RR a pevné parametre prevzaté z `6e-scalp3ma-p16`; `riskDollar` 500 a `fixedQty` z predošlého kola vynechané (§17).*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Scalping 3MA + RSI + fraktál 1.0 (kľúč `scalp3ma`) na 6E. Krok 3a (nová hypotéza s ladením). Návrh 10. 12. 2026 (agent B `.nightsearch/genk17.py`,
`.nightsearch/kritika/113_B_k17.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Tri kĺzavé priemery určia smer, RSI a fraktál pullbacku dajú vstup v smere trendu po krátkej korekcii; malý stop
za fraktálom / v ATR a RR cieľ zbierajú pokračovanie trendu.

## Zdroj
Video Money Knowledge (EURUSD, stop 5 pipov), commit `711c335af` (2. 10. 2026). Vonkajší zdroj s výsledkami nie je.

## Domovský trh (krok 3a.6)
**6E (EURUSD) — dôkaz áno (video + git):** `scalp3ma/config.py` r. 13 „Video ukazuje EURUSD a hovorí o pipoch“, `slPoints`
= 0,0005 abs (5 pipov), commit `711c335af` s profilom `eurusd_dukascopy_5m`. Body ostávajú ako v kóde.

## Štúdie a výskumy
Bez rodín (rozhodnutie používateľa 10. 12. 2026: „pretestuj všetky stratégie bez toho, aby si ich dával do rodín, proste každú jednu odznova“): **N = len pokusy tejto hypotézy** (`6e-scalp3ma-k17.jsonl`); predošlé hlavičky kľúča ani legacy behy sa do N nerátajú (DSR je aj tak len informácia, §13.3).
Štúdie, ktoré videli trezor B trhu 6E (§1; uvedené v hlavičkách kľúča/predlohy na 6E): EUR-PRIESKUM.

## Východisko (krok 3a.1)
`tradebot/strategies/scalp3ma/configs/ZAKLAD_6E.json` (predvolené hodnoty kódu kľúča `scalp3ma`), git blob `scalp3ma/configs/ZAKLAD_6E.json` 7cdd948dc7161ecb98e4810c26d18809fba50245; `scalp3ma/config.py` blob 762ae99c3e3650c9c5cb847d246bbb3096a24565; `scalp3ma/engine.py` blob 7e04706841e1614ff5168f7d558d1e499d5985a4.
Hlavička pripína HEAD 85bfff3c1; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_6E):
1. `timeframe` {**5m**, 15m};
2. `slMode` {points, **atr**, fractal};
3. `slAtr` 0,5–1,5 atr, krok 0,25 (**1,0**);
4. `rrRatio` 1,0–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5; dolná hranica 1,0 zvolená vopred (stred 2,0 zo ZAKLADu/zdroja, 5 hodnôt po 0,25), nie z výsledku (96_A N6));
5. `fractalSide` {**pullback**, trend, any}.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis 6e-scalp3ma-k17 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
6E (Databento `6e_databento`).

## Obdobie L
6E L 2016-01-03 – 2021-09-30 (§1; `--timerange 20160103-20211001`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2021-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status 6e-scalp3ma-k17` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
§14, §16, §17 a §18, žiadna sa nezmierňuje:
- riziko (§17): každý test s fill v2 má riziko **1000 $ na obchod** (`riskDollar` / `maxLossDollar` = 1000, pevný počet
  kontraktov vypnutý — nastaví sa samo); obchod, pri ktorom by aj 1 kontrakt na stope stratil > 1000 $, sa nespraví
  (§18.1, „0 obchodov“ nie je chyba kódu); stratégia sa kvôli tomu nemení (§18.2);
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3 (len meranie, §14): východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12; 2021 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (6 rokov L → 4);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = len pokusy tejto
  hypotézy — bez rodín, rozhodnutie používateľa 10. 12. 2026), PBO, haircut, break-even (≥ 2× náklad §3), test proti
  náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B 6E 2021-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): 6E nemá príbuzný trh v archíve (6B chýba) → automat 8c preskočí, najviac 🟡;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
Dĺžky priemerov, RSI, `requireMaOrder`, `rsiExit` = true (signálový výstup zo zdroja), `maxTradesPerDay` = 1, `slPoints` =
0,0005 abs (len pri `slMode` = points), `slBufferAtr` = 0,1 atr, `tradeEndH` = 16, `legacyPineSizing` = false, `leverage` = 1.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).
Riziko (§17): pri teste 1000 $ na obchod; `fixedQty` / `legacyPineSizing` sa pri teste vypnú samy — zmienky o 500 $ alebo 1 kontrakte vyššie sú z predošlého kola a pri teste neplatia.
Pre toto kolo (k17) platí časť „## Odchýlky od ZAKLADu“ nižšie (automat z nej robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `beAtR` = 0 — posun stopu na vstup po 1 R je trailing, predvoľby „bez trailingu“ (§0)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Kľúč mal behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú, s poznámkou **„najviac 🟡: 8c na 6E chýba (6B nemáme); kľúč je v `k0` trezoru B 6E (trezor ho videl, §1); štúdia EUR-PRIESKUM videla trezor B 6E“**; ✅ len cez trezor C. Na brány a stav to vplyv nemá.

## Iný režim
- režim 6E: iný (štvrťroky mimo IQR L 0.4715–0.6497 %: 2022Q2, 2022Q3, 2022Q4, 2023Q1, 2024Q1, 2024Q3, 2025Q1, 2025Q2; pokles B 17.4 % / L 14.7 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — meranie z `tester.register regime 6E`.
