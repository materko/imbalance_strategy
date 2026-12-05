# Hypotéza `legacy-ivb` (legacy, krok 10)

*Generované `python -m tester.legacy_gate headers`. Krok 10 SMERNICE V2 **bez hľadania**: legacy profil sa púšťa tak,
ako je, register pripustí len konfigurácie z „## Krok 10“. Commitni pred prvým behom; zmena po ňom = nová
hypotéza.*

## Dôvod edge
Legacy stratégia z webapp (stav k 27. 11. 2026). Dôvod edge nebol zapísaný pred ladením, preto len krok 10 (najviac 🟡).

## Zdroj
Profily z webapp pred „čistým základom“ (SMERNICA V2 krok 10 – 10 legacy rodín (crt, flashorb, ibsentry, ivb, m2, nqprec, nyva, sweepengulf, tks, vwaporb), všetky profily vo webapp k 26. 11. 2026 (39bdf1379:tester/webapp_vyber.json, hore aj dole; pôvod 4929f9510^:tester/profiles); profil pri Python aj …net kľúči len raz s kľúčom …net, IBS EZ MYM s ibsentrymymnet ako T1; MTK ORB (mtkorbnet ×3) patrí pod legacy-orb15 a je vylúčené (1m graf, ⏳ C), v zozname len na výpis; RR pod 0,5 aj z tp/sl × ATR sa nespúšťa; rozhodnutie používateľa 5. 12. 2026 (legacy sa neladia, len krok 10); verdikt ❌ zo §7 ostáva, krok 10 len informácia (--include-closed)); parametre sa nemenia.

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
- `ivb` MNQ/USD 5m, profil `PRESIEL_SMERNICAMI_IVB_MNQ_3` (sha256 `f79587528ae8c201`): config_id: `35d20ddd7b5aeeba`
- `ivbmgc` MGC/USD 5m, profil `PRESIEL_SMERNICAMI_IVB_MGC_1` (sha256 `c54b274888639ac7`): config_id: `f36cadcec4c09a40`
- `ivbmgc` MGC/USD 5m, profil `PRESIEL_SMERNICAMI_IVB_MGC_2` (sha256 `38fafb767a252619`): config_id: `548e780cfb49d331`
