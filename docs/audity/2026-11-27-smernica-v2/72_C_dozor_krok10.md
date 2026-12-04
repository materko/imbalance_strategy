# 72_C — dozor kroku 10 (C-dozor), 4. 12. 2026

Stav: **predčasne ukončený dozor** (beh agenta skončil o 18:36); dávka `legacy_gate run` ešte nezačala.

## Videné (18:34 – 18:36)
- 18:34 `verdicts --apply` (bez suchého behu `verdicts` — odchýlka od § Poradie, bez dopadu: riadky sú z tabuľky SMERNICA_7 v kóde,
  52 riadkov `event: verdict` v 18 súboroch legacy-*.jsonl, čas 17:34:54Z, žiadny iný typ riadku).
- 18:34 `t4b` (suchý), 18:35:30–18:36:02 `t1` (suchý) — bez zápisu do registra.
- Okná T1/T4b v kóde ležia celé v L (MNQ od 20190601, MYM od 20190602, ES 2015-01 – 2021-09); `emulate_windows` volá `check_windows`.
- 41 profilov z krok10_profily.json: sha256 sedí (0 odchýlok).
- git status: profily, fixtures, data bez zmien; vaults.json bez zmeny; žiadne --peek/--vault/--year-a/--fill v1/--no-detail/hyperopt/sweep.
- Hub: fronta 0, počíta sa 0; MacBooky a nas-win11 neprijímajú.

## Nálezy
- Žiadne porušenie.
- Nepokryté: t1/t4b --apply, plan, headers, dymový beh, dávka run --jobs 2, overfit status — treba nový dozor.

## Dodatočný audit dávky (18:38–18:39, 44 s, --jobs 6; commity 308cc3257, 1973935c9)
- Okná: všetkých 19 robust riadkov má `window_names` presne = `l_windows(trh)` (MNQ 4, MGC 3), step1 na posledných 8 týždňoch L (MNQ 20220806-20221001, MGC 20250710-20250904); trezor B, rok A ani C nikde; fill v2, skip_roll auto. Proces dávky v ps_batch.log bez --peek/--vault/--year-a/--fill v1/--no-detail/hyperopt.
- Konfigurácie: 18 profilov, sha256 v `krok10` riadku = `sha256` fixture zo zoznamu, súbory fixture nezmenené; všetky config_id sú v hlavičkách. Dymový riadok noanet (17:37:23) nemá sha zo zoznamu (zadaný ručne), ten istý config_id a výsledok prepísal dávkový riadok 17:37:50.
- Hlavičky legacy-*.md po 308cc3257 bez zmeny; 1973935c9 mení len 16 jsonl (19 × step1/robust/status = 57 riadkov); profily, fixtures, tradebot/ bez zmeny (git status: len tester/audit.json).
- 44 s nie je skrátenie: 236 s CPU (551 %) na 19 behov C#/emulátora; obchody sú v každom okne L (napr. noanet 129/152/160/65 = 506, MGC 3 okná), dni 890–909 MNQ / 698–709 MGC zodpovedajú celému L; delay/fee2 varianty majú vlastné počty.
- Stav: 19 riadkov `status` zapísal `overfit.status_of_register` (žiadny ručný): 🟡 voltbreaknet, orb15; ⚠ spravynet; ⏳ mag7, onbiasorb; ostatné ❌.
- Nález (drobný): výstup dávky píše pri sigmanet „krok 1 neprešiel, stav ⏳“, register má ❌ „neprešlo: t2“ — nesúlad textu výstupu so stavom (❌ prebije ⏳); neovplyvňuje trezor, len text. Odchýlky od poradia: --jobs 6 namiesto 2 (Mac mini plný výkon, OK).
- Záver: porušenie SMERNICE V2 nenájdené.
