# Hypotéza `es-vwapop-r2-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `es-vwapop-r2`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Drift VWAP Pullback (IQCapital Pine) na ES — opakovanie s opraveným `riskDollar`. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B `.nightsearch/kritika/92_B_hlavicky_nove.md`),
kontrola C, schvaľuje používateľ. Náhrada hypotézy `es-vwapop` (hlavička commit `8b97a0c1f` sa nemení). Pôvodný test bol neplatný: `tradebot/core/entry_sizing.py`
`_size` zahodí obchod, keď riziko SL na 1 kontrakt > `riskDollar`; na ES (50 $/bod) pri `riskDollar` = 100 prežijú len SL ≤ 2 body. Rodina nie je legacy: k 26. 11. 2026 nemala vo webapp žiadny profil (`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`, v `dole` má prázdny zoznam; rozhodnutie používateľa 5. 12. 2026 (1), POKRACOVANIE §2).*

## Dôvod edge
Keď VWAP ukotvený na 9:30 driftuje jedným smerom a cena drží jeho stranu, deň má smer; dotyk VWAP (pullback)
so zavretím späť je lacný vstup do pokračovania so stopom v ATR.

## Zdroj
Pine v6 „Drift VWAP Pullback“ (IQCapital), port commit `caff4c878` (30. 9. 2026), Pine
`tradebot/strategies/vwapop/docs/sources/vwap_op.pine`. Pôvodná hypotéza: `tester/register/es-vwapop.md`.

## Domovský trh (krok 3a.6)
**NQ — dôkaz áno (Pine)** (prevzaté z `es-vwapop`): `vwap_op.pine` r. 8 „5m graf NQ, VWAP z 15m ukotvený na 9:30 ET“.
Prahy v ATR → na ES sa nič neprepočítava.

## Štúdie a výskumy
- N rodiny (§15): `legacy-vwapop`
- Príbuzné hypotézy (§15): `es-vwapop-r2`, `es-vwapop`
Hypotéza nevychádza zo štúdie. N rodiny = 13 (`legacy-vwapop.jsonl`) + **pokusy pôvodnej hypotézy `es-vwapop`**
(`tester/register/es-vwapop.jsonl`, 151 riadkov k 5. 12. 2026) — rátajú sa do N tejto hypotézy. Kľúč `vwapop` nie je v `k0`
trezoru B ES; `es-vwapop` trezor neotvorila.

## Východisko (krok 3a.1)
`tradebot/strategies/vwapop/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `vwapop/configs/ZAKLAD_ES.json` fcfe291c0878d76f88cfcd0c42f8e5c2d32371c6; `vwapop/config.py` blob e9d3bccffabdd186a41b5af1bc69663a00bb36b6; `vwapop/engine.py` blob f2480b41c304f1a7ce31083e13e4e440e39c6cfd
(posledný commit config/engine f64202175). Hlavička pripína HEAD e8673474e; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES; mriežka zhodná s `es-vwapop`):
1. `timeframe` {3m, **5m**, 15m} — `htf` = 15 musí byť násobkom TF grafu;
2. `driftAtr` 0,0–0,3 atr, krok 0,05 (**0,10**);
3. `tolAtr` 0,05–0,30 atr, krok 0,05 (**0,10**);
4. `slAtr` 0,3–1,0 atr, krok 0,1 (**0,5**; ako `es-vwapop`, zúženie pre 250 $ vrátené — pri 500 $ netreba, 96_A N4);
5. `rr` 0,5–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-vwapop-r2 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
ES (Databento `es_databento`, front-month podľa objemu, bez back-adjustmentu).

## Obdobie L
ES L 2015-01-01 – 2025-09-03 (§1; `--timerange 20150101-20250904`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2010-06-06 – 2014-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2025 (8 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (11 roky/rokov L → 8);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = 13 + pokusy `es-vwapop` + všetky pokusy tejto hypotézy), PBO, haircut,
  break-even (≥ 2× náklad §3), test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B ES 2010-06-06 – 2014-12-31 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k_eff = 11 (`vaults.json`, 5. 12. 2026); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L MNQ a L MYM (`RELATED`), prahy v ATR sa neprepočítavajú; PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** na zavretí sviečky dotyku (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`htf` = 15, `rthSess` = 0930-1600, `driftLen` = 2, `needSide` = true, `needClose` = true, `firstOnly` = true, `maxTrades` = 2,
`tradeWin` = 0945-1530, `allowLong`, `allowShort` = true, `useBE` = false, `closeEOD` = false, `flatTime`, `legacyPineSizing` = false,
`minSlDistance` = 0, `reverse` = false, `leverage` = 1. Breakeven aj zatvorenie na konci dňa sú v defaulte vypnuté.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; ZAKLAD 100; pri `slAtr` 0,5 SL p50 3 b, p90 6 b → pri 500 $ (10 b) prežije 98 %; pri `slAtr` 1,0 (kraj mriežky) odhad p90 ~12 b, prežije ~85–90 %

Kontrolný beh sizingu 92_B (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, fill v2, bez `--hypothesis`, bez `--peek`): `20261205-203819-1e7e6e` (ES 1–3/2019). Beh ukázal aj PF na L (96_A N7) — nie je pokus tejto hypotézy, pri pregenerovaní N rodiny sa ráta; ostáva v histórii (nearchivuje sa bez pokynu C / používateľa).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Označenie výsledkov
Žiadne zvláštne. Pri porovnaní s `es-vwapop` uvádzať, že tá bežala so zahadzovaním ~75 % signálov.

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
