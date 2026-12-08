# Overdracht na M3a

De lead heeft op 8 december 2026 opdracht gegeven voor de lokale M3a-kijker.
De implementatie staat op `feat/m3a-observer` en is klaar voor beoordeling door de lead.
Start de simulatie en de browserkijker volgens [M3A.md](M3A.md). De kijker leest dezelfde
SQLite-database via een afzonderlijk proces. De volgende stap is de kijker beoordelen
met de criteria uit [ADR 0010](decisions/0010-phase3-observer-proposal.md).

## Historische overdracht na M2c

Bijgewerkt op 8 december 2026. De lead heeft de vier M2c-implementatiestappen uit commit
`f19b395` op 8 december opgedragen. Die autorisatie staat in
[ADR 0009](decisions/0009-m2c-tile-movement-proposal.md). De lead heeft M2c daarna geaccepteerd
met de wijziging dat inwoners elkaar niet blokkeren: de simulatie is belangrijker.

- M2c is gebouwd op `feat/m2c`; wijziging op `fix/m2c-pass-through`. Nieuwe fixture: versie
  `m2c`, expliciete `rules_version: m2c-2`, uitsluitend headless.
- Nieuwe fictieve fixture `config/m2c_demo.json`; begin met een nieuwe database.
- Grids, posities, vaste BFS-volgorde, lopen per tick, toegangscontrole bij oversteken en
  atomair herstel/replay zijn geïmplementeerd. Inwoners mogen dezelfde tegel delen; alleen
  statische obstakels en toegangsrechten begrenzen lopen. Oude `m2c-1`-databases behouden
  de oorspronkelijke botsingsregels en blijven replaybaar. Start voor de wijziging een nieuwe database.
- De beheerderterminal toont kamer, coördinaten, lopende bestemming en bewegingsuitkomst.
- Handleiding, exacte regels, bewijs en beperkingen: [M2C.md](M2C.md).
- Checks na de wijziging: Ruff lint/format en diff-controle geslaagd, 385 tests geslaagd;
  34 M2c-tests inclusief harde procesexit, dubbele requests en 1.000 mockbeslissingen/replay.
  Nieuwe CLI-proef: 80 beslissingen + heropenen en 20 hervatten, replay gelijk op tick 83;
  50 aankomsten, geen wachtende of mislukte bewegingen. Oude demo's blijven exact replaybaar.
- Volgende voorstel: een kleine lokale visuele observer, zie
  [ADR 0010](decisions/0010-phase3-observer-proposal.md). Push/merge en Phase 3-implementatie
  zijn niet geautoriseerd.
  De onderstaande M2b-meetgrenzen blijven gelden; M2c voegt geen echte-modelsoak toe.

## Historische overdracht na M2b

Bijgewerkt op 7 december 2026. Lees AGENTS.md, PROJECT_PLAN.md, docs/PHASE_0.md en
[ADR 0008](decisions/0008-m2b-time-leisure-social.md) voor de autorisatie en invarianten.

## Wat is uitgevoerd

- M2a-soak geanalyseerd: 273 seconden sampledekking over twee delen, herstart op tick 35,
  replay gelijk, 0 fouten, vrij RAM minimaal 6846 MB. De lead wil niet langer draaien.
  De twee-uurs-eis is niet gehaald; zie M2A.md en ADR 0007.
- Alle zes stappen van M2b zijn op opdracht van de lead ge?mplementeerd: Nederlands,
  geven, tijd/vrije tijd, gesprekshistorie, samen eten, tekenen/beats/knutselen en export.
- Nieuwe wereldversie m2b-1, nieuwe database nodig. Bestaande M1/M2a-werelden blijven werken.
- Zie [M2B.md](M2B.md) voor commando's, exacte grenzen, tests en modelmetingen.
- Echte-modelvoorbeelden: `data/m2b/atelier/index.html` (buiten Git), met drie voltooide werken.
  De modellen maken eenvoudige blokvormen en stappenpatronen; dit zijn geen hoogwaardige assets.

## Gemeten beperkingen

- Taalproef: 24/24 Nederlands, geen fouten, maar p95 1732 ms is boven het oorspronkelijke
  doel van 1177,2 ms. Gesprekken herhalen en verzinnen nog feiten; claims blijven claims.
- De taal- en maaltijdproeven zijn voorbereide situaties. De atelierfixture zet inwoners
  thuis met materialen. Geen bewijs voor spontane variatie in lange autonome runs.
- Herinnering, werkvoorraad en modelaanroepen zijn begrensd. Werken staan in de kamer van
  de maker; geven/verplaatsen van unieke werken is geen actie in deze snede.
- Geen lange soak gedraaid; geen stilzwijgende acceptatie van alle oorspronkelijke meetdoelen.

## Git en volgende opdracht

De lead autoriseerde na M2b alle open branches naar main te brengen. De werkbranches
`docs/before-world`, `feat/m2a`, `docs/m2b-proposal` en `feat/m2b` vormen ??n keten;
??n merge van de tip neemt de hele keten mee. Oude M1-branches zijn al in main opgenomen.
Controleer altijd de actuele refs/status voor nieuwe Git-operaties. Deze leveringsopdracht
is geen algemene autorisatie voor latere merges of pushes.

Op dit historische M2b-checkpoint waren M2c-tegels en latere fases **niet goedgekeurd**.
Eerst een volgende opdracht van de lead; geen automatische uitbreiding naar graphics,
echte profielen, economie of vrije constructie.

Checks op deze machine: `uv run ruff check .`, `uv run ruff format --check .`,
`uv run pytest -p no:cacheprovider --basetemp data/<nieuwe-map>`, `git diff --check`.
Er zijn 349 tests geslaagd; standaard Temp en pytest-cache hebben permissieproblemen.
