# 63_B — úlohy z MAC_MINI_POTREBUJEM.md priamo na Mac mini (4. 12. 2026, Inžinier B)

HEAD `866cf1383`, nič necommitnuté, nič sa neposielalo, ladenie/trezor/rok A/publikovaný test nespustené, hub ani nas-win11 nedotknuté.

## 1. base_noa / base_noaes vs ZAKLAD
- `docs/merania/2026-12-04-noa-base-vs-zaklad.md`: `load_profile` (freqtrade aj multicharts), 35 polí `asdict`.
- `base_noa.json` = bajtovo `noa/configs/mnq_databento_5m.json`; ani jeden profil nemá parameter → všade defaulty kódu.
- Rozdiely 0 voči noa ZAKLAD_MNQ, noanet ZAKLAD_MNQ, base_noaes voči noaes/noa/noanet ZAKLAD_ES. Len `_title`, `_comment`, `_timerange`.
- Záver: noa-clanok sa neruší, krok 3 môže ísť (rozhodne C / používateľ).

## 2. legacy-all
- Dry run: scratch `legacy_all.txt` (112 riadkov), `legacy_counts.json`, `legacy_check.txt`.
- Zmena kódu: `tester/register.py` `legacy_all` číta históriu raz pre všetky rodiny (predtým `history_n` za každú
  rodinu → prvý beh po 14 min nedobehol; teraz 26 s). Výsledok rovnaký (per-key filter tých istých kanonických kľúčov).
- Počty: N 1 850 158 = história 29 568 + automat 1 820 590; legacy_counts spolu 1 897 091; noa gl 37 700 sedí s 05_B.
- **`--write` NESPUSTENÝ** (append raz na hypotézu, nevratné), dve námietky na C:
  - (a) rodina len cez `base_key` → trhové kópie (`logic_of`, napr. noaes, noabtc, flashorbbtc) sú samostatné
    `legacy-<kópia>`; docstring aj SMERNICA 3a.6 chcú celú rodinu. `base_key`+`logic_of` = 48 rodín, ale `logic_of`
    spája aj ibsentry→ibs, vwaporb→orb (REGISTER.md vedie ibsentry zvlášť) → treba rozhodnúť pravidlo.
  - (b) `ibret`, `ibretmgc`, `ibretmym`, `nyva`, `va80` (46 501 pokusov) nemajú stratégiu v registri → nezapočítané.
- Zmrazenie (§3.2 = commit snímky automatu): `glsearch.py` (GROUPS zhodné, novší docstring/rok A z registra),
  `gldash.py` a 66 `base_*.json` → `docs/audity/2026-11-27-smernica-v2/nightsearch_kod/` (+`profily/`). Čaká na commit.

## 3. gl_paused, dash/V2_cakam
Obe existujú (27. 11.), nič nezapnuté.

## 4. Dokumenty
POKRACOVANIE §0.3, §2.3, §3.2 doplnené; MAC_MINI_POTREBUJEM označené ako vybavené 4. 12. (s výhradou legacy --write).

## Kontroly
`ruff check .` OK; `pytest tester/tests/test_register*.py` 33 passed.

## Čo nešlo
`legacy-all --write` — zadržaný kvôli (a), (b). Kontrola „na hube nebeží nič“ nerobená (zákaz dotyku hubu).

## Kolo 2 (po 64_A)
- A2: správne číslo pokusov bez rodiny v kole 1 je **76 501** (ibret 7 808, ibretmgc 6 936, ibretmym 7 561, nyva 14 232,
  va80 39 964); 46 501 v kole 1 bola chyba. Opravené v POKRAČOVANIE §3.2.
- A4: `tester/register.py` `_family_parent` + `family_root()` (base_key, inak logic_of len so `spec.market`, inak kľúč;
  rekurzívne, aliasy cez canonical_key) — používa ho `legacy_all` aj `_family`. `ibsentry`/`vwaporb` už nespadajú pod ibs/orb.
- A5/A6: `DELETED_FAMILIES` (nyva 6c8109696; ibret, ibretmgc, ibretmym, ibretnet 39bdf1379; va80, va80net b334c0905;
  intraday 910335f5a; orbgap, bsprofile, eodmom, uzlyprofilu, pp_test len v archíve behov — našiel ich sken archívu).
  Kľúče idú do rodín aj do `history_n` (jedno volanie). `legacy_all(report=)` vráti `outside_families`; `--write`
  s kľúčom automatu mimo rodín skončí chybou; CLI vypíše „kľúče automatu mimo rodín“.
- A3: testy `test_family_root_pravidlo` (noanet, noaes, ibsentry, vwaporb, sdeur, spravy + nyvaes, ibretmgc, alias)
  a `test_legacy_all_historia_raz_a_zmazane` (malý runs_dir, alias ibsninja→ibsnet, history_n 1×, = volanie po rodinách).
- A7: v POKRAČOVANIE §3.2 poznámka, že snímka nightsearch_kod = stav 4. 12. (27. 11. je v gite); povedať aj v commite.
- Suchý beh (scratch `legacy_all_k2.txt`): 60 rodín, N 1 926 738 = história 29 647 + automat 1 897 091,
  legacy_counts 1 897 091 → rozdiel 0, kľúče mimo rodín žiadne, žiadna legacy-* hypotéza nemá riadok source: legacy.
  legacy-noa 110 599 (11 kľúčov vrátane noaes/noabtc/…), legacy-nyva 33 900, legacy-ibret 22 344, legacy-va80 39 973.
- `ruff check .` OK, `pytest tester/tests/test_register*.py` 35 passed. `--write` nespustený (čaká na C). Necommitnuté.

## Kolo 3 (po 65_C)
- `DELETED_FAMILIES` + ibretmgcnet, ibretmymnet → ibret (39bdf1379), nyvashape → nyva (4929f9510).
- C1: `LEGACY_STATE_FILES`; `legacy_all(write=True)` odmietne zápis, keď v state-dir chýba niektorý z gl/hyper/wr/rr
  stavových súborov alebo automat dá 0 pokusov (`RegisterError`, nič sa nezapíše). Test
  `test_legacy_all_write_odmietne_prazdny_stav`.
- Suchý beh `--state-dir .nightsearch/archiv_pred_V2` (scratch `legacy_all_k3.txt`) proti `legacy_all_k2.txt`: všetky N
  zhodné (60 rodín, 1 926 738); líši sa len zoznam kľúčov legacy-ibret (+ibretmgcnet, ibretmymnet) a legacy-nyva (+nyvashape).
- ruff OK, pytest test_register* 36 passed. `--write` nespustený, necommitnuté.
