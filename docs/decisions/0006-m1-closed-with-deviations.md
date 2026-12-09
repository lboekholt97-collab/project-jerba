# ADR 0006: M1 afgesloten met vastgelegde afwijkingen

Status: **Besloten door de technische lead**. Datum: 2026-12-07.
De technische lead schreef: "ik denk dus dat we kunnen accepteren dat het werkt, performance oke is,
en dat we de wereld moeten gaan bouwen. En dan kunnen we de zaken die we hier uit halen, daarin ook
weer testen." Op de vraag om dit vast te leggen, de backlog bij te werken en een Phase 2-voorstel te
schrijven antwoordde de lead: "alle drie!".

Dit besluit sluit M1 af. Het autoriseert **geen** Phase 2-implementatie. Daarvoor is
[ADR 0007](0007-phase-2-living-world.md) een voorstel dat apart goedgekeurd moet worden.

## Besluit

M1 telt als afgerond. De infrastructuur werkt en de prestaties zijn acceptabel voor de volgende
fase. De M1-acceptatie in [BACKLOG.md](../BACKLOG.md) is niet volledig gehaald; de afwijkingen
hieronder zijn bewust geaccepteerd. De onbewezen punten gaan als eisen mee naar Phase 2 en worden
daar in de nieuwe wereld getest, niet meer in de M1-wereld van drie kamers.

## Geaccepteerde afwijkingen van de M1-acceptatie

| # | Eis | Wat ontbreekt | Waar het alsnog bewezen wordt |
|---|---|---|---|
| 2 | Begrensd gesprek tussen beide inwoners | Alleen met de mock aangetoond. Met het echte model: 0 uitnodigingen, 0 uitspraken | Phase 2-acceptatie: gesprek met het echte model in de nieuwe wereld |
| 3 | Herstart behoudt alles, ook onder het echte model | Herstart met het echte model alleen in de repetitie (hervat op tick 284), niet als soakstap | Herstartstap in de Phase 2-soak |
| 5 | Time-out en onbereikbaar Ollama: begrensde fallback | Alleen met nep-transport getest; niet echt voorgekomen | Blijft tests met nep-transport; geen aparte echte storing vereist |
| 6 | Soak van twee uur met het echte model | 13 minuten gedraaid, bewust ingekort. Criteria waren voorstellen, niet bevestigd | Twee-uurs soak als gate in Phase 2, met criteria die de lead vooraf bevestigt |
| 7 | Checks zonder GPU, netwerk of Ollama | Tests gebruiken nep-transport, maar zijn niet apart met netwerk uit gedraaid | Ongewijzigd; kan bij gelegenheid met netwerk uit worden bevestigd |

Eisen 1 en 4 zijn met tests bewezen. Aanvullend speelde de agent de 874 opgenomen
echte-modelbeslissingen van de soak opnieuw af door de engine. Dat gaf exact dezelfde tick (915),
beslissingen, locaties, behoeften en 1780 events als de opgeslagen toestand. Replay werkt dus ook
met echte modeldata.

## Wat de soak wel liet zien

Uit de soak van 7 december 2026 (`qwen3:8b`, 13 minuten, rapport buiten Git in
`data/trials/m1c/soak/20261207-182607`):

- 830 modelaanroepen, 0 fouten, 0 door de breaker overgeslagen, 0 afgewezen door de engine.
- Latentie p50 441 ms, p95 545 ms. Prompttokens 695 -> 708 (eerste naar laatste kwart).
- Ollama-proces stabiel rond 125 MB, GPU-geheugen piek 6784 van 8192 MiB, GPU-temperatuur piek 59 C.
- Vrij systeem-RAM minimaal 769 MB. (Gecorrigeerd: niet door andere programma's, zie onderaan.)

## Analyse van het gedrag (82% `move`, geen gesprekken)

De agent speelde de beslissingen opnieuw af en bekeek per beslissing wat het model zag. Het zwakke
gedrag komt grotendeels uit de wereld en de engine, niet alleen uit het model:

1. **Het voedsel raakte op.** De wereld had 28 voedsel. De laatste maaltijd was op tick 226 van 915.
   Van de 24 keer dat het model `eat` koos, was de honger 15 keer 0. Daarna stonden beide inwoners
   op honger 100 en bleven alleen `move`, `wait` en `sleep` over.
2. **Uitnodigen was zelden mogelijk.** `invite` stond bij 30 van de 830 modelbeslissingen in het
   schema (3,6%). In 220 beslissingen stonden beide inwoners in dezelfde kamer, maar in 186 daarvan
   was de ander bezig met `move`. Wie vertrekt, blijft tot aankomst in de oude kamer zichtbaar,
   terwijl een bezette inwoner niet uitgenodigd kan worden.
3. **Als het kon, koos het model het niet.** Bij de 30 kansen: 27 keer `move`, 3 keer `eat`.
   De prompt noemt praten alleen terloops; de observatie is een kale JSON-dump.
4. **Lopen was gratis en zonder keuze.** Elke kamer had precies één buur, dus `move` was pendelen.
   Lopen kost evenveel energie als wachten.

## Eisen die meegaan naar Phase 2

Deze punten worden in het Phase 2-voorstel als eis of meetpunt opgenomen:

1. Voedsel mag binnen een soak niet structureel opraken; er is aanvoer.
2. Eten met een (bijna) volle maag kan niet; de engine handhaaft een drempel.
3. "Aanwezig" en "beschikbaar om te praten" kloppen tijdens beweging.
4. Lopen kost meer dan wachten.
5. Het soakrapport meet per actiesoort hoe vaak die mogelijk was én hoe vaak die gekozen werd.
6. De observatie bevat een korte samenvatting in gewone taal naast de gestructureerde velden.
7. Een gesprek met het echte model en een twee-uurs soak met herstartstap zijn onderdeel van de
   Phase 2-acceptatie.

## Wat open blijft

- De soakcriteria uit [M1C.md](../milestones/M1C.md) zijn nog steeds voorstellen. Ze worden voor de
  Phase 2-soak opnieuw voorgelegd.
- De operationele marge voor RAM en schijfruimte (open P0 in
  [PHASE_0_DECISION.md](../milestones/PHASE_0_DECISION.md)) is niet vastgelegd. Schijfruimte is niet gemeten.
- Opruimen: branch `feat/m1c` op GitHub, `gh` installeren, de tijdelijke pytest-map in Temp,
  oude testdatabases in `data/m1c`.

## Correctie (2026-12-07, na de M2a-repetitie)

De uitleg dat het lage vrije RAM door andere programma's kwam, was **fout**. Ollama 0.40 laadt het
model in een apart proces, `llama-server`. De sampler telde alleen processen die met `ollama`
beginnen en zag dat proces niet. `llama-server` hield met de standaardinstelling `use_mmap` een kopie
van ongeveer 5 GB van het model in het systeem-RAM vast, terwijl het hele model in VRAM stond.
Gemeten: 5235 MB met mmap, 925 MB zonder. De sampler telt `llama-server` nu mee en de adapter zet
`use_mmap: false`. Zie de aanvulling in [ADR 0007](0007-phase-2-living-world.md).
