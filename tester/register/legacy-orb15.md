# Hypotéza `legacy-orb15` (legacy, krok 10)

*Generované `python -m tester.legacy_gate headers`. Krok 10 SMERNICE V2 **bez hľadania**: legacy profil sa púšťa tak,
ako je, register pripustí len konfigurácie z „## Krok 10“. Commitni pred prvým behom; zmena po ňom = nová
hypotéza.*

## Dôvod edge
Legacy stratégia z webapp (stav k 27. 11. 2026). Dôvod edge nebol zapísaný pred ladením, preto len krok 10 (najviac 🟡).

## Zdroj
Profily z webapp pred „čistým základom“ (4929f9510^:tester/webapp_vyber.json (top 1 na stratégiu, stav webapp pred „čistým základom“ 27. 11. 2026)); parametre sa nemenia.

## Štúdie a výskumy
Žiadne nové. Legacy ladenie videlo referenčné okná 10/2021–9/2026; N rodiny je v pokuse `source: legacy`.

## Mriežka
Žiadna — krok 10 bez hľadania (žiadna mriežka, hyperopt, plató ani WF ladenie). Jedna konfigurácia na profil.

## Trhy
MGC, MNQ

## Obdobie L
MGC: 20230101-20250904; MNQ: 20190505-20221001 (bez trezoru, roka A a C; krok 1 na posledných 8 týždňoch L)

## Hranice brán
Krok 10.1: krok 1 (utnutie dát a C# parita), krok 3 (fill v2, PF ≥ 1,15 na L, ≥ 75 obchodov v každom roku L), krok 9
(2× náklad, o sviečku neskôr, tercily ATR) a T2; DSR, PBO a haircut len informácia. Najviac 🟡.

## Typ vstupu a filter IBS + pin bar
Z profilu (legacy, neladí sa).

## Výnimka
Žiadna.

## Bonus za ekonomický dôvod
Žiadny.

## Krok 10
- `orb15` MNQ/USD 15m, profil `PRESIEL_SMERNICAMI_ORB_15_5_MNQ_1` (sha256 `e6947f815de597c4`): config_id: `068c10806a18996a`
- `orb15mgc` MGC/USD 5m, profil `PRESIEL_SMERNICAMI_ORB_15_5_MGC_1` (sha256 `510f9b172ad2d3bd`): config_id: `7d4c7b4f850ab538`
