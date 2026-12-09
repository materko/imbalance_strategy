# Hypotéza `es-flashorb`

*Návrh Claude 8. 12. 2026 na pokyn používateľa („všetky stratégie testuj samostatne a prejdi ich cez smernicu“): kópia hypotézy `mnq-flashorb-p16` pre trh ES. Mriežka, typ vstupu, pevné parametre a odchýlky sú ako v `mnq-flashorb-p16`, stredy mriežky = ZAKLAD_ES (cenové polia prepočítané pomerom ZAKLAD_ES / ZAKLAD_MNQ). Schvaľuje používateľ.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*Flash Trigger ORB (roboquant šablóna 07) (Python predloha `flashorb`) na ES. Krok 3a (nová hypotéza s ladením) podľa §15.*

## Dôvod edge
Prvá sviečka po otvorení NY (14:30 UTC) sústreďuje informáciu z noci; prieraz jej rozpätia nesie smer dňa (ORB).

Na ES sa overuje prenos tej istej myšlienky na iný trh (samostatná hypotéza, kópia `mnq-flashorb-p16`).

## Zdroj
roboquant šablóna `07_Flash_Trigger_ORB`, port commit `ac6fc88e3` (31. 10. 2026), `flashorb/config.py` r. 1–8.

## Domovský trh (krok 3a.6)
Domovský trh predlohy podľa `mnq-flashorb-p16`: **MNQ — dôkaz z gitu (§15.1):** `ac6fc88e3` dal kľúču `flashorb` jediný profil `flashorb/configs/mnq_databento_15m.json` (ES, MGC ako kópie `flashorbes`, `flashorbmgc`); šablóna trh neuvádza (sviečka 14:30 UTC = otvorenie NY) → bez bonusu. SL = druhá strana sviečky → nič sa neprepočítava.

**ES nie je domovský trh** — samostatná hypotéza (ako `es-noa`, `mgc-noa`). Cenové polia berie `ZAKLAD_ES` (prepočítané pri jeho vzniku, `_comment` v ZAKLAD), stredy mriežky sú hodnoty ZAKLAD_ES.

## Štúdie a výskumy
Prevzaté z `mnq-flashorb-p16` (údaje o trezore v nich platia pre trh predlohy): Hypotéza nevychádza zo štúdie. **Myšlienka ORB (81_C, ako `mnq-orb`):** N = 331 880 (`orb`, `breakout`, `orb15`, `flashorb`, `vwaporb`, `onbiasorb`, `orbgap`, `legacy-*.jsonl`) + pokusy `mnq-orb` a `es-breakout` + pokusy ostatných ORB hypotéz návrhu 102_B (`mnq-orb15`, `mnq-flashorb`, `mnq-vwaporb`, `mnq-onbiasorb`); vlastná rodina `flashorb` = 172 325 je v tom už zarátaná. Kľúč `flashorb` je v `k0` trezoru B MNQ (rodina trezor videla).
- N rodiny (§15): `legacy-orb`, `legacy-breakout`, `legacy-orb15`, `legacy-flashorb`, `legacy-vwaporb`, `legacy-onbiasorb`, `legacy-orbgap`, `legacy-ivb`
- Príbuzné hypotézy (§15): `es-breakout`, `mgc-mtkorb`, `mnq-breakout`, `mnq-flashorb`, `mnq-flashorb-p16`, `mnq-ivb`, `mnq-onbiasorb`, `mnq-orb`, `mnq-orb15`, `mnq-vwaporb`

## Východisko (krok 3a.1)
`tradebot/strategies/flashorb/configs/ZAKLAD_ES.json` (predvolené hodnoty kódu, `_timeframe` 15m), commit c5cd4fca2,
git blob `flashorb/configs/ZAKLAD_ES.json` 989adfd0107144e3c5d257e3d36d54d0002f5798; `flashorb/config.py` blob d624de7e0e2b8c97b66d827168a0d1195a6fcb30; `flashorb/engine.py` blob 232f418d6abca990483c9a9a198a7b15b08cda5e
(posledný commit config/engine 8d217c9e2). Hlavička pripína HEAD 66a266c54; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
2 voľné parametre (stred = ZAKLAD_ES):
1. `timeframe` {5m, **15m**, 30m};
2. `riskReward` 0,5–2,0, krok 0,25 (odchýlka **2,0**, ZAKLAD 3,0; RR v 0,5–2,0 podľa predvolieb používateľa, nikdy pod 0,5.)
`targetHour` = 14, `targetMinute` = 30, `utcOffset` = 0 pevné. **Známa vada predlohy (104_A H1):** engine počíta UTC + pevný
`utcOffset` bez letného času (`flashorb/engine.py` r. 3, 67–68), config čas NY nevie → sviečka 14:30 UTC je 9:30 NY len v zime
(EST), v lete (EDT) je to 10:30 NY. `targetHour` sa preto **neladí** (ladenie {13, 14} by volilo polovicu roka, nie trh);
výsledok nesie túto vadu a hlavička ju takto prijíma.

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
es-flashorb --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
ES (Databento `es_databento`, front-month podľa objemu, bez back-adjustmentu).

## Obdobie L
ES L 2015-01-01 – 2025-09-03 (§1; `--timerange 20150101-20250904`, okná L po rokoch z `tester.register`). WF V2 24/6 na L.
Trezor B 2010-06-06 – 2014-12-31 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
§16 a §17, žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5 v znení §16): **≥ 50 obchodov za rok L v každom roku** (neúplný rok pomerne × mesiace / 12;
  2025 (8 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (11 roky/rokov L → 8);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 24/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B ES 2010-06-06 – 2014-12-31 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy, `vaults.json`; prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L MNQ a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
`targetMinute` = 30, `utcOffset` = 0, `dayFilter` = false, `activateTrailing` = false, `fixedQty` = false, `legacyPineSizing` = false, `leverage` = 1.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1.

- `riskReward` = 2.0 — rovnako ako `mnq-flashorb-p16`: RR 0,5–2,0 (predvoľby používateľa)
- `useEodClose` = false — rovnako ako `mnq-flashorb-p16`: predvoľby testov „bez konca seansy“ (§0, 3a.6)

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou (§15.2: bez bonusu).

## Označenie výsledkov
Žiadne zvláštne. Ak je kľúč rodiny v `k0` trezoru B ES (rodina trezor videla, §1), najviac 🟡 a ✅ len cez trezor C — rozhodne automat z `vaults.json`.

## Iný režim
- režim ES: iný (štvrťroky mimo IQR L 0.8336–1.3805 %: 2010Q2, 2010Q3, 2011Q3, 2011Q4, 2013Q1, 2013Q4, 2014Q2, 2014Q3; pokles B 20.3 % / L 35.4 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
