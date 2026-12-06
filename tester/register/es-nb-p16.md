# Hypotéza `es-nb-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `es-nb`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*NB 1.0 (prieraz konsolidácie v smere H4, SMA 10/20) na ES. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B `.nightsearch/kritika/92_B_hlavicky_nove.md`),
kontrola C, schvaľuje používateľ. Rodina nie je legacy: k 26. 11. 2026 nemala vo webapp žiadny profil (`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`, v `dole` má prázdny zoznam; rozhodnutie používateľa 5. 12. 2026 (1), POKRACOVANIE §2). ES ako trh hypotézy určil používateľ 5. 12. 2026 (2).*

## Dôvod edge
Konsolidácia v smere trendu vyššieho TF je kompresia volatility; prieraz stop orderom v smere H4 trendu má vyššiu
pravdepodobnosť pokračovania, ak je do najbližšieho swingu vyššieho TF dosť miesta.

## Zdroj
Video TradeCZ s traderkou Nikolou (YouTube KBCvpjMWd5A, 2026), zadanie používateľa 28. 10. 2026, commit `61d88a5dd`.

## Domovský trh (krok 3a.6)
**Domov nie je jediný trh:** commit `61d88a5dd` pridal naraz profily `nb/configs/es_databento_15m.json` a
`mnq_databento_15m.json` (25_B: mnq, istota stredná); ES je trh prvého profilu a výber používateľa 5. 12. (2). Jediné
cenové pole `entryOffsetTicks` = 1 tick ostáva 1 tick (ZAKLAD_ES, pomer ATR ES/MNQ 0,239601, zaokrúhlenie o 317 % zapísané).

## Štúdie a výskumy
- N rodiny (§15): `legacy-nb`
- Príbuzné hypotézy (§15): `es-nb`
Hypotéza nevychádza zo štúdie; ES videla SP500-ES a KLZAKY (2015+), trezor ES 2010–14 nie. N rodiny = 16 (`legacy-nb.jsonl`,
dolný odhad, A14). Kľúč `nb` nie je v `k0` trezoru B ES.

## Východisko (krok 3a.1)
`tradebot/strategies/nb/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `nb/configs/ZAKLAD_ES.json` 7551db7721cb6d7b24186ab83b57f334b01972fa; `nb/config.py` blob ccef50dcb1a5bd3a03ec17f6f065cebd15a61fc5; `nb/engine.py` blob 00ca8cd3bc8be124fbb2fdb93c3aa7a3640a7d51
(posledný commit config/engine 61d88a5dd). Hlavička pripína HEAD e8673474e; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES, okrem RR — odchýlka nižšie):
1. `timeframe` {5m, **15m**};
2. `consBars` 4–12, krok 2 (**8**);
3. `consMaxWidth` 1,0–3,0 atr, krok 0,5 (**2,0**);
4. `rrRatio` 1,0–2,0, krok 0,25 (**2,0** = odchýlka; ZAKLAD 3,0 mimo predvolieb, A6; dolná hranica 1,0 zvolená vopred (stred 2,0 zo ZAKLADu/zdroja, 5 hodnôt po 0,25), nie z výsledku (96_A N6));
5. `roomMinR` 1,0–3,0, krok 0,5 (**2,5**).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-nb --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = 16 + všetky pokusy tejto hypotézy), PBO, haircut,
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
Vybrané vopred, neladí sa: **stop order** na prieraze hrany konsolidácie podľa zdroja (`entryOffsetTicks` = 1), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`htfTF` = 240, `smaFast` = 10, `smaSlow` = 20, `htfNeedClose` = true, `useRoom` = true, `consMinWidth` = 0, `slBuffer` = 0,25 atr,
`entryStartH`–`entryEndH`, `maxTradesPerDay` = 0, `leverage` = 1. Trailing ani koniec seansy nemá.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `rrRatio` = 2.0 — ZAKLAD 3,0 je mimo predvolieb RR 0,5–2,0; zároveň stred voľného poľa mriežky (96_A N6)

`riskDollar` nie je odchýlka: ZAKLAD_ES má už 500 = rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod. **Známe obmedzenie:** SL = šírka konsolidácie; pri 500 $ (10 b) prežije ~83 % — odhad len zo 6 obchodov, bez váhy; zmerať SL na celom roku L (≥ 50 obchodov, bez PnL) pred zadaním, rozhoduje používateľ. Kontrolný beh sizingu 92_B (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, fill v2, bez `--hypothesis`, bez `--peek`): `20261205-203823-e781be` (ES 1–3/2019). Beh ukázal aj PF na L (96_A N7) — nie je pokus tejto hypotézy, pri pregenerovaní N rodiny sa ráta; ostáva v histórii (nearchivuje sa bez pokynu C / používateľa).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Označenie výsledkov
Žiadne zvláštne. **Riziko (92_B):** ZAKLAD dal na ES 6 obchodov za štvrťrok (~24 za rok) — bez výnimky pod 50 (§16) kandidát
nevznikne (⏳), ak kratší TF / `consBars` počet nezvýšia; výnimka by chcela ≥ 150 obchodov v trezore (4,6 r → nedosiahnuteľné).

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
