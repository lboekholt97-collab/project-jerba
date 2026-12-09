# Voordat we de wereld gaan bouwen

Status op 7 december 2026, na de merge van M1c in `main` (`59ab76b`).
Dit document begon als voorstel. De technische lead heeft daarna besloten M1 af te sluiten met
vastgelegde afwijkingen: [ADR 0006](../decisions/0006-m1-closed-with-deviations.md). In
[ADR 0007](../decisions/0007-phase-2-living-world.md) is Phase 2 opgedeeld; de eerste snede **M2a is
goedgekeurd** en wordt gebouwd op `feat/m2a`.

## 1. Waar staan we

| Stap | Status |
|---|---|
| M1a mock, persistentie, privé-observaties | gemerged (PR #1) |
| M1b.1 herinneringen en doelen | gemerged (PR #2) |
| M1b.2 begrensde gesprekken met mocks | gemerged (PR #3) |
| M1c lokale Ollama, breaker, schema, behoeftenbeleid, soaktools, herindeling | gemerged in `main` (`59ab76b`), zonder PR |
| M1 als geheel | **Afgesloten met afwijkingen** (ADR 0006) |
| Phase 2, eerste snede M2a | Goedgekeurd (ADR 0007), in uitvoering op `feat/m2a` |

## 2. M1-acceptatie (BACKLOG.md) tegen wat bewezen is

| # | Eis | Stand |
|---|---|---|
| 1 | 1000 mockbeslissingen, replay geeft gelijke staat en events | Bewezen met tests. Ook de 874 echte soakbeslissingen gaven bij replay exact dezelfde staat en 1780 events |
| 2 | Beide inwoners doen activiteiten en voeren een begrensd gesprek; later ophalen van een echt gezien event | **Alleen met de mock** (demo M1b.2). Met het echte model 0 uitnodigingen en 0 uitspraken. Gaat naar Phase 2 |
| 3 | Herstart behoudt klok, behoeften, locatie, doel, herinneringen, activiteit; faultinjectie zonder dubbele effecten | Bewezen met tests (mock). Met het echte model eenmaal hervat in de repetitie. Herstartstap gaat naar de Phase 2-soak |
| 4 | Permissie- en privé-sentineltests, geen onmogelijke staat | Bewezen met tests |
| 5 | Ongeldige JSON, illegale acties, time-out, Ollama onbereikbaar: begrensde fallback en herstel | Tests met nep-transport. Echt waargenomen: `invalid_action`, breaker, herstel na herstart |
| 6 | **Twee uur** lokaal-model soak, fallback <= 5% | **Niet gedaan**: 13 minuten, 0% fallback, stabiele resources. Gaat naar Phase 2 |
| 7 | Normale checks slagen zonder GPU, netwerk of Ollama | 241 tests slagen met nep-transport. Niet apart met netwerk uit geverifieerd |

## 3. Waarom het gedrag tegenviel

De ontwikkelagent speelde de soakbeslissingen opnieuw af en bekeek wat het model per beslissing
zag. De oorzaken liggen grotendeels in de wereld en de engine:

| Bevinding | Cijfers |
|---|---|
| Voedsel raakte op | 28 voedsel in totaal, laatste maaltijd op tick 226 van 915. 15 van de 24 keer dat het model `eat` koos, was de honger 0 |
| Uitnodigen kon zelden | `invite` mogelijk bij 30 van de 830 modelbeslissingen. 220 keer samen in een kamer, maar 186 keer was de ander bezig met `move` en nog zichtbaar in de oude kamer |
| Model koos niet voor praten | Bij de 30 kansen: 27 keer `move`, 3 keer `eat`, 0 keer `invite` |
| Lopen was gratis pendelen | Elke kamer had één buur; lopen kostte evenveel energie als wachten |

Besloten is deze punten **niet** meer in de M1-wereld te repareren, maar als eisen mee te nemen in
de nieuwe wereld (ADR 0006, ADR 0007).

## 4. Open punten

| Punt | Wat | Stand |
|---|---|---|
| A | Gedrag met het echte model | Naar Phase 2 (ADR 0007, regels en meetpunten) |
| B | Twee-uurs soak | Gate aan het einde van M2a, met herstartstap |
| C | Soakcriteria bevestigen | Bevestigd voor de M2a-soak (ADR 0007, acceptatiepunt 6) |
| D | Herstart als soakstap | Onderdeel van de M2a-soak |
| E | Marge voor RAM en schijfruimte (open P0 in PHASE_0_DECISION) | Nog open. Schijfruimte niet gemeten. Het RAM-tekort kwam door Ollama's `llama-server` met mmap; opgelost met `use_mmap: false` (ADR 0006, correctie) |
| F | Opruimen: `feat/m1c` op GitHub, `gh` installeren, pytest-map in Temp, oude databases in `data/m1c` | Nog open |

## 5. Volgende stappen

1. M2a bouwen in de kleine stappen uit ADR 0007, op `feat/m2a`.
2. E en F tussendoor afhandelen.
3. Repetitie en twee-uurs soak met herstart als gate van M2a.
