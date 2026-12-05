# Uitvoeringsplan: herstel van de reviewbevindingen

**Status (2026-12-04):** Fase 0, 1 en 2 klaar en uitgerold op de NAS (zie §8). Fase 3 klaar en uitgerold (`main` `9b9a423`). Fase 4 op `main` (`4c99467`), nog niet uitgerold (de gebruiker herbouwt op het einde). Fase 5 op de preview door de gebruiker goedgekeurd (gsm) en op `main`; live bij de volgende publicatie. Fase 6 gebouwd op `feature/review`, nog niet op `main`. Bron: [REVIEW_BEVINDINGEN.md](./REVIEW_BEVINDINGEN.md) (R-01 – R-31). Bevindingen en plan staan op branch `feature/review`.
**Volgende concrete stap:** Fase 6 naar `main` na akkoord; daarna herbouwt de gebruiker de NAS (backup eerst) en controleert: containerlog (eigenaar aangepast, geen WAARSCHUWING), `id` in de console toont uid 999, Portainer toont *healthy*, bewaren werkt (speeldag/scores/locatie), publiceren werkt; plus feedback op Fase 4. De gebruiker herbouwt de NAS op het einde en geeft dan feedback op Fase 4.

## 1. Doel en werkafspraken

Na dit plan:
- kan de beheer-app geen ongeldige gegevens meer schrijven;
- loopt de speelavond zonder blokkades;
- kloppen prijzen en namen;
- blijft de publieke site snel en toegankelijk.

De volgorde volgt het risico: eerst vangnetten, dan data-integriteit, dan de speelavond, dan prijzen en namen, en tot slot gebruiksgemak en onderhoud.

Werkafspraken voor elke fase:
- **Branch:** elke fase krijgt een eigen branch (`feature/review-fase-<n>`). Mergen naar `main` gebeurt pas na akkoord van de gebruiker.
- **Test eerst:** schrijf eerst een test die de bevinding reproduceert (rood), dan de fix (groen). De hele suite blijft groen, vanaf Fase 0 ook in CI.
- **Testdata:** test alleen op tijdelijke kopieën via `MANILLEN_DATA_DIR`. `data/` en de gegevens op de NAS worden niet aangeraakt. Legacy- en ID-opslag blijven allebei werken.
- **GUI:** controleer elke GUI-wijziging op 360, 375, 390, 768 en 1280 px, in licht en donker thema, met de skill `gui-responsive-review`. Rapporteer welke breedtes echt gecontroleerd zijn.
- **Documentatie:** werk `README.md` in dezelfde wijziging bij. Pas `docs/` alleen aan via `publish_mirror.py`.
- **Publieke site:** wijzigingen gaan eerst naar de preview (dat mag zonder te vragen), en pas na akkoord live.
- **NAS:** een herinstallatie op de NAS en elke handeling op echte gegevens gebeuren door of na akkoord van de gebruiker. Bij Fase 1, 3 en 6 komt er vooraf een volledige backup (`data_versions.py`).
- **Voortgang:** werk §8 bij na elke mijlpaal en bij elke onderbreking.

## 2. Beslispunten

Besloten door de gebruiker op 2026-12-03. Alleen B4 wijkt af van de eerdere aanbeveling (een knop "Toevoegen als gast").

| # | Vraag (bevinding) | Besluit |
|---|---|---|
| B1 | Een speeldag met scores verwijderen (R-01) | Toestaan, en alles van die datum mee verwijderen: tafels, scores, reservenamen en paartellingen. Het venster toont de aantallen, en de verwijderde rijen komen in een herstelbestand. |
| B2 | Bewaren op een datum die al een speeldag heeft (R-02) | Waarschuwen. Zonder scores "Vervangen" aanbieden; met scores alleen annuleren. |
| B3 | Reservenamen bewaren bij publiceren (R-03) | Publiceren bewaart geen reservenamen meer. Scorebladen toont "niet bewaard" zolang de velden afwijken van wat bewaard is. |
| B4 | Een gast als reserve (R-07) | Alleen een duidelijke Nederlandse melding: voeg de gast eerst toe in Beheer > Spelers (actief, niet in de pool). Geen extra knop. |
| B5 | Prijzen van afgesloten seizoenen (R-06) | Bij het afsluiten de prijzen berekenen en vastleggen als PlayerID's, in een optioneel bestand `season_awards.csv` in de ID-versie. |
| B6 | Medailles in de tussenstand (R-16) | Alleen voor wie prijsgerechtigd is, met dezelfde regel als de seizoensprijzen. In de dagstand dus geen medailles voor reserves. |
| B7 | Seizoen heropenen (R-13) | Toestaan zolang het nieuwe seizoen nog geen speeldagen heeft; dat lege seizoen verdwijnt dan. |
| B8 | Scores zonder 101 (R-23) | Bij opslaan één keer om bevestiging vragen. |
| B9 | Container en toegang (R-22) | Een gebruiker zonder rootrechten en een healthcheck. De toegang blijft via LAN of Tailscale lopen, zonder extra wachtwoord. |

## 3. Tijdelijke werkafspraken voor de organisator

Tot Fase 1 en 2 live zijn, voorkomen deze afspraken de ergste gevolgen:
- Kijk vóór je een speeldag bewaart in Beheer > Speeldagen of die datum al bestaat. Bewaar nooit twee keer op dezelfde datum.
- Verwijder geen speeldag waarvoor al scores zijn ingevoerd.
- Gebruik "Opslaan" en publiceer daarna via Vandaag of Beheer, niet via "Opslaan en publiceren".
- Voeg een gast eerst toe in Beheer > Spelers (actief, niet in de pool) en vul pas daarna de reservenaam in. Dat blijft ook na Fase 2 de werkwijze (B4); de app geeft dan een duidelijke melding.
- Bij meer dan 16 spelers lukken de scorebladen niet. Druk voor tafel 5 en 6 een leeg scoreblad af en vul de namen met de hand in; scores invoeren werkt wel.
- Vul de scores van één tafel op één toestel in.
- Toont de app toch "Active data version failed validation", wijzig dan niets meer, maak een backup en laat de rijen herstellen (Fase 1 levert daarvoor een herstelcommando). Gebruik geen rollback met `--confirm-data-loss`: die gooit alle wijzigingen sinds de activering weg.

## 4. Fasen

### Fase 0: Vangnetten en diagnose (S, ½–1 dag)
- **Bevindingen:** R-19, R-20.
- **Doel:**
  - elke volgende wijziging wordt automatisch getest;
  - een herinstallatie op de NAS haalt geen onverwachte versie binnen;
  - we weten of de gevonden fouten al sporen in de echte gegevens hebben achtergelaten.
- **Werk:**
  1. **CI-workflow** `.github/workflows/tests.yml`: Python 3.12 op ubuntu (zoals de Docker-image), `pip install -r requirements-dev.txt`, daarna `pytest -q`. Draait bij elke push en pull request, zonder secrets.
  2. **Entrypoint-tests:** `tests/test_deployment_startup.py` zoekt Git Bash ook op de standaardlocatie of via een omgevingsvariabele. Zo vallen de tests lokaal niet meer stil weg.
  3. **Vastpinnen:** `requirements.txt` op de geteste versies (shiny 1.7.0, openpyxl 3.1.5, htmltools 0.7.0), en de Docker-basisimage op een vaste patchversie.
  4. **Diagnosecommando** `diagnose_data.py` voor de NAS, dat alleen leest. Het meldt:
     - of de actieve versie geldig is;
     - de reservenamen per speeldag, voor de laatste tien speeldagen, om schade door R-03 te zien;
     - namen die alleen in accent verschillen (R-12);
     - namen met `<` of `>`, of die beginnen met `=`, `+`, `-` of `@` (R-14);
     - legacynamen die niet via naam of alias te vinden zijn (R-05, R-17);
     - afgesloten tool-seizoenen (R-06);
     - spellen zonder 101 punten (R-23).

     De uitvoer bevat namen: alleen lokaal bekijken en nooit in de repository zetten.
- **Tests en acceptatie:**
  - de CI-run is groen op een pull request, en de entrypoint-tests draaien daar mee;
  - `diagnose_data.py` geeft op fixtures de verwachte meldingen en laat alle bestanden ongewijzigd (hashes voor en na gelijk).
- **Uitrol:**
  - Merge en herinstallatie op de NAS. Het zijn dezelfde versies als nu, dus het gedrag verandert niet.
  - De gebruiker draait de diagnose in de container en deelt alleen de conclusies.
  - Gevonden schade wordt opgelost met het herstelcommando uit Fase 1 of met de aliassen uit Fase 3.

### Fase 1: Geen ongeldige gegevens meer (M–L, 3–5 dagen)
- **Bevindingen:** R-02, R-01, R-15, R-08 en R-24, plus de meldingen van deze stromen (R-18).
- **Doel:** geen enkele actie in de beheer-app kan nog een ongeldige versie schrijven. Zijn de gegevens toch ongeldig, dan start de app in een veilige modus met een Nederlandse uitleg.
- **Werk:**
  1. **Gedeelde schrijfhelper**, gebaseerd op `registry_admin._write_validated` en als publieke helper in `manillen_core/`. Zo werkt hij:
     - hij krijgt alle te wijzigen bestanden in één keer;
     - hij schrijft eerst tijdelijke bestanden;
     - hij valideert de nieuwe combinatie (in de ID-versie met `validate_version_directory` op een tijdelijke kopie);
     - pas daarna vervangt hij de bestanden met `os.replace`, en bij een fout zet hij de oude terug.

     Alle schrijfroutes gaan erdoor: speeldag bewaren en verwijderen, scores, reservenamen, seizoenen, spelers en locaties.
  2. **Bewaren (R-02, R-24):**
     - `update_pairs_in_csv` weigert een datum die al bestaat.
     - Het bevestigingsvenster toont vooraf "Op <datum> bestaat al een speeldag (n tafels, m spellen met scores)". "Vervangen" verschijnt alleen als er geen scores zijn (B2).
     - Zonder datum kun je niet bewaren; de app valt niet meer terug op de serverdatum.
  3. **Verwijderen (R-01):**
     - Eén functie `delete_playday` verwijdert in één aanroep van de helper de tafels, scores en reservenamen, en verlaagt de paartellingen.
     - Het venster toont de aantallen.
     - De verwijderde rijen komen als JSON in een map `verwijderd/` in de datastore-root, buiten de versies (B1).
  4. **Scores en reservenamen (R-15):** `save_game_scores` en `save_reserve_assignments` gaan via de helper.
  5. **Veilige modus (R-08):**
     - Mislukt de validatie bij de start, dan toont de app alleen een onderhoudsscherm. Daarop staat wat er mis is (bestand en rij, in het Nederlands), dat er niets gewijzigd is, en wat de herstelstap is.
     - In die modus zijn geen schrijfacties mogelijk.
     - Fouten tijdens het gebruik krijgen dezelfde Nederlandse melding.
  6. **Herstelcommando** `repair_data.py` voor de twee bekende soorten schade: dubbele tafels op één datum, en verweesde scores of reservenamen. Het doet eerst een dry-run die toont wat er zou wijzigen, en past de wijziging pas toe na een volledige backup.
- **Tests (eerst rood):**
  - een tweede bewaring op dezelfde datum wordt geweigerd en laat alle bestanden byte-gelijk, in legacy- en in ID-vorm;
  - vervangen zonder scores geeft precies de nieuwe tafels en de juiste paartellingen;
  - verwijderen met scores en reservenamen geeft een geldige versie, de paartellingen van vóór die speeldag, en een herstelbestand met de verwijderde rijen;
  - een gesimuleerde fout halverwege het vervangen laat de oude bestanden intact;
  - `import app` met een ongeldige versie crasht niet en toont het onderhoudsscherm;
  - het herstelcommando maakt een kapotte kopie uit de reviewscenario's weer geldig.
- **Acceptatie:**
  - De UI-scenario's uit de review geven op een tijdelijke kopie het verwachte resultaat: een waarschuwing bij bewaren op dezelfde datum, geldige gegevens na het verwijderen van een speeldag met scores, en een app die weer start.
  - De nieuwe vensters zijn gecontroleerd op de vijf breedtes, in licht en donker.
- **Uitrol:**
  - Eerst een volledige backup, dan een herinstallatie op de NAS door de gebruiker, en een controle van het overzicht Vandaag.
  - README: bewaren, vervangen, verwijderen, de veilige modus en herstel.

### Fase 2: De speelavond loopt door (M, 2–4 dagen)
- **Bevindingen:** R-03, R-04, R-07, R-09, R-10 en R-23, plus de meldingen van deze stromen (R-18).
- **Doel:** op de speelavond kan de organisator altijd een indeling, scorebladen en scores maken, en er worden geen verkeerde reservenamen of oude scores bewaard.
- **Werk:**
  1. **R-03:** `run_publication` bewaart geen reservenamen meer. Scorebladen toont "niet bewaard" zolang de velden afwijken van wat bewaard is (B3). Het genereren van scorebladen blijft de reservenamen eerst bewaren.
  2. **R-04:**
     - `fill_scorebladen` kopieert het blad "Tafel 1" voor tafel 5 en verder, met de afdrukinstellingen (`copy_worksheet`).
     - De limiet van 4 tafels in `_load_pairings_history` en `fill_scorebladen` verdwijnt.
     - Dit werkt met het bestaande sjabloon op de NAS. Dat sjabloon wordt niet vervangen, want de entrypoint vult alleen ontbrekende bestanden aan.
  3. **R-07:** bij een onbekende reservenaam verschijnt een Nederlandse melding: de naam is geen geregistreerde speler, voeg die eerst toe in Beheer > Spelers (actief, niet in de pool) en bewaar dan opnieuw (B4). Er wordt niets bewaard. Het genereren van scorebladen stopt met dezelfde melding in plaats van een Engelse fout. De getypte naam blijft in het veld staan terwijl je de speler in Beheer toevoegt.
  4. **R-09:**
     - Een concept bewaart ook de serverwaarde van dat moment.
     - Het concept wordt alleen teruggezet als die serverwaarde niet veranderd is. Anders verschijnt "Op een ander toestel is intussen … opgeslagen", met een keuze.
     - Concepten vervallen na twee dagen.
  5. **R-10:** het gemaakte scoreblad hoort bij een datum. Status en download volgen de gekozen speeldag.
  6. **R-23:** opslaan met spellen zonder 101 punten vraagt één keer om bevestiging (B8).
  7. **Meldingen:** geen voorvoegsel "ERROR:" meer, en Nederlandse teksten in Scorebladen en Scores invoeren.
- **Tests:**
  - pytest voor punt 1: publiceren schrijft nooit naar `reserve_assignments.csv`;
  - pytest voor punt 2: 5 en 6 tafels geven 5 en 6 bladen met de juiste namen;
  - pytest voor punt 3: een onbekende reservenaam geeft de Nederlandse melding en bewaart niets; na registratie van de speler lukt bewaren;
  - pytest voor punt 5: de download hoort bij de gekozen datum;
  - punt 4 en 6 met een Playwright-scenario met twee browsercontexten, zoals in de review.
- **Acceptatie:**
  - De reviewscenario's voor R-03, R-04, R-07, R-09, R-10 en R-23 geven het verwachte resultaat.
  - De gebruiker controleert één keer in Excel het afdrukvoorbeeld van een scoreblad met 6 tafels.
  - Scorebladen en Scores invoeren zijn gecontroleerd op de vijf breedtes, in licht en donker.
- **Uitrol:** herinstallatie op de NAS. README: scorebladen voor meer dan 4 tafels, gasten en concepten.

### Fase 3: Prijzen en namen kloppen (M–L, 3–5 dagen)
- **Bevindingen:** R-17, R-05, R-06, R-12, R-14 en R-16.
- **Doel:** prijzen hangen aan PlayerID's en veranderen niet meer door een hernoeming of een wijziging in de pool. Namen kunnen de app niet meer breken.
- **Werk (de volgorde telt):**
  1. **Alias toevoegen in Beheer:**
     - nieuwe functie `registry_admin.add_player_alias`: atomisch, gevalideerd, en weigert botsingen;
     - in het spelervenster een lijst "andere schrijfwijzen" met een invoerveld.

     Dit wordt als eerste uitgerold.
  2. **Aliassen op de NAS:** de gebruiker voegt de legacynamen toe die `diagnose_data.py` als "niet gevonden" toont, ook de drie die nu hardgecodeerd in de code staan. Dat gaat door tot de diagnose niets meer meldt.
  3. **R-17 en R-05:**
     - legacynamen lopen via `ReferenceAdapter` (naam of alias → PlayerID → huidige naam);
     - de hardgecodeerde koppelingen en de heuristiek die het laatste woord weglaat, verdwijnen uit `_canonical_player`;
     - namen die niet te koppelen zijn, blijven staan als oud-spelers.
  4. **R-06:**
     - Bij het afsluiten van een seizoen worden de prijzen berekend en als PlayerID's vastgelegd in `season_awards.csv` (B5). Dat is een optioneel bestand in de ID-versie: het wordt gevalideerd als het bestaat, en samen met `seasons.csv` geschreven via de helper uit Fase 1.
     - De snapshot gebruikt de vastgelegde prijzen en rekent alleen voor seizoenen zonder vastgelegde prijzen.
     - Zijn er al afgesloten tool-seizoenen, dan worden die eenmalig vastgelegd, nadat de gebruiker de uitkomst heeft gecontroleerd.
  5. **R-12:**
     - de dubbelcontrole voor nieuwe namen en hernoemingen negeert accenten, op dezelfde manier als de slug;
     - een botsing tussen een alias en een slug geeft een waarschuwing in plaats van een exception.
  6. **R-14:**
     - nieuwe namen en hernoemingen met `<` of `>`, of die beginnen met `=`, `+`, `-` of `@`, worden geweigerd;
     - de spelerslijst in het inline script wordt veilig ge-escaped (`<` wordt `<`).
  7. **R-16:** de snapshot geeft elke rij in de tussenstand een vlag `eligible`, volgens dezelfde regel als `compute_tool_awards`. De site geeft alleen die rijen een medaille of de lantaarn (B6).
- **Tests:**
  - hernoemen met legacyprijzen houdt het aantal rijen in de Hall of Fame en de prijzen in het profiel gelijk;
  - een wijziging in de pool na het afsluiten verandert de prijzen niet;
  - een accentvariant van een bestaande naam wordt geweigerd;
  - bij een botsing tussen alias en slug slaagt de snapshot toch;
  - een naam met `</script>` wordt veilig getoond;
  - de vlag `eligible` klopt voor reserves en voor het minimum aantal spellen;
  - een snapshotvergelijking vóór en na stap 3, op een kopie met aliassen: Hall of Fame en profielen blijven gelijk, op bedoelde correcties na.
- **Uitrol:**
  - eerst stap 1 (beheer-app);
  - dan stap 2, door de gebruiker;
  - dan stap 3 tot en met 7. De publieke wijziging (R-16) gaat eerst naar de preview en pas na akkoord live.
  - README: aliassen, vastgelegde prijzen en de regels voor namen.

### Fase 4: Gebruiksgemak van de beheer-app (S–M, 1–2 dagen)
- **Bevindingen:** R-11, R-13, R-25, R-27 en de rest van R-18.
- **Werk:**
  - **R-11:** het locatieveld krijgt een wisknop en is leeg na bewaren.
  - **R-13:** heropenen mag zolang het nieuwe seizoen geen speeldagen heeft (B7).
  - **R-25:**
    - "3 reserves nodig" in plaats van "3 reserve nodig";
    - een begrijpelijk label voor de score van een indeling;
    - een bevestiging na het wijzigen van een locatie;
    - geen dubbele escaping meer;
    - Speeldag in twee kolommen vanaf ongeveer 992 px.
  - **R-27:** `<main>` en een `<h1>` per tabblad.
  - **R-18:**
    - de publicatiecontrole maakt onderscheid tussen "lokale gegevens kloppen niet" en "GitHub is niet bereikbaar";
    - de resterende Engelse teksten worden Nederlands, ook de tooltip van het datumveld.
- **Tests en acceptatie:**
  - pytest voor de regels van heropenen en voor de vertaling van foutmeldingen;
  - een volledige GUI-review met `gui-responsive-review` op de vijf breedtes, in licht en donker;
  - axe zonder overtredingen.
- **Uitrol:** herinstallatie op de NAS; README bijwerken.

### Fase 5: Publieke site (S, ½–1 dag)
- **Bevindingen:** R-26, R-28.
- **Werk:**
  - het themascript in `<head>`, zoals in de beheer-app;
  - `manifest.json` ophalen met `cache: "no-cache"`;
  - een kleinere kop op mobiel;
  - in de tussenstand de kolommen # en Speler sticky maken, of Voor en Tegen verbergen onder ongeveer 480 px.
- **Acceptatie op de preview:**
  - Lighthouse mobiel minstens 99 / 100 / 100;
  - axe zonder overtredingen;
  - geen overloop op 360–1280 px;
  - het donkere thema flitst niet, ook niet met `app.js` geblokkeerd;
  - de gebruiker geeft akkoord; daarna gaat het live.
- Deze fase hangt van niets af en kan op elk moment.

### Fase 6: Deployment en onderhoud (S–M, 1–2 dagen)
- **Bevindingen:** R-21, R-22, R-29, R-30 en R-31.
- **Werk:**
  - **R-21:** een `concurrency`-groep voor `publish-mirror.yml`.
  - **R-22:** een gebruiker zonder rootrechten in de `Dockerfile`, met dezelfde eigenaar als het NAS-volume, en een `HEALTHCHECK` (B9).
  - **R-29:** een validatiecache in `ReferenceAdapter` per bestand (pad, wijzigingstijd, grootte).
  - **R-30:** opruimen, telkens na controle dat niets het nog gebruikt. `rename_player.py` gaat naar `legacy/` of verdwijnt, met een README-aanpassing.
  - **R-31:** de README nalopen op tegenstrijdigheden.
- **Risico:** een gebruiker zonder rootrechten kan het schrijven naar het NAS-volume breken. Bepaal daarom eerst de eigenaar van de datamap op de NAS. Terugvallen kan met de vorige image en de vorige compose-instellingen.
- **Uitrol:** backup, herinstallatie op de NAS door de gebruiker, en een controle dat bewaren nog werkt.

## 5. Overzicht per bevinding

| Bevinding | Ernst | Fase |
|---|---|---|
| R-01, R-02 | kritiek | 1 |
| R-03, R-04, R-07 | hoog | 2 |
| R-05, R-06 | hoog | 3 |
| R-08 | hoog | 1 |
| R-09, R-10 | middel | 2 |
| R-11, R-13 | middel | 4 |
| R-12, R-14, R-16, R-17 | middel | 3 |
| R-15 | middel | 1 |
| R-18 | middel | 1, 2 en 4 (per stroom) |
| R-19, R-20 | middel | 0 |
| R-21, R-22 | laag | 6 |
| R-23 | laag | 2 |
| R-24 | laag | 1 |
| R-25, R-27 | laag | 4 |
| R-26, R-28 | laag | 5 |
| R-29, R-30, R-31 | laag | 6 (de README-delen van R-31 gebeuren per fase) |

## 6. Planning en volgorde

| Fase | Omvang | Richttijd | Uitrol |
|---|---|---|---|
| 0. Vangnetten en diagnose | S | ½–1 dag | merge en herinstallatie op de NAS (geen gedragswijziging) |
| 1. Geen ongeldige gegevens meer | M–L | 3–5 dagen | backup, herinstallatie op de NAS |
| 2. De speelavond loopt door | M | 2–4 dagen | herinstallatie op de NAS |
| 3. Prijzen en namen kloppen | M–L | 3–5 dagen | in twee stappen; publieke delen via de preview |
| 4. Gebruiksgemak van de beheer-app | S–M | 1–2 dagen | herinstallatie op de NAS |
| 5. Publieke site | S | ½–1 dag | eerst de preview, dan live |
| 6. Deployment en onderhoud | S–M | 1–2 dagen | backup, herinstallatie op de NAS |

- **Volgorde:** 0 → 1 → 2 → 3 → 4 → 6. Fase 5 kan op elk moment. Fase 1 komt vóór Fase 2 en 3, omdat die de schrijfhelper uit Fase 1 hergebruiken.
- **Stopmomenten:** na Fase 1 zijn de kritieke risico's weg; na Fase 2 zijn ook de blokkades op de speelavond weg. De rest kan rustig volgen.
- **Totaal:** ongeveer 11–20 werkdagen. Daar komt nog wachttijd bij voor beslissingen, herinstallaties op de NAS en het toevoegen van aliassen door de gebruiker.

## 7. Risico's

- **Meerdere bestanden vervangen is niet in één keer atomisch.** Een stroomonderbreking tussen twee vervangingen kan een mengvorm geven. Dat risico wordt beperkt door:
  - vooraf te valideren;
  - een vaste volgorde van vervangen;
  - de veilige modus;
  - het herstelcommando.

  Een journaal is alleen nodig als dit in de praktijk toch misgaat.
- **De Hall of Fame verschuift als er aliassen ontbreken.** Daarom komen eerst de alias-UI en de aliassen (Fase 3, stap 1 en 2), en een snapshotvergelijking, voordat de code zonder heuristiek live gaat.
- **Een gekopieerd scoreblad drukt anders af.** `copy_worksheet` neemt niet alle afdrukinstellingen over. Daarom controleert de gebruiker het afdrukvoorbeeld.
- **Een container zonder rootrechten:** zie Fase 6.
- **Vastgepinde versies verouderen.** Upgrades gebeuren bewust: met een groene CI-run en een korte controle van de UI.

## 8. Voortgang

| Fase | Status | Datum | Branch/commit | Opmerking |
|---|---|---|---|---|
| Beslispunten | klaar | 2026-12-03 | `feature/review` | B1–B9 genomen; B4 wijkt af van de aanbeveling |
| 0 | klaar, uitgerold | 2026-12-04 | `feature/review` | CI `tests.yml`; entrypoint-tests vinden Git Bash (ook via `MANILLEN_GIT_BASH_ROOT`) en draaien lokaal mee; pins shiny 1.7.0, htmltools 0.7.0, openpyxl 3.1.5, pytest 9.1.1, image `python:3.12.16-slim`; `diagnose_data.py` alleen-lezen met tests (bestanden byte-gelijk). Lokaal 187 geslaagd, 0 overgeslagen; CI groen op `2762ebd`. De eerste CI-run vond een Linux-fout: `data_path` liet een backslash in een bestandsnaam door; nu op elk platform geweigerd. Alleen directe dependencies zijn gepind, transitieve nog niet. NAS-diagnose (alleen aantallen): versie geldig; geen sporen van R-01, R-02, R-03, R-12, R-14, R-23; R-06 nog latent; 3 legacyprijsnamen horen bij een speler buiten de pool (voor Fase 3). De container draait als root (R-22). |
| 1 | klaar, uitgerold | 2026-12-04 | `feature/review` | `safe_write.replace_csv_files` (eerst valideren op kopie, fsync + os.replace, terugzetten bij fout) voor alle schrijfroutes; `playday_admin`: zelfde datum weigeren of vervangen zonder scores (B2), verwijderen met scores/reservenamen + `verwijderd/`-JSON (B1), datum verplicht (R-24 deels); veilige modus met Nederlandse onderhoudspagina (R-08); `data_problems` vertaalt meldingen (R-18 voor deze stromen); `repair_data.py`. Afwijkingen: herstel maakt zelf een geverifieerde kopie in `herstel-backups/` in de datamap (een backup buiten de datastore kan in de container alleen naar `/tmp`), `--backup` blijft optioneel; bij echt verschillende dubbele bewaringen kiest het herstel niet zelf (`--behoud` verplicht). Getest: 219 tests; UI op tijdelijke kopie (bewaren, vervangen, weigeren met scores, lege datum, verwijderen, herladen, onderhoudspagina) op 360/375/390/768/1280 in licht en donker zonder overflow; reviewschade R-01 en R-02 gemaakt met de oude code en hersteld. Open: Escape in de datepicker (R-24, Fase 4). |
| 2 | klaar, uitgerold | 2026-12-04 | `feature/review` | R-03: publiceren bewaart geen reservenamen meer; Scorebladen toont "Niet bewaard" zolang de velden afwijken (B3). R-04: `fill_scorebladen` kopieert "Tafel 1" (met afdrukbereik, pagina-instelling, kop/voet) voor tafel 5+; limiet van 4 weg; werkt met het bestaande sjabloon. R-07: onbekende reservenaam geeft een Nederlandse melding met de oplossing (B4), bewaart niets, en Genereer scorebladen stopt met dezelfde melding; het veld houdt de naam. R-09: concept bewaart de serverwaarde; bij een gewijzigde serverwaarde een keuze "Opgeslagen scores houden"/"Mijn waarden terugzetten"; concepten vervallen na 2 dagen. R-10: scoreblad en foutmelding horen bij één datum (`scoreblad_file_for_date`). R-23: gewijzigde spellen zonder 101 vragen bij opslaan één keer om bevestiging (B8). R-18: geen "ERROR:" meer; Nederlandse meldingen in Scorebladen. Getest: 226 tests (o.a. `tests/test_speelavond.py`); Playwright op een tijdelijke kopie met twee browsercontexten: 18 spelers → 5 tafels → 5 bladen, gast eerst geweigerd en na registratie in Beheer aanvaard, download per datum, publiceren zonder reservenamen, bevestiging bij 10–5, conflict en verval van concepten; Scorebladen en Scores invoeren (met de nieuwe vakken) op 360/375/390/768/1280 in licht en donker zonder overflow, te kleine tikdoelen of JS-fouten. Na de uitrol door de gebruiker gecontroleerd en in orde, behalve een dag met meer dan 5 tafels; het voorbeeld met 6 tafels in Excel toonde "TAFEL 1" en de kleur van tafel 1 in de titel van tafel 5 en 6; opgelost in `f42c9dd` (eigen nummer, ongebruikte themakleur) en door de gebruiker in Excel goedgekeurd, nog niet uitgerold. Zonder JavaScript slaat de server spellen zonder 101 nog zonder vraag op. |
| 3 | klaar, uitgerold | 2026-12-04 | `main` `9b9a423` | Stap 3 (R-05, R-17): legacyprijsnamen lopen via `season_helpers.legacy_player_name` (naam of alias → PlayerID → huidige naam; zonder ID-versie alleen de exacte naam van een bekende speler); de hardgecodeerde koppelingen en de laatste-woordheuristiek zijn weg (`_canonical_player` verwijderd); onbekende namen blijven oud-spelers. Diagnosesectie 10 is mee verwijderd: op de NAS toonde ze 0 na de uitrol van `04ba0b9`. De testfixture voor de Hall-of-Fame-controle krijgt haar koppelingen nu als aliassen (`tests/fixtures/legacy_award_aliases.csv`). Getest: 277 tests (o.a. hernoemen houdt één Hall-of-Fame-rij en de profielprijzen, een onbekende naam wordt pas na een alias gekoppeld); snapshots van de ID-testkopie en van `preview_data/` byte-identiek vóór en na; op een kopie na hernoeming van een goudwinnaar: zelfde 24 Hall-of-Fame-rijen, alleen de naam anders, profiel met dezelfde 3 prijzen. Geen preview-uitrol nodig: de site-code verandert niet en de preview-snapshot is identiek. Na herbouw van de NAS en publicatie: publieke site door de gebruiker nagekeken, in orde. Stap 1: `registry_admin.add_player_alias`, `remove_player_alias` (alleen bron `beheer`) en `list_player_aliases`; in het spelervenster de lijst "Andere schrijfwijzen" met herkomst, toevoegen en verwijderen (meteen bewaard). Een variant met alleen andere accenten van de eigen naam mag, omdat opzoeken exact is. Stap 5 (R-12): dubbelcontrole met `name_key` (accenten, hoofdletters, spaties én leestekens genegeerd, gelijk aan de profielslug); een alias met de profiellink van een andere speler geeft in de snapshot een waarschuwing in het log in plaats van een exception. Stap 6 (R-14): `<`, `>`, een begin met `=`, `+`, `-`, `@` en namen zonder letter of cijfer geweigerd, ook voor locaties; `script_json` escapet de spelerslijst. Stap 2 aangepast: de NAS-diagnose toonde al 0 onbekende prijsnamen; de 3 namen "buiten de pool" zijn op de testkopie echte oud-spelers, geen hardgecodeerde koppelingen. Daarom meet nieuwe diagnosesectie 10 rechtstreeks welke oude prijsnamen na stap 3 anders gekoppeld worden; op de testkopie 0 van 41. Getest: 261 tests (o.a. `tests/test_names_and_aliases.py`); UI op een tijdelijke kopie (toevoegen, weigeren, verwijderen, onveilige en accentnamen, Speeldag werkt, een in de gegevens gezette naam met `</script>` wordt letterlijk getoond zonder scriptuitvoering); spelervenster op 360/375/390/768/1280 in licht en donker zonder overflow, te kleine tikdoelen of JS-fouten. Stap 4 (R-06, B5): `append_season_and_close_current` legt in een ID-versie de prijzen van het afgesloten seizoen vast in het optionele `season_awards.csv` (samen met `seasons.csv` via de schrijfhelper); `versioned_data.OPTIONAL_SCHEMAS` valideert het bestand als het bestaat (de manifesthashes blijven bij de negen vaste bestanden); de snapshot gebruikt vastgelegde prijzen en rekent alleen nog seizoenen zonder; het bevestigingsvenster toont welke prijzen worden vastgelegd (en de dubbele escaping van namen in die tabel is weg); `rename_player.py` kopieert optionele bestanden mee; diagnosesectie 8 telt alleen afgesloten seizoenen zonder vastgelegde prijzen. Eenmalig vastleggen van oudere afgesloten tool-seizoenen is niet nodig: de NAS-diagnose toonde er 0. Getest: 269 tests (o.a. `tests/test_season_awards.py`: na het afsluiten de winnaar uit de pool halen houdt goud bij die speler); UI op een tijdelijke kopie: afsluiten schrijft 4 geldige rijen en de snapshot toont dezelfde winnaars als het venster; venster op de vijf breedtes in licht en donker. Stap 7 (R-16, B6) is eerst apart gebouwd op `feature/review-r16` en na akkoord van de gebruiker op de preview in `feature/review` gemerged: de snapshot geeft elke tussenstandrij `eligible` (`season_helpers.is_award_eligible`, ook gebruikt door `compute_tool_awards`), de site geeft alleen die rijen een medaille of de lantaarn en zegt dat onder de tabel; een snapshot zonder vlag valt terug op het oude gedrag. Getest: 275 tests; lokaal gebouwd uit `preview_data/` en op de preview uitgerold (Pages-run 47415306833): op speeldag 2026-09-19 gingen de medailles naar plaats 2, 4 en 5 in plaats van naar de twee reserves. Op verzoek van de gebruiker staan medailles en lantaarn daarna alleen nog in de seizoensstand ("Alle speeldagen"), niet per speeldag (commit `02ab097`, preview-run 47417052542, nagekeken op de preview); tussenstand op de vijf breedtes in licht en donker zonder overflow, geen JS-fouten. |
| 4 | op `main`, niet uitgerold | 2026-12-05 | `main` `4c99467` | R-13 (B7): `season_helpers.reopen_season` heropent het laatst afgesloten seizoen zolang het nieuwe seizoen geen speeldagen heeft (`season_playday_count`); het lege seizoen verdwijnt, in een ID-versie samen met de vastgelegde prijzen van het heropende seizoen (één `replace_csv_files`); weigeringen zijn `SeasonError` met Nederlandse uitleg. R-18: de publicatiecontrole meldt `local_error` ("de lokale gegevens kloppen niet" + uitleg) apart van een onbereikbare site (`admin_helpers.publication_text`); publiceren meldt een niet-GitHubfout als lokale gegevensfout; GitHub-configuratiemeldingen zeggen dat het in de stack in Portainer hoort; `data_paths` meldt "De actieve gegevensversie is ongeldig"; het datumveld heeft een Nederlandse kalender (maandag eerst) en tooltip. R-11: wisknop op beide locatievelden (selectize `clear_button`, 44 px, rol en label via `www/admin_shell.js`, focus terug in het veld, "Nieuwe locatie: …"); na bewaren is het locatieveld leeg. R-25: "3 reserves nodig", indelingslabel via `admin_helpers.configuration_label`, bevestiging na een locatiewijziging, dubbele escaping was al weg, Speeldag in twee kolommen vanaf 992 px. R-27: `<main id="main-content">`, elke tabtitel `h1` en sectiekoppen `h2` (stijl ongewijzigd). Getest: 285 tests; UI op een tijdelijke kopie van de ID-teststore: alle punten hierboven doorlopen, opgeslagen versie geldig; vijf tabbladen op 360/375/390/768/1280 in licht en donker zonder overflow en zonder kleine tikdoelen (op de twee bekende schijnmeldingen na), axe zonder overtredingen, geen JS-fouten. |
| 5 | klaar, goedgekeurd op de preview, op `main` | 2026-12-05 | `main` | R-28: themascript in `<head>` van `site/index.html` (zet `data-theme` en `theme-color` vóór de eerste weergave), `manifest.json` met `cache: "no-cache"`; het commentaar in `app.py` klopt nu. R-26: compacte paginakop tot 600 px (tabel begint op 360/390 px op 446 in plaats van 494 px), in de tussenstand blijven # en Speler sticky (`standings-table`, ook met medaillekleuren). Getest: 285 tests; lokaal gebouwd uit `preview_data/`: tussenstand op 360 px na volledig verschuiven nog # en Speler in beeld en Saldo zichtbaar, licht en donker; met `app.js` geblokkeerd en donker bewaard blijft de pagina donker (op `main` licht); themaknop werkt; alle routes op 360/375/390/768/1280 in licht en donker zonder overflow of kleine tikdoelen, axe zonder overtredingen, geen 404's, geen JS-fouten. Preview-run 47497480689 geslaagd; Lighthouse mobiel op de preview (tussenstand en Hall of Fame): performance 100, toegankelijkheid 100, best practices 100, CLS 0 (SEO 60 door de bewuste `noindex`). |
| 6 | gebouwd, niet uitgerold | 2026-12-05 | `feature/review` | Datamap op de NAS: `999:999 drwxrwxrwx`, container draaide als root. R-22 (B9): `Dockerfile` met gebruiker `APP_UID`/`APP_GID` 999 en `HEALTHCHECK` op `127.0.0.1:8000`; `docker-entrypoint.sh` geeft bestanden met een andere eigenaar (van oudere root-images) eigenaar 999:999 (inhoud ongewijzigd, aantal in het log) en start de app via `setpriv` als 999; lukt dat niet, dan draait de app als root met een waarschuwing (`MANILLEN_RUN_AS_ROOT=1` slaat de overstap over). R-21: `concurrency: publish-mirror` zonder annuleren. R-29: `ReferenceAdapter` valideert een versie alleen opnieuw na een gewijzigd bestand (pad, mtime, grootte). R-30: `_score_date` één keer (in `score_helpers`), `DEFAULT_SCORES_FILE` weg (scorebestand verplicht), overbodige `return` in `data_paths`, reserves overal via `is_reserve_reference`, `AllPlayers.csv` met BOM, ongebruikte imports weg, `rename_player.py` verwijderd (test omgezet naar `registry_admin.rename_player`), `data/pairings_history.csv.bak-pre-seasons` niet meer getrackt (lokaal bewaard, `data/*.bak-*` in `.gitignore`). Bewust niet: de `try/except ImportError`-shims, `build_static_site.py` naast `publish_mirror.py` (beide gedocumenteerd) en `load_pair_counts` (dubbele paren zijn in een ID-versie al ongeldig). R-31: README zonder de verouderde 'productieactivatie geblokkeerd'-waarschuwing, met container, concurrency en cache. Getest: 289 tests, waaronder het entrypoint met nep-`id`/`find`/`chown`/`setpriv` (overstap naar 999, en terugval naar root als `chown` faalt); workflow-YAML gevalideerd. Docker zelf kon lokaal niet draaien: de herbouw op de NAS is de echte test. |
