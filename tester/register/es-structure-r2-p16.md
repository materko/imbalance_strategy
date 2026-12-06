# Hypotéza `es-structure-r2-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `es-structure-r2`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Štruktúra trhu (CHoCH) na ES — opakovanie s opraveným `riskDollar`. Krok 3a (nová hypotéza s ladením). Návrh 5. 12. 2026 (agent B `.nightsearch/kritika/92_B_hlavicky_nove.md`),
kontrola C, schvaľuje používateľ. Náhrada hypotézy `es-structure` (hlavička commit `8b97a0c1f` sa nemení). Pôvodný test bol neplatný: `tradebot/core/entry_sizing.py`
`_size` zahodí obchod, keď riziko SL na 1 kontrakt > `riskDollar`; na ES (50 $/bod) pri `riskDollar` = 100 prežijú len SL ≤ 2 body. Rodina nie je legacy: k 26. 11. 2026 nemala vo webapp žiadny profil (`39bdf1379:tester/webapp_vyber.json` — kľúč nie je v `strategies`, v `dole` má prázdny zoznam; rozhodnutie používateľa 5. 12. 2026 (1), POKRACOVANIE §2).*

## Dôvod edge
Zlom štruktúry (CHoCH — prvé prerazenie posledného swingu proti doterajšiemu smeru) značí, že jedna strana sa vyčerpala
a stopky za swingom sa spustili; vstup v smere novej štruktúry chytá prvú časť obratu. Dôvod je slabý, ale mechanický.

## Zdroj
Vlastný archetyp TradeBotu, Pine `tradebot/strategies/structure/docs/sources/structure.pine`, commit `57f8424a3` (10. 9. 2026).
Pôvodná hypotéza: `tester/register/es-structure.md`.

## Domovský trh (krok 3a.6)
**BTC — dôkaz z gitu** (prevzaté z `es-structure`): commit `57f8424a3` pridal config s jediným profilom
`structure/configs/binance_btcusdt_5m.json`. Prahy v ATR → na ES sa nič neprepočítava.

## Štúdie a výskumy
- N rodiny (§15): `legacy-structure`
- Príbuzné hypotézy (§15): `es-structure-r2`, `es-structure`
Hypotéza nevychádza zo štúdie. N rodiny = 12 (`legacy-structure.jsonl`) + **pokusy pôvodnej hypotézy `es-structure`**
(`tester/register/es-structure.jsonl`, 181 riadkov k 5. 12. 2026; ZAKLAD PF 0,379 pri 705 obch — skreslené sizingom) — rátajú
sa do N tejto hypotézy. Kľúč `structure` nie je v `k0` trezoru B ES; `es-structure` trezor neotvorila.

## Východisko (krok 3a.1)
`tradebot/strategies/structure/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `structure/configs/ZAKLAD_ES.json` a24ad93ecbf1fe2a99826015d66b00182ce3abee; `structure/config.py` blob fecaf0727d4399bc6e0113f1b353c916ca0d0c15; `structure/engine.py` blob 4add769203dd18f4e758c713fee957e6146b1985
(posledný commit config/engine 0cce8cc4a). Hlavička pripína HEAD e8673474e; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_ES; mriežka zhodná s `es-structure`):
1. `timeframe` {3m, **5m**, 15m};
2. `swingLeft` 3–8, krok 1 (**5**);
3. `swingRight` 3–8, krok 1 (**5**) — ladí sa **spolu so `swingLeft`** (swingLeft = swingRight), v registri sú to 2 polia;
4. `minSwingSize` 0,0–1,0 atr, krok 0,25 (**0,0**);
5. `rrRatio` 1,0–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.; dolná hranica 1,0 zvolená vopred (stred 2,0 zo ZAKLADu/zdroja, 5 hodnôt po 0,25), nie z výsledku (96_A N6)).
Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-structure-r2 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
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
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = 12 + pokusy `es-structure` + všetky pokusy tejto hypotézy), PBO, haircut,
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
Vybrané vopred, neladí sa: vstup **market** na zavretí signálnej sviečky (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`entryMode` = choch, `tradeDirection` = both, `exitMode` = rr, `slMode` = swing, `slBuffer` = 0,1 atr, `slAtrMult` = 1,5, `maxBars` = 0,
`atrLen` = 14, `useSession` = false, `sessionTZ`, `leverage` = 1. Trailing ani zatvorenie na konci seansy stratégia nemá.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `riskDollar` = 500 — rozhodnutie používateľa 5. 12. 2026: 500 $ na obchod; ZAKLAD 100; SL zo swingu p50 9,25 b = 463 $, p90 30 b → pri 500 $ (10 b) prežije ~55 %; známe obmedzenie nižšie

**Známe obmedzenie (96_A N4, kolo 2):** pri 500 $ sizing zahodí ~45 % signálov (široký swing SL; okno 2018Q1 s februárovým výbuchom volatility, na celom L skôr menej). Sizing je tu **skrytý filter šírky SL**. Parameter, ktorý by SL obmedzil bez zmeny myšlienky, config nemá (`slMode` = swing, `slBuffer`, `slAtrMult` len pri `slMode` = atr; strop SL ani filter šírky swingu nie je) — prepnúť na `slMode` = atr by zmenilo myšlienku (stop za zlomeným swingom). Nechané tak a označené; zadať / nezadať rozhoduje používateľ. Kontrolný beh sizingu 92_B (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, fill v2, bez `--hypothesis`, bez `--peek`): `20261205-203752-65fdd9` (ES 1–3/2018). Beh ukázal aj PF na L (96_A N7) — nie je pokus tejto hypotézy, pri pregenerovaní N rodiny sa ráta; ostáva v histórii (nearchivuje sa bez pokynu C / používateľa).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým
pohľadom na dáta tohto trhu (A15).

## Označenie výsledkov
Žiadne zvláštne. Pri porovnaní s `es-structure` uvádzať, že tá bežala so zahadzovaním 97 % signálov.

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
