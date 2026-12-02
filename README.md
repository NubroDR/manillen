# Manillen

Een Shiny for Python-app om 2v2-manillen-tafels te organiseren voor een familie-speeldag. De app zoekt een eerlijke spelersverdeling, bewaart de speeldag, genereert scorebladen en houdt scores en klassementen bij.

## Projectstatus

Deze repository is de actuele basis voor de volledige NAS-applicatie en de read-only GitHub Pages-app. De schrijfbare hoofdapp staat in `app.py`; de productie-URL <https://nubrodr.github.io/manillen/> toont sinds 2026-12-02 de nieuwe statische publieke site (vanilla JS met afgeleide JSON). De oude Shinylive-app in `mirror_app/` is niet meer live en wordt in Fase 6 opgeruimd.

De hoofdrepo is hernoemd van `NubroDR/Manillen` naar `NubroDR/manillen`. Een HTTP HEAD-controle op 2026-12-01 gaf status 200 voor de nieuwe Pages-URL en 404 voor de oude URL met hoofdletter. Dit bevestigt alleen de URL-bereikbaarheid, niet de werking van de app; er is geen productiepublicatie of cutover uitgevoerd.

De nieuwe statische mirror staat alleen op de aparte preview <https://nubrodr.github.io/manillen-preview/>. De recentste previewdeploy bevat de tabelkopuitlijning: commit `55364b0` en geslaagde [Pages-run 46745532031](https://github.com/NubroDR/manillen-preview/actions/runs/46745532031). In de browser zijn alle zes tabellen op 360, 375, 390, 768 en 1280 px gecontroleerd: koppen en waarden zijn uitgelijnd en er is geen pagina-overflow. Ook de compacte profielrijen, reservescores, profielcirkel (1,5 rem) en 44×44 px tikzone zijn eerder bevestigd.

Stabiele PlayerID-profielroutes zijn geïmplementeerd. Browsercontrole met alleen tijdens de test onderschepte synthetische fixtures bevestigde de ID-route, de oude alias-slug en de fallback wanneer `player-routes.json` ontbreekt. De preview gebruikt de bestaande publieke snapshot, die geen actieve ID-versie bevat; live profielen gebruiken daar dus nog naam-slugs. De feedback over verborgen reserveknoppen, Hall of Fame-profielen en de rangschikking (gewonnen, puntensaldo, aanwezigheid) is verwerkt. Productie-`docs/`, NAS-data, migratie en productiecutover zijn niet aangepast of uitgevoerd.

Speeldagen toont W-L-resultaten pas na afloop volgens `Europe/Amsterdam`, plant een verversing op de volgende Amsterdamse middernacht en toont tot die tijd alleen de spelerslijst; ingevulde reservespelers hebben een `*`, net als Scores en Tussenstand. De preview heeft een eigen SVG-favicon; de bestaande productiepagina serveert al `favicon.ico`. Gelijke scores worden als ongeldig aangeduid en tellen niet mee in klassementen. Mobiele tabellen blijven horizontaal verschuifbaar. De oude Shinylive-worker is op het previewpad opgeruimd en de rollback/startup is in de preview gerepeteerd en gevalideerd (F1-44). Zie [het implementatieplan](./plans/IMPLEMENTATIEPLAN_PROFIELEN_IDS_MOBIEL_v3.md) en [het testplan](./plans/TESTPLAN_ACCEPTATIE_v3.md) voor de open acceptatiepunten.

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
- architectural changes in `app.py`, `mirror_app/` of workflow
- nieuwe env-vars, startup-commando's of lokale/ publieke deploy-flow
- wijziging in spelregels, scorelogica of onderliggende berekeningen

Kortom: als een wijziging "groot" is, dan is een README-update verplicht. Als een wijziging klein is maar de gebruikersworkflow of projectcontext beïnvloedt, ook dan upgraden.

## Functies

- Spelers selecteren met een typeahead-selector.
- Automatisch tafels van vier spelers indelen met zo weinig mogelijk herhaalde partners.
- Indelingen bewaren; speeldagen verwijderen via **Beheer** in de beheer-app.
- Speeldagen tonen spelers per tafel, gerangschikt op W-L; de volledige matchups en scores staan apart in Scores.
- Excel-scorebladen genereren vanuit een opgeslagen speeldag, met alleen het benodigde aantal reservevelden.
- Reservenamen per speeldag opslaan en automatisch opnieuw laden; reserves krijgen een afwijkende Excel-stijl.
- Scores voor de drie 2v2-spellen per tafel invoeren.
- Gelijke scores worden geweigerd; bestaande gelijke uitslagen blijven ongewijzigd, tellen niet mee in klassementen en worden als ongeldig aangeduid.
- Alle ingevulde scores voor een speeldag met één knop opslaan; onvolledige spellen worden overgeslagen met een melding.
- Op de publieke site: tussenstand, speeldagen, scores, parenhistoriek, seizoenen en Hall of Fame bekijken (de beheer-app toont deze overzichten niet meer).
- Startscherm **Vandaag** in de beheer-app met de stappen van de speeldag: indeling, scorebladen, scores en of de publieke site al bijgewerkt is.
- Doorklikbare spelersnavigatie in de statische mirror: op elke pagina is de spelersnaam zelf de link naar het profiel. De naam oogt als gewone tekst (geen blauw, geen onderstreping), kleurt bij hover/focus in de accentkleur met tooltip "Ga naar profiel" en heeft een tikzone van 44×44 px. Reserveplaatsen en ingevulde reserves (`*`) zijn geen link. Profielpagina's tonen seizoensresultaten en geregistreerde speeldagen met locaties.
- Spelersprofielen tonen aantal speeldagen, W-L, winstpercentage ("niet beschikbaar" bij 0 spellen), saldo, 3-0-tafels, Hall-of-Fame-prijzen, plaats per seizoen, rankingverloop (inline SVG met tabel), recente vorm over de laatste vijf speeldagen en een partneroverzicht. Alles wordt in Python berekend (`manillen_core/profile_helpers.py`); spellen als ingevulde reserve tellen niet mee voor het eigen profiel.
- De publieke site publiceren naar GitHub Pages (statische site sinds de cutover van 2026-12-02).

## Projectstructuur

```text
.
├── app.py                    # Volledige schrijfbare NAS-app.
├── data_paths.py             # Datastore-root en fail-closed resolutie via active-version.json.
├── manillen_core/            # Gedeelde CSV-, seizoen-, score-, profiel- en referentiehelpers.
├── manillen_functions.py     # Indeling, paringen en scorebladlogica.
├── score_functions.py        # Schrijfbare scoreworkflow met gedeelde scoreberekening.
├── reserve_assignments.py    # Datumgebonden CRUD voor ingevulde reservenamen.
├── github_publish.py         # Uploadt alleen afgeleide JSON en dispatcht de Pages-workflow.
├── profile_data.py           # Read-only nulmeting voor datamigratie.
├── requirements.txt          # Dependencies voor de volledige app.
├── requirements-dev.txt      # pytest en de runtime-dependencies voor tests.
├── Dockerfile                # Image voor de volledige NAS-app.
├── docker-compose.yml        # Portainer Stack-configuratie.
├── docker-entrypoint.sh      # Seedt ontbrekende bestanden in MANILLEN_DATA_DIR of /app/data.
├── .dockerignore             # Beperkt de Docker build context.
├── publish_mirror.py         # Bouwt de statische mirror uit CSV-data of een JSON-archief.
├── generate_static_snapshot.py # Afgeleide JSON voor de nieuwe statische mirror.
├── build_static_site.py      # Bouwt een statische preview in een lege outputmap.
├── migrate_ids.py            # Maakt een privé, alleen-lezen ID-migratievoorstel.
├── stage_ids.py              # Bouwt een gevalideerde, inactieve ID-stagingversie.
├── versioned_data.py         # Schema- en referentievalidatie voor ID-datasets.
├── data_versions.py          # Full backup, atomische activering en rollback.
├── rename_player.py          # Offline spelersnaam wijzigen met behoud van PlayerID.
├── sync_ai_instructions.py  # Houdt AI-instructies in .github (Copilot) en .claude (Claude Code) gelijk.
├── CLAUDE.md                 # Startpunt voor Claude Code; regels/skills in .claude/.
├── site/                     # Bronbestanden van de nieuwe vanilla-JS preview.
├── static_snapshot.zip       # JSON-only invoerarchief voor de handmatige Pages-workflow.
├── data/
│   ├── AllPlayers.csv        # Beschikbare spelers, één naam per regel.
│   ├── pairings.csv          # Partnerhistoriek met Player1, Player2, Count.
│   ├── pairings_history.csv  # Opgeslagen tafels per Date, Table, Players, Season en Location.
│   ├── scores_history.csv    # Scores per Date, Table en Game.
│   ├── reserve_assignments.csv # Ingevulde reservenamen per Date en Slot.
│   ├── Scorebladen.xlsx      # Leeg Excel-template.
│   └── Scorebladen/          # Gegenereerde scorebladen; lokaal genegeerd door git.
├── mirror_app/
│   ├── app.py                # Huidige alleen-lezen Shiny-app voor publicatie.
│   ├── data/                 # Publieke snapshot van de CSV-data.
│   ├── *_helpers.py          # Compatibiliteitsre-exports uit manillen_core/.
│   ├── requirements.txt      # Shinylive-compatibele dependency.
│   └── README.md             # Korte handleiding voor de GitHub Pages-app.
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

`data_paths.py` ondersteunt `active-version.json`: zonder manifest blijft de huidige datastore-root actief; met manifest worden de negen ID-CSV's uit `versions/<active_version>/` gecontroleerd op schema's en verwijzingen. `ReferenceAdapter` is de enige laag die speler- en locatie-ID's naar namen vertaalt en omgekeerd; de domeinhelpers blijven eigenaar van hun eigen CSV-lees-/schrijfwerk. De schrijfbare Shiny-app leest en schrijft in die actieve versie en toont namen in de UI en Excel-uitvoer; legacyseizoensbronnen en scorebladbestanden blijven in de datastore-root. De snapshotgenerator en archiefopbouw lezen de actieve ID-versie en exporteren alleen namen en afgeleide JSON; deze ID-route is op tijdelijke fixtures getest. `data_versions.py` biedt full-backup en manifest-activering/rollback:

```powershell
python data_versions.py activate --data-dir "<testdatastore>" `
  --staging "<private stagingmap>" `
  --backup-output "<nieuwe externe backupmap>" --confirm
python data_versions.py rollback --data-dir "<testdatastore>" `
  --backup-output "<nieuwe externe rollback-backupmap>"
```

De backup is een unieke, geverifieerde kopie van de volledige datastore. Activering kopieert een gevalideerde stagingversie naar `versions/` en wijzigt daarna alleen `active-version.json` via een tijdelijke file en atomische replace; vóór die replace blijft de vorige versie actief. Rollback weigert standaard als bestanden sinds activering zijn veranderd en rapporteert de rij-aantallen; `--confirm-data-loss` is vereist om die wijzigingen bewust te laten vallen. Oude versies worden nooit verwijderd.

Een speler hernoemen kan alleen met een actieve, ongewijzigde ID-versie. Het offline commando maakt een nieuwe versie, bewaart de oude naam als alias, maakt eerst een volledige externe backup en activeert daarna atomisch. PlayerID en historische verwijzingen blijven gelijk; reeds gegenereerde Excelbestanden worden niet aangepast. De snapshotgenerator houdt profiel-URLs op basis van de oude naam beschikbaar:

```powershell
python rename_player.py --data-dir "<testdatastore>" `
  --player-id "plr_abcde" `
  --new-name "Nieuwe naam" `
  --backup-output "<nieuwe externe backupmap>"
```

De backupmap moet nog niet bestaan en buiten de datastore en repository liggen. Controleer de nieuwe versie en genereer daarna de publieke snapshot opnieuw; voer dit commando uitsluitend op een tijdelijke testdatastore uit totdat de volledige Fase 4-acceptatie en aparte productiegoedkeuring zijn afgerond.

**Niet op de echte NAS-datastore toepassen.** De hoofdapp, scorebladexport en snapshot-/archiefopbouw zijn op tijdelijke fixtures met een actieve ID-versie getest, maar de volledige Fase 4-acceptatie en productievalidatie zijn nog open. Productieactivatie blijft geblokkeerd totdat de volledige regressie- en acceptatiesuite, deployment-/rollbackcontrole en aparte migratiegoedkeuring gereed zijn. Gebruik deze commando's nu alleen met tijdelijke testdata.

## Statische mirror-preview (preview live; productiecutover open)

De berekeningen voor de NAS-app en generator staan nu in `manillen_core/`; de oude `mirror_app/*_helpers.py`-imports blijven als compatibiliteitsshims bestaan. `generate_static_snapshot.py` maakt alleen afgeleide JSON en `build_static_site.py` assembleert die met de statische bronbestanden uit `site/`. Beide schrijven uitsluitend naar een expliciet opgegeven, lege outputmap. Gebruik voor tests een tijdelijke datastore:

```powershell
$env:MANILLEN_DATA_DIR = "<tijdelijke fixturemap>"
python build_static_site.py --output "<nieuwe lege previewmap>"
python -m http.server --directory "<previewmap>" 8000
```

`github_publish.py` genereert op de NAS een afgeleide JSON-snapshot en uploadt die als één `static_snapshot.zip`; de bron-CSV's worden niet door deze nieuwe knopstroom geüpload. De handmatige `publish-mirror.yml`-workflow assembleert het archief met `publish_mirror.py` naar `docs/`, zonder Shinylive-installatie. De eerste productiepublicatie (cutover) gebeurde op 2026-12-02 vanuit de NAS-knop **Opslaan en publiceren**: upload `01d9a5c`, Publish-run `46872805548` en Pages-run `46872852790` geslaagd. Terugdraaien kan door de commit "Update public Manillen mirror" op `main` terug te draaien; de Pages-workflow publiceert dan de vorige `docs/`.

In De statische mirror toont W-L-resultaten op Speeldagen pas na afloop van de speeldag in de tijdzone `Europe/Amsterdam`; de pagina ververst de status bij een datumwissel. Tot die tijd toont de tafel de spelerslijst zonder uitslagen. Na afloop staan de spelers verticaal gerangschikt op W-L met een plaatsnummer: de plaats volgt uit (gewonnen, gespeeld), gelijke waarden delen een plaats (bv. 1, 2, 2, 2) en het saldo telt niet mee. Een tafel zonder drie geldige spellen krijgt het label Onvolledig; een dubbele spelrij (zelfde datum, tafel en spelnummer) telt nergens mee, ook niet in Tussenstand en profielen, en wordt bij de tafel gemeld. ingevulde reservespelers krijgen, net als in Scores en de Tussenstand, een `*` achter hun naam. Tussenstand en Scores filteren per seizoen (zonder optie voor alle seizoenen); oude seizoenen zonder individuele scores (`hasIndividualData: false`) staan grijs en niet-kiesbaar in de seizoenfilters, en een link naar zo'n seizoen valt terug op het actieve seizoen. Een spelersprofiel heeft geen filters: het toont zelf alle seizoenen met data; Seizoenen toont één overzichtsrij per seizoen en linkt naar de speeldagen wanneer die beschikbaar zijn. Mobiele tabellen blijven tabellen en kunnen horizontaal worden verschoven zonder pagina-overflow. Om verspringen tijdens het laden te vermijden (CLS) maakt een klein inline script in `site/index.html` vóór de eerste weergave lege plaatshouders voor de filters van de route; de aantallen moeten gelijk blijven aan `filterFieldCount` in `site/app.js` (de snapshottest controleert dit). De laadstatus is schermhoog, zodat de voettekst pas na het laden in beeld komt.

## Beheer-app (NAS)

De NAS-app is de **beheer-app** voor de organisator; alle overzichten om te bekijken staan op de publieke site. De app heeft vijf tabbladen, mobile-first:

1. **Vandaag** (start): de speeldag van vandaag, anders de volgende geplande, anders de laatste. De vier stappen zijn indeling bewaard, scorebladen (met ingevulde reservenamen), scores (*x van y tafels volledig ingevuld*) en gepubliceerd, elk met een knop naar het juiste tabblad en de juiste datum. Zonder speeldag vandaag staat er een knop **Speeldag opmaken**.
2. **Speeldag**: datum (standaard vandaag in `Europe/Brussels`), locatie, seizoen, spelers en indeling genereren en bewaren. Na het bewaren verschijnen knoppen naar **Scorebladen** en **Scores invoeren** voor die datum.
3. **Scorebladen**: reservenamen, genereren en downloaden.
4. **Scores invoeren**: zie hieronder.
5. **Beheer**: *Publiceren* (status en knoppen), *Speeldagen* (lijst per seizoen met tafels en scorestatus, knop naar de scores en **Verwijder** met bevestiging) en *Seizoenen* (lijst met status, nieuw seizoen starten, afgesloten seizoen heropenen).

De beheer-app oogt als de publieke site: dezelfde kleuren en lettertypes (geen externe webfonts meer), dezelfde kop met logo, themaknop (licht/donker, onthouden onder `manillen-theme`; Bootstrap volgt via `data-bs-theme`) en navigatie, op gsm en tablet (≤ 900 px) als hamburgermenu (`www/admin_shell.js`). Het menu bevat ook de link naar de publieke site. De pagina wordt per bezoek opgebouwd, zodat een herladen altijd de actuele speeldagen en seizoenen toont; na bewaren of verwijderen worden de datumkeuzes meteen bijgewerkt.

**Publicatiestatus.** De beheer-app berekent de `buildId` die een publicatie van de huidige data zou krijgen (`snapshot_build_id` in `generate_static_snapshot.py`, een inhoudshash, zonder iets te schrijven) en vergelijkt die met `data/manifest.json` van de live site (`manillen_core/admin_helpers.py`). Gelijk betekent dat de publieke site de huidige gegevens toont. Dat gebeurt in de achtergrond (Shiny `ExtendedTask`) bij het openen, na opslaan of verwijderen, na publiceren en via **Opnieuw controleren**. Is de site niet bereikbaar, dan meldt de app dat de controle niet lukte; publiceren blijft gewoon mogelijk.

## Tafelindeling en scores

De indeling gebruikt een greedy-algoritme. Het algoritme probeert meerdere startvolgordes, vormt telkens de best mogelijke groep van vier en minimaliseert eerst de meest herhaalde paring in de configuratie. Daarna gebruikt het het aantal herhaalde paringen en de totale paringtelling als tie-breakers. Reservespelers worden toegevoegd wanneer het aantal aanwezigen geen veelvoud van vier is; twee reservespelers komen niet samen aan één tafel.

Elke tafel speelt drie unieke 2v2-combinaties. Een spel loopt tot en met 101 punten. In **Scores invoeren** worden met één knop alle volledige spellen van de geselecteerde speeldag opgeslagen; ontbrekende scores blokkeren de volledige spellen niet en worden gemeld. Opslaan vervangt dezelfde spellen op basis van datum, tafel en spelnummer, zodat herhaald opslaan geen dubbele rij maakt. Een volledig spel vereist twee niet-negatieve gehele scores. Het tabblad is mobile-first: per tafel een kaart met de teamnamen als label bij een groot cijferveld (numeriek toetsenbord, Enter gaat naar het volgende veld), een status *Opgeslagen x/3* per tafel, tafelknoppen bovenaan en een vaste balk onderaan met **Opslaan** en **Opslaan en publiceren**. De browser toont de regels (geen gelijke score, minstens één score van 101 of meer, gehele getallen vanaf 0) meteen bij het spel en bewaart niet-opgeslagen scores als concept per speeldag in `localStorage` (`www/score_entry.js`), zodat een wegvallende VPN-verbinding of herladen niets kwijtspeelt; na opslaan verdwijnen de concepten vanzelf. **Opslaan en publiceren** publiceert alleen na een geslaagde opslag; een publicatiefout laat de opgeslagen scores staan. Publiceren bewaart reservenamen uit **Scorebladen** alleen wanneer die velden zijn geladen, zodat opgeslagen reservenamen nooit door een lege lijst worden overschreven.

In de tussenstand worden spelers eerst gesorteerd op gewonnen spellen, daarna op puntensaldo, vervolgens op aantal gespeelde spellen en ten slotte op naam. Het puntensaldo is punten voor min punten tegen; dezelfde volgorde bepaalt de tool-seizoensprijzen. De reservekolommen in opgeslagen scores blijven herkenbaar als reserve; de tussenstand toont de per speeldag opgeslagen reservenaam met `*` en vermeldt `* = reservespeler`. Een ingevoerde reservenaam die gelijk is aan een poolspeler geeft een waarschuwing.

## Seizoenen en prijzen

`data/seasons.csv` is het register van tool-seizoenen met uitsluitend `Season`, `SeasonNumber`, `SeasonStartYear` en `Status`. Een nieuwe speeldag krijgt standaard het actieve seizoen, maar het seizoen is vóór het bewaren te kiezen. `pairings_history.csv` bewaart `Season` en `Location` per tafelrij; oude bestanden krijgen deze kolommen veilig toegevoegd en een ontbrekend seizoen wordt als `2026-2027` gelezen. De locatie is te kiezen uit eerder gebruikte locaties of als nieuwe locatie in te voeren, en verschijnt op de publieke site (Speeldagen en Seizoenen) en in **Beheer**.

Bij de eerste migratie wordt vóór wijziging van `pairings_history.csv` verplicht één backup gemaakt als `pairings_history.csv.bak-pre-seasons`; een bestaande backup wordt nooit overschreven. De migratie schrijft eerst naar een tijdelijk bestand en vervangt het origineel alleen na een geslaagde write. De startup kopieert ontbrekende seedbestanden naar `/app/data`, maar vervangt geen bestaande bestanden.

De Docker-entrypoint seedt alleen bestanden die ontbreken in `MANILLEN_DATA_DIR` (standaard `/app/data`); bestaande bestanden en versiebestanden worden niet overschreven. Zonder `MANILLEN_DATA_DIR` is de standaard NAS-mount via Compose `/app/data`.

**Maak vóór de eerste redeploy handmatig een volledige kopie van `/volume1/manillen_data` naar een veilige backup-locatie.** De automatische historybackup is aanvullend en vervangt deze NAS-backup niet.

Seizoenen worden beheerd in **Beheer > Seizoenen** van de beheer-app: een compacte lijst met status en aantal speeldagen. **Nieuw seizoen starten** toont eerst de eindstand ter controle; na bevestiging sluit het huidige seizoen en maakt het volgende actief. Een afgesloten seizoen kan worden heropend zolang er geen later seizoen actief is.

Tool-seizoenen kennen prijzen alleen toe als ze zijn afgesloten. De berekening gebruikt de getoonde rangschikking en spelers uit `AllPlayers.csv`; minimaal drie gespeelde spellen zijn vereist. Reserves zijn uitgesloten van prijzen en Hall of Fame. Bij minder dan vier eligible spelers kan volgens de gekozen regel een speler zowel een medaille als de rode lantaarn krijgen. De prijzen worden steeds uit scores berekend en niet apart opgeslagen.

De publieke pagina's **Seizoenen** en **Hall of Fame** bevatten de historische seizoenen uit `seasons_history.csv` en, voor legacy-seizoenen, de speeldagen uit `seasons_playdays_legacy.csv`. Het seizoenenoverzicht toont de seizoenen antichronologisch en aanwezigen per speeldag apart van de poolgrootte; voor tool-seizoenen worden speeldagen en aanwezigen uit `pairings_history.csv` afgeleid. Ties tellen voor iedere betrokken speler. De Hall of Fame toont alle huidige poolspelers, ook met nul prijzen, plus voormalige spelers met historische prijzen; de sortering is aflopend op goud, zilver en brons, daarna oplopend op aantal rode lantaarns. `hall_of_fame_check.csv` wordt uitsluitend als testfixture gebruikt en nooit door de entrypoint, `publish_mirror.py` of `github_publish.py` gekopieerd.

## NAS-hosting

De schrijfbare app draait via de root-level `Dockerfile`. Shiny luistert in de container op `0.0.0.0:8000`; omdat poort 8000 op de NAS al bezet is, publiceert de compose-configuratie de app op NAS-poort `8080` via `8080:8000`.

Lokaal bouwen en starten:

```powershell
docker build -t manillen:latest .
docker run --rm -p 8080:8000 -v manillen_data:/app/data manillen:latest
```

Open de app lokaal of via Tailscale op `http://<nas-hostnaam>:8080`.

De lokale `docker run`-voorbeeldopdracht gebruikt een Docker-volume met de naam `manillen_data`. De NAS-configuratie in `docker-compose.yml` gebruikt daarentegen een bind mount van `/volume1/manillen_data` naar `/app/data`; zorg dat deze map op de NAS bestaat en schrijfbaar is. Bij een eerste start kopieert de entrypoint alleen ontbrekende basisbestanden naar `/app/data`, waaronder `Scorebladen.xlsx` en de twee historische seizoensbronnen. Bestaande CSV’s en scorebladen worden nooit overschreven. Gegenereerde scorebladen blijven samen met de datastore in de gemounte map staan.

Maak in Portainer een Stack from Git repository met deze repository. De stack gebruikt `docker-compose.yml`, bouwt vanuit de repository-root, gebruikt containernaam `manillen`, restartbeleid `unless-stopped` en mount `/volume1/manillen_data:/app/data`. Er wordt geen volledige repository in de container gemount. De NAS-deployment wordt handmatig beheerd in Portainer: haal de gewenste GitHub-code op en voer **Pull and redeploy** (of de equivalente Stack-update/redeploy) uit. Portainer bouwt daarmee de image op de NAS opnieuw (`pull_policy: build` in `docker-compose.yml` dwingt die herbouw af, ook als er al een image bestaat; in het stackscherm: **Redeploy** aanvinken en **Save settings**); een lokale Docker-installatie of lokale imagebuild is voor deze deploymentprocedure niet nodig.

Beperk de toegang tot het lokale netwerk of gebruik Tailscale om de NAS-app privé te bereiken. De app gebruikt absolute paden vanuit de projectcode en blijft daardoor onafhankelijk van de working directory. Na een nieuwe GitHub-versie haal je die in Portainer op en kies je **Pull and redeploy** of voer je de stack-update/redeploy uit, zodat de image opnieuw wordt gebouwd; `/app/data` blijft behouden. Deze handmatige NAS-redeploy is de deploymentacceptatie. Een Docker-build op de ontwikkelmachine is geen vereiste; de NAS-redeploy zelf is in deze ontwikkelomgeving niet uitgevoerd.

De volledige NAS-app en de read-only GitHub Pages-app zijn aparte deployments. De Docker-container voert alleen `app.py` uit en draait `mirror_app/` niet als viewer.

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

## Read-only GitHub Pages-mirror

De live site is sinds 2026-12-02 de statische site; de Shinylive-app in `mirror_app/` en de CSV’s in `mirror_app/data/` (een publieke momentopname, nog gebruikt als previewdata) worden in Fase 6 opgeruimd. De nieuwe vanilla-JS mirror heeft zes routes en consumeert alleen afgeleide JSON. Spelerprofielen gebruiken stabiele PlayerID-routes (`players/<PlayerID>.json`); `player-routes.json` vertaalt zichtbare naam-slugs naar die routes. Oude naam-slugprofielen blijven als compatibiliteitsbestanden beschikbaar, inclusief slugs uit goedgekeurde aliassen. PlayerID's komen daardoor alleen in routebestanden en bestandsnamen voor, niet in de weergegeven spelersnamen of statistiekpayloads; ongekoppelde historische namen behouden hun slugroute. De statische site biedt standaard een lichte weergave, met een licht/donker-toggle die de keuze in de browser onthoudt; klassementmedailles en awardkolommen hebben bijpassende emoji's en kleuraccenten. CSS- en JavaScript-URL's gebruiken naast de snapshot-ID een fingerprint van de site-assets, zodat een vormgevingsupdate ook zichtbaar wordt wanneer de openbare JSON-snapshot niet is gewijzigd. De site is als preview gedeployed op <https://nubrodr.github.io/manillen-preview/>. De Pages-workflow past `prepare_legacy_pages.py` alleen toe op het deployment-artifact: statische exports blijven ongewijzigd; een legacy Shinylive-export registreert de service worker, wacht op activatie en herlaadt eenmaal als de pagina nog niet wordt bestuurd. De preview-rollback is in dezelfde browsercontext met een verse eerste load geslaagd zonder JavaScript- of consolefouten. De eerder vastgelegde rollbacktest verwijderde de worker voor `/manillen-preview/` en liet de toenmalige productie-worker onder `/Manillen/` staan; dit was vóór de repohernoeming. Productie-inhoud is niet gepubliceerd en de cutover blijft apart.

Maak een lokale preview met een geïsoleerde datastore en een nieuwe, lege uitvoermap:

```powershell
$env:MANILLEN_DATA_DIR = "<tijdelijke fixturemap>"
python build_static_site.py --data-dir $env:MANILLEN_DATA_DIR --output "<nieuwe lege previewmap>"
python -m http.server --directory "<previewmap>" 8000
```

`publish_mirror.py --snapshot-archive static_snapshot.zip --output "<nieuwe lege uitvoermap>"` assembleert hetzelfde JSON-only snapshotarchief als de workflow. Gebruik voor een NAS-datastore geen handmatige publicatie naar Pages als vervanging voor de acceptatie- en cutoverstappen in de plannen.

GitHub Pages wordt gedeployed door `.github/workflows/deploy-pages.yml`. Na een push naar `main` die `docs/` wijzigt, of na een geslaagde `publish-mirror.yml`-run, is de publieke projectsite beschikbaar op `https://nubrodr.github.io/manillen/`. De workflow heeft een aparte `build`-job (artifact uploaden) en `deploy`-job: in één job vond `deploy-pages` de net geüploade artifact soms niet ("No artifacts named github-pages were found"). De Pages-bron is **GitHub Actions**; de ingebouwde GitHub-workflow `pages-build-deployment` (bron "Deploy from a branch") draait sinds september 2026 niet meer en is niet nodig.

Let op: `publish-mirror.yml` vervangt `docs/` door de statische site en is daarmee feitelijk de productiecutover. Zonder een door de NAS geüpload `static_snapshot.zip` op de doelbranch faalt de stap "Assemble static mirror" bewust; start deze workflow dus niet handmatig vóór de goedgekeurde cutover.

Lokaal testen kan met:

```powershell
shiny run mirror_app/app.py
```

## Databestanden

- `AllPlayers.csv`: CSV zonder header, met één spelersnaam per regel.
- `pairings.csv`: CSV met de kolommen `Player1`, `Player2` en `Count`; elke rij is een ongesorteerd partnerpaar met de actuele telling.
- `pairings_history.csv`: CSV met `Date`, `Table` en `Players`; de vier spelers staan in één veld, gescheiden door ` | `.
- `pairings_history.csv` bevat daarnaast `Season`; de migratie voegt die kolom veilig toe aan bestaande volumes.
- `scores_history.csv`: CSV met `Date`, `Table`, `Game`, `Team1Players`, `Team2Players`, `Team1Score` en `Team2Score`.
- `reserve_assignments.csv`: CSV met `Date`, `Slot` en `Name`; bewaart ingevulde reservenamen per speeldag.
- `seasons.csv`: tool-seizoenen met `Season`, `SeasonNumber`, `SeasonStartYear` en `Status`.
- `seasons_history.csv` en `seasons_playdays_legacy.csv`: read-only brondata voor vroegere seizoenen en speeldagen.
- `hall_of_fame_check.csv`: testdata; niet voor app-runtime of publicatie.
- `Scorebladen.xlsx`: leeg Excel-template voor maximaal vier tafels.
- `Scorebladen/`: automatisch gemaakte Excel-bestanden per speeldatum; dit zijn uitvoerbestanden en worden niet getrackt.

## Licentie en auteur

Persoonlijk familieproject. Geen aparte open-sourcelicentie voorzien.
