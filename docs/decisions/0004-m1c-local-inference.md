# ADR 0004: M1c lokale inferentie met Ollama

Status: **Goedgekeurd voor implementatie**. Datum: 2026-12-07.
De technische lead antwoordde "akkoord" op het voorstel met de vier open vragen
(qwen3:8b, timeouts/breaker, lokale ruwe respons, volgorde). Dit autoriseert alleen
M1c zoals hieronder; geen push, PR of merge. Omdat M1b.2 nog niet gemerged is, start
`feat/m1c` lokaal vanaf `feat/m1b2` (gestapeld); mergen blijft een aparte autorisatie.
De twee-uurs soak wordt samen met de technische lead uitgevoerd, met uitleg per stap.
Backlog: M1-5 (adapter, CLI, degradatie) en M1-6 (demo en soak).

M1a, M1b.1 en M1b.2 leveren de deterministische kern met een mock. Dit voorstel
vervangt alleen de beslisbron; de engine blijft de enige die wereldstaat wijzigt.

## Voorgestelde grenzen

- **Lokaal en gratis.** Alleen Ollama op `127.0.0.1:11434`, `trust_env=False`.
  Geen cloud-API, geen account, geen betaalde dienst, geen telemetrie. Een ander
  eindpunt dan loopback wordt geweigerd.
- **Eén gedeeld model**, standaard `qwen3:8b` (voorlopige keuze uit Phase 0), met aparte
  requestcontexten per inwoner. Modelnaam, digest en Ollama-versie worden bij start
  vastgelegd; een gewijzigde digest in een bestaande wereld geeft een waarschuwing.
- **Nieuwe module `ollama_provider.py`** achter het bestaande `Provider`-protocol
  (`decide(observation) -> str`). Geen nieuwe dependency: `httpx` is al aanwezig.
  Het kiezen van mock of Ollama gebeurt in configuratie; de mock blijft de standaard
  en alle tests blijven zonder netwerk, GPU of Ollama draaien.
- **Input** is uitsluitend de bestaande per-inwoner `Observation`. Geen globale staat,
  geen adminlog, geen tools. De prompt wordt deterministisch uit de observatie gebouwd.
- **Output**: precies één JSON-voorstel volgens het bestaande actieschema, hoogstens
  4096 tekens, `stream: false`, geen retries. Engine valideert vorm, rechten en
  voorwaarden zoals voorheen.

## Foutafhandeling

| Fout | Gedrag |
|---|---|
| Verbindingstime-out 5 s, leestime-out 30 s | algemene private afwijzing + wachtfallback |
| Ongeldige JSON, schemafout, te lange output | idem |
| Weigering of lege respons | idem |
| Ollama onbereikbaar of model ontbreekt | idem; geen crash |

- **Circuit-breaker**: na 3 opeenvolgende providerfouten wordt de provider 8 ticks niet
  aangeroepen (alleen wachtfallback); daarna één proefaanroep. De breakerstaat is onderdeel
  van het checkpoint, zodat herstart het gedrag niet omzeilt. Waarden zijn fictieve
  ontwikkelregels, vastgelegd onder versie `m1c-1`.
- Fouttekst van de provider bereikt nooit een observatie of de andere inwoner.
- Een falende provider mag de simulatieklok nooit laten stilstaan of dubbel laten lopen.

## Contextbudget in tokens

De bestaande teken-/itemgrenzen blijven. Daar bovenop komt een tokenbudget per request:
`num_ctx` vast (voorstel 4096), prompt hoogstens 3000 tokens, output hoogstens 512 tokens.
Gemeten via `prompt_eval_count`/`eval_count` uit het Ollama-antwoord. Bij overschrijding
wordt eerst de oudste claim/herinnering uit de prompt gelaten (nooit uit de opslag);
blijft het te groot, dan geldt de wachtfallback. Geen tokenizer als extra dependency.

## Replay en opslag

Echte modeluitvoer is niet deterministisch. Replay betekent daarom: gelijke begintoestand,
regels, configuratie en de **opgeslagen ruwe providerbeslissing** per besliskans.
De ruwe respons komt in de lokale SQLite-database (buiten Git) naast de beslissing, binnen
dezelfde transactie. Geen modeltranscripts, databases of logs in Git. Het relationele
schema blijft indien mogelijk 1; een noodzakelijke wijziging wordt apart voorgelegd.

## CLI

`pause`/`resume` (hervat op de laatst vastgelegde tick, geen inhaaltijd),
`provider-status` (model, digest, breakerstaat, foutteller) en `unload` (Ollama
`keep_alive: 0`, geeft RAM/VRAM vrij). Bestaande `run`, `status`, `observe` blijven.

## Soak en metingen

Een soak van twee uur wordt **door de gebruiker** gestart met een meegeleverd script;
de agent voert geen langdurige modelruns uit. Het script schrijft lokaal een rapport met:
aantal beslissingen, fallbackfrequentie per oorzaak, herhaalde acties, latentie
(p50/p95), prompttokens/contextgroei, RAM (proces + Ollama), GPU-temperatuur
(bestaande `gpu_sampling`) en breakeractiviteit. Slagingscriteria worden vooraf in de
gids vastgelegd; resultaten worden niet vooraf beweerd.

## Verificatie met mocks

Nepserver of nep-`httpx`-transport voor: geldige respons, ongeldige JSON, te lange
output, time-out, weigering, onbereikbaar, breaker openen/sluiten/herstarten, tokenlimiet,
geen privévelden in de prompt (sentinels), geen netwerkverkeer buiten loopback, replay
met opgeslagen beslissingen en rollback bij onderbroken commit. Vereiste checks:
`uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest`, `git diff --check`.

## Kleine implementatiestappen na goedkeuring

1. Providerconfiguratie, `ollama_provider.py` met promptbouw en foutclassificatie, tests.
2. Circuit-breaker in checkpoint, opslag van ruwe beslissing, replaytests.
3. CLI-commando's, soakscript, gids `docs/milestones/M1C.md`, backlog en goedkeuringsregistratie.

Eén agent, branch `feat/m1c`, geen push/PR/merge zonder nieuwe autorisatie.

## Buiten scope

Vijf inwoners, graphics, website, economie, tools voor inwoners, cloudmodellen,
fine-tuning, vectordatabase, meerdere modellen tegelijk.

## Open vragen voor de technische lead

1. Akkoord met `qwen3:8b` als standaard, of eerst de 4B-variant?
2. Akkoord met de voorgestelde timeouts, 3-fouten-breaker en 8 ticks pauze?
3. Mag de ruwe modelrespons lokaal in de database staan voor replay en analyse?
4. Moet M1b.2 eerst gemerged zijn voordat `feat/m1c` start?

## Aanvulling na de eerste repetitie (2026-12-07)

De repetitie van 5 minuten liet twee afwijkingen van mijn eerste implementatie zien; beide
zijn gecorrigeerd zonder de scope van dit ADR te verruimen.

- **Hybride behoeftenbeleid.** PHASE_0_DECISION (goedgekeurd) bepaalt dat de engine urgente
  behoeften afhandelt. Mijn eerste provider liet het model dat zelf doen. Nu beslist `needs.py`
  bij honger >= 70 met voedsel in de kamer, en bij energie <= 30 (slapen thuis, anders naar huis),
  zonder modelaanroep en ook als de breaker open staat. Drempels zijn de bestaande mock-/ADR 0003-
  waarden en gelden fictief onder `m1c-1`. Alleen opt-in voor Ollama-runs; de mock is ongewijzigd.
- **Schema per observatie.** Het platte actieschema stond `eat` met `target` toe terwijl de engine
  dat afwijst (33 van 76 modelaanroepen faalden). Het verzoek bevat nu alleen acties die mogelijk
  zijn, met doelen uit de eigen observatie. De engine valideert elk voorstel opnieuw.
- **Rapport.** Faalpercentage per modelaanroep, overgeslagen en door regels beslist apart, en
  herhaling ook per soort actie.

## Oplevering (2026-12-07)

De technische lead zei "lever maar op" na de soak. Dit autoriseert alleen het pushen van `feat/m1c`
en het openen van een PR naar `main`. Mergen is niet geautoriseerd en vraagt een aparte opdracht.
De soak duurde ongeveer 13 minuten in plaats van twee uur; dat is een open punt, geen geslaagde
twee-uurs soak (zie docs/BACKLOG.md en docs/milestones/M1C.md).

Aanvulling: daarna schreef de technische lead "merge maar hoor". Dat autoriseert het mergen van
`feat/m1c` in `main` (zonder force-push of herschrijven van geschiedenis). `gh` is niet
geinstalleerd, dus de merge gebeurt lokaal als merge-commit en wordt daarna gepusht.
