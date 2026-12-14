# Evidencia metodických experimentov — alternatívy SMERNICE V2

Každý beh experimentu (aj neúspešný alebo zrušený) dostane riadok. Výsledky sú v `tester/calibration_work/<stage>/`
(`runs.jsonl`, `meta-*.json` s commitom, verziami a hashom registra pred/po) a report v tomto adresári.

| # | dátum | stage | commit | čo | seedy | úloh | stav | výsledok |
|---|---|---|---|---|---|---|---|---|
| 1 | 14. 12. 2026 | `alt1` | `aba35fa2d` | pilot alternatív R1–R5 + T2 podľa [00_METODIKA.md](00_METODIKA.md) | kalibračné 0–39 | 792 | hotový, 0 chýb, 6,1 h jadra | FP 0 vo všetkých 90 variantoch (nuly neprejdú krokom 4, test slabý); sila ref. PF 1,30/1 000 max 20 % (produkcia 15 %); stabilita hlavná príčina zamietnutí WF; plató prínos 0; T2 zjednotený = emulátor 100 % — [02_PILOT_ALT1.md](02_PILOT_ALT1.md) |
