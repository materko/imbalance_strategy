# Čo treba z Mac mini (zoznam na jedno poslanie, 1. 12. 2026)

> ✅ **Vybavené 4. 12. 2026** priamo na Mac mini (Inžinier B, `.nightsearch/kritika/63_B_mac_mini.md`), bez zipu a bez
> posielania: porovnanie `base_noa.json` / `base_noaes.json` je v
> [docs/merania/2026-12-04-noa-base-vs-zaklad.md](../../merania/2026-12-04-noa-base-vs-zaklad.md) (žiadny rozdiel v parametroch),
> `legacy-all` overené bez zápisu (`--write` čaká na súhlas C: kolo 2 zjednotilo rodiny a doplnilo zmazané
> stratégie, súčet sedí s `legacy_counts` — POKRAČOVANIE §3.2), `GROUPS` a profily automatu skopírované do
> `nightsearch_kod/` (čaká na commit),
> `gl_paused` a `dash/V2_cakam` existujú. Príkazy nižšie sú už len pre históriu.

Všetko sa zíde do jedného priečinka `~/pre_claude`. Ten pošli celý (zip). Nič sa tým nezapíše do registra ani do gitu.

## Príkazy (Terminal na Mac mini)

```sh
cd /Users/martin/IBS && git pull -q && git rev-parse HEAD
mkdir -p ~/pre_claude && git rev-parse HEAD > ~/pre_claude/head.txt
cp .nightsearch/base_noa.json .nightsearch/base_noaes.json ~/pre_claude/
ls -la .nightsearch .nightsearch/dash > ~/pre_claude/nightsearch_ls.txt 2>&1
.venv/bin/python -c "import json; from pathlib import Path; from tester.register import legacy_counts; print(json.dumps(legacy_counts(Path('.nightsearch')), indent=1, sort_keys=True))" > ~/pre_claude/legacy_counts.json
.venv/bin/python -m tester.register legacy-all > ~/pre_claude/legacy_all.txt 2>&1
cd ~ && zip -qr pre_claude.zip pre_claude && ls -la pre_claude.zip
```

`gl_state.json` má ~1 GB, takže predposledné dva príkazy bežia dlhšie. Samotný súbor neposielaj; stačia z neho počty.

## Na čo to je

| súbor | načo | čo z toho urobím |
|---|---|---|
| `base_noa.json` | T6 `noa-clanok`, **pred krokom 3**: porovnanie so `ZAKLAD_MNQ` | meranie do `docs/merania/`. Ak sa líši, `noa-clanok` sa zruší a ide nová hypotéza s parametrami článku |
| `base_noaes.json` | to isté pre `noaes` (ES) | len do toho istého porovnania |
| `legacy_counts.json`, `legacy_all.txt` | POKRAČOVANIE §3.2: legacy N všetkých rodín (história + gl/hyper/wr/rr) | `legacy-all --write` sa dá zapísať aj tu. Výpis z Mac mini overí, že sa počty zhodujú, potom commit a zmrazenie GROUPS |
| `nightsearch_ls.txt` | POKRAČOVANIE §0.3: existujú `gl_paused` a `dash/V2_cakam` (automat stojí)? | len kontrola, nič nemením |
| `head.txt` | na akom commite to bežalo | kontrola, že Mac mini mal aktuálny `main` |

## Mimo Mac mini (ak to máš)

- Kalendár makro správ 2010–2014 (CPI, NFP, FOMC…) pre SPRÁVY-jadro na ES. Bez neho je trezor ES 2010–14 bez okna
  správ (POKRAČOVANIE §8).
- Surový export Databento pre chýbajúce rolovania MYM, MGC, 6E a MNQ 2026-09-15 (`./bento-import.sh <export> --rolls-only`).
