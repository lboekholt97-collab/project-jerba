# Overdracht na M2b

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

M2c-tegels en latere fases zijn **niet goedgekeurd**. Eerst een volgende opdracht van de
lead; geen automatische uitbreiding naar graphics, echte profielen, economie of vrije constructie.

Checks op deze machine: `uv run ruff check .`, `uv run ruff format --check .`,
`uv run pytest -p no:cacheprovider --basetemp data/<nieuwe-map>`, `git diff --check`.
Er zijn 349 tests geslaagd; standaard Temp en pytest-cache hebben permissieproblemen.
