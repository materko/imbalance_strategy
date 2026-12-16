# 40 — Audit seedov (výstup 40_audit_seedov.py)

## 1. Skutočne použité seedy podľa fázy

| fáza | riadkov podľa druhu | skalárnych seedov | rozsahy | svetov (scenár × seed × rozpätie) | korene SeedSequence |
|---|---|---|---|---|---|
| alt1 | alt 792 | 40 | 0–39 | 720 | — |
| alt2 | alt 1500 | 100 | 0–99 | 1500 | — |
| confirm_alt | alt 6730 | 6730 | 2 000 000–2 000 069, 2 100 000–2 100 069, 2 200 000–2 200 069, 2 300 000–2 300 069, 2 400 000–2 400 069, 2 500 000–2 500 069 … (+17 blokov) | 6730 | — |
| e0 | vault_re 2606, alt 400 | 2919 | 2 000 016, 2 400 000, 2 400 008, 2 400 029, 2 400 066, 2 500 001 … (+528 blokov) | 400 | — |
| e1 | e1main 5280, e1null 1160, e1mix 1165 | 1165 | 3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+71 blokov) | 0 | — |
| e1h | e1hnull 5200, e1hpow 416, e1hboot 160 | 0 | — | 0 | — |
| e1r | e1rbatch 2480, e1rseq 510, e1rval 200, e1rglob 16 | 0 | — | 0 | — |
| e2 | alt 28190 | 28190 | 3 400 000–3 400 199, 3 401 000–3 401 199, 3 402 000–3 402 199, 3 403 000–3 403 199, 3 404 000–3 404 199, 3 405 000–3 405 199 … (+100 blokov) | 28190 | — |
| e2rt | alt 700 | 700 | 3 580 000–3 580 699 | 700 | — |
| e3 | alt 18600 | 18600 | 4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov) | 18600 | — |
| pilot | pipeline 2472, search 378, wf 240 | 46 | 0–39, 10 000–10 005 | 2423 | — |
| pilot2 | pipeline 2688, search 378, wf 200, plateau 400, stab2 920, t2 40 | 48 | 0–39, 10 000–10 005, 50 000–50 001 | 3280 | — |
| dym:calw/pilot2 | pipeline 5, search 3, wf 3, plateau 3, stab2 3, t2 1 | 16 | 0–1, 4, 6–8, 10, 13–15, 19 … (+3 blokov) | 18 | — |
| dym:cw/e0 | vault_re 2606, alt 400 | 2919 | 2 000 016, 2 400 000, 2 400 008, 2 400 029, 2 400 066, 2 500 001 … (+528 blokov) | 400 | — |
| dym:e1h_smoke/e1h | e1hnull 65, e1hpow 104, e1hboot 8 | 0 | — | 0 | — |
| dym:e1r_smoke/e1r | e1rbatch 155, e1rseq 28, e1rval 1, e1rglob 2 | 0 | — | 0 | — |
| dym:e2b/work/e2 | alt 50 | 50 | 3 403 000–3 403 001, 3 407 000–3 407 001, 3 411 000–3 411 001, 3 418 000–3 418 001, 3 425 000–3 425 001, 3 429 000–3 429 001 … (+19 blokov) | 50 | — |
| dym:e3_smoke/e3 | alt 18600 | 7 | 4 900 500–4 900 506 | 7 | — |
| dym:repwork/e1 | e1main 1100, e1null 29, e1mix 60, ? 1 | 60 | 3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029 | 0 | — |
| dym:reviewE0B/snap/confirm_alt | alt 3 | 3 | 2 000 012–2 000 014 | 3 | — |
| dym:reviewE1H/B/w_full | e1hnull 5200, e1hpow 416, e1hboot 160 | 0 | — | 0 | — |
| dym:reviewE1H/B/w_miss | e1hnull 5120, e1hpow 416, e1hboot 140 | 0 | — | 0 | — |
| dym:reviewE1H/B/w_part | e1hnull 5150, e1hpow 416, e1hboot 160 | 0 | — | 0 | — |
| dym:reviewE1H/C/e1h | e1hnull 5200, e1hpow 416, e1hboot 160 | 0 | — | 0 | — |
| dym:reviewE1H/C/e1h_part | e1hnull 4648, e1hpow 352 | 0 | — | 0 | — |
| dym:reviewE1R/B/cw/e1 | e1main 5280, e1null 1160, e1mix 1165 | 1165 | 3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+71 blokov) | 0 | — |
| dym:reviewE1R/B/work/e1r | e1rbatch 2480, e1rseq 510, e1rval 20, e1rglob 16 | 0 | — | 0 | — |
| dym:reviewE1R/C/work/e1r | e1rbatch 2480, e1rseq 510, e1rval 20, e1rglob 16 | 0 | — | 0 | — |
| dym:reviewE1R/C/workp/e1r | e1rbatch 1646, e1rseq 334, e1rval 12, e1rglob 8 | 0 | — | 0 | — |
| dym:reviewE3/B/cmd_first/e3 | alt 2 | 2 | 4 901 100–4 901 101 | 2 | — |
| dym:reviewE3/B/cw_badcal/e3 | alt 18600 | 18600 | 4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov) | 18600 | — |
| dym:reviewE3/B/cw_full/e3 | alt 18600 | 18600 | 4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov) | 18600 | — |
| dym:reviewE3/B/cw_orphan/e3 | alt 18600 | 18600 | 4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov) | 18600 | — |
| dym:reviewE3/B/cw_partial/e3 | alt 18500 | 18500 | 4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+121 blokov) | 18500 | — |
| dym:reviewE3/B/cw_valid/e3 | alt 18600 | 18600 | 4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov) | 18600 | — |
| dym:reviewE3/C/cw/e3 | alt 18600 | 7 | 4 900 500–4 900 506 | 7 | — |
| dym:reviewRT/B/cw_badinput/e2rt | alt 700 | 700 | 3 580 000–3 580 699 | 700 | — |
| dym:reviewRT/B/cw_error/e2rt | alt 699, ? 1 | 700 | 3 580 000–3 580 699 | 699 | — |
| dym:reviewRT/B/cw_extra/e2rt | alt 3 | 3 | 4 900 001–4 900 003 | 3 | — |
| dym:reviewRT/B/cw_full/e2rt | alt 700 | 700 | 3 580 000–3 580 699 | 700 | — |
| dym:reviewRT/B/cw_interrupted/e2rt | alt 700 | 700 | 3 580 000–3 580 699 | 700 | — |
| dym:reviewRT/B/cw_partial/e2rt | alt 3 | 3 | 3 580 000–3 580 002 | 3 | — |
| dym:smoke_e1 | e1main 1100, e1null 29, e1mix 60 | 60 | 3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029 | 0 | — |
| dym:w/e2 | alt 48 | 43 | 3 400 005, 3 403 034, 3 407 109, 3 407 292, 3 411 102, 3 414 150 … (+37 blokov) | 43 | — |

## 2. Prekrytia medzi fázami

| fáza A | fáza B | spoločné holé seedy | **spoločné svety** (rovnaký scenár, seed a rozpätie) | prekrytie prúdov optimalizátora (seed A ∈ seed B + 0…8) |
|---|---|---|---|---|
| alt1 | alt2 | 40 (0–39) | **400** — null-binary-pf0-n1000-MNQ s 0; null-binary-pf0-n1000-MNQ s 1; null-binary-pf0-n1000-MNQ s 2 | 40 |
| alt1 | pilot | 40 (0–39) | **248** — null-binary-pf0-n1000-MNQ s 0; null-binary-pf0-n1000-MNQ s 1; null-binary-pf0-n1000-MNQ s 2 | 40 |
| alt1 | pilot2 | 40 (0–39) | **260** — null-binary-pf0-n1000-MNQ s 0; null-binary-pf0-n1000-MNQ s 1; null-binary-pf0-n1000-MNQ s 2 | 40 |
| alt1 | dym:calw/pilot2 | 11 (0–1, 4, 6–8, 10, 13–15, 19) | **3** — null-binary-pf0-n2000-MNQ s 6; stable-binary-pf1.25-n1000-MNQ s 4; stable-binary-pf1.50-n600-MNQ s 1 | 28 |
| alt2 | pilot | 40 (0–39) | **236** — null-binary-pf0-n1000-MNQ s 0; null-binary-pf0-n1000-MNQ s 1; null-binary-pf0-n1000-MNQ s 2 | 48 |
| alt2 | pilot2 | 40 (0–39) | **236** — null-binary-pf0-n1000-MNQ s 0; null-binary-pf0-n1000-MNQ s 1; null-binary-pf0-n1000-MNQ s 2 | 48 |
| alt2 | dym:calw/pilot2 | 11 (0–1, 4, 6–8, 10, 13–15, 19) | **1** — null-binary-pf0-n2000-MNQ s 6 | 28 |
| confirm_alt | e0 | 2659 (2 000 016, 2 400 000, 2 400 008, 2 400 029, 2 400 066, 2 500 001 … (+526 blokov)) | **0** | 4466 |
| confirm_alt | e1 | 1165 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+71 blokov)) | **0** | 1250 |
| confirm_alt | e2 | 370 (3 400 000–3 400 199, 3 500 000–3 500 169) | **0** | 386 |
| confirm_alt | dym:cw/e0 | 2659 (2 000 016, 2 400 000, 2 400 008, 2 400 029, 2 400 066, 2 500 001 … (+526 blokov)) | **0** | 4466 |
| confirm_alt | dym:e2b/work/e2 | 2 (3 500 000–3 500 001) | **0** | 10 |
| confirm_alt | dym:repwork/e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 78 |
| confirm_alt | dym:reviewE0B/snap/confirm_alt | 3 (2 000 012–2 000 014) | **3** — null-binary-pf0-n600-MNQ s 2000012; null-binary-pf0-n600-MNQ s 2000013; null-binary-pf0-n600-MNQ s 2000014 | 11 |
| confirm_alt | dym:reviewE1R/B/cw/e1 | 1165 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+71 blokov)) | **0** | 1250 |
| confirm_alt | dym:smoke_e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 78 |
| confirm_alt | dym:w/e2 | 2 (3 400 005, 3 500 136) | **0** | 18 |
| e0 | e1 | 1165 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+71 blokov)) | **0** | 1165 |
| e0 | e2 | 219 (3 400 000, 3 400 003, 3 400 006, 3 400 010, 3 400 012, 3 400 014 … (+60 blokov)) | **0** | 230 |
| e0 | dym:cw/e0 | 2919 (2 000 016, 2 400 000, 2 400 008, 2 400 029, 2 400 066, 2 500 001 … (+528 blokov)) | **400** — null-binary-pf0-n300-MNQ-j0.3 s 3002000; null-binary-pf0-n300-MNQ-j0.3 s 3002001; null-binary-pf0-n300-MNQ-j0.3 s 3002002 | 2919 |
| e0 | dym:e2b/work/e2 | 2 (3 500 000–3 500 001) | **0** | 9 |
| e0 | dym:repwork/e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 75 |
| e0 | dym:reviewE0B/snap/confirm_alt | 0 (—) | **0** | 1 |
| e0 | dym:reviewE1R/B/cw/e1 | 1165 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+71 blokov)) | **0** | 1165 |
| e0 | dym:smoke_e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 75 |
| e0 | dym:w/e2 | 1 (3 500 136) | **0** | 11 |
| e1 | e2 | 145 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+14 blokov)) | **0** | 153 |
| e1 | dym:cw/e0 | 1165 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+71 blokov)) | **0** | 1165 |
| e1 | dym:e2b/work/e2 | 2 (3 500 000–3 500 001) | **0** | 9 |
| e1 | dym:repwork/e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 75 |
| e1 | dym:reviewE1R/B/cw/e1 | 1165 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+71 blokov)) | **0** | 1165 |
| e1 | dym:smoke_e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 75 |
| e1 | dym:w/e2 | 1 (3 500 136) | **0** | 8 |
| e2 | dym:cw/e0 | 219 (3 400 000, 3 400 003, 3 400 006, 3 400 010, 3 400 012, 3 400 014 … (+60 blokov)) | **0** | 370 |
| e2 | dym:e2b/work/e2 | 50 (3 403 000–3 403 001, 3 407 000–3 407 001, 3 411 000–3 411 001, 3 418 000–3 418 001, 3 425 000–3 425 001, 3 429 000–3 429 001 … (+19 blokov)) | **50** — stable-binary-pf1.50-n1000-MNQ s 3403000; stable-binary-pf1.50-n1000-MNQ s 3403001; stable-binary-pf1.50-n1000-MNQ s 3407000 | 250 |
| e2 | dym:repwork/e1 | 30 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031) | **0** | 40 |
| e2 | dym:reviewE1R/B/cw/e1 | 145 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+14 blokov)) | **0** | 170 |
| e2 | dym:smoke_e1 | 30 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031) | **0** | 40 |
| e2 | dym:w/e2 | 43 (3 400 005, 3 403 034, 3 407 109, 3 407 292, 3 411 102, 3 414 150 … (+37 blokov)) | **43** — stable-binary-pf1.50-n1000-MNQ s 3400005; stable-binary-pf1.50-n1000-MNQ s 3403034; stable-binary-pf1.50-n1000-MNQ s 3407109 | 374 |
| e2rt | dym:reviewRT/B/cw_badinput/e2rt | 700 (3 580 000–3 580 699) | **700** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 700 |
| e2rt | dym:reviewRT/B/cw_error/e2rt | 700 (3 580 000–3 580 699) | **699** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 700 |
| e2rt | dym:reviewRT/B/cw_full/e2rt | 700 (3 580 000–3 580 699) | **700** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 700 |
| e2rt | dym:reviewRT/B/cw_interrupted/e2rt | 700 (3 580 000–3 580 699) | **700** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 700 |
| e2rt | dym:reviewRT/B/cw_partial/e2rt | 3 (3 580 000–3 580 002) | **3** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 11 |
| e3 | dym:reviewE3/B/cw_badcal/e3 | 18600 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov)) | **1486** — stable-binary-pf1.00-n1000-MNQ s 4370002; stable-binary-pf1.00-n1000-MNQ s 4370003; stable-binary-pf1.00-n1000-MNQ s 4370004 | 18600 |
| e3 | dym:reviewE3/B/cw_full/e3 | 18600 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov)) | **1486** — stable-binary-pf1.00-n1000-MNQ s 4370002; stable-binary-pf1.00-n1000-MNQ s 4370003; stable-binary-pf1.00-n1000-MNQ s 4370004 | 18600 |
| e3 | dym:reviewE3/B/cw_orphan/e3 | 18600 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov)) | **1486** — stable-binary-pf1.00-n1000-MNQ s 4370002; stable-binary-pf1.00-n1000-MNQ s 4370003; stable-binary-pf1.00-n1000-MNQ s 4370004 | 18600 |
| e3 | dym:reviewE3/B/cw_partial/e3 | 18500 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+121 blokov)) | **1486** — stable-binary-pf1.00-n1000-MNQ s 4370002; stable-binary-pf1.00-n1000-MNQ s 4370003; stable-binary-pf1.00-n1000-MNQ s 4370004 | 18500 |
| e3 | dym:reviewE3/B/cw_valid/e3 | 18600 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov)) | **1486** — stable-binary-pf1.00-n1000-MNQ s 4370002; stable-binary-pf1.00-n1000-MNQ s 4370003; stable-binary-pf1.00-n1000-MNQ s 4370004 | 18600 |
| pilot | pilot2 | 46 (0–39, 10 000–10 005) | **2403** — degrade-binary-pf1.25-n600-MNQ s 0; degrade-binary-pf1.25-n600-MNQ s 1; degrade-binary-pf1.25-n600-MNQ s 2 | 46 |
| pilot | dym:calw/pilot2 | 14 (0–1, 4, 6–8, 10, 13–15, 19 … (+2 blokov)) | **11** — null-binary-pf0-n150-MNQ s 0; null-binary-pf0-n150-MNQ s 1; null-binary-pf0-n2000-MNQ s 6 | 34 |
| pilot2 | dym:calw/pilot2 | 16 (0–1, 4, 6–8, 10, 13–15, 19 … (+3 blokov)) | **18** — null-binary-pf0-n150-MNQ s 0; null-binary-pf0-n150-MNQ s 1; null-binary-pf0-n2000-MNQ s 6 | 36 |
| dym:cw/e0 | dym:e2b/work/e2 | 2 (3 500 000–3 500 001) | **0** | 9 |
| dym:cw/e0 | dym:repwork/e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 75 |
| dym:cw/e0 | dym:reviewE0B/snap/confirm_alt | 0 (—) | **0** | 1 |
| dym:cw/e0 | dym:reviewE1R/B/cw/e1 | 1165 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 038, 3 500 040–3 500 051, 3 500 054–3 500 058, 3 500 060–3 500 063 … (+71 blokov)) | **0** | 1165 |
| dym:cw/e0 | dym:smoke_e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 75 |
| dym:cw/e0 | dym:w/e2 | 1 (3 500 136) | **0** | 11 |
| dym:e2b/work/e2 | dym:repwork/e1 | 2 (3 500 000–3 500 001) | **0** | 2 |
| dym:e2b/work/e2 | dym:reviewE1R/B/cw/e1 | 2 (3 500 000–3 500 001) | **0** | 2 |
| dym:e2b/work/e2 | dym:smoke_e1 | 2 (3 500 000–3 500 001) | **0** | 2 |
| dym:e3_smoke/e3 | dym:reviewE3/C/cw/e3 | 7 (4 900 500–4 900 506) | **7** — stable-binary-pf1.00-n1000-MNQ s 4900502; stable-binary-pf1.00-n150-MNQ s 4900500; stable-binary-pf1.30-n1000-MNQ s 4900503 | 7 |
| dym:repwork/e1 | dym:reviewE1R/B/cw/e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 60 |
| dym:repwork/e1 | dym:smoke_e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 60 |
| dym:reviewE1R/B/cw/e1 | dym:smoke_e1 | 60 (3 500 000–3 500 002, 3 500 004–3 500 021, 3 500 023–3 500 031, 3 600 000–3 600 029) | **0** | 75 |
| dym:reviewE1R/B/cw/e1 | dym:w/e2 | 1 (3 500 136) | **0** | 8 |
| dym:reviewE3/B/cw_badcal/e3 | dym:reviewE3/B/cw_full/e3 | 18600 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov)) | **18600** — stable-binary-pf1.00-n1000-MNQ s 4360002; stable-binary-pf1.00-n1000-MNQ s 4360003; stable-binary-pf1.00-n1000-MNQ s 4360004 | 18600 |
| dym:reviewE3/B/cw_badcal/e3 | dym:reviewE3/B/cw_orphan/e3 | 18600 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov)) | **18600** — stable-binary-pf1.00-n1000-MNQ s 4360002; stable-binary-pf1.00-n1000-MNQ s 4360003; stable-binary-pf1.00-n1000-MNQ s 4360004 | 18600 |
| dym:reviewE3/B/cw_badcal/e3 | dym:reviewE3/B/cw_partial/e3 | 18500 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+121 blokov)) | **18500** — stable-binary-pf1.00-n1000-MNQ s 4360002; stable-binary-pf1.00-n1000-MNQ s 4360003; stable-binary-pf1.00-n1000-MNQ s 4360004 | 18500 |
| dym:reviewE3/B/cw_badcal/e3 | dym:reviewE3/B/cw_valid/e3 | 18600 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov)) | **18600** — stable-binary-pf1.00-n1000-MNQ s 4360002; stable-binary-pf1.00-n1000-MNQ s 4360003; stable-binary-pf1.00-n1000-MNQ s 4360004 | 18600 |
| dym:reviewE3/B/cw_full/e3 | dym:reviewE3/B/cw_orphan/e3 | 18600 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov)) | **18600** — stable-binary-pf1.00-n1000-MNQ s 4360002; stable-binary-pf1.00-n1000-MNQ s 4360003; stable-binary-pf1.00-n1000-MNQ s 4360004 | 18600 |
| dym:reviewE3/B/cw_full/e3 | dym:reviewE3/B/cw_partial/e3 | 18500 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+121 blokov)) | **18500** — stable-binary-pf1.00-n1000-MNQ s 4360002; stable-binary-pf1.00-n1000-MNQ s 4360003; stable-binary-pf1.00-n1000-MNQ s 4360004 | 18500 |
| dym:reviewE3/B/cw_full/e3 | dym:reviewE3/B/cw_valid/e3 | 18600 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov)) | **18600** — stable-binary-pf1.00-n1000-MNQ s 4360002; stable-binary-pf1.00-n1000-MNQ s 4360003; stable-binary-pf1.00-n1000-MNQ s 4360004 | 18600 |
| dym:reviewE3/B/cw_orphan/e3 | dym:reviewE3/B/cw_partial/e3 | 18500 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+121 blokov)) | **18500** — stable-binary-pf1.00-n1000-MNQ s 4360002; stable-binary-pf1.00-n1000-MNQ s 4360003; stable-binary-pf1.00-n1000-MNQ s 4360004 | 18500 |
| dym:reviewE3/B/cw_orphan/e3 | dym:reviewE3/B/cw_valid/e3 | 18600 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+122 blokov)) | **18600** — stable-binary-pf1.00-n1000-MNQ s 4360002; stable-binary-pf1.00-n1000-MNQ s 4360003; stable-binary-pf1.00-n1000-MNQ s 4360004 | 18600 |
| dym:reviewE3/B/cw_partial/e3 | dym:reviewE3/B/cw_valid/e3 | 18500 (4 300 000–4 300 399, 4 301 000–4 301 099, 4 302 000–4 302 099, 4 303 000–4 303 099, 4 304 000–4 304 099, 4 305 000–4 305 099 … (+121 blokov)) | **18500** — stable-binary-pf1.00-n1000-MNQ s 4360002; stable-binary-pf1.00-n1000-MNQ s 4360003; stable-binary-pf1.00-n1000-MNQ s 4360004 | 18500 |
| dym:reviewRT/B/cw_badinput/e2rt | dym:reviewRT/B/cw_error/e2rt | 700 (3 580 000–3 580 699) | **699** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 700 |
| dym:reviewRT/B/cw_badinput/e2rt | dym:reviewRT/B/cw_full/e2rt | 700 (3 580 000–3 580 699) | **700** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 700 |
| dym:reviewRT/B/cw_badinput/e2rt | dym:reviewRT/B/cw_interrupted/e2rt | 700 (3 580 000–3 580 699) | **700** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 700 |
| dym:reviewRT/B/cw_badinput/e2rt | dym:reviewRT/B/cw_partial/e2rt | 3 (3 580 000–3 580 002) | **3** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 11 |
| dym:reviewRT/B/cw_error/e2rt | dym:reviewRT/B/cw_full/e2rt | 700 (3 580 000–3 580 699) | **699** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 700 |
| dym:reviewRT/B/cw_error/e2rt | dym:reviewRT/B/cw_interrupted/e2rt | 700 (3 580 000–3 580 699) | **699** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 700 |
| dym:reviewRT/B/cw_error/e2rt | dym:reviewRT/B/cw_partial/e2rt | 3 (3 580 000–3 580 002) | **3** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 11 |
| dym:reviewRT/B/cw_full/e2rt | dym:reviewRT/B/cw_interrupted/e2rt | 700 (3 580 000–3 580 699) | **700** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 700 |
| dym:reviewRT/B/cw_full/e2rt | dym:reviewRT/B/cw_partial/e2rt | 3 (3 580 000–3 580 002) | **3** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 11 |
| dym:reviewRT/B/cw_interrupted/e2rt | dym:reviewRT/B/cw_partial/e2rt | 3 (3 580 000–3 580 002) | **3** — stable-binary-pf1.50-n1000-MNQ s 3580000; stable-binary-pf1.50-n1000-MNQ s 3580001; stable-binary-pf1.50-n1000-MNQ s 3580002 | 11 |

## 3. Korene SeedSequence


