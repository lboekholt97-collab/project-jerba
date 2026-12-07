# ADR 0005: gelaagde indeling van `src/jerba`

Status: **Goedgekeurd voor implementatie**. Datum: 2026-12-07.
De technische lead koos de lichte ports-and-adapters-variant ("lichte variant is beter inderdaad")
boven een volledige vier-ringen clean architecture. Dit is een herindeling zonder gedragswijziging.
Geen nieuwe dependencies, geen schemawijziging, geen push of merge.

## Waarom licht

Voor ongeveer 2500 regels is een volledige clean architecture vooral ceremonie. AGENTS.md vraagt
iets specifiekers: wereldregels onafhankelijk van terminal, HTTP, renderer, database en modelSDK's.
Dat vereist een afdwingbare afhankelijkheidsrichting, geen zwaardere mappenstructuur.

## Indeling

```
src/jerba/
  domain/     wereldtypen en pure regels; alleen standaardbibliotheek
              world.py, cognition.py, conversations.py
  engine/     use-caselogica en invoergrens; domain + pydantic
              actions.py, configuration.py, simulation.py, observations.py, needs.py,
              provider_guard.py, turn.py, ports.py
  adapters/   opslag en buitenwereld; engine + domain + pydantic/httpx
    sqlite/   store.py (transacties) en migrations/
    providers/ mock.py, ollama.py
    sampling.py
  cli/        invoegpunt en soakhulpmiddelen; mag alle lagen gebruiken
              app.py, soak.py, __main__.py
  tools/      Phase 0-benchmark en gedragsprobe; zelfstandig en weggooibaar
```

Afhankelijkheden wijzen alleen naar binnen: `cli -> adapters -> engine -> domain`. `tools` staat los.
`domain` en `engine` importeren geen `sqlite3`, `subprocess`, `socket`, `ctypes`, `http`, `urllib`,
`asyncio` of `threading`; `domain` gebruikt geen pydantic. Dit wordt getest in
`tests/test_architecture.py`; een nieuwe map of module moet daar bewust een laag krijgen.

## Drie rechtzettingen

1. `Provider` (poort) stond in `mock_provider.py`; nu in `engine/ports.py`.
2. `Action`/`GoalProposal` (pydantic-invoergrens) stonden in `simulation.py`; nu `engine/actions.py`.
3. `Store` bevatte consultatielogica (provider vragen, breaker, telemetrie); die staat nu in
   `engine/turn.py`. `Store` doet alleen transacties en opslag.

Niet gedaan, bewust: een abstracte opslagpoort (unit-of-work). Die loont pas bij een tweede
opslagvorm of wanneer renderer of website de engine gaan gebruiken.

## Oude naam en nieuwe plek

| Oud | Nieuw |
|---|---|
| `domain.py` | `domain/world.py` |
| `cognition.py`, `conversations.py` | `domain/cognition.py`, `domain/conversations.py` |
| `configuration.py`, `simulation.py`, `observations.py`, `needs.py`, `provider_guard.py` | `engine/…` (zelfde naam) |
| `persistence.py` | `adapters/sqlite/store.py` (`migrations/` ernaast) |
| `mock_provider.py`, `ollama_provider.py` | `adapters/providers/mock.py`, `adapters/providers/ollama.py` |
| `soak.py` | `cli/soak.py` (sampler naar `adapters/sampling.py`) |
| `cli.py` | `cli/app.py` |
| `benchmark.py`, `behavior_probe.py`, `gpu_sampling.py`, `expanded_cases.json` | `tools/…` |

Opdrachten: `python -m jerba.cli …` werkt ongewijzigd. De benchmark draait nu als
`python src/jerba/tools/benchmark.py` (en `behavior_probe.py` idem). Eerdere ADR's en handleidingen
noemen de oude bestandsnamen als historie; deze tabel geeft de vertaling.
