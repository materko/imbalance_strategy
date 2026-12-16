# 25 — Diagnostika L: 11 proti 12 radom, deduplikácia pred korekciou, sila podľa TF (16. 12. 2026)

**Stav:**
- **Dodatočná diagnostika existujúcich výsledkov L mimo preregistrácie**, schválená v bode 8 pokynu zo 16. 12. 2026.
- Počíta sa len z uložených štatistík [15_l_diag.json](15_l_diag.json). Dáta sa nečítali znova, trezor ani register
  sa neotvorili.
- Tabuľky: [25_L_DEDUP_report.md](25_L_DEDUP_report.md), skript [25_l_dedup.py](25_l_dedup.py).
- Žiadny TF od 2m do 4h sa z budúceho výskumu nevylučuje.

## 1. Prečo raz 11 a raz 12 radov

- **Číslo 11 bolo v priebežnej poznámke** počas behu E2 (15. 12. večer), napísané hneď po prvom výpise tabuľky
  18 hypotéz. **Kópie som tam zrátal odhadom z tabuľky, nie výpočtom.** Do žiadneho dokumentu sa to nedostalo.
- **Číslo 12 počíta skript** [20_dodatocne.py](20_dodatocne.py) podľa kľúča (trh, TF, n, ρ₁ na 9 miest).
  Teraz som ho overil **úplným odtlačkom radu** (trh, TF, n, ρ₁, ρ₂, ρ₅, ρ₁ a ρ₂ |PnL|, šikmosť, špicatosť):
  - aj tak je to **12**, aj keď sa z kľúča vynechá trh;
  - kópie sú es-m2 (3×), 6e-m2 (2×), mgc-m2 (2×), mnq-ema821 (2×) a es-lliq (2×), takže 18 − 6 = 12.
- **Správne je 12.** Číslo 11 vyjde len pri inej otázke:
  - rady len na 1m–15m, bez btc-aosretest na 1h;
  - alebo rady, ktoré prejdú BH **po** deduplikácii (§ 3).
- Priebežná poznámka bola chyba počítania, nie iná definícia.

## 2. Duplicitné rady v celej diagnostike

- **Z 830 analyzovaných hypotéz je len 675 rôznych radov obchodov.**
  - 107 skupín má kópie, nadbytočných kópií je 155;
  - veľkosti skupín: 65 dvojíc, 37 trojíc, 4 štvorice, 1 pätica.
- Kópie vznikajú tam, kde má hypotéza viac záznamov s tými istými obchodmi: `-k17`, `-p16`, legacy kópie na tom
  istom trhu a profile.
- **Najviac ich je na krátkych TF:**
  - 1m: 26 hypotéz, 11 radov;
  - 3m: 50 hypotéz, 21 radov;
  - 5m: 146 hypotéz, 84 radov;
  - 1h a 4h majú takmer každú hypotézu ako samostatný rad.

## 3. BH po odstránení duplicít (pred korekciou)

| TF | hypotéz | rôznych radov | ρ₁ > 0, BH cez 830 (hypotéz) | **ρ₁ > 0, BH po deduplikácii (radov)** | % radov | ρ₁ < 0 | Bonferroni po deduplikácii |
|---|---|---|---|---|---|---|---|
| 1m | 26 | 11 | 7 | **3** | 27,3 | 0 | 3 |
| 3m | 50 | 21 | 0 | **0** | 0 | 0 | 0 |
| 5m | 146 | 84 | 7 | **5** | 6,0 | 0 | 4 |
| 15m | 96 | 69 | 3 | **2** | 2,9 | 0 | 2 |
| 30m | 3 | 1 | 0 | 0 | 0 | 0 | 0 |
| 1h | 252 | 243 | 1 | **1** | 0,4 | 0 | 0 |
| 4h | 257 | 246 | 0 | **0** | 0 | 0 | 0 |
| **spolu** | **830** | **675** | **18** | **11** | **1,6** | **0** | **9** |

- **Pri BH sa deduplikácia prejaví dvojako:**
  - kópie prestanú nafukovať počet nálezov (18 hypotéz → 12 radov);
  - m klesne z 830 na 675, ale prah BH klesne tiež (1,08·10⁻³ → 8,15·10⁻⁴), lebo je menej nálezov.
- **Výsledok: 11 radov.** Vypadne `mgc-aospowerhour` (5m, ρ₁ 0,115, p 9,2·10⁻⁴), ktorý bol tesne nad prahom.
- **Závery diagnostiky sa nemenia:**
  - kladná závislosť je preukázaná prevažne na 1m–15m (10 z 11 radov) a raz na 1h;
  - zápornú nemá žiadny rad;
  - rozdelenie ρ₁ podľa TF ostáva, kópie majú rovnakú hodnotu ako predloha.

## 4. Sila testu podľa TF

| TF | medián n | MDE 80 %, α 0,05 | MDE 80 %, prah BH | sila pri ρ₁ 0,10 (α / BH) | radov so silou ≥ 80 % pri ρ₁ 0,10 (BH) |
|---|---|---|---|---|---|
| 1m | 2 523 | 0,056 | 0,083 | 1,00 / 0,95 | 55 % |
| 3m | 1 403 | 0,075 | 0,112 | 0,96 / 0,65 | 38 % |
| 5m | 955 | 0,091 | 0,136 | 0,87 / 0,40 | 29 % |
| 15m | 881 | 0,094 | 0,141 | 0,84 / 0,35 | 26 % |
| 1h | 667 | 0,108 | 0,162 | 0,73 / 0,22 | 16 % |
| 4h | 188 | 0,205 | **0,306** | 0,28 / **0,02** | **0 %** |

MDE je najmenšie ρ₁, ktoré test zistí s pravdepodobnosťou 80 %.

- **Schopnosť odhaliť autokoreláciu klesá s TF, lebo klesá počet obchodov.** Na 4h zistí BH len ρ₁ ≥ 0,31.
  ρ₁ 0,10 tam nezistí takmer nikdy (2 %), aj keby ho mali všetky rady.
- **„0 preukázaných“ na 4h a 3m preto neznamená „bez závislosti“.**
  - Na 4h je to nedostatok sily.
  - Na 3m je sila stredná a medián ρ₁ 0,005 je nízky, takže tam je absencia závislosti dôveryhodnejšia.
- Podiel preukázaných na TF **nie je odhad podielu radov so závislosťou.** Je to súčin skutočného podielu a sily.
  Nedá sa porovnávať medzi TF bez ohľadu na n.
- **Dôsledok pre E1H a E3:**
  - závislosť v simulácii sa nastaví z diagnostiky (ρ₁ až ≈ 0,10–0,28 pri 1m–15m);
  - pri nízkofrekvenčných TF sa použije rovnaký rozsah ρ₁, nie „nula“, lebo L ju tam nevie vylúčiť;
  - E3 zachová nízkofrekvenčné stratégie a všetky TF 2m–4h.
