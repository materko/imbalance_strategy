# Zóny repozitára: čo mení tester a čo je aplikácia

Testeri menia stratégie (aj tie, ktoré idú naživo, aj ich C# porty), smernicu a profily a púšťajú behy.
Platformu a framework (jadro, C# runtime, adaptéry platforiem, webapp, hub, automat smernice, `deploy/`) mení len
developer. Ktoré cesty patria testerovi, hovorí jediný súbor
[`tester/zones.json`](../tester/zones.json). Ten je sám aplikácia, takže si ho tester nerozšíri.

## Čo smie tester meniť

| cesta | čo to je |
|---|---|
| `tradebot/strategies/<key>/` | stratégia: kód, `SPEC`, profily v `configs/`, `platforms/`, C# port v `ports/`, `docs/`, testy v `tests/` |
| `docs/SMERNICA_TESTOVANIA.md` | smernica testovania |
| `tester/register/` | hlavičky hypotéz, pokusy, trezory |
| `tester/runs/`, `tester/sweeps/`, `tester/archive/`, `tester/analytics/` | história behov, mriežky, archív, analytiky |
| `tester/profiles/`, `docs/profily_archiv/` | vlastné profily, archív skúšaných profilov |
| `docs/merania/` | datované merania |
| `README.md`, len blok medzi `<!-- strategie:start -->` a `<!-- strategie:end -->` | tabuľka stratégií (`python -m tradebot.strategies.tables`) |

Všetko ostatné je platforma a framework: `tradebot/core/` (aj C# runtime `core/ports/csharp/`), `tradebot/adapters/`,
`tradebot/live/`, súbory priamo v `tradebot/strategies/` (registry, `base.py`), `tester/` okrem dát vyššie (webapp, hub,
automat smernice `tester/smernica/`), `deploy/`, `docker/`, príručky v `docs/`, `CLAUDE.md`, `.github/`.

Zmena stratégie, ktorá ide naživo, potrebuje tú istú zmenu v jej C# porte a paritu bar po bare
(`python -m tester.compare.csharp_parity`, docs/STRATEGIE.md). Zóny to nevynucujú — stráži to parita.

Zónu cesty povie `python -m tester.zones zone <cesta>…`.

Testy vlastnej stratégie patria do `tradebot/strategies/<key>/tests/` (s `__init__.py`, pytest ich nájde sám).
`tradebot/tests/` je aplikácia.

## Kto to stráži

| kde | čo robí | obísť sa dá? |
|---|---|---|
| Action [`tester-merge`](../.github/workflows/tester-merge.yml) | push do vetvy `tester/<meno>`: kontrola zón a lint (ruff, ESLint, C#). Ak prejde, zlúči zmenu do `main`, inak vypíše súbory mimo zón. | nie |
| pravidlo pre `main` na GitHube | do `main` pushuje len developer, deploy kľúč hubu a deploy kľúč Action | nie |
| git hook `pre-push` (`tester/githooks/`) | odmietne push zmeny mimo zón skôr, než ju odmietne GitHub | áno — je to pohodlie |
| hook Claude Code `PreToolUse` (`.claude/settings.json`) | v klone s rolou `tester` nedovolí nástrojom Edit/Write zapísať súbor aplikácie | áno — je to pohodlie |
| hook Claude Code `PreToolUse` `tester/datahook.py` (`.claude/settings.json`) | v každej role zastaví Read, Grep, Glob, Bash a PowerShell nad skladmi sviečok v `data/` (§19, [VYSKUM.md](VYSKUM.md)) | áno — je to pohodlie (napríklad `disableAllHooks` v `.claude/settings.local.json`) |

Lokálne hooky sa riadia rolou klonu (`.ibs-role` alebo `.tradebot-role`), ktorú si tester vie prepísať.
Strážcom je preto GitHub, nie klon.

Git hook zapne `python -m tester.zones install-hook` (`core.hooksPath = tester/githooks`). Inštalátor pre macOS
to robí sám, starší klon testera to spraví raz.

## Ako tester posiela zmeny

- **Dáta (behy, profily, register):** tlačidlo **Push** vo webapp. Kým je v `tester/zones.json`
  `"webapp_push": "main"`, ide priamo do `main`. S `"branch"` ide klon testera (rola iná než `developer`) do vetvy
  `tester/<meno>` (meno z gitu, bez diakritiky) a hlavička webapp ukáže `tester/<meno> → main`. Push vtedy pošle aj
  commity jeho stratégií a smernice, ale nie zmenu platformy alebo frameworku.
- **Stratégia, smernica:** commit a buď Push vo webapp (pri `"branch"`), alebo `git push origin HEAD:tester/<meno>`.
  Action ju zlúči do `main` do pár minút. Keď neprejde, GitHub pošle e-mail s odkazom na beh, kde sú súbory mimo zón.
- **Zmena platformy alebo frameworku:** opíše ju developerovi (issue, správa). Do vetvy testera nepatrí.

Beh spustený z klonu, v ktorom je necommitnutá zmena platformy alebo frameworku, nesie v `run.json` zoznam
`framework_dirty` a detail behu ukáže ⚠ — taký beh sa nedá zopakovať z commitu, ktorý nesie (`repo_version`).

## Zapnutie na GitHube

Kým sa nezapne, kontrola beží len lokálne a Action len zlučuje. Nastavuje developer:

1. **Deploy kľúč pre Action:** Settings → Deploy keys → nový kľúč so zápisom. Súkromný kľúč ide do
   Settings → Secrets → Actions ako `TESTER_MERGE_SSH_KEY`.
2. **Pravidlo pre `main`:** Settings → Rules → Rulesets → nové pravidlo pre `main`, „Restrict updates“
   a „Block force pushes“. Bypass dostane správca repozitára a deploy kľúče (hub, `TESTER_MERGE_SSH_KEY`).
3. **Push webapp do vetvy testera:** v `tester/zones.json` nastaviť `"webapp_push": "branch"` a pushnúť do `main`
   v tom istom čase ako pravidlo z bodu 2. Inak pravidlo zablokuje Push dát z webapp testera.
4. **Klony vývojárov** musia mať `.ibs-role` = `developer`, inak aj ich webapp pushne do `tester/<meno>`.
