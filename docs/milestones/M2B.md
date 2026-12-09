# M2b — het atelier en het dagelijks leven

Alle zes stappen goedgekeurd op 7 december 2026, zie [ADR 0008](../decisions/0008-m2b-time-leisure-social.md).
M2b is gebouwd op M2a. Gebruik een **nieuwe database** met `tests/fixtures/m2b.json`; bestaande M1/M2a
databases veranderen niet van regels. Alle profielen en regelwaarden zijn fictief.

## Gedrag

| Onderdeel | Wat werkt |
|---|---|
| Taal | `language: nl` of `en`, opgeslagen bij de wereld. Nederlandse samenvatting en taalinstructie; JSON-acties blijven Engels |
| Geven | `give` verplaatst 1-3 inventarisstuks naar iemand die hier is en ruimte heeft. Geen overdracht door alleen te zeggen dat iets gegeven is |
| Tijd | Dag en tijd uit ticks; standaard 240 ticks per dag, start 08:00. Geen klok van de pc of offline inhalen |
| Vrije tijd | 0 = behoefte aan ontspanning, 100 = vervuld. Daalt 1/tick; herstel 40 na lezen, maken of samen eten |
| Hobby's | Configureerbaar: `read`, `draw`, `beat`, `craft`. Lezen duurt 6 ticks; maken 8; starten bij vrije tijd <=70 |
| Herinneringen | Twee eerdere gesprekken per partner, vier toegeschreven claims per gesprek; alleen eigen/ontvangen claims en begrensde promptselectie |
| Samen eten | `meal_invite`, `meal_accept`, `meal_decline`. Deadline 4 ticks, eigen portie en honger >=30 bij beide deelnemers; gezamenlijke duur 3 ticks |
| Werken | Uniek ID, maker, eigenaar, kamer, voltooiingstick en gevalideerde inhoud. Thuis maken, maximaal 12 per maker; zichtbaar na voltooiing |
| Tekenen/knutselen | 16x16 pixels met maximaal 8 kleuren. Model stelt maximaal 24 begrensde rechthoeken voor; eigen code maakt raster en SVG |
| Beats | 16/32 stappen, 60-180 BPM, kick/snare/hihat/bas. Eigen code maakt mono 22050 Hz WAV, vier herhalingen, maximaal 32 s |
| Materialen | Knutselen kost 2 papier + 1 lijm uit eigen inventaris. Winkel vult die aan. Ongeldige voorstellen verbruiken niets |
| Privacy | Inwoners zien titels/beschrijvingen alleen bij waarneembare werken in hun huidige kamer. De beheerder mag alle werken exporteren |

Titels, beschrijvingen en gespreksteksten zijn claims van het model. Ze veranderen de wereld niet.
Een werk staat in de kamer van de maker; geven/verplaatsen van unieke werken is nog geen actie.
Dit is een kleine creatieproef, geen algemene constructie-engine.

## Zelf bekijken of beluisteren

```powershell
$env:PYTHONPATH = "$PWD\src"
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv run python -m jerba.cli --db data/trials/m2b/demo.sqlite3 --config tests/fixtures/m2b_demo.json run --steps 24 --delay 0
uv run python -m jerba.cli --db data/trials/m2b/demo.sqlite3 works
uv run python -m jerba.cli --db data/trials/m2b/demo.sqlite3 export all --out data/trials/m2b/demo
Start-Process data/trials/m2b/demo/index.html
```

Dit gebruikt herkenbare **mockvoorbeelden**, geen modeluitvoer. Voor echte modeluitvoer kies je een
andere nieuwe database en voeg je `--provider ollama` toe aan `run`. Ollama moet lokaal draaien.
De atelierconfiguratie zet iedereen thuis, met materiaal, behoefte aan vrije tijd en één creatieve
hobby. De gewone `tests/fixtures/m2b.json` bevat ook lezen en start inwoners verspreid door de wereld.

Eén werk exporteren: `uv run python -m jerba.cli --db <database> export work:decision:0`.
`--out <map>` kiest de uitvoermap; bestandsnamen komen uit een hash van het werk-ID, nooit uit
modeltekst. Export verandert geen simulatietijd of wereldstaat.

## Uitgevoerde controle op 7 december 2026

Alle uitvoer hieronder staat buiten Git in `data/trials/m2b/`. Model `qwen3:8b`, digest
`500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`, Ollama 0.40.21.

| Controle | Uitkomst |
|---|---|
| Finale atelierproef (`atelier.sqlite3`) | 12 beslissingen, 5 extra ontwerpen = 17 HTTP-modelaanroepen; 0 fouten, 0 afwijzingen, replay exact gelijk |
| Voltooide voorbeelden | Lot: **Rode knoop** (papier/lijm), Mira: **Blauw Schrift** (tekening), Sam: **Geheime ritme** (120 BPM beat). Alle drie voltooid op tick 8 |
| Export | `data/trials/m2b/atelier/index.html`, SVG's en WAV. Rastervoorbeelden visueel geïnspecteerd: eenvoudige abstracte blokvormen, geen hoogwaardige illustraties |
| Atelierlatentie | p50 876 ms, p95/max 5600 ms per beslissing inclusief eventuele ontwerpaanroep |
| Taalproef (`language-probe-v2.sqlite3`) | 24 modelaanroepen op voorbereide spreekbeurten; 24/24 Nederlands, 0 fouten/afwijzingen; replay gelijk |
| Taal/kwaliteit | 16 verschillende teksten uit 24; herhaling en verzonnen bezit/hobby's blijven. De proef beperkt alternatieve acties en is geen autonome dorpsrun |
| Taallatentie | p50 1480 ms, p95 1732 ms, max 1759 ms. Het voorgestelde doel <=1,2 × 981 = 1177,2 ms is **niet gehaald** |
| Context taalproef | Gemiddeld 1535,5 -> 2268,3 tokens, max 2406; geschiedenis groeit naar de vaste limiet. Geen bewijs voor langdurige stabiliteit |
| Samen eten (`meal-probe.sqlite3`) | Voorbereide uitnodiging; echte modelaanroep koos `meal_accept`, beide porties geconsumeerd (27 -> 25 eenheden), replay gelijk |
| Tests | 349 geslaagd, waaronder 1000 mockbeslissingen/replay; privacy, ongeldige ontwerpen, begrensde modelstoringen, behoud van giften, onderbroken start/voltooiing/maaltijd |

Vroege ontwikkelproeven staan eveneens buiten Git. De eerste bleef bij volle vrije tijd lezen;
de volgende wees lege modelrasters terecht af. Dat leidde tot de startdrempel en de compacte
rechthoekrepresentatie. De eerste taalproef had p95 2632 ms; korte-zinsinstructies brachten dit
naar 1732 ms, nog steeds boven het oorspronkelijke doel. Geen mislukte proeven als succes tellen.

Checks: `uv run ruff check .`, `uv run ruff format --check .`,
`uv run pytest -p no:cacheprovider --basetemp data/<nieuwe-testmap>` en `git diff --check`.
Gebruik een nieuwe testmap: pytest mag bestaande basetemp-mappen zelf opruimen.
Een lange soak is niet uitgevoerd en wordt niet alsnog gestart zonder opdracht van de lead.
