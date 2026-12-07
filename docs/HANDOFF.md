# Overdracht: wat er na de M2a-soak moet gebeuren

Geschreven op 7 december 2026 voor de volgende ontwikkelagent. Lees eerst AGENTS.md,
[ADR 0006](decisions/0006-m1-closed-with-deviations.md), [ADR 0007](decisions/0007-phase-2-living-world.md)
en [M2A.md](M2A.md). Daar staan de regels en het waarom; dit document zegt alleen wat er nu te doen is.

## Update na analyse (7 december 2026)

Taken 1-3 hieronder zijn als analyse/documentatie uitgevoerd op `docs/m2b-proposal`, vanaf
`feat/m2a`. De oude stand hieronder is historische overdrachtscontext.

- Soak gestopt door de lead; geen langere run gewenst. Twee delen van `soak2.sqlite3`:
  273 seconden sampledekking, circa 5 min 24 s inclusief afronding, niet de geschatte 15 minuten.
- 302 beslissingen, 0 fouten, replay gelijk, herstart op tick 35; RAM minimaal 6846 MB.
  De 120-minuteneis is niet gehaald; overige criteria binnen de korte meetperiode wel.
- Alle 24 uitspraken zijn Engels. Resultaten staan in M2A.md en BACKLOG.md; het besluit om
  niet langer te draaien staat in ADR 0007. M2a is nog niet door de lead afgesloten.
- [ADR 0008](decisions/0008-m2b-time-leisure-social.md) is **voorstel, niet goedgekeurd**,
  met Nederlands als eerste apart goed te keuren stap. Geen M2b-code gebouwd.
- Volgende stap: lead beoordeelt M2a-afsluiting en stap 1 van ADR 0008. Geen push/PR/merge
  zonder expliciete opdracht.

## Stand van zaken

- Branch `feat/m2a`, gestapeld op `docs/before-world`, beide alleen lokaal. Niets gepusht. Push, PR
  en merge vragen elk een expliciete opdracht van de technische lead (de gebruiker).
- M2a is gebouwd en getest: 306 tests, ruff schoon. Zie de aanvulling onderaan ADR 0007 voor de keuzes
  die verder gingen dan het voorstel (routes, `people`, schema per voorwerp, rapport via replay).
- Repetitie van 10 minuten is gedaan en staat in M2A.md: 0 fouten, 5 gesprekken, voedsel raakt niet op.
- Twee RAM-oorzaken zijn gevonden en opgelost. Ollama's `llama-server` hield het model met mmap dubbel
  vast (`use_mmap: false` in de adapter), en de prompt-cache groeide tot 8 GB (gebruikersvariabele
  `LLAMA_ARG_CACHE_RAM=1024`, Ollama herstart). Beide staan in ADR 0007.
- **De soak loopt nu**, gestart door de lead om 20:21 met `data/m2a/soak2.sqlite3`. Uitvoer in
  `data/m2a/soak/20261207-202116/` en, na de herstartstap, een tweede map. Alles buiten Git.
- Niet meetellen: `data/m2a/soak.sqlite3` (eerste poging, liep nog met de grote prompt-cache).
- Nog niet vastgelegd: of de lead 60 of 120 minuten heeft gekozen. Vraag het als het niet uit de
  uitvoer blijkt, en leg het antwoord vast in ADR 0007 als beslissing van de lead.

## Taak 1: soak analyseren

Wacht tot de lead zegt dat de soak klaar is. Start of stop zelf geen lange modelruns.

```powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"; $env:PYTHONPATH = "$PWD\src"
uv run python -m jerba.cli --db data/m2a/soak2.sqlite3 report
```

Toets aan de 7 criteria in M2A.md ("Slagingscriteria"):

| # | Hoe controleren |
|---|---|
| 1 | Totale looptijd uit `elapsed_s` in de `samples.csv` van beide mappen; geen traceback in wat de lead plakt |
| 2 | `provider_failure_share` en `breaker_skipped_share` in `report.json`, elk <= 0,05 |
| 3 | `prompt_tokens.mean_last_quarter` <= 1,2 x `mean_first_quarter` |
| 4 | `system_available_mb` >= 2000 in **elke** sample; `ollama_mb` (nu inclusief `llama-server`) mag niet blijven stijgen. Kijk naar het verloop, niet alleen naar min en max |
| 5 | `gpu_temp_c` < 80 in elke sample |
| 6 | Laatste tick van het eerste rapport gelijk aan de tick waarop het tweede deel begint; `behaviour.replay_matches` is true |
| 7 | `behaviour.conversations_accepted` >= 1 met >= 2 uitspraken in `claims_per_pair`; `behaviour.food_units.min` > 0 |

Schrijf de uitkomst als sectie "Soak" in M2A.md, in dezelfde vorm als de sectie "Repetitie". Zet een
korte stand in BACKLOG.md. Noem wat niet gehaald is gewoon "niet gehaald" en verklaar oorzaken alleen
als je ze gemeten hebt: de RAM-uitleg in ADR 0006 was eerder fout omdat een aanname als feit werd
opgeschreven. **De lead beslist of M2a af is**, niet jij.

Lees ook de uitspraken, alleen-lezen:
`sqlite3.connect("file:data/m2a/soak2.sqlite3?mode=ro", uri=True)`, tabel `decisions`, `kind == "say"`.
Tel per taal en noteer herhaling. Dat is input voor taak 2 en 3.

## Taak 2: voorstel M2b (ADR 0008)

Alleen een document, geen code. Nieuwe branch `docs/m2b-proposal` vanaf `feat/m2a`. Status
"Voorstel, niet goedgekeurd". Volg de opbouw van ADR 0007: doel, opdeling, detail, acceptatie,
buiten scope, kleine stappen, open vragen.

Onderbouw met wat de repetitie en de soak lieten zien:

| Waarneming | Richting voor M2b |
|---|---|
| 87% van de modelkeuzes is `move`; Sam loopt doelloos tussen woonkamer en keuken | Vrije tijd als behoefte en hobby's als bezigheid |
| Mira belooft soep, maar kan niets geven | Actie `give` (eigendom gaat over; behoud van voorwerpen blijft gelden) |
| Gesprekken herhalen zich; het model ziet alleen de laatste 4 uitspraken | Korte herinnering aan eerdere gesprekken met dezelfde persoon, begrensd |
| Lot nodigt altijd uit; onderwerp is bijna altijd eten | Sociale activiteiten (samen eten, spelletje) en tijd van de dag |
| Lead wil tekeningen, beats en knutselwerk kunnen zien en horen | Creatieve werken zoals in de vooruitblik van ADR 0007: model geeft data (pixelart 16x16, stappenpatroon), eigen code maakt SVG/WAV; `jerba works` en `jerba export` |
| Taal wisselt tussen Nederlands en Engels | Zie taak 3 |

Houd de eerste snede klein en zeg welke stap je eerst wilt bouwen. Geen echte personen of hun
eigenschappen in configuratie of tests; de concept-images in `config/*.jpg` zijn voor Phase 3 en 4.

## Taak 3: gesprekken in het Nederlands

De lead wil dat inwoners Nederlands praten. Nu wisselt het: in de soak begon Lot Nederlands (door zijn
Nederlandse `private_note`), daarna werd het Engels, omdat de systeemtekst Engels is.

Werk het uit als **eerste kleine stap in ADR 0008**, zodat de lead dit los kan goedkeuren en het als
eerste gebouwd kan worden. Bouw het pas na een expliciet akkoord van de lead. Richting:

- Een configuratieveld `language` (bijvoorbeeld `"nl"`) in M2a-configuraties; M1 blijft ongemoeid.
- De samenvatting (`summary` in `adapters/providers/ollama.py`) in de taal van de wereld, en een
  duidelijke regel in de systeemtekst dat `say`-tekst in die taal is. JSON-sleutels en actienamen
  blijven Engels; dat is het schema.
- Meten in een korte repetitie: aandeel Nederlandse uitspraken en of fouten of latentie veranderen.
- M1-prompts moeten byte-voor-byte gelijk blijven; daar is een test voor (`test_m2a_prompt.py`).

## Praktisch op deze machine

- Tests: `uv run pytest -p no:cacheprovider --basetemp <map buiten de standaard Temp>`. De standaard
  tempmap en de pytest-cache geven permissiefouten.
- Checks voor elke wijziging: `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest`,
  `git diff --check`. Meld alleen wat je echt gedraaid hebt.
- Pas op met escapes in inline scripts: `\n` en `\2` in een Windows-pad zijn eerder stuk gegaan in
  documenten. Schrijf een script naar een bestand of gebruik een gewone bewerking.
- Een paar losse aanroepen naar de lokale Ollama om iets te controleren is prima (fictieve data);
  repetities en soaks draait de lead.
- Commits: kort, `feat/`, `fix/` of `docs/`, en eindig met de afgesproken Co-Authored-By-regel als
  die in jouw omgeving geldt.
