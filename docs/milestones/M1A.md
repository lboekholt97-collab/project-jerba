# M1a — persistente mocksimulatie

Architectuur en uitsluitend M1a goedgekeurd op 7 december 2026; zie
[ADR 0001](../decisions/0001-phase-0-proposal.md). Implementatie op `feat/m1a`.
Backlog: M1-1/M1-2, observaties uit M1-3, activiteitenscheduling uit M1-4 en mockterminal uit M1-5.
De gebruiker heeft op 7 december 2026 bevestigd dat de demo werkt en een push plus PR naar
`main` gevraagd. Merge en vervolgimplementatie zijn niet inbegrepen. Geen inference, gesprekken,
geheugenretrieval, economie,
graphics of website. M1b en M1c zijn afzonderlijke vervolgbesluiten.

## Zelf uitvoeren

Vanuit `C:\project-jerba`, in PowerShell:

```powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
$env:PYTHONPATH = "$PWD\src"
uv run python -m jerba.cli run --steps 40 --delay 0.25
uv run python -m jerba.cli status
uv run python -m jerba.cli run --steps 40 --delay 0.25
```

De eerste opdracht maakt `data/trials/m1a/world.sqlite3` met de fictieve configuratie `tests/fixtures/m1a.json`.
De tweede toont de opgeslagen status zonder tijd te verplaatsen. De derde hervat dezelfde wereld.
`Ctrl+C` stopt; opnieuw `run` hervat de laatste volledige commit. Geen offline inhaaltijd.
`--steps` telt beslissingen, niet ticks; meerdere inwoners kunnen op dezelfde tick beslissen.
`--delay` is alleen terminaltempo. Geen Ollama, GPU of netwerk nodig voor de simulatie.
Bij iedere start worden geen nieuwe bewoners of voedsel toegevoegd.

Een aparte verse wereld starten zonder de bestaande te verwijderen:

```powershell
uv run python -m jerba.cli --db data/trials/m1a/demo2.sqlite3 --config tests/fixtures/m1a.json run --steps 100
uv run python -m jerba.cli --db data/trials/m1a/demo2.sqlite3 status
```

Configuratie wordt met de beginstaat opgeslagen. Hervatten gebruikt opgeslagen regels/configuratie;
een expliciet meegegeven afwijkende configuratie wordt geweigerd. Gebruik een andere database voor
gewijzigde fixtures. Populatie en regels zijn configureerbaar; Mira/Sam zijn uitsluitend fictief.
Terminalstatus is een **adminweergave**, geen inwonerobservatie.

## Regels versie m1a-1

| Actie | Standaardduur | Voorwaarde en effect |
|---|---:|---|
| Wachten | 1 tick | Altijd beschikbaar als de inwoner vrij is. |
| Verplaatsen | 2 ticks | Aangrenzende toegestane ruimte; locatie verandert bij voltooiing. |
| Eten | 2 ticks | Minimaal één voedsel ter plaatse; verbruik bij start, honger -35 bij voltooiing. |
| Slapen | 8 ticks | Alleen eigen geconfigureerde thuisruimte; energie +55 bij voltooiing. |

Honger stijgt standaard 1 per tick; energie daalt 1 per tick behalve tijdens slapen.
Beide zijn begrensd op 0..100. Geen dood, gezondheid of bevoorrading in M1a: na uitputting van de
28 voedseleenheden blijft de simulatie veilig doorlopen, maar honger kan 100 blijven.
Deze getallen zijn fictieve testregels, geen model van menselijk gedrag.
Actieduren en behoefte-effecten zijn via `rules` configureerbaar.

Vrije inwoners beslissen in stabiele ID-volgorde met een opgeslagen roterend startpunt.
Als iedereen bezig is, springt de klok naar de eerstvolgende voltooiing. Gelijke voltooiingen
worden op inwoner-ID afgehandeld. Actieve inwoners krijgen geen nieuwe providercall.
De mock kiest deterministisch uit de eigen observatie; dit bewijst nog geen rijke autonomie.
Er is geen toeval/random state in deze versie. Replay vereist dezelfde regelsversie, beginconfiguratie
en opgenomen voorstellen; nieuwe modelgeneraties zijn later geen deterministische replaybron.

## Grenzen en opslag

- `domain/world.py`: gewone Python-wereldtypen; `engine/configuration.py`: strikte Pydantic-configuratiegrens.
- `engine/simulation.py` (acties in `engine/actions.py`): scheduler en validatie van schema, toegang, voorraad en actievoorwaarden.
- `engine/observations.py`: expliciete projectie van eigen gegevens, huidige ruimte, zichtbare aanwezigen
  en toegestane aangrenzende bestemmingen. Geen globale staat, remote voorraden, andere privénotities
  of adminlog. Er is nog geen event-/geheugenretrieval.
- `adapters/providers/mock.py`: één gedeeld, stateless mockobject met afzonderlijke immutable observaties.
  Geen host-/internettools. Eén voorstel per kans, maximaal 4096 tekens, geen retries.
  Ongeldige output of providerexception geeft een algemene afwijzing en een wachtactie.
  Echte providerdeadlines/circuit breakers horen bij M1c; een willekeurig blokkerende provider
  wordt in M1a niet als ondersteunde runtime aangeboden.
- `adapters/sqlite/store.py`: `BEGIN IMMEDIATE`, foreign keys en `synchronous=FULL`. Checkpoint inclusief klok,
  cursor, behoeften, regels en activiteiten; beslissing plus bijbehorende events in dezelfde commit.
  SQL-migratie `migrations/001_initial.sql` gebruikt `user_version`; onbekende schema-/regelsversies
  worden geweigerd. SQLite serialiseert schrijvers; bedoeld gebruik is één terminalproces per wereld.
- Stabiele `decision:N`-ID's en unieke SQLite-sleutels voorkomen dubbel verwerken. Expliciete replay
  met dezelfde ID, actor en voorstel retourneert het opgeslagen resultaat. Conflicterend hergebruik
  wordt geweigerd. `Store.submit` is een vertrouwde scheduler-/replayinterface, geen inwonertool.
- De database bevat private admininformatie en voorstellen; staat onder genegeerd `data/`.
  Snapshots/events blijven op schijf; observationele context groeit niet mee met de adminhistorie.

## Verificatie

Uitgevoerd op 7 december 2026 met Python 3.14.10: `uv run ruff check .`,
`uv run ruff format --check .` en `uv run pytest` geslaagd; 72 tests (36 bestaande,
36 nieuwe M1a-tests). Ook `git diff --check` geslaagd. De lokale uv-cache is gebruikt
omdat de standaardcache buiten de schrijfbare workspace ligt. Daarna alleen dit resultaat
aan de documentatie toegevoegd.

```powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

Nieuwe tests bewijzen onder meer 1000 mockbeslissingen zonder negatieve voorraad of verboden
toegang, identieke staat en eventvolgorde bij opgenomen replay en herstart, privé-sentinels,
misvormde/illegale output, configureerbare populatie, eindige voorraad en terminal stop/hervatten.
Een subprocess eindigt met `os._exit` vóór/na commit; herstel plus herhaling consumeert maar één keer.
Een onderbreking tijdens voltooiing test rollback van klok, behoefte-effect, events en nieuwe activiteit.
Tests gebruiken tijdelijke databases; de gebruikersdemo wordt niet vooraf uitgevoerd.
Dit test procesuitval, geen fysieke stroomuitval of defecte opslaghardware. Formele RAM-metingen,
langdurige modelstabiliteit en beoordeling van latere milestones blijven afzonderlijk.
