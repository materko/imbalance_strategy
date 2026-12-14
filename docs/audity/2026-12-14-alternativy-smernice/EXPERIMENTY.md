# Evidencia metodických experimentov — alternatívy SMERNICE V2

Každý beh experimentu (aj neúspešný alebo zrušený) dostane riadok. Výsledky sú v `tester/calibration_work/<stage>/`
(`runs.jsonl`, `meta-*.json` s commitom, verziami a hashom registra pred/po) a report v tomto adresári.

| # | dátum | stage | commit | čo | seedy | úloh | stav | výsledok |
|---|---|---|---|---|---|---|---|---|
| 1 | 14. 12. 2026 | `alt1` | `aba35fa2d` | pilot alternatív R1–R5 + T2 podľa [00_METODIKA.md](00_METODIKA.md) | kalibračné 0–39 | 792 | hotový, 0 chýb, 6,1 h jadra | FP 0 vo všetkých 90 variantoch (nuly neprejdú krokom 4, test slabý); sila ref. PF 1,30/1 000 max 20 % (produkcia 15 %); stabilita hlavná príčina zamietnutí WF; plató prínos 0; T2 zjednotený = emulátor 100 % — [02_PILOT_ALT1.md](02_PILOT_ALT1.md) |
| 2 | 14. 12. 2026 | `alt2` | `122313051` | náročnejšie nuly (podmienené FP po kroku 4), referencie PF 1,30 a 1,50 / 1 000, WF prod/K4/K8 × tvrdá/diag. stabilita, plató pri režimoch (`cat`); zjednotený model, snapshot `vaults.json` — [03_METODIKA_ALT2.md](03_METODIKA_ALT2.md) | kalibračné 0–99 | 1 500 | hotový, 0 chýb, 1,3 h (2,5 h jadra), izolácia OK (kód aj snapshot bez zmeny) | FP 0/240 nepodmienené, 0/480 po kroku 4 (CI do 0,8 %) vo všetkých 24 variantoch; sila PF 1,50/1 000: produkcia 27 %, `prod · K8 · diag` 57 %; PF 1,30/1 000 max 4 %; cieľ 80 % nesplnený; plató prínos 0; rtrue 0 % všade — [04_PILOT_ALT2.md](04_PILOT_ALT2.md) |
| 3 | 14. 12. 2026 | `confirm_alt` | (commit metodiky) | nezávislé potvrdenie `prod · K8 · diag`: 9 druhov náročných núl do 80 po kroku 4 (GARCH pevne 2 700, strop 6 000), referencie 625 + 625, pôvodné nuly 420, trhy 4 × 100, režimy 2 × 100; párovo produkcia, K4 · diag, K8b75 · diag — [05_PLAN_POTVRDENIA.md](05_PLAN_POTVRDENIA.md) | potvrdzovacie od 2 000 000 | ≈ 6 730 (strop ≈ 13 550) | beží (worktree, 6 procesov) | — |
