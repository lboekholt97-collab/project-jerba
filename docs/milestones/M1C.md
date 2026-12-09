# M1c — lokale inferentie met Ollama en de soak

Goedgekeurd op 7 december 2026: [ADR 0004](../decisions/0004-m1c-local-inference.md).
Backlog: M1-5 (adapter, CLI, degradatie) en M1-6 (demo en soak).
Alles draait lokaal en kost geen geld: Ollama op `127.0.0.1`, geen cloud, geen account.
Inwoners krijgen alleen hun eigen observatie; het model stelt één actie voor en de engine
valideert die opnieuw. Er zijn geen tools, geen retries en maximaal 4096 tekens output.

## Wat is er nieuw

| Onderdeel | Gedrag |
|---|---|
| `--provider ollama` | Vraagt per besliskans één actie aan het model (`qwen3:8b` standaard) |
| Behoeftenbeleid | Urgente honger (>= 70, voedsel hier) en energie (<= 30) beslist de code zelf, zonder model en ook bij open breaker. Het model kiest alleen de rest |
| Schema | Het model krijgt per observatie alleen de nu mogelijke acties en doelen te zien; de engine controleert alles nogmaals |
| Foutafhandeling | Time-out (5 s verbinden, 30 s lezen), ongeldige JSON/actie, lege of te lange output, onbereikbaar, model ontbreekt: altijd één wachtactie |
| Circuit-breaker | 3 fouten achter elkaar: 8 ticks geen aanroepen; daarna één proefaanroep. Staat blijft bewaard bij herstart |
| Tokenbudget | `num_ctx` 4096, prompt hoogstens 3000 tokens (schatting 3 tekens/token), output 512. Te lang: oudste herinnering, dan oudste claim, alleen uit de prompt |
| Telemetrie | Per aanroep: reden, latentie, tokens, en bij een fout de afgewezen modeltekst. Alleen in jouw database, nooit in observaties |
| Pauze | `pause` / `resume` vanuit een tweede terminal |
| `soak` | Getimede run met resource-samples en rapport |

De providercall gebeurt buiten de databasetransactie. Daardoor werken `status`, `pause` en
`provider-status` ook terwijl het model nadenkt.

## Voorbereiding (eenmalig)

Ollama draait al en `qwen3:8b` en `qwen3:4b` staan geïnstalleerd. Ollama staat niet in je PATH;
dat is niet nodig, want `jerba` praat via HTTP met de lokale service.

```powershell
cd C:\project-jerba
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
$env:PYTHONPATH = "$PWD\src"
```

Zet voor de soak je pc op "nooit slapen" (netstroom), sluit games en andere zware GPU-programma's,
en gebruik bij een laptop de lader. Een slaapstand midden in de run telt als storing in de meting.

## Stap 1 — korte repetitie (ongeveer 5 minuten)

Doe dit altijd eerst. Het controleert dat het model antwoordt en laat zien wat je kunt verwachten.

```powershell
uv run python -m jerba.cli --db data/trials/m1c/rehearsal.sqlite3 --config tests/fixtures/m1b2.json soak --minutes 5
```

Je ziet eerst `Ollama: {...}` met versie, model en digest. Daarna volgt per beslissing een regel
zoals bij `run`. De eerste aanroep is traag omdat het model in het geheugen geladen wordt.
Aan het einde staat het rapport in het scherm en in `data/trials/m1c/soak\<tijdstip>\`.

Wat je mag verwachten: tientallen beslissingen, een paar seconden per beslissing, en meestal
wat wachtacties. Een paar fallbacks zijn normaal. Als bijna alles faalt, stop dan en laat het
rapport zien voordat we de lange run starten.

## Stap 2 — de echte soak (2 uur)

Gebruik een nieuwe database, anders loopt de wereld door op de repetitie.

```powershell
uv run python -m jerba.cli --db data/trials/m1c/soak.sqlite3 --config tests/fixtures/m1b2.json soak --minutes 120
```

Het commando weigert te starten als Ollama of het model ontbreekt; een soak zonder model bewijst niets.
Elke 30 seconden komt er een regel in `samples.csv` met vrij systeem-RAM, geheugen van Ollama en van
dit proces, en GPU-geheugen en -temperatuur. Sampling is bewust licht en kan korte pieken missen.

### Tijdens de run (tweede terminal, zelfde `$env`-regels)

```powershell
uv run python -m jerba.cli --db data/trials/m1c/soak.sqlite3 provider-status   # pauze, breaker, laatste aanroepen
uv run python -m jerba.cli --db data/trials/m1c/soak.sqlite3 status            # wereldstatus
uv run python -m jerba.cli --db data/trials/m1c/soak.sqlite3 pause             # houdt de run vast na de huidige beslissing
uv run python -m jerba.cli --db data/trials/m1c/soak.sqlite3 resume
```

Een gepauzeerde run telt wel mee in de klok van de soak. Pauzeer dus alleen als je iets wilt
bekijken. Ctrl+C stopt netjes en schrijft alsnog het rapport; hervatten gaat vanaf de laatste
volledige commit, zonder offline inhaaltijd.

### Na de run

```powershell
uv run python -m jerba.cli --db data/trials/m1c/soak.sqlite3 report
uv run python -m jerba.cli unload --model qwen3:8b    # geeft RAM/VRAM weer vrij
```

Uitvoer staat in `data\m1c\soak\<tijdstip>\`: `report.txt`, `report.json` en `samples.csv`.
Alles staat buiten Git (`data/` is genegeerd) en bevat geen echte persoonsgegevens, alleen fictieve data.

## Hoe lees je het rapport

| Regel | Betekenis |
|---|---|
| Door regels beslist | Urgente behoeften die de code zelf afhandelde; geen modelaanroep |
| Modelaanroepen / fouten | Aanroepen waar het model faalde en de wereld wachtte, per oorzaak, als aandeel van de aanroepen |
| Overgeslagen door breaker | Beslissingen zonder aanroep omdat het model te vaak faalde; apart van de fouten |
| Door engine afgewezen | Geldige JSON, maar de actie was niet toegestaan (bijvoorbeeld eten zonder voedsel) |
| Herhaling | Aandeel gelijk aan de vorige (zelfde actie+doel, en alleen zelfde soort), langste reeks en aantal per soort |
| Uitspraken | Hoeveel verschillende zinnen er gezegd zijn; weinig variatie wijst op herhaling |
| Latentie | p50 is typisch, p95 is de trage staart in milliseconden |
| Prompttokens | Gemiddelde eerste en laatste kwart; stijgt dit steeds, dan groeit de context |
| Breaker | Hoe vaak aanroepen zijn overgeslagen omdat het model te vaak faalde |
| Resources | Piek van Ollama-RAM, minimum aan vrij systeem-RAM, piek GPU-geheugen en -temperatuur |

## Voorgestelde slagingscriteria (bevestig of wijzig vóór de run)

Dit zijn mijn voorstellen, geen resultaten en geen eerder vastgestelde normen:

1. De run duurt 120 minuten zonder crash, databasefout of handmatig ingrijpen.
2. Fouten zijn hoogstens 5% van de modelaanroepen en door de breaker overgeslagen beslissingen hoogstens 5% van alle beslissingen.
3. Prompttokens in het laatste kwart liggen niet meer dan 20% boven het eerste kwart (begrensde context).
4. Het vrije systeem-RAM zakt niet onder 2 GB en het Ollama-geheugen groeit niet gestaag door.
5. De GPU-temperatuur blijft onder 80 °C; de eerdere benchmark liet een gemeten piek van ongeveer 58 °C zien.
6. Herstart na Ctrl+C hervat op dezelfde tick en dubbele acties of herinneringen ontbreken.

Wat dit niet bewijst: of de gesprekken en keuzes inhoudelijk goed zijn. Het rapport telt herhaling en
fouten, maar een mens moet de uitspraken in `observe`/`status` beoordelen. Eén run met twee
inwoners zegt niets over vijf inwoners of over andere hardware.

## Bevindingen uit de eerste repetitie (5 minuten, 7 december 2026)

- 526 beslissingen; 33 van 76 modelaanroepen faalden (`invalid_action`), daarna opende de breaker en werden
  450 beslissingen overgeslagen. Oorzaak: het model stelde `eat` met een doel voor, wat de engine afwijst.
  Opgelost met een schema per observatie en het hybride behoeftenbeleid hierboven.
- Latentie p50 379 ms, p95 449 ms; Ollama-proces ongeveer 128 MB RAM (het model zit in VRAM), GPU-geheugen
  piek 6781 MiB van 8192 MiB, temperatuur piek 52 C, vrij systeem-RAM minimaal 3484 MB. Dit zijn 10 samples
  in 5 minuten en dus geen langetermijnbewijs.
- Beide inwoners liepen ongeveer 40 ticks lang alleen heen en weer. Het model kiest voor niet-urgente
  toestanden graag `eat`; een drempel in de prompt veranderde dat niet. Dit is een kwaliteitsbevinding voor
  de soak en voor een latere promptronde, geen reden om het model nu te vervangen.

## Resultaten van de soak (7 december 2026)

Door de technische lead gedraaid met `qwen3:8b` en gestopt na ongeveer 13 minuten (laatste sample op
786 s), niet de geplande 2 uur. Uitvoer: `data\m1c\soak\20261207-182607\` (buiten Git).

| Criterium (voorstel) | Uitkomst |
|---|---|
| 1. 120 minuten zonder crash of handmatig ingrijpen | **Niet gehaald als bedoeld**: 13 minuten, bewust ingekort. Wel zonder crash |
| 2. Fouten <= 5% van aanroepen; breaker-overslagen <= 5% | Gehaald: 0 van 830 aanroepen, 0 overgeslagen |
| 3. Prompttokens laatste kwart <= +20% | Gehaald: 695 -> 708 (+1,9%), max 721 van 3000 |
| 4. Vrij systeem-RAM >= 2 GB; Ollama-geheugen stabiel | **Deels**: Ollama stabiel (123 -> 125 MB); vrij RAM minimaal 769 MB. Correctie: dat kwam door het niet-gemeten `llama-server`-proces van Ollama (ADR 0006) |
| 5. GPU-temperatuur < 80 C | Gehaald: piek 59 C (plateau na ongeveer 10 minuten) |
| 6. Herstart hervat op dezelfde tick | Niet als aparte soakstap getest; wel in de repetitie (hervat op tick 284) en met tests |

Daarnaast: 874 beslissingen, 44 door regels (urgente behoefte), latentie p50 441 ms en p95 545 ms.

Open punten: de 2-uurs run is niet gedaan, dus een traag geheugenlek of zeldzame fouten zijn niet uit te
sluiten. Het gedrag is zwak: 82% van de acties is `move` en er waren geen uitnodigingen of uitspraken.
De criteria waren voorstellen van de agent en zijn niet expliciet door de lead bevestigd.

Vervolg: een analyse van de opgenomen beslissingen liet zien dat het voedsel op tick 226 op was en
dat uitnodigen maar bij 30 van de 830 aanroepen mogelijk was. De technische lead sloot M1 daarna af
met vastgelegde afwijkingen; de open punten gaan naar Phase 2. Zie
[ADR 0006](../decisions/0006-m1-closed-with-deviations.md) en
[ADR 0007](../decisions/0007-phase-2-living-world.md).

## Beperkingen

- De sampler gebruikt `tasklist` en `nvidia-smi` en werkt alleen op Windows met een NVIDIA-kaart;
  ontbrekende bronnen geven lege cellen.
- De tokenlimiet is een schatting (3 tekens per token); de echte `prompt_eval_count` van Ollama wordt
  wel geteld en over-budgetgevallen staan in de providerstatistieken.
- Modeluitvoer is niet deterministisch. Replay gebruikt de opgeslagen beslissingen, niet het model.
- Procesuitval en herstart zijn getest met mocks; stroomuitval of defecte hardware niet.
- De promptformulering is een eerste versie en niet geoptimaliseerd.

Vereiste checks voor de code: `uv run ruff check .`, `uv run ruff format --check .`,
`uv run pytest` en `git diff --check`; de definitieve resultaten staan in de backlog.
