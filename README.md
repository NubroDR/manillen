# Manillen

Manillen regelt de speeldagen van een familiecompetitie manillen: telkens vier spelers aan een tafel, die drie spellen twee tegen twee spelen. Het project heeft twee delen:

- **Beheer-app** (`app.py`, Shiny for Python): draait in Docker op de NAS en is alleen bereikbaar via het lokale netwerk of Tailscale. De organisator maakt er de tafelindeling en de scorebladen, voert de scores in, beheert spelers, locaties en seizoenen, en publiceert.
- **Publieke site** (`site/`, statische HTML en JavaScript): <https://nubrodr.github.io/manillen/> op GitHub Pages, met tussenstand, speeldagen, scores, parenhistoriek, seizoenen, Hall of Fame en spelersprofielen. De site leest alleen afgeleide JSON (plus de Excel-scorebladen van komende speeldagen) en schrijft nooit.

```text
beheer-app (NAS) ──leest en schrijft──▶ datastore /volume1/manillen_data (privé)
     │ Publiceren
     ▼
static_snapshot.zip (afgeleide JSON + scorebladen) ──GitHub API──▶ publish-mirror.yml ──▶ docs/
     ──▶ deploy-pages.yml ──▶ GitHub Pages
```

Alle berekeningen (klassementen, prijzen, profielen) gebeuren in Python, in `manillen_core/`, en worden gedeeld door de beheer-app en de snapshotgenerator. Gegevens van de NAS gaan alleen als afgeleide JSON naar GitHub, plus de scorebladen van speeldagen zonder scores; bron-CSV's, backups en rapporten met namen nooit.

## Werken aan dit project

- Dit README is de canonieke projectcontext, ook voor AI-assistenten. Werk het bij in dezelfde change als een wijziging aan functionaliteit, rekenregels, dataformaten, architectuur, publicatie of deployment. Beschrijf de huidige toestand, geen geschiedenis.
- De werkafspraken staan voor GitHub Copilot in `.github/copilot-instructions.md`, `.github/instructions/` en `.github/skills/`, en identiek voor Claude Code in `.claude/rules/` en `.claude/skills/` (startpunt `CLAUDE.md`). Pas één kant aan en draai `python sync_ai_instructions.py --from github` (of `--from claude`); `tests/test_ai_instructions_sync.py` faalt als ze verschillen.
- De belangrijkste afspraken: `data/` en de NAS-gegevens zijn gebruikersdata; `docs/` is gegenereerd en wordt nooit met de hand gewijzigd; elke schermwijziging moet werken op gsm én desktop; wijzigingen aan de publieke site gaan eerst naar de [preview](#bouwen-en-preview).
- Actieve plannen staan in `plans/`, afgewerkte in `plans/archief/`. Codecommentaar verwijst naar die archiefplannen met reviewbevindingen (`R-01` tot `R-31`), beslissingen (`B1` tot `B9`) en fasen (zoals `Fase 3` of `7D`).

## Projectstructuur

```text
.
├── app.py                      # beheer-app (Shiny)
├── manillen_core/              # gedeelde logica van beheer-app en snapshot
│   ├── admin_helpers.py        #   startscherm, publicatiestatus, veilige JSON in scripts
│   ├── data_helpers.py         #   CSV-lezers
│   ├── data_problems.py        #   Nederlandse uitleg bij datafouten
│   ├── playday_admin.py        #   speeldag bewaren, vervangen en verwijderen
│   ├── profile_helpers.py      #   spelersprofielen
│   ├── reference_adapter.py    #   ID's ↔ namen
│   ├── reference_helpers.py    #   naamnormalisatie, name_key, nieuwe ID's
│   ├── registry_admin.py       #   spelers- en locatiebeheer
│   ├── reserve_placement.py    #   beste tafel voor elke reserve
│   ├── safe_write.py           #   gevalideerd en veilig schrijven
│   ├── score_helpers.py        #   scores, tussenstand en tafelstand
│   ├── season_helpers.py       #   seizoenen, prijzen en Hall of Fame
│   └── table_allocation.py     #   tafelindeling
├── manillen_functions.py       # indeling aanroepen, speeldag bewaren, Excel-scorebladen
├── score_functions.py          # scores opslaan
├── reserve_assignments.py      # reservenamen per speeldag
├── data_paths.py               # datastore en actieve ID-versie
├── versioned_data.py           # schema's en validatie van een ID-versie
├── github_publish.py           # snapshot uploaden en de publicatieworkflow starten
├── generate_static_snapshot.py # afgeleide JSON (en scorebladen) voor de publieke site
├── build_static_site.py        # publieke site bouwen (JSON + site/)
├── publish_mirror.py           # idem, aangeroepen door publish-mirror.yml
├── diagnose_data.py            # gegevens controleren
├── repair_data.py              # gegevens herstellen
├── data_versions.py            # backup, activeren en terugdraaien van ID-versies
├── profile_data.py, migrate_ids.py, stage_ids.py  # ID-migratie
├── sync_ai_instructions.py     # AI-instructies in .github en .claude gelijk houden
├── site/                       # bron van de publieke site
├── www/                        # CSS en JavaScript van de beheer-app
├── docs/                       # gegenereerde publieke site (GitHub Pages)
├── static_snapshot.zip         # laatste snapshot die de NAS uploadde
├── data/                       # seed- en demodata (legacy-vorm)
├── preview_data/               # publieke demodata voor de preview
├── tests/                      # pytest
├── plans/                      # plannen; afgewerkte in plans/archief/
├── Dockerfile, docker-compose.yml, docker-entrypoint.sh, .dockerignore
├── requirements.txt, requirements-dev.txt
├── .github/                    # workflows, Copilot-instructies en skills
└── .claude/, CLAUDE.md         # Claude Code-regels en skills
```

## Lokaal starten en testen

Gebruik Python 3.11 of nieuwer (de Docker-image en CI gebruiken 3.12). Vanuit de repository-root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt   # app en pytest
```

Start de beheer-app op een kopie van de publieke demodata, zodat de getrackte bestanden in `data/` niet veranderen:

```powershell
Copy-Item -Recurse preview_data "<nieuwe tijdelijke map>"
$env:MANILLEN_DATA_DIR = "<nieuwe tijdelijke map>"
$env:GITHUB_REPOSITORY = "NubroDR/manillen"   # optioneel, voor de publicatiestatus
shiny run app.py
```

Open daarna `http://127.0.0.1:8000`. Zonder `MANILLEN_DATA_DIR` werkt de app rechtstreeks in `data/`. Publiceren lukt lokaal niet, want er is geen token. De demodata staan in de [legacy-vorm](#legacy-vorm): alles werkt, behalve spelers- en locatiebeheer, waarvoor een [ID-versie](#lokaal-een-id-versie-maken) nodig is.

Tests draaien met `pytest`:

- `tests/conftest.py` zet `MANILLEN_DATA_DIR` op een tijdelijke map; tests gebruiken nooit `data/`.
- `.github/workflows/tests.yml` draait de suite bij elke push en pull request (Ubuntu, Python 3.12, zonder secrets).
- Op Windows hebben de entrypoint-tests in `tests/test_deployment_startup.py` Git Bash nodig, anders worden ze overgeslagen. Ze zoeken die via `git` en in de standaardmappen van Git for Windows; staat Git Bash elders, zet dan `MANILLEN_GIT_BASH_ROOT` op de Git for Windows-map (met `bin/bash.exe`).
- `requirements.txt` en `requirements-dev.txt` pinnen exacte versies, en de `Dockerfile` een vaste Python-patchversie, zodat een herbouw op de NAS niets onverwachts binnenhaalt. Upgrade bewust: pas de pin aan en laat CI groen draaien.

## Beheer-app

De beheer-app is mobile-first en heeft vijf tabbladen. De pagina wordt per bezoek opgebouwd, dus herladen toont altijd de actuele speeldagen en seizoenen.

1. **Vandaag** (start): de speeldag van vandaag, anders de volgende geplande, anders de laatste. Vier stappen tonen hoe ver die speeldag is: indeling bewaard, scorebladen (met het aantal ingevulde reservenamen), scores (*x van y tafels volledig ingevuld*) en gepubliceerd. Elke stap heeft een knop naar het juiste tabblad en de juiste datum. Is er vandaag geen speeldag, dan staat er een knop **Speeldag opmaken**.
2. **Speeldag**: tafelindeling maken en bewaren.
3. **Scorebladen**: reservenamen invullen en Excel-scorebladen maken.
4. **Scores invoeren**: scores opslaan en publiceren.
5. **Beheer**: publiceren, speeldagen, spelers, locaties en seizoenen.

### Speeldag

- De datum is verplicht: standaard vandaag in `Europe/Brussels`, met een Nederlandse kalender die op maandag begint. Een seizoen kiezen kan ook; standaard is dat het actieve seizoen.
- De locatie kies je uit de actieve locaties, of je typt een nieuwe ("Nieuwe locatie: …"), die bij het bewaren automatisch wordt geregistreerd. Na het bewaren is het veld weer leeg.
- Alleen poolspelers zijn kiesbaar, en ze zijn allemaal voorgeselecteerd; reservespelers (actief, niet in de pool) staan hier niet, die kies je in **Scorebladen**. De teller zegt hoeveel reserves nodig zijn.
- **Genereer indeling** toont de vijf beste verschillende indelingen (zie [Tafelindeling](#tafelindeling)). De keuzelijst zegt per indeling hoe vaak tafelgenoten al samen speelden ("niemand speelde al samen" of "max. 2× al samen").
- **Bevestig en bewaar** vraagt een bevestiging. Bestaat er op die datum al een speeldag, dan zegt het venster dat ("Op 2026-12-10 bestaat al een speeldag (2 tafels, 0 spellen met scores).") en biedt het **Vervangen** alleen aan zolang die speeldag geen scores heeft.
- **Spelers wijzigen** van een bewaarde speeldag (iemand zegt af of komt erbij): **Spelers wijzigen** op Vandaag of **Spelers** in Beheer > Speeldagen opent dit tabblad met de spelers van die dag en de huidige indeling. Datum, locatie en seizoen blijven gelijk. Kiesbaar zijn de poolspelers en wie die dag al meespeelde. Na **Genereer indeling** en een bevestiging (wie weg is, wie erbij komt, hoeveel reserves nodig zijn) vervangt de nieuwe indeling de oude. Ingevulde reservenamen blijven staan zolang er een reserveplaats voor is, en al gemaakte scorebladen worden opnieuw gemaakt. De knop ontbreekt zodra er een score is.
- Verander je de spelers na het genereren, dan vervallen de voorstellen en moet je opnieuw genereren.
- Na het bewaren verschijnen knoppen naar **Scorebladen** en **Scores invoeren** voor die datum.
- Vanaf 992 px breed staat het formulier links en de indeling rechts.

### Scorebladen

- Per reserveplaats is er een keuzelijst voor de speler die ze innam: de actieve spelers die niet in de pool zitten. Een andere naam typen kan ook ("Andere naam: …"). In een ID-versie moet dat een geregistreerde speler zijn; anders verschijnt "… is geen geregistreerde speler. Voeg die eerst toe in Beheer > Spelers (actief, niet in de pool) en bewaar dan opnieuw." en wordt er niets bewaard. Is de naam die van een poolspeler, dan waarschuwt de app.
- Wijken de velden af van wat bewaard is, dan staat er **Niet bewaard**. Reservenamen worden alleen hier bewaard, met **Bewaar reservenamen** of **Genereer scorebladen**, zodat namen nooit onder een verkeerde datum terechtkomen.
- **Wie zit best waar?** verschijnt zodra er een reservenaam ingevuld is, op een speeldag zonder scores. Per reserve staat er de tafel, de tafelgenoten en met wie die al samen zat (*Eerder samen: Frederik (1×)*). De organisator kiest zelf wie komt; de app geeft hoogstens twee voorstellen (zie [Plaatsing van reserves](#plaatsing-van-reserves)):
  - **Beter, met dezelfde tafels**: de namen anders over de reserveplaatsen verdeeld. **Neem plaatsing over** vult de velden in; bewaren blijft een aparte stap.
  - **Of met een wissel aan de tafels**: één wissel die herhalingen vermijdt. **Kies deze wissel** vraagt een bevestiging en bewaart dan de nieuwe tafels en de reservenamen; al gemaakte scorebladen worden opnieuw gemaakt.
- **Genereer scorebladen** maakt `Scorebladen/scorebladenJJJJMMDD.xlsx` in de datastore, met per tafel een blad met de drie spellen, en niet meer bladen dan er tafels zijn. Reserveplaatsen krijgen een afwijkende opmaak. Status en download horen altijd bij de gekozen speeldag.
- Bij het publiceren maakt de app de scorebladen van elke speeldag van het actieve seizoen zonder scores opnieuw, met de bewaarde indeling en reservenamen, en zet ze op de publieke site (zie [Speeldagen](#paginas)). Bewaar dus eerst de reservenamen en publiceer daarna; verander je nog iets, publiceer dan opnieuw.
- Het sjabloon `Scorebladen.xlsx` heeft de bladen "Tafel 1" tot "Tafel 4". Bladen van tafels die er die dag niet zijn, laat de app weg. Voor tafel 5 en verder kopieert de app het lege blad "Tafel 1" met zijn afdrukinstellingen; de titel (A1) krijgt het eigen tafelnummer en een themakleur die nog geen ander blad gebruikt. Het sjabloon zelf blijft ongewijzigd.
- De app zet de afdrukinstellingen van elk tafelblad zelf, ongeacht het sjabloon: één A4 staand, afdrukbereik `A1:W28` (de vier spellen; de lege kolom X valt weg), marges 1 cm links en rechts en 1,5 cm boven en onder, horizontaal gecentreerd en passend op één pagina (de schaal, ±65%, is alleen een terugval voor programma's die dat negeren). Zo vullen de vier spellen de breedte van het A4, ook met een ouder sjabloon op de NAS. Ook de kleine teksten maakt de app groter waar ze kleiner zijn: de titel 16 pt, `datum:` en de datum 14 pt, `Punten:` en de rondenummers 12 pt (rij 2 wordt minstens 20 pt hoog).

### Scores invoeren

- Per tafel is er een kaart met de teamnamen als label bij een groot cijferveld (numeriek toetsenbord; Enter gaat naar het volgende veld) en de status *Opgeslagen x/3*. Bovenaan staan tafelknoppen, onderaan een vaste balk met **Opslaan** en **Opslaan en publiceren**.
- **Opslaan** bewaart alle volledige spellen van de speeldag in één keer; onvolledige spellen worden overgeslagen en gemeld. Een spel vervangt de bestaande rij met dezelfde datum, tafel en spelnummer, dus opnieuw opslaan maakt geen dubbele rij.
- Een score is een geheel getal vanaf 0, en de twee scores van een spel mogen niet gelijk zijn. De browser toont die regels meteen bij het spel. Een gewijzigd spel waarin geen van beide scores 101 haalt, vraagt bij het opslaan één keer om bevestiging ("Klopt dat?").
- Niet-opgeslagen invoer blijft per speeldag als concept in `localStorage` (`www/score_entry.js`), zodat herladen of een wegvallende VPN-verbinding niets kost. Concepten verdwijnen na het opslaan en vervallen na twee dagen. Is een score intussen op een ander toestel anders opgeslagen, dan zet de app het concept niet stil terug, maar toont ze per veld beide waarden en kies je **Opgeslagen scores houden** of **Mijn waarden terugzetten**.
- **Opslaan en publiceren** publiceert alleen na een geslaagde opslag; een publicatiefout laat de opgeslagen scores staan.

### Beheer

- **Publiceren**: de [publicatiestatus](#publicatiestatus) met de knoppen **Publiceren** en **Opnieuw controleren**.
- **Speeldagen**: lijst per seizoen met het aantal tafels en de scorestatus, en per speeldag de knoppen **Scores**, **Spelers** (zolang er geen scores zijn, zie [Speeldag](#speeldag)), **Locatie** (locatie van alle tafels kiezen, wijzigen of wissen) en **Verwijder**.
- **Spelers**: speler toevoegen (in de pool of niet) en per speler **Wijzig** voor naam, status (*In de pool*, *Actief, niet in de pool* of *Inactief*) en andere schrijfwijzen.
- **Locaties**: locatie toevoegen, de naam wijzigen, en actief of inactief zetten (inactief is niet kiesbaar bij een nieuwe speeldag).
- **Seizoenen**: lijst met status en aantal speeldagen, **Nieuw seizoen starten** en het laatst afgesloten seizoen heropenen (zie [Seizoenen en prijzen](#seizoenen-en-prijzen)).

### Spelers, locaties en schrijfwijzen

Spelers- en locatiebeheer werkt alleen met een actieve ID-versie (`manillen_core/registry_admin.py`).

- Een naam is niet leeg, heeft hoogstens 60 tekens en minstens één letter of cijfer, bevat geen `|`, `<` of `>`, begint niet met `=`, `+`, `-` of `@` (Excel leest dat als formule) en is niet `Reserve n`.
- Een naam of schrijfwijze mag niet dezelfde profiellink geven als een naam of schrijfwijze van een andere speler. Hoofdletters, accenten, spaties en leestekens tellen daarbij niet (`name_key` in `manillen_core/reference_helpers.py`, dezelfde sleutel als de profiellink op de publieke site). Een naam opzoeken gebeurt wel exact, op hoofdletters en spaties na.
- Bij een nieuwe naam blijven de PlayerID en alle historiek gelijk: de nieuwe naam geldt meteen voor alle vroegere speeldagen en scores. De oude naam wordt een schrijfwijze, zodat getypte namen en oude profiellinks blijven werken. Al gemaakte Excelbestanden veranderen niet.
- Het spelervenster toont de andere schrijfwijzen met hun herkomst: vroegere naam, uit de oude gegevens of toegevoegd in Beheer. Een schrijfwijze toevoegen (bijvoorbeeld een oude naam uit de prijzenlijst) wordt meteen bewaard en overal herkend. Een variant die alleen accenten toevoegt aan of weglaat uit de eigen naam mag. Alleen schrijfwijzen die in Beheer zijn toegevoegd, kun je weer verwijderen.
- Een inactieve speler zit nooit in de pool.
- Heeft een oudere schrijfwijze toch dezelfde profiellink als een andere speler, dan slaat de snapshot die link over met een waarschuwing in het log, in plaats van het publiceren te stoppen.
- Na een wijziging zegt **Vandaag** dat de publieke site verouderd is; publiceer om de namen ook daar bij te werken.

### Bewaren, vervangen en verwijderen

- Een speeldag bewaren vraagt altijd een datum; de app valt nooit terug op de datum van de server. Spelers en locatie worden opgezocht vóór er iets geschreven wordt, zodat een fout nooit half bewaarde gegevens achterlaat, zoals opgehoogde paartellingen zonder speeldag.
- **Vervangen** (alleen zonder scores) verwijdert de oude tafels en reservenamen van die dag, past de paartellingen aan en bewaart de nieuwe indeling, in één stap. Bij **Spelers wijzigen** blijven de reservenamen behouden waar dat kan (`carry_over_reserves`).
- **Verwijder** toont vooraf hoeveel tafels, spellen met scores en reservenamen weggaan, en verwijdert ze samen, met de paartellingen.
- Bij vervangen en verwijderen komen de verwijderde rijen eerst als JSON in de map `verwijderd/` van de datastore, zodat ze hersteld kunnen worden (`manillen_core/playday_admin.py`).

### Veilig schrijven en veilige modus

Alle schrijfacties gaan door `replace_csv_files` in `manillen_core/safe_write.py`. Die bouwt eerst de nieuwe inhoud van alle gewijzigde bestanden op, valideert in een ID-versie de volledige nieuwe versie op een tijdelijke kopie, en vervangt pas daarna elk bestand via een tijdelijk bestand (`fsync` en `os.replace`). Mislukt dat halverwege, dan zet hij de al vervangen bestanden terug. Een actie die ongeldige gegevens zou opleveren, wordt dus geweigerd met een Nederlandse melding (`manillen_core/data_problems.py`) en wijzigt niets. Elk bestand is altijd volledig; meerdere bestanden samen vervangen is echter geen atomische operatie.

Zijn de gegevens bij het starten toch ongeldig, dan start de container wel, maar in een **veilige modus**: de app toont alleen een onderhoudspagina met wat er mis is (bestand en rij, in het Nederlands), de bevestiging dat er niets gewijzigd is, en de herstelstappen met `repair_data.py` of `diagnose_data.py` (zie [Onderhoud van de gegevens](#onderhoud-van-de-gegevens)). In die modus zijn er geen schrijfacties. Herstart de container na het herstel.

### Publicatiestatus

De app berekent de `buildId` die een publicatie van de huidige gegevens zou krijgen (`snapshot_build_id` in `generate_static_snapshot.py`, een hash van de inhoud, zonder iets te schrijven) en vergelijkt die met `data/manifest.json` van de live site (`manillen_core/admin_helpers.py`). Zijn ze gelijk, dan toont de publieke site de huidige gegevens. De controle loopt op de achtergrond (Shiny `ExtendedTask`): bij het openen, na bewaren, verwijderen of publiceren, en met **Opnieuw controleren**.

- Is de site niet bereikbaar, dan meldt de app dat de controle niet lukte; publiceren blijft mogelijk.
- Kan de snapshot niet gebouwd worden omdat de lokale gegevens niet kloppen, dan zegt de app dat, met de uitleg van de fout. Publiceren meldt dan "Niet gepubliceerd: de lokale gegevens kloppen niet" en verstuurt niets.
- Ontbreekt een instelling, dan noemt de melding de variabele en dat die in de stack in Portainer hoort.

### Vormgeving

De beheer-app oogt als de publieke site: dezelfde kleuren, lettertypes (geen externe webfonts), kop met logo en navigatie (`www/manillen.css` volgt `site/styles.css`). De themaknop (licht of donker) onthoudt de keuze onder `manillen-theme`; Bootstrap volgt via `data-bs-theme`, en een klein script in `<head>` zet het donkere thema al vóór de eerste weergave. Tot 900 px breed is de navigatie een hamburgermenu (`www/admin_shell.js`), met ook de link naar de publieke site. De tabbladen staan samen in één `<main>`, elk met één `<h1>`.

## Spelregels en berekeningen

### Tafelindeling

De indeling (`manillen_core/table_allocation.py`, aangeroepen via `make_groups_greedy` in `manillen_functions.py`) vult het aantal spelers met reserves (`Reserve 1`, `Reserve 2`, …) aan tot een veelvoud van vier. Elke tafel heeft hoogstens één reserve, dus met 1, 2 of 5 spelers is er geen indeling (*Kies 3, 4 of minstens 6 spelers*).

Ze zoekt lokaal: vanuit 24 geschudde startindelingen wisselt ze telkens twee spelers van verschillende tafels, zolang dat beter is. Een indeling is beter volgens deze criteria, in deze volgorde:

1. zo laag mogelijk het hoogste aantal keer dat twee tafelgenoten al samen aan tafel zaten (`pairings.csv`, alle seizoenen even zwaar);
2. zo weinig mogelijk paren op dat hoogste aantal;
3. reservetafels eerlijk rondlaten gaan: wie al vaker aan een tafel met een reserve zat (`pairings_history.csv`), krijgt voorrang op een volledige tafel;
4. herhalingen zo dun mogelijk gespreid (de som van de kwadraten).

Paren met een reserve tellen hier niet mee, en bij het opnieuw indelen van een bestaande speeldag telt de oude indeling van die dag ook niet mee. Dezelfde spelers en geschiedenis geven altijd dezelfde voorstellen. De app toont de vijf beste verschillende indelingen; de score in de keuzelijst is het hoogste aantal keer samen (criterium 1). Een wissel wordt incrementeel doorgerekend, zodat een indeling voor 20 spelers ongeveer 0,1 s duurt.

### Plaatsing van reserves

`manillen_core/reserve_placement.py` telt hoe vaak een reserve al met iemand aan tafel zat, over alle seizoenen: als gewone speler (`pairings.csv`) en als reserve (de namen in `reserve_assignments.csv` bij de tafels van `pairings_history.csv`). De speeldag zelf telt niet mee. Er wordt niets extra opgeslagen, en de publieke site toont deze telling niet.

- **Zelfde tafels**: van alle verdelingen van de ingevulde namen over de reserveplaatsen wint die met het laagste hoogste aantal keer samen, dan de minste paren op dat aantal, dan de laagste som van de kwadraten. Een even goede verdeling wordt niet voorgesteld.
- **Met een wissel**: twee spelers wisselen van tafel, of één speler ruilt met een reserveplaats (hoogstens één reserve per tafel). Een wissel wordt enkel voorgesteld als hij beter is dan de beste verdeling met dezelfde tafels, zowel voor de reserves als voor alle paren van die speeldag samen. Bij gelijke stand wint de wissel waarbij één speler verhuist, dan die met de eerlijkste reservetafels.

### Spellen, scores en tussenstand

- Elke tafel speelt drie spellen, telkens met een andere teamverdeling (AB–CD, AC–BD, AD–BC), dus iedereen is één keer partner van elke tafelgenoot. Een spel gaat tot 101 punten.
- Gelijke scores worden geweigerd. Oude gelijke uitslagen blijven staan, tellen nergens mee en worden als ongeldig getoond. Een dubbele spelrij (dezelfde datum, tafel en spelnummer) telt ook nergens mee.
- **Tussenstand**: gesorteerd op gewonnen spellen, dan puntensaldo (punten voor min punten tegen), dan aantal gespeelde spellen, dan naam. Een ingevulde reserveplaats staat in de stand als de naam met een sterretje (`Naam*`, `* = reservespeler`), in een eigen rij naast de gewone rij van die speler.
- **Tafelstand** van een speeldag: de plaats volgt uit (gewonnen, gespeeld); gelijke waarden delen een plaats (1, 2, 2, 2) en het saldo telt niet mee. Een tafel zonder drie geldige spellen is *Onvolledig*.

### Seizoenen en prijzen

- `seasons.csv` is het register van de seizoenen die met de app gespeeld zijn, met precies één actief seizoen.
- **Nieuw seizoen starten** (Beheer > Seizoenen) toont eerst de eindstand en de prijzen ter controle. Na bevestiging wordt het huidige seizoen afgesloten en het nieuwe actief. In een ID-versie worden de prijzen dan vastgelegd als PlayerID's in `season_awards.csv`, in dezelfde gevalideerde schrijfstap. Vastgelegde prijzen veranderen niet meer als de pool verandert, en volgen een speler die van naam verandert.
- **Heropenen** kan alleen voor het laatst afgesloten seizoen, zolang het nieuwe seizoen nog geen speeldagen heeft (bijvoorbeeld na een vergissing). Het lege nieuwe seizoen verdwijnt dan, net als de vastgelegde prijzen van het heropende seizoen. Heeft het nieuwe seizoen al speeldagen, dan legt de app uit dat die eerst weg moeten.
- Prijzen (goud, zilver, brons en de rode lantaarn voor de laatste) worden alleen voor afgesloten seizoenen toegekend, volgens de volgorde van de tussenstand, en alleen aan poolspelers met minstens drie gespeelde spellen; reserves krijgen nooit een prijs (`season_helpers.is_award_eligible`). Met minder dan vier zulke spelers kan één speler een medaille én de rode lantaarn krijgen.
- De snapshot gebruikt de vastgelegde prijzen. Alleen voor afgesloten seizoenen zonder vastgelegde prijzen (van vóór die regel, of in de legacy-vorm) berekent hij ze, met de huidige pool.

### Oude seizoenen en Hall of Fame

- De seizoenen van vóór de app staan in `seasons_history.csv` (seizoen, poolgrootte en prijzen; meerdere namen voor één prijs gescheiden door `|`, en een gedeelde prijs telt voor iedere betrokkene) en `seasons_playdays_legacy.csv` (hun speeldagen).
- Een naam uit die bestanden wordt via het register aan een speler gekoppeld (naam of schrijfwijze → PlayerID → huidige naam, `season_helpers.legacy_player_name`), dus de prijzen blijven bij de speler, ook na een nieuwe naam. Er wordt niets geraden: een onbekende naam blijft staan als oud-speler, tot iemand die schrijfwijze in Beheer > Spelers bij een speler zet. Zonder ID-versie telt alleen de exacte naam van een bekende speler (hoofdletters en spaties genegeerd).
- De **Hall of Fame** toont alle huidige poolspelers (ook zonder prijzen) plus oud-spelers met prijzen, gesorteerd op goud, zilver en brons (aflopend) en daarna op rode lantaarns (oplopend).

## Publieke site

### Pagina's

- **Startpagina**: **Speeldagen** van het actieve seizoen zolang dat een speeldag van vandaag of later heeft (`Europe/Amsterdam`), anders de **Tussenstand**. Dat geldt voor de site zonder adres na `#` en voor het logo (`#/`). Het menu volgt de volgorde Tussenstand, Speeldagen, Scores, Parenhistoriek, Seizoenen, Hall of Fame.
- **Tussenstand**: filters Seizoen en Speeldag. Zonder speeldag is het de seizoensstand, met medailles en 🏮 voor de rijen met `eligible: true` in de snapshot (dezelfde regel als de prijzen; een onderschrift zegt dat). Een speler buiten die regel houdt zijn plaats, maar krijgt geen emoji. De stand van één speeldag heeft geen medailles. De kolommen # en Speler blijven staan als je de cijfers horizontaal verschuift.
- **Speeldagen**: per speeldag de tafels met hun spelers. Speeldagen van vandaag of later staan bovenaan onder **Komende speeldag(en)**, de dichtstbijzijnde eerst; daaronder volgen de **Gespeelde speeldagen**, nieuwste eerst. Uitslagen verschijnen pas als de speeldag voorbij is in de tijdzone `Europe/Amsterdam`; tot dan staan alleen de spelers er, zonder extra melding. De pagina ververst bij een datumwissel. Daarna staan de spelers per tafel gerangschikt volgens de tafelstand, met hun W-L. Dubbele spelrijen worden bij de tafel gemeld. Een speeldag van vandaag of later met gepubliceerde scorebladen krijgt onderaan een kleine grijze link **Scorebladen (Excel)** die het Excel-bestand downloadt om af te drukken. Filters: seizoen (ook alle seizoenen) en speeldag, bijvoorbeeld `#/speeldagen?seizoen=…&datum=…`.
- **Scores**: alle spellen, met filters Seizoen, Speeldag, Tafel en Speler. Een volledige spelersnaam toont alleen die speler ("An" toont dus geen Johan); twee volledige namen met `+` ("Bruno + Zoë") tonen de spellen die ze samen in één team speelden; andere tekst zoekt op een deel van de naam. De tafelfilter vervalt bij een ander seizoen of een andere speeldag.
- **Parenhistoriek**: hoe vaak twee spelers aan dezelfde tafel zaten, met een zoekveld.
- **Seizoenen**: één rij per seizoen (nieuwste eerst) met de poolgrootte, de prijzen en een link naar de speeldagen.
- **Hall of Fame**: de prijzen per speler over alle seizoenen.
- **Spelersprofiel** (`#/speler/<naam>`): aantal speeldagen, W-L, winstpercentage ("niet beschikbaar" bij 0 spellen), saldo, 3-0-tafels, prijzen, resultaten en plaats per seizoen, rankingverloop (inline SVG met een tabel), recente vorm (laatste vijf speeldagen), partners en aanwezigheid per seizoen. Een profiel heeft geen filters en toont alle seizoenen met gegevens. Spellen als ingevulde reserve tellen niet mee in de eigen spelcijfers (wel in de aanwezigheid). Speeldagen en aanwezigheid tellen alleen speeldagen met scores; een ingedeelde maar nog niet gespeelde speeldag telt niet mee.

Tussenstand en Scores tonen altijd één seizoen. Oude seizoenen zonder individuele scores (`hasIndividualData: false`) staan grijs en niet kiesbaar in de seizoenfilters; een link naar zo'n seizoen valt terug op het actieve seizoen.

### Doorklikken

- Een spelersnaam is overal de link naar het profiel. Hij oogt als gewone tekst, kleurt bij hover of focus in de accentkleur met de tooltip "Ga naar profiel", en heeft een tikzone van 44×44 px. Reserveplaatsen en ingevulde reserves (`Naam*`) zijn geen link.
- Een W-L-resultaat (op Speeldagen en onder Recente vorm) opent Scores met dat seizoen, die speeldag en die speler. In de Tussenstand openen Gewonnen en Gespeeld de spellen van die speler.
- Op Speeldagen opent de tafeltitel de spellen van die tafel en de datumtitel de dagstand in de Tussenstand. In Scores opent de datum die speeldag. Op Seizoenen opent de seizoensnaam de tussenstand (alleen voor seizoenen met individuele scores).
- Op een profiel openen in Per seizoen het seizoen en de plaats de tussenstand, Gespeeld de spellen en Aanwezig de speeldagen; Partners › Samen opent de spellen met die partner; een datum onder Rankingverloop of Aanwezigheid per seizoen opent die speeldag.
- Een nieuwe pagina opent bovenaan; een filterwijziging behoudt de scrollpositie.

### Gsm en desktop

- Tot 600 px breed is de paginakop compact en staan de filters van Tussenstand, Speeldagen en Scores ingeklapt achter één knop **Filters**, die de actieve filters opsomt. Op grotere schermen, en bij Parenhistoriek, zijn de filters altijd zichtbaar.
- Tabellen blijven tabellen en schuiven horizontaal binnen hun kader, zonder dat de pagina breder wordt.
- Om verspringen tijdens het laden te vermijden, maakt een inline script in `site/index.html` vóór de eerste weergave de knop **Filters** en lege plaatshouders voor de filters van de route. Die aantallen moeten gelijk blijven aan `filterFieldCount` in `site/app.js`; een snapshottest controleert dat. De laadstatus is schermhoog, zodat de voettekst pas na het laden in beeld komt.
- De site is standaard licht, met een licht/donker-knop die de keuze in de browser onthoudt (`manillen-theme`). Een script in `<head>` zet het donkere thema vóór de eerste weergave, ook als `site/app.js` traag of geblokkeerd is.

### Gegevens en caching

De site leest alleen de afgeleide bestanden in `data/` van de gebouwde site:

| Bestand | Inhoud |
|---|---|
| `manifest.json` | `schemaVersion` (1), `buildId`, `generatedAt`, `activeSeason` en de seizoenen, elk met `hasIndividualData` |
| `seasons/<seizoen>.json`, `seasons/all.json` | stand (met `eligible`), speeldagen met tafels en tafelstand, scores en prijzen |
| `players/<route>.json` | één spelersprofiel |
| `player-routes.json` | naam- en aliasslugs met hun profielroute |
| `players.json`, `pairings.json`, `hall-of-fame.json` | pool, parenhistoriek en Hall of Fame |
| `scoresheets/<datum>.xlsx` | de scorebladen van een speeldag zonder scores, zoals de beheer-app ze maakt |

- De `buildId` is een hash van de inhoud: dezelfde gegevens geven dezelfde `buildId`.
- Scorebladen komen alleen in de snapshot voor speeldagen van het actieve seizoen zonder enige score, en alleen als `Scorebladen.xlsx` in de datastore staat. De speeldag in de seizoensbestanden noemt het bestand en zijn SHA-256 (`scoresheet: {file, sha256}`), zodat de `buildId` ook de scorebladen dekt. De generator zet vaste tijden in het Excel-bestand, zodat dezelfde gegevens dezelfde bytes geven. `build_static_site.py` aanvaardt alleen scorebladen onder `scoresheets/` met een datum als naam, die een speeldag noemt en die bij die SHA-256 passen. Lukt een scoreblad niet, dan wordt de publicatie gewoon gedaan zonder dat scoreblad (met een waarschuwing in het log).
- `manifest.json` wordt opgehaald met `cache: "no-cache"`, zodat een nieuwe publicatie meteen zichtbaar is ondanks de cache van tien minuten van GitHub Pages. De andere bestanden dragen de `buildId` in hun URL. De CSS- en JavaScript-URL's dragen daarnaast een vingerafdruk van de site-bestanden, zodat ook een nieuwe vormgeving zonder nieuwe gegevens meteen zichtbaar is.
- Profiel-URL's gebruiken de naam (`#/speler/bruno`, bestand `players/bruno.json`). Alleen als twee spelers dezelfde naam-slug hebben, krijgen beide een vast achtervoegsel uit hun PlayerID (`#/speler/jan-8m53x`). Slugs van schrijfwijzen en vroegere namen werken via `player-routes.json`. Elk profiel bestaat ook als `players/<PlayerID>.json`, zodat eerder gedeelde ID-links blijven werken; de site zet zo'n adres om naar de naam-URL. PlayerID's staan alleen in die bestandsnamen, nooit in getoonde namen of statistieken.
- De seizoensbestanden bevatten ook `legacyPlaydays` (uit `seasons_playdays_legacy.csv`) en `playersPresent` per speeldag; de site toont die nog niet.

### Bouwen en preview

`generate_static_snapshot.py` maakt de afgeleide JSON, en `build_static_site.py` voegt die samen met de bestanden uit `site/`. `publish_mirror.py` doet hetzelfde, vanuit een datastore of vanuit `static_snapshot.zip`, en is wat de workflow aanroept. Alle drie schrijven alleen naar een nieuwe, lege uitvoermap en lezen de datastore alleen. Een lokale preview van de demodata:

```powershell
python build_static_site.py --data-dir preview_data --output "<nieuwe lege map>"
python -m http.server --directory "<nieuwe lege map>" 8000
```

Wijzigingen aan de publieke site gaan eerst naar de aparte preview-repository `NubroDR/manillen-preview` (<https://nubrodr.github.io/manillen-preview/>), gebouwd uit `preview_data/`. Die staat lokaal als aparte clone in `manillen-preview/` (genegeerd door git). Pas na goedkeuring op de preview gaat een wijziging naar `main`, en dus bij de volgende publicatie naar de live site. Echte gegevens publiceer je altijd vanuit de beheer-app.

### Opruimen van de oude site

Tot 2026-12-02 was de publieke site een Shinylive-app met een service worker. Bij bezoekers die de oude site nog in hun browser hebben, verwijdert `site/service-worker-cleanup.js` die service worker en zijn caches; anders kunnen zij oude pagina's blijven zien. Lukt dat niet, dan toont het element `#legacy-worker-status` in `site/index.html` een melding. Het script blijft enkele maanden na de overstap staan. Verwijder het daarna samen met de scripttag en dat element in `site/index.html`, de vermelding in `SITE_ASSETS` van `build_static_site.py` en de controles in `tests/test_static_snapshot.py`; dat is een wijziging aan de publieke site, dus eerst via de preview.

## Publiceren

In de beheer-app publiceer je met **Opslaan en publiceren** (Scores invoeren), met **Publiceren** op Vandaag, of in Beheer > Publiceren.

1. `github_publish.py` bouwt in een tijdelijke map de afgeleide snapshot, verpakt alleen de JSON-bestanden en de scorebladen in `static_snapshot.zip` en uploadt dat ene bestand via de GitHub Contents API naar de repository.
2. Daarna start het `publish-mirror.yml` via `workflow_dispatch`. De beheer-app commit verder niets.
3. `publish-mirror.yml` bouwt met `publish_mirror.py --snapshot-archive static_snapshot.zip` de site, vervangt `docs/` en commit die als "Update public Manillen mirror". Twee publicaties kort na elkaar lopen na elkaar (`concurrency: publish-mirror`); een wachtende run haalt bij zijn start de nieuwste upload op.
4. `deploy-pages.yml` zet `docs/` op GitHub Pages: na een geslaagde run van `publish-mirror.yml`, na een push naar `main` die `docs/` wijzigt, of handmatig. De Pages-bron in de repository-instellingen is **GitHub Actions**.

Een succesmelding in de app betekent dat de workflow gestart is; GitHub Pages is meestal binnen enkele minuten bijgewerkt, en de publicatiestatus toont wanneer. `publish-mirror.yml` handmatig starten publiceert de laatst geüploade snapshot opnieuw. **Terugdraaien**: revert op `main` de commit "Update public Manillen mirror"; `deploy-pages.yml` publiceert dan de vorige `docs/`.

### Instellingen op de NAS

Deze environment variables staan in de stack in Portainer:

| Variabele | Betekenis |
|---|---|
| `GITHUB_TOKEN` | Verplicht. Token met schrijfrechten voor *Contents* en *Actions* op de repository. Wordt alleen uit de environment gelezen en nooit getoond of gelogd. |
| `GITHUB_REPOSITORY` | Verplicht, in de vorm `eigenaar/repository`: `NubroDR/manillen`. |
| `GITHUB_WORKFLOW` | De workflow die de app start. `docker-compose.yml` vult standaard `publish-mirror.yml` in; hernoem die workflow daarom niet. |
| `GITHUB_REF` | De branch voor upload en workflow; standaard `main`. |
| `PUBLIC_SITE_URL` | Optioneel: de `https://`-URL van de publieke site, voor de publicatiestatus en de link in het menu. Zonder deze variabele leidt de app de Pages-URL af uit `GITHUB_REPOSITORY` (`NubroDR/manillen` → `https://nubrodr.github.io/manillen/`). |

## NAS-hosting

- De image (`Dockerfile`, `python:3.12.16-slim`) bevat de modules die de app gebruikt, `manillen_core/`, `www/`, de onderhoudsscripts `diagnose_data.py`, `repair_data.py` en `data_versions.py`, en `data/` als seed in `/app/data-seed`. Tests, `site/`, `docs/`, `preview_data/` en `plans/` blijven erbuiten (`.dockerignore`). Een test in `tests/test_deployment_startup.py` controleert dat elke lokale module die `app.py` importeert, in de image zit.
- Shiny luistert in de container op poort 8000. Omdat die poort op de NAS bezet is, publiceert `docker-compose.yml` de app op NAS-poort **8080**, met containernaam `manillen`, `restart: unless-stopped` en de bind mount `/volume1/manillen_data:/app/data`. Die map moet op de NAS bestaan.
- De app is bereikbaar op `http://<nas-hostnaam>:8080`, alleen via het lokale netwerk of Tailscale.

### Opstarten

`docker-entrypoint.sh` doet bij elke start het volgende:

- Het kopieert alleen ontbrekende seedbestanden naar `MANILLEN_DATA_DIR` (standaard `/app/data`). Bestaande bestanden worden nooit overschreven, en `versions/` en `active-version.json` worden nooit aangemaakt of gewijzigd. Met een actieve ID-versie seedt het alleen nog `Scorebladen.xlsx`, `seasons_history.csv` en `seasons_playdays_legacy.csv`; een lege datastore start dus in de legacy-vorm.
- De app draait zonder rootrechten, als `999:999` (`APP_UID` en `APP_GID` in de `Dockerfile`), de eigenaar van `/volume1/manillen_data`. Het script start als root, geeft bestanden en mappen van een andere eigenaar (bijvoorbeeld van oudere images) die eigenaar, met het aantal in het log en zonder de inhoud te wijzigen, en start de app daarna via `setpriv`. Lukt dat niet, dan draait de app met een waarschuwing in het log als root verder, zodat bewaren blijft werken. `MANILLEN_RUN_AS_ROOT=1` slaat de overstap bewust over.
- Een `HEALTHCHECK` vraagt elke 30 seconden de startpagina op; Portainer toont de container als *unhealthy* als de app niet meer antwoordt.

### Deployen

De stack staat in Portainer als *Stack from Git repository* met `docker-compose.yml`; er wordt geen repository in de container gemount. Na een nieuwe versie op GitHub open je de stack en kies je **Pull and redeploy** (in het stackscherm: **Redeploy** aanvinken en **Save settings**). `pull_policy: build` zorgt ervoor dat de image op de NAS opnieuw gebouwd wordt, ook als er al een image bestaat; `/app/data` blijft behouden. Een lokale Docker-installatie is daarvoor niet nodig. Lokaal de image proberen kan met een Docker-volume in plaats van de NAS-map:

```powershell
docker build -t manillen:latest .
docker run --rm -p 8080:8000 -v manillen_data:/app/data manillen:latest
```

**Backups.** Maak regelmatig, en zeker vóór een redeploy met nieuwe code of een herstel, een volledige kopie van `/volume1/manillen_data` naar een veilige plek. De kopieën die de app zelf maakt (`verwijderd/`, `herstel-backups/`) vervangen die backup niet.

## Gegevens

### Datastore

Op de NAS is de datastore `/volume1/manillen_data` (in de container `/app/data`); lokaal is het `MANILLEN_DATA_DIR`, anders `data/` in de repository. `data_paths.py` bepaalt alle paden vanuit de broncode, los van de werkmap.

```text
<datastore>/
├── active-version.json          # welke ID-versie actief is
├── versions/<versie-id>/        # de gegevens van die versie (zie hieronder)
├── Scorebladen.xlsx             # leeg sjabloon
├── Scorebladen/                 # gemaakte scorebladen
├── seasons_history.csv          # oude seizoenen: poolgrootte en prijzen (alleen lezen)
├── seasons_playdays_legacy.csv  # oude seizoenen: speeldagen (alleen lezen)
├── verwijderd/                  # JSON-kopieën van verwijderde of vervangen rijen
├── herstel-backups/             # kopieën van repair_data.py --toepassen
└── AllPlayers.csv, pairings.csv, …  # legacy-bestanden; naast een ID-versie alleen voor rollback
```

Op de NAS is een ID-versie actief. Zonder `active-version.json` (of met `"active_version": "legacy"`) is de datastore-root zelf de gegevensmap, in de [legacy-vorm](#legacy-vorm). Met een manifest moeten alle negen verplichte bestanden in `versions/<versie-id>/` staan, en valideert `ReferenceAdapter` (`manillen_core/reference_adapter.py`) de hele versie met `versioned_data.py`; opnieuw alleen als een bestand gewijzigd is. `ReferenceAdapter` is de enige laag die ID's naar namen vertaalt en omgekeerd: de schermen, de Excel-bestanden en de publieke site tonen alleen namen.

### Bestanden in een ID-versie

| Bestand | Kolommen | Inhoud |
|---|---|---|
| `players.csv` | `PlayerID`, `Name`, `PoolMember`, `Active` | spelers; `PoolMember` en `Active` zijn `0` of `1` |
| `player_aliases.csv` | `Alias`, `PlayerID`, `Source` | andere schrijfwijzen; `Source` is `rename`, `beheer` of de herkomst uit de migratie |
| `locations.csv` | `LocationID`, `Name`, `Active` | locaties |
| `location_aliases.csv` | `Alias`, `LocationID`, `Source` | andere schrijfwijzen van locaties |
| `pairings_history.csv` | `Date`, `Table`, `Players`, `Season`, `Location` | één rij per tafel, met vier spelers |
| `pairings.csv` | `Player1`, `Player2`, `Count` | hoe vaak twee spelers aan dezelfde tafel zaten |
| `scores_history.csv` | `Date`, `Table`, `Game`, `Team1Players`, `Team2Players`, `Team1Score`, `Team2Score` | één rij per spel (`Game` 1 tot 3) |
| `reserve_assignments.csv` | `Date`, `Slot`, `PlayerID` | wie een reserveplaats innam |
| `seasons.csv` | `Season`, `SeasonNumber`, `SeasonStartYear`, `Status` | seizoensregister; `Status` is `actief` of `afgesloten` |
| `season_awards.csv` (optioneel) | `Season`, `Award`, `PlayerID` | vastgelegde prijzen: `Gold`, `Silver`, `Bronze` of `RedLantern` |

- Een speler is `plr_` plus vijf willekeurige tekens, een locatie `loc_` plus vijf, een reserveplaats `RESERVE:n`. ID's zijn niet afgeleid van de naam. `Players`, `Team1Players` en `Team2Players` bevatten zulke verwijzingen, gescheiden door ` | `; `Location` is een LocationID of leeg.
- De validatie eist onder meer: precies deze kolommen; unieke ID's en namen; schrijfwijzen die naar één bestaande speler of locatie wijzen; elk tafelnummer één keer per datum; hoogstens één reserve per tafel, en reservenummers niet hoger dan het aantal tafels; scores bij een bestaande tafel, als gehele getallen vanaf 0; reservenamen en vastgelegde prijzen die naar een bestaande reserveplaats, een bestaand seizoen en een bestaande speler wijzen.

### Legacy-vorm

`data/` en `preview_data/` in de repository bevatten dezelfde publieke demodata, in de oude, naamgebaseerde vorm: `AllPlayers.csv` (zonder kop, één naam per regel: de pool), namen in plaats van ID's, `Reserve n` in plaats van `RESERVE:n`, en `reserve_assignments.csv` met een kolom `Name` in plaats van `PlayerID`. `data/` is ook de seed van de Docker-image; `preview_data/` is de bron van de preview.

In de legacy-vorm werkt alles behalve spelers- en locatiebeheer. Bij het starten maakt de app dan zo nodig `seasons.csv` aan en vult ze ontbrekende `Season`- en `Location`-kolommen in `pairings_history.csv` aan, na een eenmalige backup `pairings_history.csv.bak-pre-seasons`; een rij zonder seizoen hoort bij `2026-2027`.

## Onderhoud van de gegevens

De commando's hieronder werken ook in de container: in Portainer via Containers > manillen > Console (`/bin/sh`), of met `docker exec manillen …` via SSH. Rapporten met namen zijn privé: bekijk ze alleen lokaal en zet ze nooit in de repository.

### Controleren

`diagnose_data.py` leest de datastore zonder iets te wijzigen, ook als de actieve versie ongeldig is. Het meldt: de geldigheid van de actieve versie, dubbele tafels op een datum, scores of reservenamen zonder speeldag, opvallende reservenamen op de laatste tien speeldagen, namen die alleen in accenten verschillen, onveilige namen, prijsnamen uit oude seizoenen zonder speler of schrijfwijze, afgesloten seizoenen uit de app, en spellen zonder 101 punten. De exitcode is 0 zonder opvallende punten en anders 1.

```sh
python diagnose_data.py                     # volledig rapport, met namen
python diagnose_data.py --alleen-aantallen  # alleen aantallen, mag gedeeld worden
```

### Herstellen

`repair_data.py` herstelt twee bekende soorten schade: een speeldag die twee keer op dezelfde datum bewaard is, en scores of reservenamen die na het verwijderen van een speeldag zijn blijven staan. Andere problemen meldt het alleen.

- Zonder `--toepassen` toont het alleen wat het zou doen; `--namen` toont daarbij de spelers per tafel.
- Een bewaring die alleen rijen van een eerdere bewaring herhaalt, verdwijnt vanzelf. Verschillen de bewaringen echt, dan kies je met `--behoud eerste` of `--behoud laatste` welke blijft; zonder keuze gebeurt er niets. De paartellingen van een verwijderde bewaring worden verlaagd.
- Met `--toepassen` maakt het eerst een geverifieerde kopie in `herstel-backups/<tijdstip>/` en bewaart het de verwijderde rijen in `verwijderd/`, allebei in de datastore (op de NAS zichtbaar in File Station). Daarna schrijft het alles in één gevalideerde stap. `--backup <map>` maakt daarnaast een volledige backup buiten de datastore.

```sh
python repair_data.py
python repair_data.py --toepassen
```

Herstart daarna de container.

### ID-versies activeren en terugdraaien

`data_versions.py` maakt altijd eerst een unieke, geverifieerde volledige backup buiten de datastore.

- `activate` kopieert een gevalideerde stagingversie naar `versions/` en wijzigt daarna alleen `active-version.json`, via een tijdelijk bestand en een atomische replace. Tot die replace blijft de vorige versie actief.
- `rollback` zet de vorige versie terug; op de NAS zijn dat de legacy-bestanden van vóór de overstap naar ID's. Zijn er sinds de activering gegevens veranderd, dan weigert het en toont het per gewijzigd bestand het aantal rijen toen en nu; `--confirm-data-loss` laat die wijzigingen bewust vallen. Op de NAS betekent dat: alles verliezen wat sinds de overstap bewaard is.
- Oude versies worden nooit verwijderd.

```powershell
python data_versions.py activate --data-dir "<datastore>" --staging "<stagingmap>" --backup-output "<nieuwe backupmap>" --confirm
python data_versions.py rollback --data-dir "<datastore>" --backup-output "<nieuwe backupmap>"
```

### Lokaal een ID-versie maken

De NAS is eenmalig met deze stappen naar een ID-versie overgezet. Gebruik ze nu alleen op een tijdelijke kopie, bijvoorbeeld van `preview_data/`, om spelers- en locatiebeheer lokaal te testen. Voorstel, goedkeuring en staging bevatten namen: bewaar ze buiten de repository en buiten de datastore.

1. **Voorstel.** `migrate_ids.py` maakt, zonder iets te wijzigen, een JSON-voorstel met willekeurige ID's, schrijfwijzen, bronhashes en datakwaliteitsbevindingen. Het weigert de datastore als uitvoerplaats en overschrijft geen bestaand voorstel. Het gebruikt `profile_data.py`, dat ook los een rapport over de gegevens maakt (namen alleen met `--include-names`).

   ```powershell
   python migrate_ids.py --data-dir "<kopie>" --proposal-output "<privémap>\proposal.json"
   ```

2. **Review.** Vul in het voorstel voor elke speler `Active` en `PoolMember` in en voor elke locatie `Active` (telkens `0` of `1`). Elke wijziging maakt de hash in het voorstel ongeldig; bereken die opnieuw en bewaar het resultaat als nieuw bestand:

   ```powershell
   python -c "import json; from pathlib import Path; from migrate_ids import calculate_proposal_hash; s=Path(r'<bewerkt voorstel>'); p=Path(r'<nieuw voorstel>'); d=json.loads(s.read_text(encoding='utf-8')); d['proposal_sha256']=calculate_proposal_hash(d); p.open('x', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, indent=2)+'\n')"
   ```

3. **Goedkeuring.** Maak een approval-JSON die exact die hash noemt:

   ```json
   {
     "status": "approved",
     "proposal_sha256": "<proposal_sha256 uit het nieuwe voorstel>",
     "approved_by": "<naam>",
     "approved_at": "2026-11-04T12:00:00+01:00"
   }
   ```

4. **Staging.** `stage_ids.py` bouwt een gevalideerde, nog niet actieve versie. Het weigert een niet-goedgekeurd, gewijzigd of verouderd voorstel en overschrijft geen bestaande map.

   ```powershell
   python stage_ids.py --data-dir "<kopie>" --proposal "<nieuw voorstel>" --approval "<approval.json>" --staging-output "<stagingmap>"
   ```

5. **Activeren** met `data_versions.py activate` (zie hierboven), met `--data-dir "<kopie>"`.

## Licentie

Persoonlijk familieproject, zonder open-sourcelicentie.
