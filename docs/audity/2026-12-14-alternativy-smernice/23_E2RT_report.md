# 23 — E2-RT: nezávislé doplnenie `regime_trans` T 1,00 (výstup skriptu 23_e2rt_report.py)

*Generované z `calibration_work/e2rt/runs.jsonl`; metodika [22_METODIKA_E2RT.md](22_METODIKA_E2RT.md). Intervaly Clopper–Pearson 95 % obojstranné; štatistika a rozhodnutia krokov zo zamrznutého [17_e2_report.py](17_e2_report.py). Pôvodná bunka E2 sa sem nezlučuje.*

## 1. Beh a platnosť

- plán 700 svetov (seedy 3580000 – 3580699); unikátnych riadkov 700, trvalých chýb 0, chýbajúcich 0, mimo plánu 0; izolácia True, jeden odtlačok kódu True, jedny vstupy True, čas 10.3 min → **úplný a izolovaný**
- svetov s kandidátom kroku 4: 700 z 700
- vstupy (amplitúda, overenie úrovní, snapshot registra) zhodné s E2 podľa sha z jeho meta: True
- **nulových svetov (PF_B ≤ 1,00) zo všetkých svetov: 430/700 = 61,4 (57,7–65,1)**; E2 242/400 = 60,5 (55,5–65,3); rozdiel 0,9 b. b. (-5,0 až 6,9) → zhoda s E2
- potrebných pri 0 FP: 368 → dosť
- PF_B kandidáta: medián 0,989, nulových 0,970; PF optima v B medián 0,998

## 2. Primárny výsledok — H2a (pravda PF_B)

| variant | FP / nulových | MCSE | rozhodnutie (individuálne 95 %) | simultánne 0,05/9 (len popis) |
|---|---|---|---|---|
| **produkcia** | 0/430 = 0,00 (0,00–0,85) | — | **splnené** | orientačné (málo nulových svetov) |
| **K8 · diag** | 0/430 = 0,00 (0,00–0,85) | — | **splnené** | orientačné (málo nulových svetov) |

## 3. Sekundárne (vopred, nerozhodujú o H2a)

| variant | FP_B / nulových PF_B | rozhodnutie | FP_end / nulových PF_end |
|---|---|---|---|
| produkcia | 0/430 = 0,00 (0,00–0,85) | splnené | 0/432 = 0,00 (0,00–0,85) |
| K8 · diag | 0/430 = 0,00 (0,00–0,85) | splnené | 0/432 = 0,00 (0,00–0,85) |
| bez WF | 0/430 = 0,00 (0,00–0,85) | splnené | 0/432 = 0,00 (0,00–0,85) |
| bez trezoru | 141/430 = 32,79 (28,37–37,45) | **preukázane prekročené** | 138/432 = 31,94 (27,57–36,57) |
| bez zamietnutia kroku 4 | 0/430 = 0,00 (0,00–0,85) | splnené | 0/432 = 0,00 (0,00–0,85) |

- **H2b otázka B (produkcia proti bez WF):** D = 0,00 b. b. (0,00 až 0,85) → nerozhodnuté
- **H2b otázka B (K8 · diag proti bez WF):** D = 0,00 b. b. (0,00 až 0,85) → nerozhodnuté
- **🟡 na všetkých svetoch bunky:** produkcia 0/700 = 0,0 (0,0–0,5), K8 · diag 0/700 = 0,0 (0,0–0,5)
- seedy falošných schválení (prod alebo K8 · diag): žiadne

