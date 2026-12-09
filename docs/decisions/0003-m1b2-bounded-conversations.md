# ADR 0003: M1b.2 begrensde gesprekken met mocks

Status: **Goedgekeurd voor implementatie**. Datum: 2026-12-07.
De technische lead keurde dit contract expliciet goed met "ja dat is goed".
Dit autoriseert M1b.2 met mocks; geen push, PR of merge.
Backlog: gespreksgedeelte van M1-4, met privacy uit M1-3 en herstel uit M1-2.

M1a en M1b.1 zijn gemerged (PR #1 en #2; lokale basis c54394b).
De M1a-demo is bevestigd. Voor M1b.1 is implementatie/merge goedgekeurd;
een afzonderlijke uitgevoerde gebruikersdemo is niet bevestigd.
Dit contract vraagt uitsluitend toestemming voor de onderstaande M1b.2-implementatie.
De bestaande architectuur en eerdere milestones staan niet opnieuw ter goedkeuring.

## Gedrag en grenzen

- Een gesprek heeft precies twee configureerbare deelnemers. Per inwoner maximaal
  één open uitnodiging of actief gesprek. Geen groepsgesprek of berichten op afstand.
- De initiatiefnemer kan alleen een andere aanwezige, toegelaten en beschikbare
  inwoner uitnodigen. Beide hebben toegang tot dezelfde ruimte; niemand slaapt,
  verplaatst zich, eet of zit in een ander gesprek. Een technische wachtactiviteit
  mag bij de ontvanger nog lopen; antwoorden gebeurt op diens volgende vrije beurt.
- Uitnodigen bevat geen vrije tekst. De ontvanger kiest expliciet `accept` of `decline`;
  de initiatiefnemer kan met `end` intrekken. Zonder antwoord vervalt de uitnodiging
  na 4 ticks. Op de deadline is acceptatie niet meer toegestaan.
- Na acceptatie spreekt de initiatiefnemer eerst; daarna wisselen sprekers af.
  `say` bevat uitsluitend tekst en het eigen gespreks-ID. De engine bepaalt spreker,
  ontvanger, tijd en beurtindex. Geen door de provider gekozen afleverlijst.
- Beide deelnemers kunnen op hun eigen besliskans `end` kiezen, ook buiten hun spreekbeurt.
  Een legale fysieke actie (verplaatsen, eten, slapen) beëindigt eerst het gesprek of
  de uitnodiging in dezelfde transactie. Wachten laat het open. Er worden geen
  fysieke activiteiten afgebroken om iemand tot deelname te dwingen.
- Maximaal **6 uitspraken totaal**, maximaal **240 Unicode-tekens per uitspraak**;
  lege/uitsluitend witte tekst en besturingstekens worden afgewezen. Na uitspraak zes
  volgt direct sluiting. Een actief gesprek eindigt uiterlijk **16 ticks na acceptatie**;
  op die deadline wordt geen uitspraak meer afgeleverd.
- Na weigering, intrekking, expiratie of beëindiging geldt voor beide deelnemers
  **8 ticks cooldown** voordat zij weer mogen uitnodigen of uitgenodigd worden.
  Dit is per inwoner, zodat wisselen van gesprekspartner de grens niet omzeilt.
- Toegang en aanwezigheid worden opnieuw gecontroleerd bij acceptatie en iedere uitspraak.
  Verlies daarvan sluit het gesprek zonder verdere aflevering. Buitenstaanders krijgen
  geen uitleg die verborgen identiteit, ruimte of inhoud onthult.

Deze vaste limieten zijn fictieve ontwikkelregels, vastgelegd onder versie `m1b2-1`.
Geen nieuwe behoeften, relatiescores, beloftenmechaniek of sociaal doeltype.

## Scheduler en foutgedrag

Gespreksacties gebruiken de bestaande roterende scheduler en verbruiken een besliskans
met 1 tick activiteit voor de handelende inwoner. Effecten zoals acceptatie en aflevering
vinden bij de gevalideerde start plaats; de activiteit bewaakt het tempo. Een uitnodiging
of uitspraak roept nooit direct de provider voor de ander aan. Maximaal één voorstel
per normale besliskans, maximaal 4096 tekens output, geen retries.

De andere deelnemer kan wachten of stoppen wanneer het niet diens spreekbeurt is.
Behoeften en doeldeadlines blijven doorlopen. De mock geeft urgente fysieke behoeften
voorrang en kan daarvoor weigeren of uitstappen. Ongeldige output/providerexceptions
geven de bestaande algemene private afwijzing en wachtfallback; geen claimaflevering.
Verval wordt verwerkt vóór de volgende observatie/actie zodra de simulatietick de
deadline bereikt of passeert; geen wandkloktijd of offline inhaaltijd.

## Claims, observaties en geheugen

- Een uitspraak is een onveranderlijke **claim** met claim-ID, gespreks-ID, beurtindex,
  spreker-ID, ontvangers, tick en tekst. Het event bewijst dat iets is gezegd, niet
  dat de inhoud waar is. Tekst verandert geen voedsel, toegang, doelen of andere feiten.
- Voor deze increment zijn alleen de twee deelnemers gerechtigde ontvangers van
  gespreksinhoud en protocol-events. Geen meeluisteren door andere aanwezigen,
  geen latere aflevering aan bezoekers en geen terugzoeken in het adminlog.
- De spreker onthoudt de eigen uitspraak; de ontvanger uitsluitend werkelijk ontvangen
  uitspraken. Beide houden claimstatus en bron-ID, spreker, ontvangers en tijd intact.
  Geen automatisch kopiëren van private notities, doelen of herinneringen tussen deelnemers.
  Als een spreker eigen informatie uitspreekt, is dat een nieuwe toegeschreven claim;
  er wordt geen algemene semantische geheimendetector beloofd.
- De bestaande limieten blijven **32 herinneringen opgeslagen / 5 opgehaald** per inwoner,
  inclusief claimherinneringen. De eigen actieve gesprekscontext bevat daarnaast hoogstens
  de laatste **4** toegestane claims, chronologisch, plus vaste protocolmetadata.
  Dus maximaal 9 tekstdragende items van ieder 240 tekens in deze twee contextonderdelen.
  Dit is een teken-/itemgrens; een tokenizerbudget hoort bij M1c.
- Gesloten gesprekken verdwijnen uit de actieve checkpointcontext. Alleen begrensde
  eigen herinneringen, cooldown en het bestaande append-only adminlog blijven over.
  Adminhistorie groeit op schijf; providercontext groeit daar niet mee.

## Opslag en compatibiliteit

Uitnodiging, deelnemers, status, volgende spreker, deadlines, cooldown, begrensde claims,
herinneringen, klok, activiteit, beslissing en events delen de bestaande SQLite-transactie.
Gespreks-ID wordt afgeleid van de uitnodigingsactie-ID, claim-ID van de spreekactie-ID.
Herhaling van een opgeslagen actie retourneert het eerdere resultaat zonder nieuwe
aflevering of herinnering; conflicterend ID-hergebruik blijft geweigerd.
Een niet-gecommitteerde beurt mag opnieuw worden uitgevoerd; een gecommitteerde niet.

Nieuwe velden passen in checkpoint- en event-JSON: relationeel schema blijft 1,
geen nieuwe dependencies of service. `conversations: true` vereist `cognition: true`
en start een nieuwe wereld met regels-/cognitieversie `m1b2-1`.
M1a en M1b.1 blijven ondersteund met hun eigen gedrag en versies; geen automatische
omzetting van bestaande databases. Onbekende versies worden geweigerd.
Nieuwe fictieve fixture: `tests/fixtures/m1b2.json`, met Mira en Sam en een aparte database.

## Kleine implementatiestappen na goedkeuring

1. Domeintypen en deterministisch protocol in een kleine `conversations.py`,
   actievalidatie/schedulerintegratie en tests voor toestanden, limieten en fallback.
2. Private observaties, claimherinneringen, checkpointcompatibiliteit en hersteltests.
3. Deterministische mock, fixture en CLI-weergave via bestaande `observe`/`status`;
   gebruikersdemohandleiding, backlog en goedkeuringsregistratie bijwerken.

Iedere stap blijft reviewbaar op `feat/m1b2`, met één agent. Geen push, PR of merge
zonder nieuwe autorisatie. De gebruiker voert demo's en eventuele modelruns uit.

## Acceptatie en verificatie

- Tests voor uitnodigen, expliciet accepteren/weigeren, intrekken, stoppen door beide
  deelnemers, vertrek, ontoegankelijke/afwezige/bezige deelnemers en dubbele uitnodigingen.
- Exacte grensgevallen: 6/7 uitspraken, 240/241 tekens, deadlines, cooldown,
  beurtvolgorde, outputlimiet, providerexception en geen recursieve providercalls.
- Privacytests met fictieve sentinels, inclusief een derde inwoner alleen als testfixture:
  buitenstaander, slaper en latere bezoeker krijgen geen claims; eigen notities/doelen
  lekken niet via protocol of foutmeldingen. Onjuiste claims veranderen geen wereldfeiten.
- Herstart tijdens uitnodiging, na acceptatie, na uitspraak en tijdens cooldown behoudt
  exact de protocolstaat. Procesuitval vóór/na commit en rollback tijdens expiratie/sluiting
  leveren geen halve statuswijzigingen, dubbele claims of dubbele herinneringen op.
- Opgenomen replay geeft identieke staat en eventvolgorde. Een run met 1000 mockbeslissingen
  bewaakt context-, gespreks- en geheugengrenzen en voortgang van fysieke activiteiten.
- Bestaande M1a/M1b.1- en benchmarktests blijven slagen zonder netwerk, GPU of Ollama.
  Vereiste checks: `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest`
  en `git diff --check`. Dit zijn acceptatie-eisen, nog geen M1b.2-testresultaten.

Echte inference, modelkwaliteit, formele RAM-metingen en langdurige stabiliteit blijven M1c.
Economie, graphics, website en uitbreiding van de demopopulatie vallen buiten dit contract.
