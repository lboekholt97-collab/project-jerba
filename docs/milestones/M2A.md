# M2a — voorwerpen, eigendom en huishoudens

Goedgekeurd op 7 december 2026: [ADR 0007](../decisions/0007-phase-2-living-world.md).
Eerste snede van Phase 2. Alles draait lokaal: de mock zonder GPU, of Ollama op `127.0.0.1`.
De wereld is fictief (`tests/fixtures/m2a.json`). Echte personen of hun eigenschappen staan er niet in.

## Wat is er nieuw

| Onderdeel | Gedrag |
|---|---|
| Wereld | 9 kamers: twee huizen (woonkamer, keuken, slaapkamer), plein, cafe, winkel. Reistijd per verbinding (1 tick binnen een huis, 2-3 ticks naar het plein) |
| Inwoners | Mira en Sam vormen huishouden Noord. Lot woont alleen in huis Zuid. Alle drie fictief |
| Voorwerpen | `brood`, `appel`, `soep` (eetbaar, met eigen verzadiging) en `schrift` (niet eetbaar). Hoeveelheden zijn gehele getallen |
| Containers | Koelkasten, een lade, het winkelschap en de toonbank van het cafe. Eigenaar is een inwoner, een huishouden of publiek |
| Toegang | Pakken en opbergen alleen bij eigen containers, die van je huishouden, of publieke. Zonder toegang zie je de container wel, de inhoud niet |
| Acties | `take` en `put` (container, voorwerp, 1-3 stuks), `eat` (een eetbaar voorwerp uit je inventaris). Inventaris hoogstens 5 stuks |
| Aanvoer | Het winkelschap krijgt elke 24 ticks 2 brood en 2 appels (tot 8 per soort). De toonbank krijgt elke 30 ticks 1 soep (tot 4) |
| Regels uit ADR 0006 | Eten pas vanaf honger 30. Lopen kost 2 energie per tick, wachten 1. Wie vertrekt, is niet meer aanwezig en ziet onderweg niets. Uitnodigen kan ook bij iemand die kort bezig is met eten, pakken of opbergen |
| Routes | Inwoners kennen de weg door kamers waar ze in mogen. Doelen mogen elke bekende kamer zijn, ook als die niet naast de huidige ligt |
| Behoeftenbeleid | Urgente honger: eten wat je draagt, anders voedsel pakken uit een toegankelijke container hier. Urgente vermoeidheid: via de route naar huis, daar slapen |
| Prompt | Bovenaan een samenvatting in gewone taal: wie er is en kan praten, wat je draagt, welke containers open zijn, en of je een uitnodiging moet beantwoorden |
| Rapport | Per actie hoe vaak die mogelijk was en hoe vaak gekozen, voedsel over de tijd, honger bij eten, gesprekken per paar |

M1-werelden (`tests/fixtures/m1a.json`, `m1b1.json`, `m1b2.json`) werken precies zoals voorheen. Een
M1-database draait niet als M2a-wereld; begin voor M2a altijd met een nieuwe database.

## Voorbereiding

```powershell
cd C:\project-jerba
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
$env:PYTHONPATH = "$PWD\src"
```

Zet de pc op "nooit slapen", sluit zware programma's en gebruik bij een laptop de lader. Het lage
vrije RAM in eerdere runs kwam door Ollama zelf (zie "Repetitie" hieronder) en is opgelost.

### Eenmalig: prompt-cache van Ollama begrenzen

Ollama's `llama-server` bewaart eerdere prompts standaard tot 8192 MiB in het RAM. Bij de eerste
soakpoging groeide het daardoor in 3 minuten tot ongeveer 8 GB en bleef er 1 GB vrij. Begrens dit
eenmalig en herstart daarna Ollama (systeembalk: Quit, dan opnieuw starten):

```powershell
[Environment]::SetEnvironmentVariable("LLAMA_ARG_CACHE_RAM", "1024", "User")
```

Gemeten na 59 aanroepen: `llama-server` 1806 MB in plaats van ruim 4 GB en groeiend, vrij RAM
7292 MB, latentie p50 586 ms (was 579 ms), 0 fouten.

## Stap 0 — eerst met de mock (zonder GPU, een minuut)

```powershell
uv run python -m jerba.cli --db data/trials/m2a/mock.sqlite3 --config tests/fixtures/m2a.json run --steps 300 --delay 0
uv run python -m jerba.cli --db data/trials/m2a/mock.sqlite3 report
```

Je ziet de inwoners pakken, eten, opbergen, lopen en praten. `status` toont wat iedereen draagt
en wat er in elke container zit.

## Stap 1 — repetitie met het model (ongeveer 20 minuten)

```powershell
uv run python -m jerba.cli --db data/trials/m2a/rehearsal.sqlite3 --config tests/fixtures/m2a.json soak --minutes 20
```

Bekijk daarna het rapport (staat ook in `data\m2a\soak\<tijdstip>\`). Voor acceptatiepunt 5 kijken we naar:

- **Gesprekken geaccepteerd**: minstens 1, met minstens 2 uitspraken in "uitspraken per paar".
- **Voedsel (eenheden)**: het minimum blijft boven 0.
- **Mogelijk/gekozen per actie**: laat zien of `invite` vaak kon en hoe vaak het model het koos.
  Bij de M1-soak was dat 30/0.
- **Honger bij eten**: "onder de drempel" moet 0 zijn; de engine dwingt dat af.

Valt dit tegen, stop dan en laat het rapport zien. Dan passen we eerst iets aan voordat we twee uur
gaan draaien.

## Stap 2 — de twee-uurs soak met herstart

Nieuwe database, met dezelfde configuratie:

```powershell
uv run python -m jerba.cli --db data/trials/m2a/soak.sqlite3 --config tests/fixtures/m2a.json soak --minutes 120
```

**Herstartstap**: druk na 5 tot 10 minuten op Ctrl+C. Het rapport van dat eerste stuk wordt geschreven.
Noteer de tick uit `status`, en start daarna hetzelfde commando opnieuw met `--minutes 110`. De run moet
op dezelfde tick verdergaan. Het rapport aan het einde telt alle beslissingen van beide delen.

Tijdens de run werken in een tweede terminal (zelfde `$env`-regels): `status`, `provider-status`,
`pause` en `resume`, zoals bij M1c.

Na de run:

```powershell
uv run python -m jerba.cli --db data/trials/m2a/soak.sqlite3 report
uv run python -m jerba.cli unload --model qwen3:8b
```

## Slagingscriteria (bevestigd in ADR 0007)

1. De run duurt in totaal 120 minuten zonder crash of databasefout. De herstart is de enige onderbreking.
2. Fouten zijn hoogstens 5% van de modelaanroepen; door de breaker overgeslagen hoogstens 5% van de beslissingen.
3. Prompttokens in het laatste kwart liggen hoogstens 20% boven het eerste kwart.
4. Het vrije systeem-RAM zakt niet onder 2 GB en het Ollama-geheugen groeit niet gestaag.
5. De GPU-temperatuur blijft onder 80 °C.
6. Na de herstart gaat de run verder op dezelfde tick, zonder dubbele acties of voorwerpen.
7. Minstens één geaccepteerd gesprek met minstens twee uitspraken, en het voedsel raakt niet op.

## Bevindingen van de agent vóór de repetitie

- Een rooktest van 20 beslissingen met `qwen3:8b` (7 december 2026, wegwerpdatabase): 0 fouten, alle
  20 voorstellen geaccepteerd. Ollama accepteert het nieuwe schema. Het model koos `take` (7 keer),
  `move` (10), `eat` (2, bij honger 31) en `invite` (1). Prompt maximaal 1034 tokens. Eerste aanroep
  6,8 s (model laden), daarna p50 0,57 s.
- In die rooktest liep de uitgenodigde weg, omdat de samenvatting "not your turn" zei. Dat is
  gerepareerd: de samenvatting zegt nu wie wie uitnodigde en dat je kunt accepteren of weigeren.
- Sam leegde de koelkast van het huishouden in een paar stappen. Dat is toegestaan (eigen huishouden,
  inventaris hoogstens 5) en is gedrag om in de repetitie te volgen, geen fout.

## Repetitie (7 december 2026, ongeveer 10 minuten)

Door de technische lead gedraaid en na ongeveer 10 minuten gestopt. Uitvoer:
`data/trials/m2a/soak/20261207-195159/` (buiten Git).

| Meting | Uitkomst |
|---|---|
| Beslissingen | 557 (510 modelaanroepen, 47 door regels), 239 ticks |
| Fouten, breaker, afgewezen | 0, 0, 0 |
| Gesprekken | 5 geaccepteerd, 30 uitspraken (27 verschillend): Lot/Mira 18, Mira/Sam 12 |
| `invite` mogelijk/gekozen | 5/5 (M1-soak: 30/0) |
| Voedsel (eenheden) | start 22, minimum 18, eind 20: raakt niet op |
| Honger bij eten | 14 keer, mediaan 30, 0 keer onder de drempel |
| Latentie | p50 579 ms, p95 962 ms |
| Prompttokens | 985 -> 947 (eerste naar laatste kwart), max 1322 |
| GPU | piek 6684 MiB, 60,6 C |
| Vrij systeem-RAM | **minimaal 767 MB** |

Acceptatiepunt 5 (gesprek met het echte model, voedsel raakt niet op) is daarmee gehaald.

**RAM-oorzaak gevonden.** Ollama 0.40 laadt het model in een apart proces, `llama-server`. De sampler
telde dat niet mee; het hield met mmap een kopie van ongeveer 5 GB van het model in het RAM, terwijl het
hele model in VRAM stond. Gemeten door de agent na de repetitie:

| Situatie | Vrij RAM | `llama-server` |
|---|---|---|
| Geen model geladen | 9597 MB | 0 MB |
| Standaard (`use_mmap` aan) | 4335 MB | 5235 MB |
| `use_mmap: false` | 8700 MB | 925 MB |

De adapter zet nu `use_mmap: false` en de sampler telt `llama-server` mee in `ollama_mb`. Een controle
via `jerba` gaf daarna 1327 MB voor Ollama plus runner en 8379 MB vrij.

**Gedrag om te volgen, geen gate:**

- 443 van de 510 modelkeuzes waren `move` (87%). Het model koos nooit `wait`, `put`, `end`,
  `decline` of zelf `sleep`; slapen deed steeds het behoeftenbeleid.
- Sam liep zonder doel heen en weer tussen woonkamer en keuken.
- Gesprekken liepen altijd tot de limiet van 6 uitspraken en herhaalden onderwerpen ("kun je me
  helpen eten te vinden", "ik heb soep"). Er werd soep beloofd, maar geven bestaat nog niet (M2b).

## Soak (7 december 2026, verkort, met herstart)

De lead meldde ongeveer 15 minuten en besloot niet langer te draaien. De bestanden van
`soak2.sqlite3` tonen een kortere run: `20261207-202116` en `20261207-202252` hebben hun
laatste samples op 61 en 212 seconden, samen 273 seconden (4 min 33 s gemeten dekking).
De rapporten zijn geschreven om 20:22:41 en 20:26:51; vanaf de starttijden is dat samen
ongeveer 5 min 24 s inclusief afronding. De exacte actieve duur staat niet in de rapporten.
De eerdere poging met de grote prompt-cache telt niet mee. Alle ruwe uitvoer blijft buiten Git.

| Meting | Uitkomst |
|---|---|
| Beslissingen (cumulatief, rapporten niet optellen) | 302, tick 133; 276 modelaanroepen, 26 regelbeslissingen |
| Fouten, breaker, afgewezen | 0, 0, 0 |
| Latentie | p50 584 ms, p95 981 ms, max 1163 ms |
| Prompttokens | 996,2 -> 961,6; max 1312 |
| Vrij systeem-RAM | minimaal 6846 MB over alle 11 samples |
| Ollama inclusief runner | 1825-2094 MB; eerste deel 1928 -> 2094, tweede 1942 -> 1929 MB; fluctueert, geen aanhoudende stijging in deze korte reeks |
| GPU | piek 6357 MiB, 59,12 C |
| Herstart | eerste rapport eindigt op tick 35; `decision:74` en de eerste volgende `decision:75` beide tick 35; replay komt overeen |
| Gesprekken | 5 geaccepteerd; 24 uitspraken, 22 verschillend; Lot/Mira 18, Mira/Sam 6 |
| Voedsel | start 22, minimum 18, eind 21 |
| Honger bij eten | 13 keer, minimum/mediaan 30; 0 onder de drempel |

**Toetsing:** criterium 1 (120 minuten) **niet gehaald**. Geen fouten gemeld door de lead;
geen terminaltranscript beschikbaar om onafhankelijk op tracebacks te controleren. Criteria
2, 3, 4, 5, 6 en 7 gehaald binnen deze verkorte meetperiode. Replay reproduceert de opgeslagen
toestand; de herstartgrens sluit aan zonder dubbele actie-ID's. Langdurige stabiliteit is
hiermee niet bewezen. De lead beslist over afsluiting van M2a; die is nog niet vastgelegd.

**Gesprekken en gedrag (handmatig gelezen, database alleen-lezen):** 24 Engelse uitspraken,
0 Nederlandse; het plaatswoord "plei" maakt een Engelse zin niet Nederlandstalig. Twee exacte
herhalingen bovenop 22 unieke teksten, plus bijna gelijke zinnen over samen eten en spullen
dragen. Drie van de vier gesprekken met uitspraken gaan over eten; het andere over voorraden
halen. Een vijfde geaccepteerd gesprek heeft nog geen uitspraken. Het model koos 216/276 keer
`move` (78,3%), `put` 0/90 en `invite` 5/5. Beloften om appels of soep te delen verplaatsen
geen voorwerpen. Deze bevindingen onderbouwen het voorstel in ADR 0008.

## Wat dit niet bewijst

Twintig beslissingen zeggen niets over twee uur. Of de gesprekken inhoudelijk goed zijn, moet een
mens beoordelen in `status` en het rapport. Drie fictieve inwoners zeggen niets over vijf echte
profielen.

Vereiste checks voor de code: `uv run ruff check .`, `uv run ruff format --check .`,
`uv run pytest` en `git diff --check`.
