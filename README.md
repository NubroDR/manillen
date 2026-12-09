# Manillen

Manillen organiseert 2v2-manillen-tafels voor een familie-speeldag. De beheer-app (Shiny for Python) zoekt een eerlijke spelersverdeling, bewaart de speeldag, genereert scorebladen en houdt de scores bij; de publieke site toont klassementen, speeldagen en spelersprofielen.

## Projectstatus

De repository bevat twee delen:

- de **beheer-app** (`app.py`, Shiny for Python) op de NAS: speeldag opmaken, scorebladen, scores invoeren, seizoenen beheren en publiceren;
- de **publieke site** (`site/`, statisch, vanilla JS met afgeleide JSON) op <https://nubrodr.github.io/manillen/>, live sinds 2026-12-02: tussenstand, speeldagen, scores, parenhistoriek, seizoenen, Hall of Fame en spelersprofielen.

De beheer-app publiceert alleen afgeleide JSON naar de publieke site. De vroegere Shinylive-app (`mirror_app/`) is in Fase 6 verwijderd; de publieke momentopname die ze gebruikte staat nu in `preview_data/`. Wijzigingen aan de publieke site gaan eerst naar de aparte preview <https://nubrodr.github.io/manillen-preview/>.

Sinds 2026-12-02 draait de NAS op een ID-versie van de gegevens (stabiele PlayerID's en LocationID's) en beheert de beheer-app spelers en locaties zelf (7D). Profiel-URL's op de publieke site gebruiken de naam. Ook Fase 8 (tafelverdeling via lokaal zoeken) en de review-opvolging (R-01 – R-31) zijn afgerond. De afgewerkte plannen staan in [`plans/archief/`](./plans/archief/), onder meer [het implementatieplan](./plans/archief/IMPLEMENTATIEPLAN_PROFIELEN_IDS_MOBIEL_v3.md) en [het testplan](./plans/archief/TESTPLAN_ACCEPTATIE_v3.md).

## LLM-context en wijzigingsbasis

AI-instructies staan dubbel: `.github/` voor GitHub Copilot (`copilot-instructions.md`, `instructions/`, `skills/`) en `.claude/` voor Claude Code (`rules/`, `skills/`). Pas één kant aan en draai daarna `python sync_ai_instructions.py --from github` of `--from claude`; `tests/test_ai_instructions_sync.py` faalt als ze verschillen.

Dit README is de canonieke projectcontext voor nieuwe feature-verzoeken, bugs, refactors en AI/LLM-hulp. Gebruik dit bestand als eerste input bij een nieuw wijzigingsverzoek: het beschrijft het actuele doel van het project, de huidige architectuur, deploy-omgeving, relevante bestanden, dataflow en onderhoudsregels.

Belangrijk: als een wijziging groot genoeg is om de app, de dataflow, de deploy, de interfaces of de projectstructuur te beïnvloeden, dan moet ook dit README direct worden bijgewerkt. Een verouderd README is een projectprobleem, niet alleen een documentatieprobleem.

## README-onderhoudsregel

Wanneer een wijziging een van deze punten raakt, werk dan dit bestand direct bij in dezelfde change:

- nieuwe of gewijzigde app-functionaliteit
- nieuwe datafiles of gewijzigde CSV/Excel-structuur
- gewijzigde deployment of Docker/NAS-opzet
- nieuwe GitHub Actions- of publish-workflows
- architectural changes in `app.py`, `site/` of workflow
- nieuwe env-vars, startup-commando's of lokale/ publieke deploy-flow
- wijziging in spelregels, scorelogica of onderliggende berekeningen

Kortom: als een wijziging "groot" is, dan is een README-update verplicht. Als een wijziging klein is maar de gebruikersworkflow of projectcontext beïnvloedt, ook dan upgraden.

## Functies

- Spelers selecteren met een typeahead-selector.
- Automatisch tafels van vier spelers indelen met zo weinig mogelijk herhaalde partners.
- Indelingen bewaren; speeldagen verwijderen via **Beheer** in de beheer-app.
- Speeldagen tonen spelers per tafel, gerangschikt op W-L; de volledige matchups en scores staan apart in Scores. Met de filter *Speeldag* toon je één dag (`#/speeldagen?seizoen=…&datum=…`); in het spelersprofiel opent een datum onder *Aanwezigheid per seizoen* meteen die speeldag. Een nieuwe pagina opent bovenaan, een filterwijziging behoudt de scrollpositie.
- Excel-scorebladen genereren vanuit een opgeslagen speeldag, met alleen het benodigde aantal reservevelden.
- Reservenamen per speeldag opslaan en automatisch opnieuw laden; reserves krijgen een afwijkende Excel-stijl.
- Scores voor de drie 2v2-spellen per tafel invoeren.
- Gelijke scores worden geweigerd; bestaande gelijke uitslagen blijven ongewijzigd, tellen niet mee in klassementen en worden als ongeldig aangeduid.
- Alle ingevulde scores voor een speeldag met één knop opslaan; onvolledige spellen worden overgeslagen met een melding.
- Op de publieke site: tussenstand, speeldagen, scores, parenhistoriek, seizoenen en Hall of Fame bekijken (de beheer-app toont deze overzichten niet meer).
- Startscherm **Vandaag** in de beheer-app met de stappen van de speeldag: indeling, scorebladen, scores en of de publieke site al bijgewerkt is.
- Doorklikbare spelersnavigatie op de publieke site: op elke pagina is de spelersnaam zelf de link naar het profiel. De naam oogt als gewone tekst (geen blauw, geen onderstreping), kleurt bij hover/focus in de accentkleur met tooltip "Ga naar profiel" en heeft een tikzone van 44×44 px. Reserveplaatsen en ingevulde reserves (`*`) zijn geen link. Profielpagina's tonen seizoensresultaten en geregistreerde speeldagen met locaties.
- Spelersprofielen tonen aantal speeldagen, W-L, winstpercentage ("niet beschikbaar" bij 0 spellen), saldo, 3-0-tafels, Hall-of-Fame-prijzen, plaats per seizoen, rankingverloop (inline SVG met tabel), recente vorm over de laatste vijf speeldagen en een partneroverzicht. Alles wordt in Python berekend (`manillen_core/profile_helpers.py`); spellen als ingevulde reserve tellen niet mee voor het eigen profiel.
- De publieke site publiceren naar GitHub Pages (statische site sinds de cutover van 2026-12-02).

## Projectstructuur

```text
.
├── app.py                    # Beheer-app (Shiny) voor de NAS.
├── data_paths.py             # Datastore-root en fail-closed resolutie via active-version.json.
├── manillen_core/            # Gedeelde CSV-, seizoen-, score-, profiel-, referentie- en spelers-/locatiebeheerhelpers.
├── manillen_functions.py     # Indeling (aanroep), paringen en scorebladlogica.
├── score_functions.py        # Schrijfbare scoreworkflow met gedeelde scoreberekening.
├── reserve_assignments.py    # Datumgebonden CRUD voor ingevulde reservenamen.
├── github_publish.py         # Uploadt alleen afgeleide JSON en dispatcht de Pages-workflow.
├── profile_data.py           # Read-only nulmeting voor datamigratie.
├── diagnose_data.py          # Read-only diagnose van de datastore op sporen van bekende fouten.
├── repair_data.py            # Herstel van dubbele speeldagen en verweesde scores/reservenamen.
├── requirements.txt          # Vastgepinde dependencies voor de volledige app.
├── requirements-dev.txt      # Vastgepinde pytest en de runtime-dependencies voor tests.
├── Dockerfile                # Image voor de volledige NAS-app.
├── docker-compose.yml        # Portainer Stack-configuratie.
├── docker-entrypoint.sh      # Seedt ontbrekende bestanden; naast een ID-versie alleen rootbestanden.
├── .dockerignore             # Beperkt de Docker build context.
├── publish_mirror.py         # Bouwt de publieke site uit CSV-data of een JSON-archief (workflow).
├── generate_static_snapshot.py # Afgeleide JSON voor de publieke site; ook de buildId-controle.
├── build_static_site.py      # Bouwt de publieke site in een lege outputmap.
├── prepare_legacy_pages.py   # Vangnet in de Pages-workflow bij terugdraaien naar een Shinylive-export.
├── migrate_ids.py            # Maakt een privé, alleen-lezen ID-migratievoorstel.
├── stage_ids.py              # Bouwt een gevalideerde, inactieve ID-stagingversie.
├── versioned_data.py         # Schema- en referentievalidatie voor ID-datasets.
├── data_versions.py          # Full backup, atomische activering en rollback.
├── sync_ai_instructions.py  # Houdt AI-instructies in .github (Copilot) en .claude (Claude Code) gelijk.
├── CLAUDE.md                 # Startpunt voor Claude Code; regels/skills in .claude/.
├── site/                     # Bronbestanden van de publieke site (vanilla JS).
├── www/                      # CSS en JavaScript van de beheer-app.
├── static_snapshot.zip       # JSON-only invoerarchief voor de handmatige Pages-workflow.
├── data/
│   ├── AllPlayers.csv        # Beschikbare spelers, één naam per regel.
│   ├── pairings.csv          # Partnerhistoriek met Player1, Player2, Count.
│   ├── pairings_history.csv  # Opgeslagen tafels per Date, Table, Players, Season en Location.
│   ├── scores_history.csv    # Scores per Date, Table en Game.
│   ├── reserve_assignments.csv # Ingevulde reservenamen per Date en Slot.
│   ├── Scorebladen.xlsx      # Leeg Excel-template.
│   └── Scorebladen/          # Gegenereerde scorebladen; lokaal genegeerd door git.
├── preview_data/             # Publieke CSV-momentopname voor preview en lokale demo (geen NAS-data).
├── tests/                    # Geïsoleerde pytest-suite en tijdelijke fixtures.
├── legacy/
│   ├── ManillenGUI.py        # Oude Tkinter/ipywidgets-interface.
│   └── Manillen.ipynb        # Oude notebook-workflow.
└── docs/                     # Gegenereerde statische publieke site voor GitHub Pages (via publish-mirror.yml).
```

De gegenereerde bestanden onder `data/Scorebladen/` worden niet getrackt; het lege `data/Scorebladen.xlsx`-template blijft wel behouden.

## Aan de slag

Gebruik Python 3.11 of nieuwer. Maak bij voorkeur een virtuele omgeving aan en installeer de dependencies vanuit de repository-root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
shiny run app.py
```

Open daarna de URL die Shiny toont, normaal `http://127.0.0.1:8000`.

Voor geïsoleerde lokale tests wordt `MANILLEN_DATA_DIR` gebruikt. Zonder deze variabele blijft de projectmap `data/` de standaard. Installeer de testafhankelijkheden en voer pytest uit:

```powershell
pip install -r requirements-dev.txt
pytest
```

De tests zetten `MANILLEN_DATA_DIR` naar een tijdelijke map. `tests/`, `requirements-dev.txt` en `data/hall_of_fame_check.csv` worden niet in het Docker-image opgenomen.

`.github/workflows/tests.yml` draait dezelfde suite bij elke push en pull request op Ubuntu met Python 3.12, zonder secrets. Op Windows hebben de entrypoint-tests (`tests/test_deployment_startup.py`) Git Bash nodig. Ze zoeken die via `git` en op de standaardlocaties van Git for Windows; staat Git Bash elders, zet dan `MANILLEN_GIT_BASH_ROOT` op die map (de map met `bin/bash.exe`).

`requirements.txt` en `requirements-dev.txt` pinnen de geteste versies, en de Dockerfile gebruikt een vaste Python-patchversie. Een herbouw op de NAS haalt zo geen onverwachte versie binnen. Upgrade bewust: pas de pin aan en laat CI groen draaien.

## Datamigratie nulmeting

`profile_data.py` maakt een read-only JSON-rapport met CSV-schema's en aantallen, naamvarianten en onbekende verwijzingen, conflicterende aliassen, ongeldige of gelijke scores, drift tussen partnercounts en pairing history, en de huidige imports en CSV-routes. Het leest standaard de geconfigureerde `MANILLEN_DATA_DIR` (of `data/`) en schrijft niets naar de datastore:

```powershell
python profile_data.py
```

Namen zijn standaard weggelaten uit het rapport. Voeg `--include-names` alleen toe voor een lokale, private mappingreview; deel of publiceer die uitvoer niet. Een alternatieve datastore kan met `--data-dir <pad>` worden gecontroleerd.

`migrate_ids.py` maakt de eerste alleen-lezen stap van Fase 3: een JSON-voorstel met willekeurige PlayerID's/LocationID's, aliassen, bronhashes en de datakwaliteitsbevindingen. Geef altijd een nieuwe outputlocatie buiten de datastore op:

```powershell
python migrate_ids.py --data-dir "<datastore>" --proposal-output "<private reviewmap>\manillen-id-proposal.json"
```

Het voorstel bevat namen en is dus privé. Het commando weigert de actieve datastore als uitvoerlocatie, overschrijft geen bestaand voorstel en verandert geen bronbestanden. Het voorstel blijft `pending`; niet-poolspelers en locaties krijgen geen automatische actieve status.

Na een private mappingreview kan een stagingversie worden gebouwd. De reviewer moet in het voorstel alle `Active`- en `PoolMember`-statussen invullen en een aparte approval-JSON maken die exact de hash van dat voorstel noemt:

```json
{
  "status": "approved",
  "proposal_sha256": "<proposal_sha256 uit het reviewed voorstel>",
  "approved_by": "<reviewer>",
  "approved_at": "2026-11-04T12:00:00+01:00"
}
```

De hash in het voorstel moet overeenkomen met de inhoud; iedere wijziging aan het voorstel maakt de bestaande hash ongeldig. Bewaar het reviewed voorstel als een nieuwe privé-kopie en bereken daarna de hash opnieuw:

```powershell
python -c "import json; from pathlib import Path; from migrate_ids import calculate_proposal_hash; s=Path(r'<original proposal.json>'); p=Path(r'<new reviewed proposal.json>'); d=json.loads(s.read_text(encoding='utf-8')); d['proposal_sha256']=calculate_proposal_hash(d); p.open('x', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=2)+'\n')"
```

Maak vervolgens de approval-JSON met deze nieuwe hash. Bewaar voorstel, approval en staging buiten de repository en de datastore. De stagingopdracht weigert een pending, gewijzigd of verouderd voorstel, overschrijft geen bestaande uitvoermap en activeert de data niet:

```powershell
python stage_ids.py --data-dir "<tijdelijke datastore>" `
  --proposal "<private reviewmap>\proposal.json" `
  --approval "<private reviewmap>\approval.json" `
  --staging-output "<private stagingmap>"
```

`data_paths.py` ondersteunt `active-version.json`: zonder manifest blijft de huidige datastore-root actief; met manifest worden de negen ID-CSV's uit `versions/<active_version>/` gecontroleerd op schema's en verwijzingen. `ReferenceAdapter` is de enige laag die speler- en locatie-ID's naar namen vertaalt en omgekeerd; hij valideert een versie alleen opnieuw als een bestand ervan (of het manifest) veranderd is, op pad, wijzigingstijd en grootte (review R-29); de domeinhelpers blijven eigenaar van hun eigen CSV-lees-/schrijfwerk. De schrijfbare Shiny-app leest en schrijft in die actieve versie en toont namen in de UI en Excel-uitvoer; legacyseizoensbronnen en scorebladbestanden blijven in de datastore-root. De snapshotgenerator en archiefopbouw lezen de actieve ID-versie en exporteren alleen namen en afgeleide JSON; deze route draait sinds 2026-12-02 op de NAS. `data_versions.py` biedt full-backup en manifest-activering/rollback:

```powershell
python data_versions.py activate --data-dir "<testdatastore>" `
  --staging "<private stagingmap>" `
  --backup-output "<nieuwe externe backupmap>" --confirm
python data_versions.py rollback --data-dir "<testdatastore>" `
  --backup-output "<nieuwe externe rollback-backupmap>"
```

De backup is een unieke, geverifieerde kopie van de volledige datastore. Activering kopieert een gevalideerde stagingversie naar `versions/` en wijzigt daarna alleen `active-version.json` via een tijdelijke file en atomische replace; vóór die replace blijft de vorige versie actief. Rollback weigert standaard als bestanden sinds activering zijn veranderd en rapporteert de rij-aantallen; `--confirm-data-loss` is vereist om die wijzigingen bewust te laten vallen. Oude versies worden nooit verwijderd.

Spelers hernoem je in **Beheer > Spelers** (`registry_admin.rename_player`): de PlayerID en alle historiek blijven gelijk, de oude naam wordt een alias (bron `rename`) en profiel-URL's op basis van de oude naam blijven werken. Reeds gemaakte Excelbestanden worden niet aangepast. Het vroegere offline commando `rename_player.py` is verwijderd (review R-30): het weigerde zodra de app iets bewaard had, en zolang de container draaide, schreef de app verder in de oude versie.

De migratiecommando's hierboven (`migrate_ids.py`, `stage_ids.py`, `data_versions.py activate`) zijn op 2026-12-02 eenmalig gebruikt om de NAS naar een ID-versie over te zetten. Gebruik ze nu alleen nog met een tijdelijke testdatastore; `data_versions.py rollback` is de terugweg, na een backup.

## Publieke site: opbouw en preview

De berekeningen voor de beheer-app en de generator staan in `manillen_core/`. `generate_static_snapshot.py` maakt alleen afgeleide JSON en `build_static_site.py` assembleert die met de statische bronbestanden uit `site/`. Beide schrijven uitsluitend naar een expliciet opgegeven, lege outputmap. Gebruik voor tests een tijdelijke datastore, bijvoorbeeld een kopie van `preview_data/`:

```powershell
$env:MANILLEN_DATA_DIR = "<tijdelijke fixturemap>"
python build_static_site.py --output "<nieuwe lege previewmap>"
python -m http.server --directory "<previewmap>" 8000
```

`github_publish.py` genereert op de NAS een afgeleide JSON-snapshot en uploadt die als één `static_snapshot.zip`; de bron-CSV's worden niet door deze nieuwe knopstroom geüpload. De handmatige `publish-mirror.yml`-workflow assembleert het archief met `publish_mirror.py` naar `docs/`, zonder Shinylive-installatie. Twee publicaties kort na elkaar lopen na elkaar (`concurrency: publish-mirror`, review R-21); een wachtende run haalt bij zijn start de nieuwste upload op. De eerste productiepublicatie (cutover) gebeurde op 2026-12-02 vanuit de NAS-knop **Opslaan en publiceren**: upload `01d9a5c`, Publish-run `46872805548` en Pages-run `46872852790` geslaagd. Terugdraaien kan door de commit "Update public Manillen mirror" op `main` terug te draaien; de Pages-workflow publiceert dan de vorige `docs/`.

Op de publieke site haalt `site/app.js` `data/manifest.json` op met `cache: "no-cache"`, zodat een nieuwe publicatie meteen zichtbaar is ondanks de cache van tien minuten van GitHub Pages; de andere databestanden dragen de `buildId` in hun adres. Op gsm (≤ 600 px) is de paginakop compact, en staan de filters van Tussenstand, Speeldagen en Scores ingeklapt achter één knop **Filters** die de actieve filters opsomt (bv. `2026-2027 · 2026-09-19 · Tafel 1 · Bruno`); op grotere schermen en bij Parenhistoriek blijven ze altijd zichtbaar. Het inline script in `site/index.html` toont die knop al vóór de eerste weergave, zodat er niets verspringt; en in de tussenstand blijven # en Speler staan terwijl je de cijfers horizontaal verschuift. Op de publieke site toont Speeldagen W-L-resultaten pas na afloop van de speeldag in de tijdzone `Europe/Amsterdam`; de pagina ververst de status bij een datumwissel. Tot die tijd toont de tafel de spelerslijst zonder uitslagen. Na afloop staan de spelers verticaal gerangschikt op W-L met een plaatsnummer: de plaats volgt uit (gewonnen, gespeeld), gelijke waarden delen een plaats (bv. 1, 2, 2, 2) en het saldo telt niet mee. Een tafel zonder drie geldige spellen krijgt het label Onvolledig; een dubbele spelrij (zelfde datum, tafel en spelnummer) telt nergens mee, ook niet in Tussenstand en profielen, en wordt bij de tafel gemeld. ingevulde reservespelers krijgen, net als in Scores en de Tussenstand, een `*` achter hun naam. Elk W-L-resultaat (bv. 2-1) is een link naar **Scores** met het seizoen, die speeldag en die speler als filter; ook de resultaten onder **Recente vorm** op een spelersprofiel linken zo. Een speeldag in de seizoensbestanden draagt daarvoor zijn eigen `season`, ook in `all.json`. Staat in de spelersfilter van Scores een volledige spelersnaam van dat seizoen, dan toont Scores alleen die speler ("An" toont dus geen Johan); twee volledige namen met `+` ("Bruno + Zoë") tonen de spellen die ze samen in één team speelden; andere tekst zoekt op een deel van de naam. Scores heeft ook een filter **Tafel** (`tafel` in de URL; vervalt bij een ander seizoen of andere speeldag). Verdere doorklikken: in Scores opent de datum die speeldag; op Speeldagen opent de tafeltitel (na afloop, met uitslagen) de spellen van die tafel en de datumtitel de dagstand in de Tussenstand; op Seizoenen opent de seizoensnaam de tussenstand (alleen seizoenen met individuele scores); onder Rankingverloop opent de datum in de tabel die speeldag; in de Tussenstand openen Gewonnen en Gespeeld de spellen van die speler (in het seizoen of op de gekozen speeldag); op een profiel opent Partners › Samen de spellen met die partner (in het actieve seizoen), en in Per seizoen openen Seizoen en Plaats de tussenstand, Gespeeld de spellen en Aanwezig de speeldagen van dat seizoen (alleen voor seizoenen met individuele scores). Tussenstand en Scores filteren per seizoen (zonder optie voor alle seizoenen); oude seizoenen zonder individuele scores (`hasIndividualData: false`) staan grijs en niet-kiesbaar in de seizoenfilters, en een link naar zo'n seizoen valt terug op het actieve seizoen. Een spelersprofiel heeft geen filters: het toont zelf alle seizoenen met data; Seizoenen toont één overzichtsrij per seizoen en linkt naar de speeldagen wanneer die beschikbaar zijn. Mobiele tabellen blijven tabellen en kunnen horizontaal worden verschoven zonder pagina-overflow. Om verspringen tijdens het laden te vermijden (CLS) maakt een klein inline script in `site/index.html` vóór de eerste weergave lege plaatshouders voor de filters van de route; de aantallen moeten gelijk blijven aan `filterFieldCount` in `site/app.js` (de snapshottest controleert dit). De laadstatus is schermhoog, zodat de voettekst pas na het laden in beeld komt.

## Beheer-app (NAS)

De NAS-app is de **beheer-app** voor de organisator; alle overzichten om te bekijken staan op de publieke site. De app heeft vijf tabbladen, mobile-first:

1. **Vandaag** (start): de speeldag van vandaag, anders de volgende geplande, anders de laatste. De vier stappen zijn indeling bewaard, scorebladen (met ingevulde reservenamen), scores (*x van y tafels volledig ingevuld*) en gepubliceerd, elk met een knop naar het juiste tabblad en de juiste datum. Zonder speeldag vandaag staat er een knop **Speeldag opmaken**.
2. **Speeldag**: datum (verplicht, standaard vandaag in `Europe/Brussels`; Nederlandse kalender, week vanaf maandag), locatie, seizoen, spelers en indeling genereren en bewaren. Vanaf 992 px staat het formulier links en de indeling rechts. Het locatieveld heeft een wisknop (44 px, ook met het toetsenbord); daarna staat de cursor weer in het veld en wordt een getypte naam een nieuwe locatie ("Nieuwe locatie: …"). Na het bewaren is het locatieveld weer leeg. De teller onder de spelers zegt hoeveel reserves nodig zijn, en de keuzelijst toont per indeling hoe vaak tafelgenoten al samen speelden ("niemand speelde al samen" of "max. 2× al samen"). Na het bewaren verschijnen knoppen naar **Scorebladen** en **Scores invoeren** voor die datum.
3. **Scorebladen**: reservenamen, genereren en downloaden. Het sjabloon heeft de bladen "Tafel 1" tot "Tafel 4"; voor tafel 5 en verder kopieert `fill_scorebladen` het lege blad "Tafel 1" met zijn afdrukinstellingen (afdrukbereik, pagina-instelling, marges, kop- en voettekst); de titel (A1) krijgt het eigen tafelnummer en een themakleur die nog geen ander blad gebruikt, zodat ook 17 of meer spelers scorebladen krijgen. Het sjabloon zelf wordt niet gewijzigd. Een reserve moet een geregistreerde speler zijn: een onbekende naam geeft "… is geen geregistreerde speler. Voeg die eerst toe in Beheer > Spelers (actief, niet in de pool) en bewaar dan opnieuw." en er wordt niets bewaard; de getypte naam blijft in het veld staan. Wijken de velden af van wat bewaard is, dan staat er **Niet bewaard**. Status en download horen bij de gekozen speeldag: na een datumwissel biedt de knop nooit het scoreblad van een andere datum aan.
4. **Scores invoeren**: zie hieronder.
5. **Beheer**: *Publiceren* (status en knoppen), *Speeldagen* (lijst per seizoen met tafels en scorestatus, knop naar de scores, **Locatie** om de locatie van een bewaarde speeldag te kiezen of te wijzigen voor alle tafels (met een bevestiging na het bewaren), en **Verwijder** met bevestiging), *Spelers* (speler toevoegen; per speler **Wijzig** voor naam en status *In de pool*, *Actief, niet in de pool* of *Inactief*), *Locaties* (toevoegen; naam wijzigen, actief of inactief) en *Seizoenen* (lijst met status, nieuw seizoen starten, afgesloten seizoen heropenen). De tabbladen staan samen in één `<main>` en elk tabblad heeft één `<h1>` (axe zonder meldingen).

**Spelers en locaties (7D).** Werkt alleen met een actieve ID-versie (`manillen_core/registry_admin.py`). Elke wijziging van `players.csv`, `locations.csv` of de aliasbestanden gaat via de gedeelde schrijfhelper (zie **Veilig schrijven**): de nieuwe versie wordt eerst gevalideerd en pas daarna weggeschreven. Namen mogen niet gelijk zijn aan een andere naam of alias van een andere speler; hoofdletters, accenten, spaties en leestekens tellen daarbij niet, want zulke namen zouden dezelfde profiellink krijgen (`name_key` in `manillen_core/reference_helpers.py`, zoals de slug van de publieke site). Een naam is niet leeg, heeft hoogstens 60 tekens, minstens één letter of cijfer, geen `|`, `<` of `>`, begint niet met `=`, `+`, `-` of `@` (Excel leest dat als formule) en is niet `Reserve n`. De spelerslijst in het script van **Speeldag** wordt ge-escaped (`script_json`), zodat ook een oude naam met `</script>` de pagina niet breekt.

**Andere schrijfwijzen.** In het spelervenster van **Beheer > Spelers** staan de andere schrijfwijzen (aliassen) van een speler, met hun herkomst: vroegere naam, uit de oude gegevens of toegevoegd in Beheer. Een nieuwe schrijfwijze, bijvoorbeeld een oude naam uit de prijzenlijst, wordt meteen bewaard (`registry_admin.add_player_alias`, bron `beheer`) en daarna overal herkend als die speler. Ze mag niet bij een andere speler horen; een variant die alleen accenten toevoegt of weglaat aan de eigen naam mag wel, want opzoeken gebeurt exact. Alleen schrijfwijzen die in Beheer zijn toegevoegd, kun je daar weer verwijderen; vroegere namen en migratie-aliassen blijven staan, zodat oude links en namen blijven werken. Heeft een oudere alias toch dezelfde profiellink als een andere speler, dan slaat de snapshot die aliasroute over met een waarschuwing in het log, in plaats van het publiceren te stoppen. Een nieuwe naam geldt meteen voor alle vroegere speeldagen en scores (die bewaren de ID); de oude naam wordt een alias, zodat getypte namen en oude profiellinks blijven werken. Een inactieve speler zit nooit in de pool. **Speeldag** stelt alle actieve spelers voor en selecteert standaard de pool; de locatielijst toont de actieve locaties, en een getypte nieuwe locatie wordt bij het bewaren automatisch geregistreerd. `update_pairs_in_csv` controleert de locatie vóór er iets geschreven wordt, zodat een fout nooit partnertellingen ophoogt zonder bewaarde speeldag. Na een wijziging toont **Vandaag** dat de publieke site verouderd is; publiceer om de namen ook daar bij te werken.

**Bewaren, vervangen en verwijderen.** Een speeldag bewaren vraagt altijd een datum; de app valt niet meer terug op de serverdatum. Bestaat er op die datum al een speeldag, dan zegt het bevestigingsvenster dat vooraf ("Op 2026-12-10 bestaat al een speeldag (2 tafels, 0 spellen met scores).") en biedt het **Vervangen** alleen aan zolang die speeldag geen scores heeft; met scores kan je alleen terug. Vervangen verwijdert de oude tafels en reservenamen van die dag, past de paartellingen aan en bewaart de nieuwe indeling in één stap. **Verwijder** in Beheer > Speeldagen toont vooraf hoeveel tafels, spellen met scores en reservenamen er weggaan, en verwijdert ze samen, met de paartellingen. Bij vervangen en verwijderen komen de verwijderde rijen eerst als JSON in de map `verwijderd/` van de datastore-root, zodat ze hersteld kunnen worden (`manillen_core/playday_admin.py`).

**Veilig schrijven.** Alle schrijfacties van de beheer-app (speeldagen, scores, reservenamen, locatie van een speeldag, seizoenen, spelers en locaties) gaan door `replace_csv_files` in `manillen_core/safe_write.py`. Die rendert alle gewijzigde bestanden, valideert in een ID-versie eerst de volledige nieuwe versie op een tijdelijke kopie, schrijft elk bestand via een tijdelijk bestand met `fsync` en `os.replace`, en zet bij een fout halverwege de al vervangen bestanden terug. Een actie die ongeldige gegevens zou opleveren, wordt dus geweigerd zonder iets te wijzigen, met een Nederlandse melding (`manillen_core/data_problems.py`). Meerdere bestanden worden na elkaar vervangen: elk bestand is altijd volledig, maar het geheel is niet één atomische operatie.

**Veilige modus.** Zijn de gegevens bij het starten toch ongeldig, dan start de container wel, maar toont de app alleen een onderhoudspagina: wat er mis is (bestand en rij, in het Nederlands), dat er niets gewijzigd is, en de herstelstappen. In die modus zijn er geen schrijfacties. Na het herstel herstart je de container.

De beheer-app oogt als de publieke site: dezelfde kleuren en lettertypes (geen externe webfonts meer), dezelfde kop met logo, themaknop (licht/donker, onthouden onder `manillen-theme`; Bootstrap volgt via `data-bs-theme`; op beide sites zet een klein script in `<head>` het donkere thema vóór de eerste weergave, ook als `site/app.js` traag of geblokkeerd is) en navigatie, op gsm en tablet (≤ 900 px) als hamburgermenu (`www/admin_shell.js`). Het menu bevat ook de link naar de publieke site. De pagina wordt per bezoek opgebouwd, zodat een herladen altijd de actuele speeldagen en seizoenen toont; na bewaren of verwijderen worden de datumkeuzes meteen bijgewerkt.

**Publicatiestatus.** De beheer-app berekent de `buildId` die een publicatie van de huidige data zou krijgen (`snapshot_build_id` in `generate_static_snapshot.py`, een inhoudshash, zonder iets te schrijven) en vergelijkt die met `data/manifest.json` van de live site (`manillen_core/admin_helpers.py`). Gelijk betekent dat de publieke site de huidige gegevens toont. Dat gebeurt in de achtergrond (Shiny `ExtendedTask`) bij het openen, na opslaan of verwijderen, na publiceren en via **Opnieuw controleren**. Is de site niet bereikbaar, dan meldt de app dat de controle niet lukte; publiceren blijft gewoon mogelijk. Kloppen de lokale gegevens niet (de snapshot kan niet gebouwd worden), dan zegt de app dat, met de uitleg van de fout, in plaats van naar de internetverbinding te verwijzen; ook publiceren meldt dan "Niet gepubliceerd: de lokale gegevens kloppen niet". Ontbreekt een GitHub-instelling, dan zegt de melding welke en dat die in de stack in Portainer hoort.

## Tafelindeling en scores

De indeling (`manillen_core/table_allocation.py`, aangeroepen via `make_groups_greedy` in `manillen_functions.py`) zoekt lokaal: vanuit 24 geschudde startindelingen wisselt ze telkens twee spelers van verschillende tafels zolang dat beter is. Het doel wordt in deze volgorde vergeleken: (1) zo laag mogelijk het hoogste aantal keer dat twee tafelgenoten al samen zaten (`pairings.csv`, alle seizoenen even zwaar), (2) zo weinig mogelijk paren op dat hoogste aantal, (3) reservetafels eerlijk rondlaten gaan: wie in `pairings_history.csv` al vaker aan een tafel met een reserve zat, krijgt voorrang op een volledige tafel, (4) herhalingen zo dun mogelijk spreiden (som van de kwadraten). Paren met een reserve tellen niet; elke tafel heeft hoogstens één reserve, dus met 1, 2 of 5 spelers is er geen indeling (de app zegt dan *Kies 3, 4 of minstens 6 spelers*). Dezelfde spelers en geschiedenis geven altijd dezelfde voorstellen; de app toont de vijf beste verschillende indelingen. De score in de keuzelijst is het hoogste aantal keer samen. Een swap wordt incrementeel doorgerekend, zodat 20 spelers ongeveer 0,1 s duurt.

Elke tafel speelt drie unieke 2v2-combinaties. Een spel loopt tot en met 101 punten. In **Scores invoeren** worden met één knop alle volledige spellen van de geselecteerde speeldag opgeslagen; ontbrekende scores blokkeren de volledige spellen niet en worden gemeld. Opslaan vervangt dezelfde spellen op basis van datum, tafel en spelnummer, zodat herhaald opslaan geen dubbele rij maakt. Een volledig spel vereist twee niet-negatieve gehele scores. Het tabblad is mobile-first: per tafel een kaart met de teamnamen als label bij een groot cijferveld (numeriek toetsenbord, Enter gaat naar het volgende veld), een status *Opgeslagen x/3* per tafel, tafelknoppen bovenaan en een vaste balk onderaan met **Opslaan** en **Opslaan en publiceren**. De browser toont de regels (geen gelijke score, minstens één score van 101 of meer, gehele getallen vanaf 0) meteen bij het spel en bewaart niet-opgeslagen scores als concept per speeldag in `localStorage` (`www/score_entry.js`), zodat een wegvallende VPN-verbinding of herladen niets kwijtspeelt; na opslaan verdwijnen de concepten vanzelf. Een concept onthoudt ook de opgeslagen waarde waarover het getypt is. Is die intussen op een ander toestel veranderd, dan wordt het concept niet stil teruggezet: de app meldt "Op een ander toestel is intussen een andere score opgeslagen …" met per veld beide waarden, en je kiest **Opgeslagen scores houden** of **Mijn waarden terugzetten**. Concepten vervallen na twee dagen. Gewijzigde spellen waarin geen van beide scores 101 haalt, vragen bij opslaan één keer om bevestiging ("Klopt dat?"); na **Ja, toch opslaan** vraagt dezelfde invoer het niet opnieuw. **Opslaan en publiceren** publiceert alleen na een geslaagde opslag; een publicatiefout laat de opgeslagen scores staan. Publiceren bewaart nooit reservenamen: dat gebeurt alleen in **Scorebladen** (met **Bewaar reservenamen** of **Genereer scorebladen**), zodat velden van een andere speeldag nooit onder de verkeerde datum terechtkomen.

In de tussenstand worden spelers eerst gesorteerd op gewonnen spellen, daarna op puntensaldo, vervolgens op aantal gespeelde spellen en ten slotte op naam. Het puntensaldo is punten voor min punten tegen; dezelfde volgorde bepaalt de tool-seizoensprijzen. De reservekolommen in opgeslagen scores blijven herkenbaar als reserve; de tussenstand toont de per speeldag opgeslagen reservenaam met `*` en vermeldt `* = reservespeler`. Een ingevoerde reservenaam die gelijk is aan een poolspeler geeft een waarschuwing.

## Seizoenen en prijzen

`data/seasons.csv` is het register van tool-seizoenen met uitsluitend `Season`, `SeasonNumber`, `SeasonStartYear` en `Status`. Een nieuwe speeldag krijgt standaard het actieve seizoen, maar het seizoen is vóór het bewaren te kiezen. `pairings_history.csv` bewaart `Season` en `Location` per tafelrij; oude bestanden krijgen deze kolommen veilig toegevoegd en een ontbrekend seizoen wordt als `2026-2027` gelezen. De locatie is te kiezen uit eerder gebruikte locaties of als nieuwe locatie in te voeren, en verschijnt op de publieke site (Speeldagen en Seizoenen) en in **Beheer**.

Bij de eerste migratie wordt vóór wijziging van `pairings_history.csv` verplicht één backup gemaakt als `pairings_history.csv.bak-pre-seasons`; een bestaande backup wordt nooit overschreven. De migratie schrijft eerst naar een tijdelijk bestand en vervangt het origineel alleen na een geslaagde write. De startup kopieert ontbrekende seedbestanden naar `/app/data`, maar vervangt geen bestaande bestanden.

De Docker-entrypoint seedt alleen bestanden die ontbreken in `MANILLEN_DATA_DIR` (standaard `/app/data`); bestaande bestanden worden nooit overschreven en `versions/` en `active-version.json` worden nooit aangemaakt of gewijzigd. Is er een ID-versie actief (`active-version.json`), dan seedt de entrypoint alleen nog de rootbestanden `Scorebladen.xlsx`, `seasons_history.csv` en `seasons_playdays_legacy.csv`; de oude naamgebaseerde CSV's in de root dienen dan alleen voor rollback en worden niet met voorbeelddata aangevuld. Een lege datastore start dus in de legacy-vorm; een ID-versie ontstaat alleen via de migratie (`data_versions.py activate`). Zonder `MANILLEN_DATA_DIR` is de standaard NAS-mount via Compose `/app/data`.

**Maak vóór de eerste redeploy handmatig een volledige kopie van `/volume1/manillen_data` naar een veilige backup-locatie.** De automatische historybackup is aanvullend en vervangt deze NAS-backup niet.

Seizoenen worden beheerd in **Beheer > Seizoenen** van de beheer-app: een compacte lijst met status en aantal speeldagen. **Nieuw seizoen starten** toont eerst de eindstand ter controle; na bevestiging sluit het huidige seizoen en maakt het volgende actief. Het laatst afgesloten seizoen kan worden heropend zolang het nieuwe seizoen nog geen speeldagen heeft, bijvoorbeeld na een vergissing; dat lege seizoen verdwijnt dan, en in een ID-versie ook de vastgelegde prijzen van het heropende seizoen (het is weer open). Heeft het nieuwe seizoen al speeldagen, dan legt de app uit dat die eerst weg moeten.

Tool-seizoenen kennen prijzen alleen toe als ze zijn afgesloten. De berekening gebruikt de getoonde rangschikking en de spelers van de pool; minimaal drie gespeelde spellen zijn vereist. Reserves zijn uitgesloten van prijzen en Hall of Fame. Bij minder dan vier eligible spelers kan volgens de gekozen regel een speler zowel een medaille als de rode lantaarn krijgen. In een ID-versie legt **Nieuw seizoen starten** de prijzen van het afgesloten seizoen vast als PlayerID's in het optionele bestand `season_awards.csv` (`Season`, `Award`, `PlayerID`), in dezelfde gevalideerde schrijfstap als `seasons.csv`; het bevestigingsvenster toont vooraf welke prijzen worden vastgelegd. Daarna veranderen die prijzen niet meer als de pool verandert, en een hernoeming volgt de speler. De snapshot gebruikt de vastgelegde prijzen en berekent alleen nog seizoenen zonder vastgelegde prijzen (oude afgesloten seizoenen, of een legacy-opslag). `season_awards.csv` wordt gevalideerd als het bestaat: elk seizoen bestaat, elke speler is bekend, en elke prijs komt hoogstens één keer per seizoen voor.

De publieke pagina's **Seizoenen** en **Hall of Fame** bevatten de historische seizoenen uit `seasons_history.csv` en, voor legacy-seizoenen, de speeldagen uit `seasons_playdays_legacy.csv`. Het seizoenenoverzicht toont de seizoenen antichronologisch en aanwezigen per speeldag apart van de poolgrootte; voor tool-seizoenen worden speeldagen en aanwezigen uit `pairings_history.csv` afgeleid. Ties tellen voor iedere betrokken speler. Een naam uit `seasons_history.csv` wordt via het register aan een speler gekoppeld (`season_helpers.legacy_player_name`): naam of alias → PlayerID → huidige naam, dus ook na een hernoeming blijven de prijzen bij dezelfde speler en in het profiel. Er wordt niets geraden: een naam die geen speler en geen alias is, blijft staan als oud-speler, tot iemand in **Beheer > Spelers** die schrijfwijze bij een speler zet. Zonder ID-versie telt alleen de exacte naam van een bekende speler (hoofdletters en spaties genegeerd). De Hall of Fame toont alle huidige poolspelers, ook met nul prijzen, plus voormalige spelers met historische prijzen; de sortering is aflopend op goud, zilver en brons, daarna oplopend op aantal rode lantaarns. `hall_of_fame_check.csv` wordt uitsluitend als testfixture gebruikt en nooit door de entrypoint, `publish_mirror.py` of `github_publish.py` gekopieerd.

## NAS-hosting

De schrijfbare app draait via de root-level `Dockerfile`. Shiny luistert in de container op `0.0.0.0:8000`; omdat poort 8000 op de NAS al bezet is, publiceert de compose-configuratie de app op NAS-poort `8080` via `8080:8000`.

Lokaal bouwen en starten:

```powershell
docker build -t manillen:latest .
docker run --rm -p 8080:8000 -v manillen_data:/app/data manillen:latest
```

Open de app lokaal of via Tailscale op `http://<nas-hostnaam>:8080`.

**Zonder rootrechten (review R-22, B9).** De app draait als gebruiker `999:999` (`APP_UID`/`APP_GID` in de `Dockerfile`), de eigenaar van `/volume1/manillen_data`. `docker-entrypoint.sh` start als root, zet de eigenaar van bestanden en mappen in de datamap die nog van een andere gebruiker zijn (bijvoorbeeld van oudere images die als root draaiden) op `999:999` — de inhoud blijft ongewijzigd en het log meldt hoeveel het er waren — en start daarna de app via `setpriv` als die gebruiker. Lukt dat niet, dan draait de app als root verder, met een waarschuwing in het log, zodat bewaren blijft werken. `MANILLEN_RUN_AS_ROOT=1` slaat de overstap bewust over. Een `HEALTHCHECK` vraagt elke 30 seconden de startpagina op; Portainer toont de container als *unhealthy* als de app niet meer antwoordt. Terug naar een vorige image kan gewoon: root kan ook bestanden van `999` lezen en schrijven.

De lokale `docker run`-voorbeeldopdracht gebruikt een Docker-volume met de naam `manillen_data`. De NAS-configuratie in `docker-compose.yml` gebruikt daarentegen een bind mount van `/volume1/manillen_data` naar `/app/data`; zorg dat deze map op de NAS bestaat en schrijfbaar is. Bij een eerste start kopieert de entrypoint alleen ontbrekende basisbestanden naar `/app/data`, waaronder `Scorebladen.xlsx` en de twee historische seizoensbronnen. Bestaande CSV’s en scorebladen worden nooit overschreven. Gegenereerde scorebladen blijven samen met de datastore in de gemounte map staan.

Maak in Portainer een Stack from Git repository met deze repository. De stack gebruikt `docker-compose.yml`, bouwt vanuit de repository-root, gebruikt containernaam `manillen`, restartbeleid `unless-stopped` en mount `/volume1/manillen_data:/app/data`. Er wordt geen volledige repository in de container gemount. De NAS-deployment wordt handmatig beheerd in Portainer: haal de gewenste GitHub-code op en voer **Pull and redeploy** (of de equivalente Stack-update/redeploy) uit. Portainer bouwt daarmee de image op de NAS opnieuw (`pull_policy: build` in `docker-compose.yml` dwingt die herbouw af, ook als er al een image bestaat; in het stackscherm: **Redeploy** aanvinken en **Save settings**); een lokale Docker-installatie of lokale imagebuild is voor deze deploymentprocedure niet nodig.

Beperk de toegang tot het lokale netwerk of gebruik Tailscale om de NAS-app privé te bereiken. De app gebruikt absolute paden vanuit de projectcode en blijft daardoor onafhankelijk van de working directory. Na een nieuwe GitHub-versie haal je die in Portainer op en kies je **Pull and redeploy** of voer je de stack-update/redeploy uit, zodat de image opnieuw wordt gebouwd; `/app/data` blijft behouden. Deze handmatige NAS-redeploy is de deploymentacceptatie. Een Docker-build op de ontwikkelmachine is geen vereiste; de NAS-redeploy zelf is in deze ontwikkelomgeving niet uitgevoerd.

### Gegevens controleren

`diagnose_data.py` leest de datastore en meldt sporen van de fouten uit de review (`plans/archief/REVIEW_BEVINDINGEN.md`): de geldigheid van de actieve versie, dubbele tafels op een datum, scores of reservenamen zonder speeldag, opvallende reservenamen op de laatste tien speeldagen, namen die alleen in accenten verschillen, onveilige namen, legacyprijsnamen zonder speler of alias, afgesloten seizoenen uit de tool, en spellen zonder 101 punten. Het script wijzigt niets en werkt ook als de actieve versie ongeldig is. In de container op de NAS:

```sh
docker exec manillen python diagnose_data.py
docker exec manillen python diagnose_data.py --alleen-aantallen
```

Het volledige rapport bevat namen: bekijk het alleen lokaal en zet het nooit in de repository. De variant met `--alleen-aantallen` bevat geen namen en kan gedeeld worden. De exitcode is 0 zonder opvallende punten en anders 1. Zonder SSH typ je dezelfde commando's zonder `docker exec manillen` in de console van de container (Portainer > Containers > manillen > Console, `/bin/sh`).

### Gegevens herstellen

`repair_data.py` herstelt de twee bekende soorten schade: een speeldag die twee keer op dezelfde datum bewaard is, en scores of reservenamen die na het verwijderen van een speeldag zijn blijven staan. Zonder `--toepassen` toont het alleen wat het zou doen. Een bewaring die alleen rijen van een eerdere bewaring herhaalt, verdwijnt vanzelf; verschillen de bewaringen echt, dan kies je met `--behoud eerste` of `--behoud laatste` welke blijft (zonder keuze gebeurt er niets). De paartellingen van een verwijderde bewaring worden verlaagd. Met `--toepassen` maakt het eerst een geverifieerde kopie van de actieve gegevens in `herstel-backups/<tijdstip>/` en bewaart het de verwijderde rijen in `verwijderd/`, allebei in de datamap op de NAS (zichtbaar in File Station); daarna schrijft het alles in één gevalideerde stap. Andere problemen herstelt het niet: het meldt ze. `--backup <map>` maakt daarnaast een volledige backup buiten de datastore. In de console van de container:

```sh
python repair_data.py
python repair_data.py --toepassen
```

Herstart daarna de container. `repair_data.py` en `data_versions.py` zitten in de image; een test controleert dat elke lokale module die `app.py`, `diagnose_data.py` en `repair_data.py` importeren, ook in de image gekopieerd wordt.

De beheer-app en de publieke site zijn aparte deployments. De Docker-container voert alleen `app.py` uit; de publieke site is statisch en draait op GitHub Pages.

### NAS -> GitHub Pages-publicatie voorbereiden

In de beheer-app publiceer je via **Opslaan en publiceren** (Scores invoeren), **Publiceren** op het startscherm **Vandaag** of **Beheer > Publiceren**. De code genereert eerst lokaal een afgeleide JSON-snapshot, verpakt alleen JSON in `static_snapshot.zip`, uploadt dat ene bestand via de GitHub Contents API en start daarna de workflow via `workflow_dispatch`. De workflow assembleert de statische site, vervangt `docs/` in de workflow-checkout en commit alleen de gegenereerde site. Een succesmelding betekent alleen dat de workflow is gestart; GitHub Pages kan daarna nog enige tijd nodig hebben.

De publieke projectsite staat op `https://nubrodr.github.io/manillen/`. De URL `https://nubrodr.github.io/` is alleen de gebruikerssite van GitHub en verwijst niet automatisch naar deze repository.

Stel in Portainer de volgende environment variables in voor de container:

- `GITHUB_TOKEN`: verplicht; een token met Contents write- en Actions write-rechten op de repository.
- `GITHUB_REPOSITORY`: verplicht, in de vorm `owner/repository`.
- `GITHUB_WORKFLOW`: verplicht; voor de meegeleverde workflow is dit `publish-mirror.yml`.
- `GITHUB_REF`: optioneel; de ref waarop de workflow dispatcht, standaard `main`.
- `PUBLIC_SITE_URL`: optioneel; de URL van de publieke site (alleen `https://`). Zonder deze variabele leidt de beheer-app de GitHub Pages-URL af uit `GITHUB_REPOSITORY` (`NubroDR/manillen` → `https://nubrodr.github.io/manillen/`).

De meegeleverde workflow staat in `.github/workflows/publish-mirror.yml` en kan handmatig of via de NAS-knop worden gestart. De token wordt uitsluitend uit de environment gelezen en wordt nooit in de UI, logs of foutmeldingen getoond. De NAS-app commit niets; de workflow commit alleen de statische uitvoer. De volledige nieuwe flow is:

```text
NAS-knop -> JSON-generator -> static_snapshot.zip -> GitHub API -> workflow_dispatch
         -> statische sitebouw -> docs-commit -> GitHub Pages
```

`data/seasons_history.csv`, `data/seasons_playdays_legacy.csv` en `data/hall_of_fame_check.csv` zijn opgenomen in Git en worden niet genegeerd, zodat ze beschikbaar zijn in de Portainer Stack-from-Git-build. De Hall-of-Fame-check is alleen voor tests; hij komt niet in de JSON-snapshot of Pages-uitvoer.

## Publieke site (GitHub Pages)

De publieke site heeft zes routes en consumeert alleen afgeleide JSON. Spelerprofielen gebruiken de naam in de URL (`#/speler/bruno`, bestand `players/<naam-slug>.json`). Alleen als twee verschillende spelers dezelfde naam-slug hebben, krijgen beide een vast achtervoegsel uit hun PlayerID (`#/speler/jan-8m53x`). `player-routes.json` vertaalt naam- en alias-slugs naar die route; slugs uit goedgekeurde aliassen en oude namen na een hernoeming blijven werken. Elk profiel bestaat daarnaast als `players/<PlayerID>.json`, zodat eerder gedeelde ID-links blijven werken; de site zet zo'n adres om naar de naam-URL. PlayerID's staan alleen in die bestandsnamen, niet in de weergegeven spelersnamen of statistiekpayloads. De statische site biedt standaard een lichte weergave, met een licht/donker-toggle die de keuze in de browser onthoudt; klassementmedailles en awardkolommen hebben bijpassende emoji's en kleuraccenten. In **Tussenstand** staan medailles en de rode lantaarn alleen bij "Alle speeldagen" (de seizoensstand), niet bij de stand van één speeldag. Ze gaan alleen naar rijen met `eligible: true` in de snapshot: poolspelers met minstens drie spellen, nooit reserves (`*`), met dezelfde regel als de seizoensprijzen (`season_helpers.is_award_eligible`). Een speler buiten die regel houdt zijn plaats maar krijgt geen emoji; een onderschrift zegt dat. Een oudere snapshot zonder die vlag valt terug op iedereen met gespeelde spellen. CSS- en JavaScript-URL's gebruiken naast de snapshot-ID een fingerprint van de site-assets, zodat een vormgevingsupdate ook zichtbaar wordt wanneer de openbare JSON-snapshot niet is gewijzigd. Wijzigingen gaan eerst naar de preview <https://nubrodr.github.io/manillen-preview/>, gebouwd uit `preview_data/`. `site/service-worker-cleanup.js` ruimt bij bezoekers van de vroegere Shinylive-site de oude service worker op. De Pages-workflow past `prepare_legacy_pages.py` alleen toe op het deployment-artifact: een statische export blijft ongewijzigd, een Shinylive-export (alleen na terugdraaien naar een `docs/` van vóór 2026-12-02) start pas als de service worker de pagina bestuurt. Dit vangnet kan weg zodra terugdraaien naar de oude site niet meer nodig is.

Maak een lokale preview met een geïsoleerde datastore en een nieuwe, lege uitvoermap:

```powershell
$env:MANILLEN_DATA_DIR = "<tijdelijke fixturemap>"
python build_static_site.py --data-dir $env:MANILLEN_DATA_DIR --output "<nieuwe lege previewmap>"
python -m http.server --directory "<previewmap>" 8000
```

`publish_mirror.py --snapshot-archive static_snapshot.zip --output "<nieuwe lege uitvoermap>"` assembleert hetzelfde JSON-only snapshotarchief als de workflow. Publiceer echte data altijd vanuit de beheer-app.

GitHub Pages wordt gedeployed door `.github/workflows/deploy-pages.yml`. Na een push naar `main` die `docs/` wijzigt, of na een geslaagde `publish-mirror.yml`-run, is de publieke projectsite beschikbaar op `https://nubrodr.github.io/manillen/`. De workflow heeft een aparte `build`-job (artifact uploaden) en `deploy`-job: in één job vond `deploy-pages` de net geüploade artifact soms niet ("No artifacts named github-pages were found"). De Pages-bron is **GitHub Actions**; de ingebouwde GitHub-workflow `pages-build-deployment` (bron "Deploy from a branch") draait sinds september 2026 niet meer en is niet nodig.

`publish-mirror.yml` vervangt `docs/` door de publieke site gebouwd uit het laatst door de NAS geüploade `static_snapshot.zip`; handmatig starten publiceert die snapshot dus opnieuw. De bestandsnaam van de workflow blijft `publish-mirror.yml`, omdat de NAS hem via `GITHUB_WORKFLOW` aanroept.

De beheer-app lokaal uitproberen zonder echte data kan met een kopie van de publieke momentopname (publiceren werkt dan niet, omdat er geen token is):

```powershell
Copy-Item -Recurse preview_data "<tijdelijke map>"
$env:MANILLEN_DATA_DIR = "<tijdelijke map>"
$env:GITHUB_REPOSITORY = "NubroDR/manillen"   # alleen voor de publicatiestatus
shiny run app.py
```

## Databestanden

- `AllPlayers.csv`: CSV zonder header, met één spelersnaam per regel.
- `pairings.csv`: CSV met de kolommen `Player1`, `Player2` en `Count`; elke rij is een ongesorteerd partnerpaar met de actuele telling.
- `pairings_history.csv`: CSV met `Date`, `Table` en `Players`; de vier spelers staan in één veld, gescheiden door ` | `.
- `pairings_history.csv` bevat daarnaast `Season`; de migratie voegt die kolom veilig toe aan bestaande volumes.
- `scores_history.csv`: CSV met `Date`, `Table`, `Game`, `Team1Players`, `Team2Players`, `Team1Score` en `Team2Score`.
- `reserve_assignments.csv`: CSV met `Date`, `Slot` en `Name`; bewaart ingevulde reservenamen per speeldag.
- `seasons.csv`: tool-seizoenen met `Season`, `SeasonNumber`, `SeasonStartYear` en `Status`.
- `season_awards.csv` (optioneel, alleen in een ID-versie): de vastgelegde prijzen van afgesloten seizoenen met `Season`, `Award` (`Gold`, `Silver`, `Bronze`, `RedLantern`) en `PlayerID`.
- `seasons_history.csv` en `seasons_playdays_legacy.csv`: read-only brondata voor vroegere seizoenen en speeldagen.
- `hall_of_fame_check.csv`: testdata; niet voor app-runtime of publicatie.
- `Scorebladen.xlsx`: leeg Excel-template met de bladen "Tafel 1" tot "Tafel 4"; voor meer tafels wordt "Tafel 1" gekopieerd.
- `Scorebladen/`: automatisch gemaakte Excel-bestanden per speeldatum; dit zijn uitvoerbestanden en worden niet getrackt.

## Licentie en auteur

Persoonlijk familieproject. Geen aparte open-sourcelicentie voorzien.
