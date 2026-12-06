# Hypotéza `6e-scalp3ma-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `6e-scalp3ma`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Scalping 3MA + RSI + fraktál 1.0 (Money Knowledge) na 6E. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B `.nightsearch/kritika/92_B_hlavicky_nove.md`),
kontrola C, schvaľuje používateľ. Rodina nie je legacy: k 26. 11. 2026 nemala vo webapp žiadny profil (`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`, v `dole` má prázdny zoznam; rozhodnutie používateľa 5. 12. 2026 (1), POKRACOVANIE §2).*

## Dôvod edge
Tri kĺzavé priemery určia smer, RSI a fraktál pullbacku dajú vstup v smere trendu po krátkej korekcii; malý stop
za fraktálom / v ATR a RR cieľ zbierajú pokračovanie trendu.

## Zdroj
Video Money Knowledge (EURUSD, stop 5 pipov), commit `711c335af` (2. 10. 2026). Vonkajší zdroj s výsledkami nie je.

## Domovský trh (krok 3a.6)
**6E (EURUSD) — dôkaz áno (video + git):** `scalp3ma/config.py` r. 13 „Video ukazuje EURUSD a hovorí o pipoch“, `slPoints`
= 0,0005 abs (5 pipov), commit `711c335af` s profilom `eurusd_dukascopy_5m`. Body ostávajú ako v kóde.

## Štúdie a výskumy
- N rodiny (§15): `legacy-scalp3ma`
- Príbuzné hypotézy (§15): `6e-scalp3ma`
Hypotéza nevychádza zo štúdie; 6E videl EUR-PRIESKUM. N rodiny = 92 (`legacy-scalp3ma.jsonl`). Kľúče `scalp3ma`,
`scalp3mamgc` sú v `k0` trezoru B 6E.

## Východisko (krok 3a.1)
`tradebot/strategies/scalp3ma/configs/ZAKLAD_6E.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `scalp3ma/configs/ZAKLAD_6E.json` 7cdd948dc7161ecb98e4810c26d18809fba50245; `scalp3ma/config.py` blob 762ae99c3e3650c9c5cb847d246bbb3096a24565; `scalp3ma/engine.py` blob 7e04706841e1614ff5168f7d558d1e499d5985a4
(posledný commit config/engine 0cce8cc4a). Hlavička pripína HEAD e8673474e; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_6E):
1. `timeframe` {**5m**, 15m};
2. `slMode` {points, **atr**, fractal};
3. `slAtr` 0,5–1,5 atr, krok 0,25 (**1,0**);
4. `rrRatio` 1,0–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5; dolná hranica 1,0 zvolená vopred (stred 2,0 zo ZAKLADu/zdroja, 5 hodnôt po 0,25), nie z výsledku (96_A N6));
5. `fractalSide` {**pullback**, trend, any}.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
6e-scalp3ma --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
6E (Databento `6e_databento`).

## Obdobie L
6E L 2016-01-03 – 2021-09-30 (§1; `--timerange 20160103-20211001`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2021-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2021 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (6 roky/rokov L → 4);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = 92 + všetky pokusy tejto hypotézy), PBO, haircut,
  break-even (≥ 2× náklad §3), test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B 6E 2021-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k0 = 154; prah sa počíta a zapíše raz pri vyhodnotení),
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

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; ZAKLAD 100; SL p90 6,2 pipu, pri `slAtr` 1,5 ~ 9 pipov ≪ 40 pipov, prežije 100 %
- `beAtR` = 0 — posun stopu na vstup po 1 R je trailing, predvoľby „bez trailingu“ (§0)

Kontrolný beh sizingu 92_B (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, fill v2, bez `--hypothesis`, bez `--peek`): `20261205-203854-f9de3f` (6E 1–3/2018). Beh ukázal aj PF na L (96_A N7) — nie je pokus tejto hypotézy, pri pregenerovaní N rodiny sa ráta; ostáva v histórii (nearchivuje sa bez pokynu C / používateľa).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Označenie výsledkov
Výsledky sa zobrazia tak, ako dopadnú, s poznámkou **„najviac 🟡: 8c na 6E chýba (6B nemáme) a kľúč rodiny je v `k0`
trezoru B 6E (rodina trezor videla, §1)“**; ✅ len cez trezor C. Na brány a stav to vplyv nemá.

## Iný režim
- režim 6E: iný (štvrťroky mimo IQR L 0.4715–0.6497 %: 2022Q2, 2022Q3, 2022Q4, 2023Q1, 2024Q1, 2024Q3, 2025Q1, 2025Q2; pokles B 17.4 % / L 14.7 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
