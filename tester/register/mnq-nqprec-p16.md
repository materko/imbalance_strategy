# Hypotéza `mnq-nqprec-p16`

*Tretie kolo podľa §16 (rozhodnutie používateľa 6. 12. 2026: ≥ 50 obchodov v každom roku L, všetky stratégie znova od začiatku). Hlavička je inak zhodná s `mnq-nqprec`; jej pokusy sa rátajú do N tejto hypotézy.*

*Hlavička podľa SMERNICE V2 §2. Commitni ju **pred prvým behom**; zmena po prvom behu = nová hypotéza.*
*NQ PRECISION (OR 9:30–9:45, snímka 10:00, filtre RVOL a ATR) na MNQ. Krok 3a (nová hypotéza s ladením) podľa §15. Návrh 6. 12. 2026 (agent B `.nightsearch/kritika/103_B_hlavicky_ostatne.md`), kontrola C, schvaľuje používateľ.*

## Dôvod edge
Poloha ceny voči otváraciemu rozsahu o 10:00 pri normálnom objeme a volatilite nesie krátke pokračovanie (port `NqPrecisionBot`).

## Zdroj
Port `NqPrecisionBot` (roboquant šablóna 5), commit `ac6fc88e3` (31. 10. 2026).

## Domovský trh (krok 3a.6)
**MNQ — dôkaz z gitu a mena:** commit `ac6fc88e3` pridal jediný profil `nqprec/configs/mnq_databento_1m.json` (predloha „NQ“). Legacy profil webapp bol MGC — výsledok ladenia, nie domov.

## Štúdie a výskumy
Hypotéza nevychádza zo štúdie. N rodiny = **103 719** (`legacy-nqprec.jsonl`, kľúče nqprec, nqpreces, nqprecmgc). Kľúč je v `k0` trezoru B MNQ.
- N rodiny (§15): `legacy-nqprec`
- Príbuzné hypotézy (§15): `mnq-nqprec`

## Východisko (krok 3a.1)
`tradebot/strategies/nqprec/configs/ZAKLAD_MNQ.json` (predvolené hodnoty kódu), commit c5cd4fca2,
git blob `nqprec/configs/ZAKLAD_MNQ.json` 4715bcb72dcb59d3b6b1a7bcd12848a29b2161bd; `nqprec/config.py` blob 27c99f2bdd3815aeed03c95da356c66793423233; `nqprec/engine.py` blob 8862a77917df20058ade39c326bb741ba55c61c6
(posledný commit config/engine ac6fc88e3). Hlavička pripína HEAD ef31f44b7; behy idú na commite hlavičky (`repo_version` v `run.json`).

## Mriežka
5 voľných parametrov (stred = ZAKLAD_MNQ + odchýlky):
1. `timeframe` {**1m**, 2m};
2. `atrTpMult` 1,0–4,0, krok 0,5 (**1,0**; pri `atrSlMult` 2,0 je RR 0,5–2,0);
3. `closeAfterMin` 4–16, krok 4 (**8**; časový stop zdroja);
4. `regimeMin` 0,5–1,5, krok 0,25 (**1,0**);
5. `rvolMin` 0,25–1,0, krok 0,25 (**0,5**).
RR = atrTpMult / atrSlMult je pri pevnom `atrSlMult` 2,0 v celej mriežke 0,5–2,0 (predvoľby používateľa).

Rozpočet (§2): ≤ 300 konfigurácií spolu vrátane plató. 1 beh ZAKLAD (krok 3) + Optuna (`cli hyperopt --hypothesis
mnq-nqprec --windows ref --select plateau`, len okná L) ≤ 200 pokusov + plató najviac 3 kandidáti × ~30 susedov = ≤ 291.
Plná mriežka sa neprechádza. Vyčerpaný rozpočet = koniec. Hľadanie nikdy nesiaha na trezor, rok A ani C.

## Trhy
MNQ (Databento `mnq_databento`).

## Obdobie L
MNQ L 2019-05-05 – 2022-09-30 (§1; `--timerange 20190505-20221001`, okná L po rokoch z `tester.register`). WF V2 18/6 na L.
Trezor B 2022-10-01 – 2025-09-03 raz (krok 8); rok A 2025-09-04 – 2026-09-03 len kontrola (`--year-a`), nikdy na zoradenie.

## Hranice brán
Stav počíta len `python -m tester.overfit status <hypotéza>` z registra; hranice = smernica so zmenami §13 a §14 (5. 12. 2026),
žiadna sa nezmierňuje:
- krok 1: utnutie dát (lookahead) a kontrola kresieb proti sviečkam na 2–3 mesiacoch L;
- krok 3: východisko (ZAKLAD + „## Odchýlky od ZAKLADu“) na L, fill v2, `--skip-roll auto` = **len meranie** (§14.1: PF a obchody
  do registra, ❌ ani ⏳ nedá; bez obchodov alebo bez PF → ⏳ „meranie neprebehlo“);
- krok 4 (výber, §13.5): **≥ 50 obchodov v každom roku L (§16)** (neúplný rok pomerne 50 × mesiace / 12;
  2019 (8 mes.) a 2022 (9 mes.) pomerne); kandidát PF na L ≥ 1,25 a **aspoň ⌈2/3⌉ rokov L s PF > 1** (4 roky L → 3);
  cieľ `break_even` (alebo PF a najhorší rok), nikdy WR; RR obchodov v 0,5–2,0 (pravidlo výberu); bez kandidáta ⏳;
- krok 5 plató (výber): každý parameter ±1 krok + 20 náhodných susedov s 2 parametrami; medián susedov ≥ 0,85 × PF,
  minimum ≥ 0,70; vyberá sa stred plató; bez plató ⏳;
- krok 6 WF V2 18/6 na L (raz, zámok) = **negatívny filter** (§13.4): `wf_pf_min` = 1,15, `wfe_min` = 0,5,
  `wf_positive_min` = 0,75; neprejde → ❌, prejde → bez váhy dôkazu, nezmeraný → ⏳;
- krok 7 **len informácia** (§13.3): DSR (N = N rodiny z riadkov `N rodiny (§15)` a `Príbuzné hypotézy (§15)` v „## Štúdie a výskumy“ + všetky pokusy tejto hypotézy; automat ho ukáže ako informáciu `N_family` / `N_total`), PBO, haircut, break-even (≥ 2× náklad §3),
  test proti náhode, Sortino;
- krok 9 odolnosť na L (❌ ak neprejde): 2× náklad PF ≥ 1,05, vstup o sviečku neskôr PF ≥ 1,05 a ≥ 80 % PF, tercily
  ATR(20): žiadny pod 0,90 a žiadny nenesie > 60 % zisku;
- krok 8a trezor B MNQ 2022-10-01 – 2025-09-03 (raz, zámok): t ≥ t_req z **BHY** (§13.2, jednostranne α = 0,025, m = k_eff trezoru B
  pri otvorení vrátane tejto hypotézy; dnes k_eff = 61 (`vaults.json`); prah sa počíta a zapíše raz pri vyhodnotení),
  `vault_pf_min` = 1,10 / `vault_pf_green` = 1,15, `vault_trades_min` = 150 / `vault_trades_green` = 200;
- krok 8b: ≥ 60 % rokov trezoru v pluse, pre ✅ žiadny rok pod 0,90;
- krok 8c (negatívny test): na L ES a L MYM (`RELATED`), bodové polia prepočíta automat pomerom ZAKLAD_<trh> (krok 3a.5); PF ≥ 0,95, inak ❌;
- krok 11 (portfólio, prop riziko účtu) pred demom.

## Typ vstupu a filter IBS + pin bar
Vybrané vopred, neladí sa: vstup **market** (`entryOrderType` = market), bez potvrdenia IBS / pin bar (`entryConfirm` = none), bez filtra trendu, volatility a špičky (`trendFilter` = off, `volFilter` = off, `spikeFilter` = false).

## Pevné parametre
OR 930–945, `triggerTime` 1000, `tradeUntil` 1100, `useFilters` = true, `useTimeClose` = true (časový stop zdroja, nie koniec seansy), `legacyPineSizing` = false, `leverage` = 1, bez trailingu. Ostatné polia = ZAKLAD.
Odchýlky od ZAKLADu sú v časti „## Odchýlky od ZAKLADu“ (automat z nich robí profil východiska).

## Odchýlky od ZAKLADu
Strojovo čitateľné (96_A N1): automat smernice z nich spraví profil východiska `vychodisko.json` (ZAKLAD + odchýlky) pre kroky 3, 4, 6 a kandidáta; pôvodný ZAKLAD len krok 1 a prepočet 8c.

- `atrSlMult` = 2.0 — RR minimum 0,5 (predvoľby používateľa): ZAKLAD 2,2 / 0,3 = RR 0,14; pevný 2,0, aby mriežka cieľa dala RR 0,5–2,0 — **prijaté C/koordinátorom 6. 12. 2026 (104_A bod 6): mení profil výplaty zdroja (vysoké WR pri RR 0,14 → RR ≥ 0,5); výsledok je iná hypotéza ako predloha, nie jej test**
- `atrTpMult` = 1.0 — RR minimum 0,5: ZAKLAD 0,3 (RR 0,14); stred mriežky = RR 0,5, najbližšie k zdroju
- `fixedQty` = false — rozhodnutie používateľa 6. 12. 2026 (104_A bod 2): 500 $ na obchod naozaj, nie 1 kontrakt; ZAKLAD true. Skutočný stop: stop 2,0 ATR (odchýlka `atrSlMult`): SL pri 2,2 ATR max 128 $ na 1 kontrakt (`20261206-142811-6351a7`), pri 2,0 menej → nič sa nezahodí

Sizing: `fixedQty` = false (odchýlka) → počet kontraktov = 500 $ / (SL × 2 $); SL × hodnota bodu na 1 kontrakt nižšie ukazuje, či by 1 kontrakt prekročil 500 $ (vtedy sa obchod zahodí). ZAKLAD má `riskDollar` = 500. SL (2,2 ATR) p50 47 $, p90 73,5 $, max 128 $ (100 %).
Kontrolný beh sizingu (história webapp, poznámka „B hlavička: kontrola sizingu“; ZAKLAD na krátkom okne vnútri L, riziko bez stropu, fill v2, bez `--hypothesis`, bez `--peek`): `20261206-142811-6351a7` (MNQ 6–8/2020, 19 obchodov). Nie je pokus tejto hypotézy; ostáva v histórii.

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny. Rodina mala behy pred touto hlavičkou; zdroj nie je publikovaný pred naším prvým pohľadom na dáta (A15).

## Označenie výsledkov
Výsledky ladenia sa zobrazia vo webapp aj na stránke výsledkov tak, ako dopadnú, s poznámkou **„chýbajú dáta: trezor MNQ je vyčerpaný (k≈160), dáta NQ 2010+ nemáme — najviac 🟡“** (rozhodnutie používateľa 5. 12. 2026). Navyše kľúč `nqprec` je v `k0` trezoru B MNQ (`vaults.json`) → aj preto najviac 🟡, ✅ len cez trezor C. Odchýlka RR mení profil výplaty zdroja (malý cieľ, vysoká WR) — pri porovnaní s legacy uvádzať.

## Iný režim
- režim MNQ: iný (štvrťroky mimo IQR L 1.4136–2.2325 %: 2022Q4, 2023Q2, 2023Q3, 2023Q4, 2024Q1, 2024Q2, 2024Q4, 2025Q3; pokles B 24.9 % / L 33.3 %; tester.register regime 2026-12-05)
Iný režim v trezore B je podmienka 8b (§1) — splnená meraním vopred.
