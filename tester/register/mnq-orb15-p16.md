# Hypotéza `mnq-orb15-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-orb15`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*ORB 15/5 (roboquant šablóna 06) (Python predloha `orb15`) na MNQ. Krok 3a (nová hypotéza s ladením) podľa **§15.1** (súhlas používateľa 6. 12. 2026). Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/102_B_hlavicky_legacy1.md`),
kontrola C, schvaľuje používateľ. Rodina je legacy (profil vo webapp k 26. 11. 2026, `tester/register/legacy-orb15.md`, krok 10); legacy profily ostávajú **len krokom 10**
a ich výsledok je informácia, nikdy stred ani kandidát (3a.4). Toto je iná hypotéza s vlastným registrom, od ZAKLADu.*

## Dôvod edge
Prieraz 15-minútového otváracieho rozsahu NY s filtrom predošlého dňa nesie intradenné momentum (ORB).

## Zdroj
roboquant šablóna `06_ORB_15m_5m_Breakout`, port commit `ac6fc88e3` (31. 10. 2026).

## Domovský trh (krok 3a.6)
**MNQ — dôkaz z gitu (§15.1):** `ac6fc88e3` dal kľúču `orb15` jediný profil `orb15/configs/mnq_databento_5m.json` (ES a MGC ako kópie `orb15es`, `orb15mgc`); šablóna trh neuvádza, `targetPoints` 40 (neaktívne) sedí na NQ → bez bonusu. Prahy v R → nič sa neprepočítava.

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. **Myšlienka ORB (81_C, ako `mnq-orb`):** N = 331 880 (`orb`, `breakout`, `orb15`, `flashorb`, `vwaporb`, `onbiasorb`, `orbgap`, `legacy-*.jsonl`) + pokusy `mnq-orb` a `es-breakout` + pokusy ostatných ORB hypotéz návrhu 102_B (`mnq-orb15`, `mnq-flashorb`, `mnq-vwaporb`, `mnq-onbiasorb`); vlastná rodina `orb15` = 89 377 je v tom už zarátaná. Kľúč `orb15` je v `k0` trezoru B MNQ (rodina trezor videla).
- N rodiny (§15): `legacy-orb`, `legacy-breakout`, `legacy-orb15`, `legacy-flashorb`, `legacy-vwaporb`, `legacy-onbiasorb`, `legacy-orbgap`, `legacy-ivb`
- Príbuzné hypotézy (§15): `mnq-orb`, `es-breakout`, `mnq-vwaporb`, `mnq-onbiasorb`, `mnq-flashorb`, `mnq-breakout`, `mgc-mtkorb`, `mnq-ivb`, `mnq-orb15`
- Myšlienka ORB vrátane `ivb` (104_A bod 3; prieraz IB 9:30–10:00 ≈ ORB, konzervatívne): N rodín = **445 107** + pokusy príbuzných ORB hypotéz. Príbuzná `mnq-orb` je ❌ (walk-forward 5. 12. 2026, commit 4f6cb2450) — táto hypotéza hľadá v blízkom priestore, výsledok to musí uniesť.

## Východisko (krok 3a.1)
`tradebot/strategies/orb15/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu, `_timeframe` 5m), commit c5cd4fca2,
git blob `orb15/configs/ZAKLAD_MNQ.json` a6852e07d373b15ad06f5e345cc4733b01427f61; `orb15/config.py` blob fd705d5a9c7eef3b34f6345dc685c6ce7ad0b99f; `orb15/engine.py` blob d122ca9281c4f67ce48aa2e715ffa953355ad360
(posledný commit config/engine 8d217c9e2). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ):
1. `timeframe` {**5m**, 15m};
2. `orMinutes` {**15**, 30, 45};
3. `rr` 0,5–2,0, krok 0,25 (**2,0**; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.)
4. `useDailyBias` {false, **true**};
5. `maxOrWidthMult` {**0**, 1.5, 2.0} (0 = vypnuté).
`targetMode` = 0 (RR) pevné.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-orb15 --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 (5. 12. 2026) a §14,
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3 (len meranie, §14): východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto`: PF < 0,95 pri ≥ 200 obchodoch → ❌; PF < 1,15 → ⏳
  (rýchly filter);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2019 (8 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3, stav nemení, webapp hodnotu mimo hranice zafarbí): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut,
  break-even (≥ 2× náklad §3), test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MNQ 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k_eff = 61 (`vaults.json`, 5. 12. 2026); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ES a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`orStart` = 930, `lastEntry` = 1600, `maxTradesPerDay` = 1, `targetMode` = 0, `firstBreakOnly` = false, `entryAtLevel` = false, `useWickFilter` = false, `gapFilter` = 0, `allowLong`, `allowShort` = true, `fixedQty` = false, `legacyPineSizing` = false, `leverage` = 1.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c (odchýlky idú na iný trh bez prepočtu).

- `closeAtEnd` = false — predvoľby testov „bez konca seansy“ (§0, 3a.6); `riskDollar` 500 má už ZAKLAD (nie odchýlka); SL p90 112 b = 224 $, prežije 100 %; kraj `orMinutes` 45 odhad p90 ~200 b ≈ 400 $

Kontrolný beh sizingu 102_B (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, fill v2, bez `--hypothesis`, bez `--peek`, strop rizika vypnutý): `20261206-142800-7312c5` (MNQ 6–8/2020: p50 64 b, p90 112 b, max 202 b). Nie je pokus tejto hypotézy, pri pregenerovaní N rodiny sa ráta; ostáva v histórii (nearchivuje sa bez pokynu C / používateľa).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Podmienka 1 (§2) neplatí — rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Výsledky ladenia sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou **„chýbajú dáta: trezor
MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac 🟡“** (rozhodnutie používateľa 5. 12. 2026). Navyše kľúč
rodiny je v `k0` trezoru B MNQ (`vaults.json`, rodina trezor už videla, §1 „Dnešné stratégie“) → aj preto najviac 🟡,
✅ len cez trezor C. Na brány a stav to vplyv nemá, je to len označenie.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
