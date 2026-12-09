# Testplan en acceptatietests (afgeleid van Implementatieplan v3)

**Doel:** een controleerbare lijst van tests waaraan het resultaat moet voldoen. Elke test heeft een ID, een verwacht resultaat, een type en een prioriteit. Een fase is pas klaar als alle **M**-tests van die fase slagen én de regressiesuite (§2) groen is.

**Basisregel voor alle tests:** gebruik uitsluitend tijdelijke testdata (`MANILLEN_DATA_DIR`); de echte `data/` blijft ongewijzigd.

### ID-migratie dry-run op een kopie van de NAS-data (2026-12-02)

- **Bron:** kopie van `/volume1/manillen_data` door de gebruiker, buiten de repo. Alle uitvoer met namen staat privé buiten de repo (niet in Git).
- **Nulmeting en voorstel:** 26 spelers, 5 locaties; 0 schemaproblemen, naamvarianten, normalisatiebotsingen, ongeldige/gelijke scores, ongeldige reservetokens en partnercount-drift. 5 namen buiten de huidige pool: 3 alleen in de seizoenshistoriek, 2 alleen als ingevulde reserve.
- **Review (keuzes gebruiker):** oud-spelers inactief; ingevulde reserves actief zonder poollidmaatschap; geen dubbels (geen aliassen); alle locaties actief. Nieuw voorstel met herberekende hash + approval; `stage_ids.py` valideerde de staging (33 scorerijen, partnertotaal 60).
- **Proefactivatie op een tweede kopie:** `data_versions.py activate` met externe backup; snapshot vóór/na identiek voor `manifest` (actief seizoen, seizoenindex), alle seizoens-, klassement-, scores- en Hall-of-Fame-bestanden; enkel `player-routes.json` verwijst nu naar PlayerID's en er komen 24 `players/plr_*.json` bij (oude naam-slugs blijven werken). De beheer-app op de ID-versie toont dezelfde pool, speeldagen, locaties en scorestatus als op de legacy-data (F4-xx klassement/partnercounts identiek). `rollback` met externe backup: snapshot na rollback exact gelijk aan vóór activatie. De kopie van de gebruiker bleef byte-identiek (sha256 van alle bestanden vóór/na).
- **Productie (2026-12-02):** activatie op een verse kopie buiten OneDrive, `versions/` + `active-version.json` door de gebruiker op de NAS gezet en gepubliceerd. Publish-run `46980169618` en Pages-run `46980225738` geslaagd. Live: `buildId` `f9438c81ca59532d` (vooraf berekend op de kopie), `player-routes.json` verwijst naar `plr_…`, de 20 spelerslinks op de startpagina gebruiken ID-routes, een profiel opent via ID-route én via de oude naam-slug zonder fouten (390 px, Playwright).
- **Profiel-URL's op naam, Fase 6, 7D (2026-12-02):** na NAS-redeploy en publicatie live `buildId` `55c8fc66c2799a7a`; `player-routes.json` zonder `plr_`, spelerslinks op naam, ID-links springen naar de naam-URL, profieldatum → Speeldagen met dagfilter, bovenaan (390 en 1280 px, geen fouten). Entrypoint: shell-test legacy (alleen ontbrekende bestanden) en ID-versie (geen naam-CSV's, `versions/` en manifest ongewijzigd). 7D: 12 pytest-tests (`tests/test_registry_admin.py`) en lokaal doorgeklikt op 360/375/390/768/1280 px licht/donker.
- **Speeldaglocatie (2026-12-03):** 2 pytest-tests (ID-versie en legacy; alleen die dag gewijzigd, onbekende locatie/datum wijzigt niets, leegmaken kan); lokaal op een kopie de drie locaties via de UI gezet, snapshot toont ze; 360/375/390/768/1280 px licht/donker zonder overflow, knoppen ≥ 44 px.
- **Live (2026-12-03):** locaties op de NAS via de knop ingevuld en gepubliceerd; live `seasons/2026-2027.json` en de Speeldagen-pagina tonen ze (390 en 1280 px). Daarmee is ook *Locatie wijzigen* uit 7D in de praktijk gecontroleerd.
- **Praktijkcontrole op de NAS (2026-12-09):** speler en locatie toevoegen gedaan door de gebruiker. Een speeldag met de nieuwe locatie volgt bij de eerstvolgende echte speeldag. Fase 8 is afgerond.

### Fase 6 opruimen + 7C benaming (2026-12-02)

- **Gedaan:** `mirror_app/` verwijderd; `mirror_app/data` → `preview_data/` (zelfde inhoud, git-rename); tests importeren uit `manillen_core`; Dockerfile kopieert geen `mirror_app` meer; getrackte `__pycache__`-bestanden uit de index; README, `legacy/README.md`, AI-instructies (`.claude` → `.github` gesynchroniseerd) en meldingen van `publish_mirror.py`/`build_static_site.py`/`github_publish.py` spreken van beheer-app en publieke site (F7-12).
- **Controle:** pytest 140 passed, 1 skipped (incl. AI-sync-test en de Dockerfile-importtest zonder uitzondering voor `mirror_app`); `publish_mirror.py --data-dir preview_data` gaf dezelfde buildId `ac097b82197c03fe` als de vorige build uit `mirror_app/data`.
- **Open:** NAS-redeploy na merge (Dockerfile gewijzigd); entrypoint-seeds voor ID-bestanden na de ID-migratie.

### Fase 7B beheer-app (2026-12-02)

- **Gebouwd:** tabbladen Vandaag, Speeldag, Scorebladen, Scores invoeren en Beheer (F7-01). Knoppen in herrenderde blokken zijn gewone knoppen met `Shiny.setInputValue` (navigatie `goto`, `delete_playday`, `admin_action`): een opnieuw gerenderde actieknop zou zijn klikteller verliezen, waardoor de oude verwijderknoppen na een verversing konden haperen. Publicatiestatus via `snapshot_build_id` ↔ live `data/manifest.json` in een Shiny `ExtendedTask`.
- **Automatisch:** pytest 139 passed, 1 skipped; nieuwe `tests/test_admin_helpers.py` (URL-afleiding en onveilige waarden, focusdag vandaag/volgende/laatste, Nederlandse datum, manifest lezen); `snapshot_build_id` gelijk aan de `buildId` van `generate_snapshot`; markup-test controleert de vijf tabbladen, het ontbreken van Tussenstand/Hall of Fame/Paringen en het startscherm (F7-05).
- **Browser (lokale beheer-app op kopieën van de publieke snapshot in de scratchpad, met `GITHUB_REPOSITORY` maar zonder token; echte `data/` niet gebruikt):** alle vijf tabbladen op 360/375/390/768/1280 px zonder overflow en zonder fouten; tikdoelen ≥ 44 px (ook de ×-knoppen bij gekozen spelers, die waren 18×28); op 1280 px staan de stappen en lijsten in twee kolommen (F7-13). Vandaag toonde de laatste speeldag met *4 van 4 tafels* en "publieke site toont nog niet de laatste gegevens" (testdata ≠ live data, klopt) (F7-15). Knoppen Vandaag → Scores en Beheer → Scores openen het juiste tabblad met de juiste datum. Nieuwe speeldag bewaard: knoppen naar Scorebladen/Scores, datumkeuzes meteen bijgewerkt, Vandaag schakelt naar "Vandaag"; daarna verwijderd via Beheer met bevestiging: lijst en keuzes bijgewerkt, paartellingen identiek aan vóór (alleen rijen met telling 0 blijven staan, bestaand gedrag) (F7-02). Publiceren zonder token: nette melding "niet geconfigureerd" (F7-03, pad zelf ongewijzigd). Nieuw seizoen starten en heropen-weigering werken; lijsten en keuzes bijgewerkt, ook na herladen (F7-04). Alleen rondkijken en herladen op een verse kopie veranderde geen enkel bestaand bestand; de eerste start voegde enkel de bestaande eenmalige `pairings_history.csv.bak-pre-seasons` toe (F7-14).
- **Stijl gelijkgetrokken met de publieke site (op vraag van de gebruiker):** zelfde tokens, kop, logo, themaknop en hamburgermenu (≤ 900 px); Google Fonts verwijderd. Controle op 360/375/390/768/1280 px in licht én donker op alle vijf tabbladen: geen overflow, geen tikdoelen < 44 px, geen invoer < 16 px, geen fouten; menu sluit met Escape; axe (WCAG 2 A/AA) 0 bevindingen op alle tabbladen in licht en donker op 390 en 1280 px.
- **Open:** NAS-redeploy en test op gsm via VPN door de gebruiker.

### Feedback na cutover: gegevensversie in voettekst, geen 'alleen-lezen'-teksten (2026-12-02)

- **Gebruiker (gsm):** snapshotcode naast de paginatitel te prominent; "alleen-lezen overzicht" heeft geen meerwaarde (publieke site is de frontend, geen mirror).
- **Aanpassing:** label verhuisd naar de voettekst als "Manillen · gegevensversie <buildId>"; de mobiele tweeregelreservering in de kop vervalt. "Alleen-lezen" verwijderd uit introductie, voettekst en meta-description; merk is nu "MANILLEN" (zonder "/ OVERZICHT").
- **Controle:** 6 routes op 360/375/390/768/1280 px in licht en donker: geen overflow, geen fouten, voettekst één regel; CLS 0 op tussenstand/speeldagen/scores (412 en 1350 px); pytest 128 passed, 1 skipped.

### Productiecutover F1-46 en eerste NAS-publicatie F6-01 (2026-12-02)

- **Voorbereiding:** branch fast-forward in `main` op vraag van de gebruiker. Daarbij twee deploymentfouten opgelost vóór de NAS-redeploy: de Dockerfile kopieerde `versioned_data.py` niet (de app zou bij opstarten falen; nieuwe test volgt de imports) en `docker-compose.yml` miste `pull_policy: build` (Portainer kon het oude image hergebruiken).
- **NAS:** gebruiker maakte een backup, deed **Redeploy** in Portainer en bevestigde de nieuwe score-invoer; 7A op gsm via VPN goedgekeurd (F7-06..F7-09 handmatig).
- **Publicatie:** **Opslaan en publiceren** op gsm via VPN: snapshot-upload commit `01d9a5c`, Publish-run `46872805548` (docs-commit `71fb4af`) en Pages-run `46872852790` geslaagd (F6-01).
- **Live controle `https://nubrodr.github.io/manillen/`:** snapshot `131dd2bc8edd97ab`; Tussenstand, Speeldagen (plaatsen, `*` voor reserves) en profiel laden; 6 routes op 360/375/390/768/1280 px in licht en donker: geen overflow, geen JavaScript- of consolefouten; axe op 390 en 1280 px: 0 bevindingen; geen service worker geregistreerd; `docs/` bevat alleen html/css/js/svg en 41 JSON-bestanden (F6-03 op productie, F1-15). Lighthouse (AdGuard geblokkeerd): mobiel en desktop performance 100, accessibility 100, best practices 100, LCP 1,5 s / 0,6 s, CLS ≤ 0,005, 25 KB.
- **Open:** F1-46-deel "toestel dat de oude site eerder bezocht" is niet door mij te reproduceren; de gebruiker controleert dit op een eigen toestel (eenmaal openen, zo nodig herladen).

### Fase 7A scores invoeren op gsm (2026-12-02)

- **Gebouwd:** score-invoer met kaart per tafel, teamnamen als label bij een groot cijferveld (`inputmode="numeric"`, 20 px, 96×48 px), Enter naar het volgende veld, status *Opgeslagen x/3* per tafel, tafelknoppen (44 px) met voortgang *x van y tafels volledig opgeslagen*, controles per spel tijdens het typen (`www/score_entry.js`), concepten per speeldag in `localStorage`, markering en teller van niet-opgeslagen tafels, en een vaste actiebalk met **Opslaan** en **Opslaan en publiceren**. De aparte serverlijst met waarschuwingen onderaan is vervangen door de meldingen per spel; de opslagregels op de server zijn ongewijzigd.
- **Ontwerpkeuze:** alle tafels onder elkaar met springknoppen in plaats van één tafel tegelijk, en één opslagactie voor alle volledige spellen in plaats van per tafel. Omdat concepten per speeldag in de browser blijven, gaat bij wisselen van tafel of datum niets verloren; een aparte waarschuwing (F7-10) is daardoor niet nodig. Op desktop staan de tafels in twee kolommen.
- **Bestaande fout gevonden en opgelost:** publiceren las de reservevelden van **Scorebladen**, die pas bestaan nadat dat tabblad is geopend; zonder die velden faalde publiceren met "onverwachte fout" (ook bij de oude knop). Nu worden reservenamen alleen bewaard wanneer de velden bestaan, zodat bewaarde namen nooit door een lege lijst worden gewist.
- **Browser (lokale NAS-app op een kopie van de publieke snapshot in de scratchpad, met een extra lege testspeeldag; echte `data/` niet gebruikt):** F7-06 op 360/375/390/768/1280 px zonder overflow, actiebalk steeds in beeld, invoer 20 px, tikdoelen ≥ 44 px; F7-07 meldingen voor gelijke score en geen 101; F7-08 voortgang 0 → 1 van 4 tafels; F7-09 na herladen staan concepten terug met melding, na opslaan blijven alleen onvolledige spellen als concept; opslaan schreef alleen de volledige spellen naar de CSV; F7-11 zonder GitHub-configuratie: scores opgeslagen en melding "niet geconfigureerd". Geen JavaScriptfouten.
- **Tests:** markup-asserts in `tests/test_reference_adapter.py` en `tests/test_score_entry_assets.py`; volledige suite `127 passed, 1 skipped`.
- **Open:** controle op een echte gsm via VPN (gebruiker), daarna 7B na cutover en Fase 6.

### Lighthouse-meting en layout shift (2026-12-02)

- **Beslissing gebruiker:** budget F0-11 akkoord; MOB-15 (rotatie) en MOB-16 (zoom 200%) zijn nice-to-have en worden overgeslagen.

- **Meetopzet:** Lighthouse 12 via Node.js (door gebruiker geïnstalleerd), headless Chromium van Playwright, mobiel (gesimuleerd Slow 4G, koud) en desktop-preset. Op deze pc injecteert AdGuard ~2,4 MB scripts in elke pagina (`local.adguard.org`); die verzoeken zijn met `--blocked-url-patterns` geblokkeerd, anders meet je AdGuard (FCP ~15 s) in plaats van de site.
- **Gevonden:** layout shift tijdens eerste laadbeurt (CLS 0,3–0,9): filters verschenen pas met de data, de voettekst stond onder de korte laadmelding in beeld en werd weggeduwd, en op mobiel verschoof de kop door het themalabel ("Donkere modus" → "Donker") en het later gevulde snapshotlabel.
- **Aanpassing:** inline script in `site/index.html` maakt vóór de eerste weergave lege filterplaatshouders per route (aantallen gelijk aan `filterFieldCount` in `app.js`, gecontroleerd door de snapshottest); laadstatus is schermhoog; themalabel start als "Donker"; leeg snapshotlabel reserveert op mobiel twee regels.
- **Resultaat preview (Pages-run `46862263370`), 7 routes:** performance 99–100 mobiel en 100 desktop; accessibility 100; best practices 100; FCP/LCP 1,5–1,7 s mobiel en 0,4–0,6 s desktop; TBT 0 ms; CLS ≤ 0,01; transfer 23–30 KB. SEO 60 komt uitsluitend door de bewuste `noindex`.
- **F0-08 baseline (huidige productie, Shinylive, alleen gelezen):** ~13,6 MB transfer; Lighthouse kon de laadbeurt niet binnen 90 s afronden (geen performancescore); accessibility 85; CLS 0,27 mobiel / 0,79 desktop.
- **Status:** F0-08, F1-30 en F1-33 geslaagd (transfer ~500× kleiner, inhoud binnen 2 s). F1-31 (warme cache) niet apart gemeten: Lighthouse start telkens met een leeg profiel. **F0-11 prestatiebudget bevestigd door de gebruiker (2026-12-02):** transfer ≤ 100 KB per eerste bezoek, LCP mobiel ≤ 2,5 s, CLS ≤ 0,1, performance ≥ 90, accessibility ≥ 95.
- Lokaal na de aanpassing: axe 0 bevindingen, MOB-02..MOB-12-audit schoon, CLS ≤ 0,005 gemeten via PerformanceObserver op 412 en 1350 px; suite `125 passed, 1 skipped`.

### Oude seizoenen in filters en axe-controle MOB-09 (2026-12-02)

- **Besluit gebruiker:** seizoenen zonder individuele data (S1–S10) blijven zichtbaar in de seizoenfilters van Tussenstand, Speeldagen en Scores, maar grijs met "(geen scores)" en niet kiesbaar. Een URL met zo'n seizoen valt terug op het actieve seizoen.
- **MOB-09 (axe-core via `axe-playwright-python`, met akkoord geïnstalleerd in `.venv`):** 8 routes (incl. profiel en onbekende speler) op 360/390/768/1280 px in licht en donker thema. Eerste run: `aria-label` op `#view-controls` zonder rol (→ `role="group"`), logo-`aria-label` bevatte de zichtbare tekst niet (→ geen `aria-label`, verborgen tekst ", startpagina"), en scrolltabellen op een profiel hadden hetzelfde regiolabel (→ label naar de sectiekop). Na fixes: **0 bevindingen** (geen serious/critical/moderate). De eigen MOB-02..MOB-12-audit blijft schoon.
- Volledige suite: `125 passed, 1 skipped`.

### Filters op profielpagina en echte toestellen (2026-12-02)

- **Gebruikersfeedback:** op een profiel stonden nog de seizoen- en speeldagfilters van de vorige pagina; ze deden niets (speeldag kiezen ging terug naar Tussenstand) en boden ook oude seizoenen zonder individuele data aan.
- **Oorzaak en aanpassing:** de profielroute maakte `#view-controls` niet leeg. Nu wel: een profiel toont zelf alle seizoenen met data onder elkaar, dus filters zijn daar overbodig en het blijft toekomstbestendig bij nieuwe seizoenen. Statische test in `tests/test_static_snapshot.py`.
- **Browser (lokaal):** vanuit Tussenstand, Scores, Parenhistoriek en Speeldagen naar een profiel en terug op 360/375/390/768/1280 px: 0 filters op het profiel, filters terug na Terug, geen overflow of JavaScriptfouten.
- **H-01..H-07 (echte telefoon):** door de gebruiker goedgekeurd.
- **Preview:** Pages-run `46858984171` geslaagd; live op 390 en 1280 px: profiel geopend vanuit Tussenstand toont geen filters meer.

### Toegankelijkheids- en mobiele audit MOB-02..MOB-12 (2026-12-02)

- **Methode:** Playwright-audit (request-interceptie, publieke snapshot) over Seizoenen, Hall of Fame, Tussenstand, Speeldagen, Scores, Parenhistoriek en een profiel, op 360/375/390/768/1280 px in licht en donker thema: tikzones, invoergrootte, WCAG-contrast per tekstknoop, `th scope`, koppenhiërarchie, labels, overflow, menu, tabvolgorde, zichtbare focus en `prefers-reduced-motion`.
- **Gevonden en opgelost:** lichte `--muted` haalde 4,30:1 → `#56656c` (≥ 4,58:1); accentkleur op actieve tab 4,43:1 → `--accent`/`--focus` `#0f6e67` (≥ 4,61:1); link "Bekijk N speeldagen" was 18 px hoog → tikzone 44 px; profielkoppen sprongen h2 → h4 → nu h3/h4. Donker thema ongewijzigd (geen bevindingen).
- **Resultaat na fixes:** 0 overflow, 0 JavaScriptfouten, 0 tikzones < 44 px (MOB-02), 0 invoervelden < 16 px (MOB-03), 0 contrastfouten licht en donker (MOB-08, MOB-11), geen koppensprongen, alle `thead th` met `scope`, alle selects/inputs gelabeld (MOB-10). Menu op 375×667 en 667×375: opent, past, sluit met Escape (focus terug op menuknop) en buitenklik (MOB-06). Tabvolgorde logisch met zichtbare focus overal (MOB-07). Reduced motion: 0 bewegende elementen (MOB-12). MOB-04/05: tabellen in `.table-scroll`, `viewport-fit=cover` en safe-area-regels aanwezig.
- **Niet van toepassing:** geen `aria-current` op een profielroute, omdat profielen geen navigatietab hebben.
- **Open (inmiddels afgehandeld, zie hierboven):** MOB-09 (axe-core) en Lighthouse vereisten extra tooling. MOB-15/16 (rotatie, zoom 200%) en H-01..H-07 op echte toestellen staan nog open.
- Volledige suite: `125 passed, 1 skipped`.
- **Preview:** Pages-run `46858253728` geslaagd; live op 360 en 1280 px: nieuwe kleuren actief, speeldagenlink 44 px hoog, profielkoppen h2 → h3 → h4, geen overflow of JavaScriptfouten.

### Profielkop met spelersnaam (2026-12-02)

- **Gebruikersfeedback:** op een profiel was niet duidelijk welke speler het betrof; de naam stond klein onder de titel "Speler".
- **Aanpassing:** de spelersnaam is nu de paginatitel (kicker SPELERSPROFIEL), groter en vetter dan gewone titels (33,6 px op 360 px, 46,4 px op 1280 px); de kleine herhaling verdween. Het browsertabblad toont `<naam> | Manillen`; andere routes zetten `Manillen | <route>`. Onbekende speler houdt de titel "Speler".
- **Browser:** 360/375/390/768/1280 px, ook met een synthetische naam van 26 tekens (alleen in de browser onderschept): nette regelafbreking, geen overflow of JavaScriptfouten.
- **Preview:** commit `6877bc7`, Pages-run `46857220703` geslaagd; live op 360 en 1280 px gecontroleerd.

### GUI-review profiellinks (2026-12-02)

- **Gebruikersfeedback op preview:** de profielknopjes in Hall of Fame, Scores en Parenhistoriek waren te druk en niet consistent uitgelijnd (knopjes direct achter namen van wisselende lengte; tot vier per rij in Scores; aparte Profiel-kolom in Hall of Fame/Tussenstand).
- **Besluit gebruiker:** overal de naam zelf als link, ook in Speeldagen; geen icoontjes of Profiel-kolommen meer. De link mag niet opvallen: gewone tekstkleur zonder onderstreping, accentkleur bij hover/focus en tooltip "Ga naar profiel". Dit vervangt de icoonaanpak van 2026-12-01.
- **Browser (lokaal, publieke snapshot):** zes routes plus profiel op 360/375/390/768/1280 px: 0 icoontjes, 0 onderstreepte links, geen dode links, tikzone ≥ 44×44 px via onzichtbaar `::after`, Speeldagen-rijen 40 px, geen overflow of consolefouten; hover-kleur en tooltip gecontroleerd.
- **Preview:** commit `915e811`, Pages-run `46856418199` geslaagd. Live op 360 en 1280 px: geen icoontjes of Profiel-kolommen op Hall of Fame, Scores, Parenhistoriek, Speeldagen en Tussenstand; geen overflow; klik op een naam opent het profiel zonder fouten.

### Voortgang Fase 5 profiellinks overal (2026-12-02)

- **F5-01:** Scores-teams, Parenhistoriek en de awardnamen in Seizoenen hebben nu dezelfde inline profielknop als Speeldagen; Tussenstand, Hall of Fame en profielpartners hadden al een profielkolom. Reserveplaatsen en `*`-reserves krijgen geen knop (F5-03).
- **Browser (lokaal, publieke snapshot):** alle zes routes op 360/375/390/768/1280 px: 371 profielknoppen op 390 px, alle linkdoelen bestaan als profielbestand (geen dode links), tikzone ≥ 44×44 px, geen overflow of consolefouten.
- **Preview:** commit `636d401`, Pages-run `46854068666` geslaagd; live op 360 en 1280 px: knoppen aanwezig in Scores (126), Parenhistoriek (118) en Seizoenen (41), geen overflow, profiel opent vanuit Parenhistoriek zonder fouten.
- F5-02 (aparte **Open profiel**-knop bij filters) is niet van toepassing: de filters zijn vrije zoekvelden; namen in de resultaten hebben zelf een profielknop.

### Voortgang Fase 2 tafelrangschikking (2026-12-02)

- **Geautomatiseerd geslaagd (`tests/test_table_ranking.py`):** F2-02 t/m F2-09, F2-11 t/m F2-13 en F2-10 op functieniveau. De snapshot-schematest dekt F2-06.
- **F2-10 gedeeltelijk:** de gedeelde historielader slaat tafelrijen met ≠ 4 spelers over, waardoor zo'n tafel niet in de snapshot komt; de UI-markering bestaat maar wordt met huidige data niet bereikt.
- **Preview:** commit `54994d6` in `NubroDR/manillen-preview`, Pages-run `46853253900` geslaagd (eerste deploy met de gesplitste build-/deployworkflow). Live: Speeldagen-rijen 40 px met plaatsnummers op 360/768/1280 px, geen overflow of consolefouten. F5-07 geslaagd: profiel direct openen, refresh, delen in een nieuwe browsercontext, klik vanuit Tussenstand en terug/vooruit. F5-04: onbekende slug toont "Speler niet gevonden." zonder JavaScriptfout.
- **Browser (Playwright, request-interceptie):** F2-24 geslaagd in UTC, America/New_York, Asia/Tokyo en Europe/Amsterdam; F2-40/F2-42 en MOB-01 voor Speeldagen op 360/375/390/768/1280 px met publieke data en randgevallenfixture.

### Voortgang Fase 5 profielstatistieken (2026-12-02)

- **Geautomatiseerd geslaagd:** F5-10 (incl. totaal speeldagen), F5-11 (UI toont "niet beschikbaar"; JSON houdt `winRate` 0.0 zonder nulls), F5-12, F5-13 (plaats alleen met eigen uitslagen), F5-20, F5-22, F5-23, F5-24 en F5-25 (statische controle). Handberekende fixtures in `tests/test_profile_helpers.py`; snapshottest controleert plaats, rankingverloop, recente vorm, partners en de lege status.
- **Browser (lokaal, Playwright met request-interceptie):** F5-05, F5-21, F5-26 en MOB-01 voor alle 24 profielen uit de publieke snapshot op 360/375/390/768/1280 px; geen consolefouten. MOB-13 gedeeltelijk: waarden staan als labels in de grafiek en er is een tabelalternatief; aparte tik-/focusinteractie is niet gebouwd.
- Volledige suite: `114 passed, 1 skipped`.

### Voortgang repohernoeming (2026-12-01)

- De hoofdrepo is hernoemd naar `NubroDR/manillen`; de canonieke Pages-URL is nu `https://nubrodr.github.io/manillen/`. Een HTTP HEAD-controle gaf 200 op deze URL en 404 op de oude URL `https://nubrodr.github.io/Manillen/`. Dit controleert alleen bereikbaarheid, niet de app of service-workerstatus.
- Historische browser- en service-workerresultaten hieronder blijven de destijds gebruikte hoofdletter-URL beschrijven. De actieve acceptatiecriteria F1-43 en F1-47 zijn aangepast naar de nieuwe canonieke URL. Geen productiepublicatie, `docs/`-wijziging, migratie of cutover uitgevoerd.

### Voortgang Fase 4 adaptergrondwerk: eerste stap (2026-11-04)

- `manillen_core/reference_adapter.py` kan op tijdelijke fixtures namen en aliassen naar PlayerID/LocationID vertalen, IDs terug naar zichtbare namen omzetten, de actieve pool scheiden van niet-poolspelers en reserve-labels naar `RESERVE:n` converteren. Zonder ID-versie blijft de naamgebaseerde legacyweergave behouden.
- Pool/pairings, score- en reservehelpers zijn in deze eerste stap deels aangesloten op ID-opslag. De latere aanvullingen voor hoofdapp, Excel en snapshot staan hieronder.
- **Validatie:** `.venv\Scripts\python.exe -m pytest -q tests\test_reference_adapter.py tests\test_reserve_assignments.py tests\test_score_functions.py` — `18 passed`; volledige `.venv\Scripts\python.exe -m pytest -q` — `94 passed`. `compileall` voor gewijzigde Pythonmodules en `git diff --check` slaagden.
- Geen F4-acceptatietest werd op dit tussenmoment als volledig geslaagd beschouwd; alleen tijdelijke fixtures werden gebruikt.
- **Vervolg:** de app-, historie-, locatie-, Excel- en snapshot-/archiefintegratie is op tijdelijke ID-datasets aangesloten; zie de bijgewerkte Fase 4-voortgang hieronder. Voltooi nu de resterende F4-pariteits- en deploymentacceptatie voordat productieactivatie kan worden overwogen.

### Voortgang Fase 4 app-/Excelintegratie (2026-11-04)

- `app.py` resolveert de actieve versiegebonden CSV's en start nu ook met een gevalideerde ID-versie; legacyseizoensbronnen en scorebladbestanden blijven in de datastore-root. De naamgebaseerde UI toont spelers, locaties en speeldagen via de adapter.
- Gedeelde historie-/locatie-/seizoensspeeldaghelpers, pairing-update/verwijdering en Excelgeneratie zijn op ID-fixtures getest. De tests controleren zichtbare namen in de historie en scorebladen, reservekoppeling, locatie, seizoenaanwezigheid en behoud van pair-counts en ID-opslag na update/verwijdering.
- Gerichte validatie: `.venv\Scripts\python.exe -m pytest -q tests\test_reference_adapter.py tests\test_season_helpers.py tests\test_reserve_assignments.py tests\test_score_functions.py` — `39 passed`.
- Alleen tijdelijke fixtures gebruikt; geen echte datastore aangeraakt, geen migratie toegepast en geen GitHub-publicatie gestart. De generator en lokale JSON-archiefopbouw exporteren geen IDs. Snapshot-/archieftests: `19 passed`; volledige regressiesuite na de generatorwijziging: `.venv\Scripts\python.exe -m pytest -q` — `99 passed`; `compileall` en `git diff --check` slaagden. F4-acceptatietests zijn nog niet volledig uitgevoerd.
- **Vervolg:** voltooi de resterende F4-acceptatie. NAS-deployment gebeurt na acceptatie handmatig door de beheerder: GitHub-code ophalen via Portainer en **Pull and redeploy**; er is geen lokale Docker-build nodig. Productieactivatie blijft geblokkeerd tot de aparte goedkeuring.

### Voortgang Fase 4 deployment-/rollbackvalidatie (2026-11-04)

- `.venv\Scripts\python.exe -m pytest -q tests\test_deployment_startup.py` — `1 passed`. Git Bash voerde de entrypoint op een tijdelijke datamap uit: bestaande `AllPlayers.csv` en `active-version.json` bleven onveranderd, een ontbrekende seed werd gekopieerd en de ingestelde `MANILLEN_DATA_DIR` werd gebruikt.
- Gemockte publisher-/workflowtest op een actieve ID-fixture bevestigt volgorde GET → PUT → POST, uitsluitend JSON-bestanden in het archief, geen `plr_`-/`loc_`-referenties en geen wijzigingen aan de brondata. Bestaande rollbacktests bevestigen terugschakelen naar legacy en vereisen expliciete toestemming bij latere datawijzigingen.
- Volledige regressiesuite: `.venv\Scripts\python.exe -m pytest -q` — `101 passed`; `compileall` en `git diff --check` geslaagd. Geen echte data, GitHub-API, NAS of productie geraakt.
- Lokale Docker-engine is niet beschikbaar. De deploymentprocedure is handmatig: GitHub-code ophalen via Portainer en **Pull and redeploy** / stack-redeploy, waarna Portainer op de NAS de image bouwt. Een lokale Docker-build is geen vereiste. De NAS-redeploy moet door de beheerder na acceptatie en met backup worden uitgevoerd; hier zijn geen echte migratie, upload of dispatch gestart.

### Voortgang Fase 4 snapshot-pariteit (2026-11-04)

- `tests\test_static_snapshot.py::test_snapshot_matches_legacy_output_after_id_version_activation` bouwt met uitsluitend `tmp_path` dezelfde fixture eerst als legacydata en daarna na goedgekeurde ID-staging/activatie; manifest en alle JSON-bestanden moeten exact gelijk zijn.
- De test vond een verschil in de volgorde van de twee partners: de actieve ID-opslag sorteerde op IDs, terwijl de publieke uitvoer namen bevat. `generate_static_snapshot.py` sorteert daarom elk paar op zichtbare naam voordat het de partnerregels sorteert.
- Gerichte validatie: `.venv\Scripts\python.exe -m pytest -q tests\test_static_snapshot.py` — `17 passed`. Volledige regressiesuite: `.venv\Scripts\python.exe -m pytest -q` — `102 passed`; `compileall` en `git diff --check` geslaagd. Alleen tijdelijke fixtures gebruikt; geen migratie op echte data of publicatie uitgevoerd.
- Een lokale Docker-imagebuild is niet vereist voor de Portainer-deployment. De handmatige NAS-redeploy (GitHub pull via Portainer) en productieacceptatie zijn niet uitgevoerd en blijven voor de cutover open. Productieactivatie blijft geblokkeerd.

### Voortgang Fase 4 naamwijziging (2026-11-04)

- `rename_player.py` werkt alleen op een actieve ID-dataset waarvan de actuele bestandshashes overeenkomen met het manifest. Het maakt een nieuwe versie met ongewijzigde PlayerID's, bewaart de oude naam als `Source=rename`-alias, valideert de versie, maakt via het bestaande activatiepad een geverifieerde backup en wisselt atomisch.
- Tijdelijke-fixturetest dekt naamresolutie in app en nieuw Excel, historische ID's, ongewijzigde oude Excel en oude én nieuwe profiel-URL's na snapshotregeneratie; de vorige versie blijft byte-identiek. Een conflictnaam wordt vóór backup of mutatie geweigerd.
- Gerichte renamevalidatie: beide rename-regressietests — `2 passed`; adapter-/snapshottests — `30 passed`; volledige regressiesuite: `.venv\Scripts\python.exe -m pytest -q` — `104 passed`. Syntaxiscontrole, CLI-help en `git diff --check` slagen.
- Dit voltooit niet de volledige Fase 4-acceptatie: GUI-/alle-tabbladen HTML-scan en resterende alias-/schrijfpadacceptatie moeten nog worden gevalideerd. Een lokale Docker-imagebuild is geen vereiste; Portainer haalt de gekozen GitHub-code op en bouwt bij **Pull and redeploy** op de NAS. Die handmatige NAS-redeploy en productieacceptatie zijn niet door deze tests uitgevoerd. Geen echte datastore, GitHub-publicatie, NAS of productie gebruikt.

### Voortgang Fase 4 UI- en reserveacceptatie (2026-11-04)

- Een actieve ID-fixture laat de app-UI en inhoud van de renderhelpers voor Speeldagen, Seizoenen, Hall of Fame, Paringen, Scores en Tussenstand renderen. Navigatie bevat alle acht tabs; zichtbare spelers/locaties blijven namen en de HTML bevat geen `plr_`-/`loc_`-ID's. Dit is server-side rendering van de UI en geen interactieve browseracceptatie.
- Niet-gemapte reservenaam wordt afgewezen voordat de bestaande assignment wordt overschreven; de fixture blijft byte-identiek. Excelacceptatie controleert nu naast namen ook afwijkende reservevulling en tekstkleur. Deze checks gebruiken uitsluitend `tmp_path`.
- Gerichte Fase 4-/versiebeheer-/snapshotselectie: `53 passed`; volledige pytest-suite: `106 passed`; syntaxiscontrole en `git diff --check` slagen.
- **Besluit F4-13 vastgelegd:** `ReferenceAdapter` is de enige speler-/locatie-identiteitsgrens voor naam/ID-resolutie. Domeinhelpers blijven eigenaar van hun CSV-I/O en moeten alle referenties via de adapter vertalen; geen brede centrale CSV-I/O-refactor vereist. De fixturetests voor opslagroundtrips, aliasresolutie, UI en snapshot controleren deze grens.
- Interactieve browsertest op de NAS, Portainer Pull and redeploy en productieacceptatie zijn niet uitgevoerd. Dit is geen lokale Docker-buildverplichting; de beheerder voert de NAS-redeploy handmatig uit na acceptatie.

### Voortgang Fase 5 stabiele profielroutes (2026-11-04)

- De snapshotgenerator publiceert voor geregistreerde spelers `players/<PlayerID>.json` en `player-routes.json`; naam-slugbestanden blijven bestaan voor oude links en aliassen. Niet-gemapte historische namen blijven bereikbaar via hun naam-slug.
- De pariteitstest vergelijkt alle bestaande publieke seizoens-, score-, partner-, award- en slugprofielinhouden vóór en na ID-activatie, en controleert afzonderlijk de ID-profielkopieën en route-mapping. De routebestanden en ID-paden zijn de enige bedoelde nieuwe plekken waar PlayerID's publiek voorkomen.
- Een versiegebonden JSON-only archief is ook door `build_site_from_archive` geassembleerd; de ID-profielbestanden en route-index staan in de site-uitvoer. De tests gebruiken uitsluitend `tmp_path`.
- Gerichte validatie: `.venv\Scripts\python.exe -m pytest -q tests\test_static_snapshot.py tests\test_reference_adapter.py` — `32 passed`; volledige regressiesuite — `106 passed`; Python-syntaxiscontrole en `git diff --check` geslaagd.
- **Afgerond (2026-12-01):** browsercontrole van de ID-route, alias-slug en legacy-snapshotfallback; de preview staat in `NubroDR/manillen-preview` commit `55364b0` en Pages-run `46745532031` slaagde. De publieke snapshot bevat geen actieve ID-versie. Productie-`docs/`, productie-URL, NAS-datastore, NAS-redeploy, migratie en cutover blijven buiten scope.
- **Repo-/deploystatus vóór vervolgdeploy (2026-12-01):** bronbranch stond op `fc6ad14`; de live previewrepo stond op `584f5cc` (Pages-run `41836029669`, geslaagd). De lokale clone `manillen-preview/` stond toen nog op `a9fc499`. Op dat moment was de stable-ID-routewijziging nog niet in de preview; dit is ingehaald door de fixturebrowseracceptatie hieronder.
- **Fixturebrowsercontrole geprobeerd (2026-12-01):** tijdelijke legacy- en actieve-ID-sites zijn opgebouwd uit de synthetische `test_static_snapshot`-fixture; `An` is daarna hernoemd naar `Anne`, waarbij de oude slug `an` naar dezelfde PlayerID bleef wijzen. De geïntegreerde browser kon de lokale pagina/assets laden, maar gaf `ERR_CONNECTION_RESET` bij appdata (`manifest.json` en `player-routes.json`), terwijl de lokale Python-server voor de verzoeken HTTP 200 registreerde. Daardoor bleef deze eerste browserpoging onbeslist. De gerichte regressies `test_snapshot_matches_legacy_output_after_id_version_activation` en `test_offline_player_rename_preserves_id_history_excel_and_old_profile_url` slaagden (`2 passed`); `git diff --check` slaagde. De acceptatie is later met browserrequest-interceptie op de preview afgerond; zie de volgende registratie.
- **Fixturebrowseracceptatie geslaagd (2026-12-01):** Playwright onderschepte alleen in de browser synthetische routedata en profielbestanden. Een profielknop linkte naar de PlayerID-route; de oude alias-slug `an` en de ID-route toonden hetzelfde profiel zonder PlayerID in de UI. Een `player-routes.json`-antwoord met HTTP 404 liet het legacy-profiel via de naam-slug laden. ID- en aliasroutes zijn gecontroleerd op 360, 375, 390, 768 en 1280 px zonder pagina-overflow; de fallback is op 360 px gecontroleerd. De fixtures zijn niet gepubliceerd. Previewcommit `55364b0` / Pages-run `46745532031` is geslaagd.
- **UI-feedback en rangschikking (2026-12-01):** profielacties zijn verborgen voor `Reserve n` en met `*` gemarkeerde invallers; Hall of Fame-rijen hebben een profielknop; het profielicoon gebruikt een gecentreerde inline SVG. `compute_standings` en tool-seizoensprijzen gebruiken nu als volgorde gewonnen, puntensaldo, gespeelde spellen en naam. Regressies controleren zowel dat puntensaldo vóór aanwezigheid weegt als dat aanwezigheid de volgende tie-breaker blijft. Volledige suite vóór de CSS-correctie: `108 passed`.
- **Correctie Speeldagen-layout (2026-12-01):** de 44×44 px profiel-linkbox maakte spelersrijen 57 px hoog, tegenover 40 px voor reserves, en hun scores stonden niet meer op dezelfde x-positie. De linkbox is nu 1,5 rem; een absoluut pseudo-element levert de 44×44 px tikzone zonder de rijhoogte te vergroten. De vaste profielkolom blijft staan wanneer een speler reserve is, maar toont geen knop. Browsermetingen op 360, 375, 390, 768 en 1280 px bevestigen voor beide rijtypen 40 px hoogte, dezelfde scorepositie, een 24×24 px zichtbare cirkel, een werkende 44×44 px tikzone en geen pagina-overflow. `tests/test_static_snapshot.py`: `17 passed`; `git diff --check` geslaagd.
- **Preview na layoutcorrectie (2026-12-01):** de export is met uitsluitend de bestaande publieke `mirror_app/data/` opgebouwd (46 bestanden, geen CSV's). Correctiecommit `a9b86b9` is live; de uiteindelijke Pages-run `46739905114` is geslaagd na twee mislukte artifact-lookupruns (`46738536617`, `46739179401`). De live browser bevestigde dezelfde rijhoogte, score-uitlijning, profielcirkel en tikzone op 360, 375, 390, 768 en 1280 px. De gebruikte publieke snapshot heeft geen actieve ID-versie; live profielen blijven op bestaande naam-slugs. Productie-`docs/`, productie-URL en NAS-data zijn niet gewijzigd.

### Uitvoeringsstatus Fase 0 (2026-10-25)

- **Geslaagd:** F0-01 t/m F0-06, F0-09 en F0-10. F0-03/F0-04 zijn als handberekende golden fixture vastgelegd in `tests/expected/phase0_baseline.json`; F0-05 bevestigt dat een gescoorde speler buiten de huidige pool in de tussenstand blijft staan (de huidige bron heeft nog geen `PoolMember`-kolom).
- **Gedeeltelijk:** F0-07. De huidige CSV-routes en voorlopige versioned kandidaten staan in de output van `profile_data.py`; de definitieve migratielijst wordt vastgesteld wanneer de versiegrens in Fase 3 wordt ontworpen.
- **Open:** F0-08 en F0-11. Een gecontroleerde Lighthouse-run met mobiel Slow 4G (koud en warm) is nog niet uitgevoerd; de losse browserinspectie is geen vervanging en er wordt nog geen prestatiebudget vastgesteld.
- **Regressies:** REG-01 geslaagd (`36 passed`); REG-02 geslaagd (hashes van alle 14 bestanden onder `data/` identiek vóór en na pytest).

### Uitvoeringsstatus Fase 1 (2026-10-25)

- **Pytest:** volledige suite geslaagd (`52 passed`), inclusief helperpariteit voor klassementen, scores, paren en Hall of Fame op synthetische fixtures, F1-10 t/m F1-14, F1-16, F1-18, statische controles voor F1-17/F1-28 en drie tests voor de legacy rollback-helper.
- **Browser op fixturedata:** F1-07/F1-08, relevante F1-20 t/m F1-28 en de vijf viewports uit MOB-01 zijn lokaal gecontroleerd. Dit omvat alle zes routes, actieve/all-season- en speeldagfilters, spelerzoek inclusief toegewezen reserve, refresh/back, laadstatus, vriendelijke 404-melding, XSS-tekstweergave, buildId-query's, benodigde lazy JSON-verzoeken, eigen-origin-resources, noindex, geen overflow en geen pagina-JavaScriptfouten op normale routes.
- De ontbrekende-JSON-test forceerde bewust een 404; de UI toonde de bedoelde foutmelding. De browserconsole registreerde daarbij de verwachte 404/fetch-fout, niet een fout op een normale route.
- **Huidige gepubliceerde snapshot, read-only:** generatoruitvoer exact vergeleken met gedeelde helpers over 11 seizoensindexitems, alle 11 klassementen/awards, 33 scores, 3 actieve speeldagen, 8 legacy-speeldagrijen, Hall of Fame en parentellingen; invoerhashes gelijk gebleven.
- **Browser op huidige snapshot:** alle zes routes onder `/`, `/Manillen/` en `/Manillen-preview/` (18 combinaties) op 390 px. Alle routes hadden inhoud, geen horizontale overflow, alleen dezelfde origin, geen HTTP-fouten en geen JavaScriptfouten.
- **Export-/transfercontrole:** lokale build bevatte 3 site-assets plus 16 JSON-bestanden en geen CSV's of andere bestandstypen. Gzip-berekening voor HTML/CSS/JS, manifest en actief seizoensbestand: 10.628 bytes; dit is geen gemeten HTTP-transfer of Lighthouse-score.
- De uploadtest controleert dat alleen het JSON-archief via GitHub Contents API wordt aangeboden en dat een mislukte upload de workflow niet dispatcht. Assemblage weigert path traversal en een buildId-mismatch. De Dockerfile bevat de generator en gedeelde kern; de Shiny-app importeerde met een tijdelijke fixture.
- `service-worker-cleanup.js` is toegevoegd aan de sitebuild; de gerichte statische-snapshottest en volledige pytest-suite slagen (`12 passed`, respectievelijk `52 passed`). F1-40/F1-41/F1-42 zijn op de HTTPS-preview uitgevoerd: na bezoek aan de oude Shinylive-preview laadde dezelfde browser na de nieuwe deploy de statische site; de worker voor `/manillen-preview/` en de cache verdwenen, terwijl de worker voor `/Manillen/` bleef bestaan.
- De gedeelde PageSpeed Insights-run op de huidige Shinylive-site gaf `NO_FCP` (geen paint) en dus geen bruikbare performance-score; accessibility was 80. Dit sluit F0-08/F0-11 en F1-30 t/m F1-33 niet af.
- **Workflowvalidatie:** Python-build en assemblage van het JSON-archief slagen lokaal. De previewworkflow slaagde voor de rollback (run `40214417333`) en het herstel naar statisch (run `40214498388`); de Actions-workflow van de hoofdrepo en de NAS-publicatieworkflow zijn nog niet uitgevoerd. `actionlint` en PyYAML zijn niet beschikbaar.
- `NubroDR/manillen-preview` is publiek; Pages-run `40211116929` deployde de legacy-baseline en run `40211245371` deployde de statische preview. De previewbuild bevatte alleen 20 toegestane site-/JSON-bestanden. Op zes routes was inhoud geladen zonder console-/HTTP-fouten; 30 route-/viewportcombinaties hadden geen overflow. Touch targets en invoervelden voldeden op 360 px; hamburgermenu/Escape werkte.
- **F1-44 geslaagd op preview:** de eerste guard-iteratie liep vast op `navigator.serviceWorker.ready`; een volgende browserproef vond een top-level `return`-syntaxfout. De definitieve helper registreert de worker expliciet, wacht op activatie en herlaadt eenmalig wanneer de pagina nog niet wordt bestuurd. In run `40214417333` werd de rollbacksite na het verwijderen van alleen de previewregistratie op de eerste navigatie actief na die ene reload: controller aanwezig, Shinylive-viewer gemount, geen page errors of consolefouten.
- **Preview teruggezet:** commit `e89ec4c` / Pages-run `40214498388` herstelde de statische mirror. De route laadde met inhoud zonder page errors of consolefouten; de registratie voor `/manillen-preview/` en de caches waren weg, terwijl de productie-worker voor `/Manillen/` behouden bleef.
- **Open:** handmatige echte-telefooncontrole, gecontroleerde Lighthouse-/Slow-4G-meting en budget, F1-15 op de uiteindelijke productie-`docs/` en F1-46 live-cutover. F1-43 is read-only gecontroleerd en de bestaande Shinylive-site bleef werken. Productie is niet gewijzigd.

### Previewfeedback: thema en awardaccenten (2026-10-25)

- **Preview geslaagd:** licht is de standaard, ongeacht OS-thema; de toegankelijke toggle wisselt en onthoudt de keuze. Lokaal controleerde Playwright alle zes routes op 360, 375, 390, 768 en 1280 px (30 combinaties): geen horizontale overflow, page errors of consolefouten. Op 360 px is de knop 44×44; donkerthema en awardrijkleuren bleven na refresh behouden. Previewcommit `7b124ba` / Pages-run `40217686913` slaagde. Op de live preview zijn de vernieuwde asset-URL's, lichte standaard, persistente toggle, gekleurde medaillerijen en Hall-of-Fame-awardkolommen bevestigd; op 360 px geen overflow.
- Klassementen tonen opnieuw 🥇/🥈/🥉 en 🏮 voor de actieve laatste plaats, met bijbehorende zachte rijachtergronden. Seizoens-awards en Hall of Fame tonen dezelfde emoji's en zachte kolomachtergronden.
- **F1-29 geslaagd:** lokale en previewbrowseracceptatie geslaagd voor licht standaard, donkere toggle, onthouden keuze, awardemoji's en gekleurde rijen/kolommen. Type E, prioriteit M.
- **F1-34 preview geslaagd:** op 1440 px staan vier tafels in één rij; de eerste speeldagkaart is 342 px hoog (voor de grid-aanpassing 1215 px). Op 1024 px staan drie tafels per rij; op 900 px en mobiel blijven ze onder elkaar. Geen horizontale overflow op 1440, 1024, 900, 768, 390 of 360 px. Previewcommit `30d631f` / Pages-run `40219277473` slaagde. Type E, prioriteit S.

### Overdracht: gewenste Speeldagen-weergave (2026-10-25)

- Destijds nog niet geïmplementeerd: per tafel vier spelers als verticale lijst, met W-L van die speeldag naast elke naam. Geen afzonderlijke matchups of ruwe scores in Speeldagen; volledige uitslagen blijven in Scores.
- De implementatie en lokale browsercontrole zijn op 2026-11-04 uitgevoerd; zie de voortgangsnotitie hieronder. Previewacceptatie blijft open.

### Voortgang Speeldagen-W-L-weergave (2026-11-04)

- De snapshotgenerator publiceert per tafel de W-L-resultaten uit de gedeelde scoreberekening. Ruwe matchups en scores staan niet langer dubbel in de `playdays[].tables[]`-gegevens; de afzonderlijke `scores`-lijst blijft volledig.
- Lokale browsercontrole op een geïsoleerde fixture: vier verticale spelersrijen met W-L, geen matchups/scores in Speeldagen, en detailmatchup plus ruwe scores zichtbaar op Scores. Geen pagina-overflow op 360, 375, 390, 768, 1024 en 1440 px; mobiel stapelt de tafels en desktop toont de bestaande auto-grid. De browser heeft fixture-JSON gebruikt; er is niet gepubliceerd naar de preview.
- Validatie: `tests/test_static_snapshot.py` geslaagd (`13 passed`) en de volledige regressiesuite geslaagd (`53 passed`). F2-43 t/m F2-45 zijn lokaal geverifieerd; de overige Fase 2-tests blijven open.

### Voortgang scorevalidatie gelijke scores (2026-11-04)

- Nieuwe gelijke scores worden in de Shiny-invoer gemeld en door beide opslagroutes (`save_game_scores` en `save_scores`) geweigerd vóórdat bestaande rijen worden vervangen.
- Historische gelijke scores blijven ongewijzigd, tellen niet mee als gespeeld of gewonnen en krijgen in de JSON-snapshot en Scores-weergave een zichtbare ongeldige markering.
- Regressies voor opslag-immutabiliteit, klassementen en snapshotmarkering slagen. De volledige pytest-suite slaagde (`57 passed`); op een geïsoleerde fixture was de markering in de browser zichtbaar op 360, 390, 768 en 1440 px zonder pagina-overflow of JavaScriptfouten.
- De overige Fase 2-tests en previewreview blijven open; Fase 2 is hiermee niet als geheel geaccepteerd.

### Voortgang gepasseerd-status Speeldagen (2026-11-04)

- Speeldagen toont geen W-L-uitslagen op de speeldag zelf of op toekomstige speeldagen; de spelerslijst blijft zichtbaar met een melding. Na afloop in `Europe/Amsterdam` worden de W-L-resultaten getoond. Speeldagen zonder scores blijven herkenbaar als "Nog geen scores".
- De status wordt bij een Amsterdamse datumwissel opnieuw gerenderd zolang Speeldagen openstaat.
- Met een bevroren browserklok is op de live preview een speeldag op de volgende Amsterdamse datum 1 ms voor middernacht zonder W-L getoond, op exact 00:00 nog zonder W-L met de melding voor vandaag, en na de volgende middernacht mét W-L. De view ververst zonder handmatige refresh; hiermee zijn F2-20 t/m F2-23 getest.
- De timer plant nu de eerstvolgende Amsterdamse middernacht in plaats van elke 30 seconden te pollen. De geplande UTC-tijdstippen rond zowel de zomer- als wintertijdwissel van 2026 zijn gecontroleerd (F2-25).
- Alternatieve browsertijdzones (F2-24) zijn nog niet getest: de browseromgeving stond niet toe extra tijdzonecontexten te openen. De datum- en timerberekening gebruiken expliciet `Europe/Amsterdam`.

### Voortgang Fase 3: read-only ID-voorstel (2026-11-04)

- `migrate_ids.py` maakt een nieuw JSON-voorstel buiten de datastore met speler-/locatie-ID's, normalisatie-aliassen, bronhashes en datakwaliteitsbevindingen; het markeert het voorstel als `pending` en heeft geen apply-route.
- `profile_data.py` meldt aliassen die na hoofdletter-/spatie-normalisatie naar meerdere ID's wijzen; de standaardrapportage geeft de aliassleutel en doel-ID's niet prijs.
- Tests op tijdelijke fixtures bevestigen de ID-prefixen/alfabetten, collision retry, poolstatus, reserve-placeholders, handmatige statusreview voor niet-poolspelers en locaties, weigeren van output in de datastore en weigeren van overschrijven. De hashcontrole omvat ook bestaande scorebladbestanden en de geneste `Scorebladen/`-map.
- `tests/test_migrate_ids.py` en `tests/test_profile_data.py`: `13 passed`. Geen echte of NAS-data gebruikt.
- **Open bij voorstel:** F3-08 t/m F3-19, F3-22, F3-25, F3-29 t/m F3-39. Backup, activering/rollback, schema-/referentiechecks en manifestonderbreking zijn gedeeltelijk geautomatiseerd; de app-adapter en productie-/containeracceptatie ontbreken. Het voorstel mag niet op actieve data worden toegepast.

### Voortgang Fase 3: inactieve staging (2026-11-04)

- `stage_ids.py` transformeert uitsluitend een voorstel waarvan de inhoudshash geldig is, de bronbestanden nog dezelfde hashes hebben en een aparte approval-JSON exact naar die voorstelhash verwijst. Handmatige `Active`-/`PoolMember`-statussen zijn verplicht.
- Staging wordt naar een nieuwe directory buiten datastore en repository geschreven via een tijdelijke sibling-map en rename. De uitvoer bevat de negen geversioneerde CSV's plus een privé manifest; actieve bronbestanden, legacybronnen, `Scorebladen.xlsx` en `Scorebladen/` blijven onaangeroerd.
- Validatie controleert schemas, ID-/aliasreferenties, reserve-slots en scores. `data_versions.py` maakt een unieke, volledige geverifieerde backup, activeert via een atomische manifestwissel en ondersteunt rollback met controle op wijzigingen en expliciete bevestiging bij mogelijk dataverlies.
- `tests/test_stage_ids.py`, `tests/test_migrate_ids.py` en `tests/test_profile_data.py`: gericht geslaagd (`17 passed`).
- **Validatie:** de lifecycle-/resolver-/stagingtests slaagden (`23 passed`) en de volledige regressiesuite slaagde (`88 passed`). Tests gebruiken uitsluitend tijdelijke fixtures; backup-copy-fouten laten geen gedeeltelijke backup achter en een onderbreking vóór manifest-replace laat de vorige versie actief. CLI-help en `git diff --check` zijn gecontroleerd.
- **Nog open:** foutinjectie tijdens het kopiëren van staging naar `versions/`, rollback naar een vorige ID-versie, Docker-startup, en integratie van de Fase 4-adapter. Alleen tijdelijke fixtures; productie blijft geblokkeerd.

### Voortgang Fase 3: active-version-resolutie (2026-11-04)

- `data_paths.py` behoudt legacygedrag wanneer `active-version.json` ontbreekt. Met manifest resolveert het uitsluitend de negen versioned CSV-bestanden naar `versions/<active_version>/`; niet-versioned legacybronnen en scorebladen blijven in de datastore-root.
- `versioned_data.py` valideert alle negen schemas, ID-formaten, aliassen en CSV-referenties. Ongeldig JSON/schema, ongeldige of ontbrekende versie, ontbrekende bestanden en referentiefouten stoppen expliciet.
- `data_versions.py` maakt een unieke full-backup en controleert die op bestands-hashes; activatie bouwt de versie onder `versions/` en gebruikt een atomische manifest-replace. Foutinjectie vóór replace bevestigt dat de oude legacyversie actief blijft.
- Rollback is getest naar legacydata; wijzigingen na activering worden met rij-aantallen gemeld en rollback weigert zonder `confirm_data_loss`. Een geverifieerde backup wordt ook vóór rollback gemaakt.
- In deze Fase 3-mijlpaal weigerden de toenmalige schrijfbare app en snapshotgenerator ID-data; de Fase 4-integratie hieronder heeft die lokale blokkade inmiddels vervangen. Geen productie- of NAS-data gebruikt.
- **Nog open:** Docker-startup, foutinjectie tijdens installatiekopie, rollback naar een vorige ID-versie en Fase 4-adapterintegratie; uitsluitend tijdelijke fixtures.

### Mobiele UI-feedback (2026-11-04)

- Donkere modus gebruikt nu ook een donkere achtergrondgloed in plaats van de lichte decoratieve cirkel. Mobiele tabellen blijven semantische tabellen in een eigen horizontaal scrollgebied met zichtbare kolomkoppen en een vaste eerste kolom; de kaartweergave is verwijderd voor Tussenstand, Seizoenen, Scores en Parenhistoriek.
- Tussenstand en Scores bieden geen filteroptie "Alle seizoenen"; oude `seizoen=all`-links vallen terug op het actieve seizoen. Seizoenen toont één overzichtsrij per seizoen met een link naar het Speeldagen-tabblad wanneer detaildagen beschikbaar zijn; legacy-seizoenen zonder die details tonen geen link. Tafelspelers in Speeldagen staan op W-L (wins, daarna games, daarna naam), zonder puntenverschil als tie-break.
- `tests/test_static_snapshot.py` en de volledige pytest-suite slagen (`13 passed`, respectievelijk `53 passed`); de snapshottest bevestigt ook W-L-sortering zonder saldo-tie-break. Browseracceptatie is daarna alsnog lokaal afgerond op een geïsoleerde fixture: alle zes routes op 360, 375, 390, 768, 1024 en 1440 px, plus landscape op 844×390. Geen pagina-overflow, lege views of JavaScript-/consolefouten; donker thema bleef na verversen actief en Escape sloot het mobiele menu met focusherstel. De Speeldagen- en Scores-scheiding is gecontroleerd. Op dat moment waren preview en productie nog ongewijzigd; de previewdeploy volgde daarna (zie hieronder).
- **Preview (2026-11-04):** deploycommit `0fc9093` / Pages-run `41803098506` geslaagd. Browsercontrole op de live preview bevestigde de nieuwe W-L-rijen op Speeldagen en de volledige spelrijen met scores op Scores; op 390 px geen pagina-overflow of JavaScript-/consolefouten. De dataset kwam uit de bestaande publieke snapshot. Menselijke review blijft open; productie en hoofdrepo-`docs/` zijn ongewijzigd.
- Aanvullende feedback op Seizoenen: verwijderd zijn de spelers- en lange speeldagenkolommen; er is nu één rij per seizoen met een directe link naar het juiste Speeldagen-seizoen indien die weergave details heeft.

## 1. Legenda

| Code | Betekenis |
|---|---|
| **U** | pytest unit-test op pure logica |
| **I** | pytest integratietest (bestanden, scripts, processen, app-start) |
| **S** | statische code-/inhoudscontrole (grep, AST, bestandenlijst) |
| **E** | end-to-end in de browser (Playwright, optionele dev-tool) |
| **L** | Lighthouse-meting (optionele dev-tool) |
| **H** | handmatige test, bij voorkeur op een echte telefoon |
| **M / S** (prioriteit) | **M**ust: blokkeert oplevering. **S**hould: sterk gewenst, afwijking vraagt onderbouwing. |

## 2. Fixtures en regressiesuite

### 2.1 Gedeelde testdataset (`tests/fixtures/`)

De handberekende verwachte uitkomsten staan naast de fixtures (`tests/expected/`). Een fixture bevat minstens:

| ID | Inhoud |
|---|---|
| FX-01 | 10 spelers, twee actieve seizoenen en één legacyseizoen zonder individuele scores |
| FX-02 | Volledige speeldag: 2 tafels × 3 spellen, alle scores geldig |
| FX-03 | Onvolledige speeldag: één ontbrekend spel en één spel met één ontbrekende score |
| FX-04 | Speeldag met dubbele spelrij en een tafel met ≠ 4 deelnemers |
| FX-05 | Spel met gelijke score (bv. 101-101) in bestaande data |
| FX-06 | Speeldag met een reserve zonder koppeling (`Reserve 1`) en een met expliciete koppeling aan een PlayerID |
| FX-07 | Speler met `PoolMember=0` |
| FX-08 | Naamvarianten: hoofdletter-/spatieverschil, verkorte versus volledige voornaam (ambigu), expliciet goedgekeurde alias |
| FX-09 | Hall of Fame met gedeeld brons (twee spelers, zelfde seizoen) |
| FX-10 | `pairings.csv` met bewuste drift ten opzichte van `pairings_history.csv` |
| FX-11 | Speler zonder enige data en een hernoemde speler |
| FX-12 | Stresscase: naam van 25 tekens, naam met HTML-tekens (`<script>`, `"`, `&`), 12 spelers op één speeldag |
| FX-13 | Speeldag met 4+ tafels (voor `RESERVE:n` met n > 3) |
| FX-14 | Locaties met legacynaam en alias |
| FX-15 | Seizoen met slechts één speeldag en een speler met precies één spel |

### 2.2 Regressiesuite (draait bij elke fase)

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| REG-01 | Volledige bestaande pytest-suite | Groen, zonder wijziging van bestaande tests behalve gedocumenteerde import-aanpassingen | I | M |
| REG-02 | Hash van echte `data/` vóór en na de testrun | Identiek | I | M |
| REG-03 | Hoofdapp start (`shiny run app.py`) op fixturedata | Start zonder fout; alle bestaande hoofdapp-tabs laden | I | M |
| REG-04 | Klassement en partnercounts op fixture (baseline uit Fase 0) | Identiek aan baseline, tenzij een fase dit expliciet verklaart | U | M |
| REG-05 | Indelingsregels (oorspronkelijke specificatie): vier spelers per tafel, maximaal één reserve per tafel, maximaal vijf unieke configuraties | Ongewijzigd | U | M |
| REG-06 | Scoreregels: alleen volledige spellen met beide niet-negatieve gehele scores worden opgeslagen; ontbrekende/onvolledige spellen worden gemeld maar blokkeren andere volledige spellen niet; opnieuw opslaan vervangt alleen hetzelfde spel op basis van datum, tafel en spelnummer; niet-ingediende spellen blijven behouden; waarschuwing als geen score ≥ 101 | Huidige gedeeltelijke opslagsemantiek blijft behouden; gelijke score wordt vanaf Fase 2 geweigerd | I | M |
| REG-07 | Klassementsortering: gewonnen, gespeeld, saldo, naam; saldo = punten voor − punten tegen | Ongewijzigd | U | M |
| REG-08 | Paths: geen `Path.cwd()` of relatieve paden; paden gebaseerd op `Path(__file__).resolve().parent` of `data_paths.py` | Geen overtredingen | S | M |
| REG-09 | Geen nieuwe runtime-dependencies zonder akkoord; generator draait met alleen stdlib | `requirements` ongewijzigd of goedgekeurd | S | M |

## 3. Fase 0: baseline en meting

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F0-01 | Profileringscommando draait op fixture en op kopie van echte data | Wijzigt geen bestand (hashvergelijking) | I | M |
| F0-02 | Profileringsrapport inhoud | Bevat schemas, aantallen, onbekende en dubbele namen, hoofdletter-/spatieverschillen, aliasconflicten, ongeldige verwijzingen, gelijke scores en `pairings`-drift | I | M |
| F0-03 | Baselineklassementen per seizoen en per speeldag | Opgeslagen als fixture; twee runs geven identiek resultaat | U | M |
| F0-04 | Baseline partnercounts (genormaliseerde paren) | Opgeslagen en reproduceerbaar | U | M |
| F0-05 | Gedrag van `PoolMember=0` in de Tussenstand | Vastgelegd in rapport en als test (beslissing 10) | U | M |
| F0-06 | Inventaris imports uit `mirror_app/` door `app.py` en tests | Volledige lijst in rapport | S | M |
| F0-07 | Inventaris van alle CSV's waar de app naar schrijft of die ID's gaan bevatten | Lijst voor het versioned datamodel vastgesteld | S | M |
| F0-08 | Lighthouse mobiel, Slow 4G, koud en warm, op de huidige Shinylive-export | Cijfers (LCP, transfer, performance) in meetrapport | L | M |
| F0-09 | Grootte van de huidige `docs/` | Gemeten en vastgelegd | S | M |
| F0-10 | Service worker van de huidige export | Bestandsnaam en scope vastgesteld (via `getRegistrations()` op de live site); bevestigd dat `/Manillen-preview/` buiten die scope valt | H | M |
| F0-11 | Prestatiebudget bevestigd of aangepast op basis van meting | Definitief budget in plan | H | S |

## 4. Fase 1: gedeelde kern en statische mirror

### 4.1 Pariteit met de oude mirror

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F1-01 | Klassement per seizoen uit gegenereerde JSON versus bestaande helpers op dezelfde snapshot | Identiek (inhoud en volgorde) | U | M |
| F1-02 | Tussenstand gefilterd op één speeldag | Identiek aan oude berekening | U | M |
| F1-03 | Scores per speeldag en tafel | Identiek (teams, scores, volgorde van spellen) | U | M |
| F1-04 | Parenhistoriek incl. all-time teller en spelerzoekfilter | Identiek | U | M |
| F1-05 | Hall of Fame op FX-09 | Beide spelers staan op de gedeelde bronzen plaats (regressiecase 2024–2025) | U | M |
| F1-06 | Seizoenen: awards en speeldaggegevens, legacy en actief | Identiek | U | M |
| F1-07 | Standaardfilter Tussenstand en Speeldagen | Actief seizoen is startwaarde | E | M |
| F1-08 | Alle zes tabs bereikbaar en gevuld in de nieuwe site | Seizoenen, Hall of Fame, Tussenstand, Speeldagen, Scores, Parenhistoriek | E | M |

### 4.2 Gedeelde kern en generator

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F1-10 | Generator in schone omgeving zonder extra packages | Draait met alleen stdlib | I | M |
| F1-11 | Twee runs op dezelfde invoer | Identieke uitvoer (behalve `buildId` en tijdstempel) | I | M |
| F1-12 | Generator wijzigt geen bronbestand | Hash van invoer ongewijzigd | I | M |
| F1-13 | `manifest.json` | Bevat buildId, gegenereerd-op, actief seizoen, seizoenslijst | U | M |
| F1-14 | JSON-validatie van alle uitvoer | Geldige JSON, vast schema, geen onverwachte nulls of NaN | U | M |
| F1-15 | `docs/`-inhoud | Alleen toegestane afgeleide bestanden; geen CSV, backups, rapporten, migratiestatus | S | M |
| F1-16 | Hoofdapp en tests via re-export-shims | Importeren werken; geen circulaire imports; REG-01 en REG-03 groen | I | M |
| F1-17 | Geen dubbele rekenlogica | Berekeningen in `manillen_core/`; JavaScript bevat geen klassement- of profielberekening (codecontrole) | S | M |
| F1-18 | NAS-upload en workflow-invoer | Upload bevat één buildId-gevalideerd JSON-archief; geen bron-CSV's; mislukte upload dispatcht niet | I | M |

### 4.3 Frontend

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F1-20 | Naam met HTML-tekens (FX-12) | Wordt als tekst getoond, geen scriptuitvoering, geen ongeëscapete HTML | E | M |
| F1-21 | Hash-routes | Elke tab via URL bereikbaar; refresh behoudt de weergave; back/forward werken | E | M |
| F1-22 | Filters seizoen, speeldag en spelerzoek | Resultaat gelijk aan verwachte fixtureuitkomst | E | M |
| F1-23 | Laadindicator en foutafhandeling | Indicator zichtbaar tijdens laden; vriendelijke melding als een JSON-bestand ontbreekt | E | M |
| F1-24 | Netwerkverzoeken | Alleen eigen origin; geen externe fonts of scripts | E | M |
| F1-25 | Cachebusting | Data-URL's volgen `buildId`; CSS/JS/HTML-deploywijzigingen krijgen bovendien een assetfingerprint zodat assets bij ongewijzigde snapshotdata ook nieuwe URL's krijgen | E | M |
| F1-26 | Console | Geen JavaScript-fouten op alle routes | E | M |
| F1-27 | Tab-inhoud wordt lui geladen | Per tab/seizoen enkel de benodigde JSON opgehaald | E | S |
| F1-28 | `noindex`-meta | Aanwezig op alle pagina's; er is geen standaard `Disallow: /` in `robots.txt` | S | M |
| F1-29 | Thema en awardaccenten | Licht is standaard, ook bij OS-dark; toggle schakelt thema en onthoudt keuze; medailles/lantaarn en gekleurde awardrijen/-kolommen blijven zichtbaar in beide thema's | E | M |
| F1-34 | Speeldagen desktop compacter | Vanaf 901 px is verticale witruimte kleiner; op mobiele breedtes blijven de bestaande afmetingen en geen-overflow-gedrag behouden | E | S |

### 4.4 Prestaties (budget uit plan; definitief na F0-11)

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F1-30 | Lighthouse mobiel, Slow 4G, koud | Inhoud zichtbaar binnen ca. 2 s; performance ≥ 90; accessibility ≥ 95 | L | M |
| F1-31 | Lighthouse warm | Niet slechter dan koud; assets uit cache | L | S |
| F1-32 | Eerste transfer (HTML, CSS, JS, manifest en eerste data) | Ca. 150 KB gecomprimeerd | L | M |
| F1-33 | Vergelijking met baseline F0-08 | Aantoonbare verbetering in LCP en transfer | L | M |

### 4.5 Cutover en publicatie

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F1-40 | Preview-locatie `https://nubrodr.github.io/manillen-preview/` | Geen registratie van de oude worker onder dat pad; pagina's komen van de nieuwe site | H | M |
| F1-41 | Repetitie van de cutover op het previewproject | Oude Shinylive-export in preview bezocht met testprofiel; daarna nieuwe site met opruimscript; na één bezoek toont het profiel de nieuwe site en is de oude worker uitgeschreven | H | M |
| F1-42 | Opruimscript op het pad van de oude worker | Schrijft worker en caches uit; geen fouten in console | E | M |
| F1-43 | Publieke URL | `https://nubrodr.github.io/manillen/` blijft werken | H | M |
| F1-44 | Rollback | Terugzetten van vorige `docs/`-commit herstelt een werkende site | H | M |
| F1-45 | Workflow `publish-mirror.yml` | Geen Shinylive-installatie; duur korter dan baseline | H | S |
| F1-46 | Live cutover | Zelfde controle als F1-41 op de echte URL met een profiel dat de oude site eerder bezocht | H | M |
| F1-47 | Basepad-onafhankelijkheid | Dezelfde build werkt onder `/`, `/manillen/` en `/manillen-preview/` (relatieve URL's, geen 404's) | E | M |

## 5. Fase 2: Speeldagen-rangschikking en scorevalidatie

### 5.1 Berekening (W-L per tafel)

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F2-01 | Volledige tafel (FX-02) | Drie matchups AB-CD, AC-BD, AD-BC; W-L per speler gelijk aan handberekening | U | M |
| F2-02 | Som van overwinningen op een complete tafel | Altijd 6 (drie spellen × twee winnaars) | U | M |
| F2-03 | Voorbeeld uit het plan: één speler 3-0, drie spelers 1-2 | Eerste speler plaats 1; de drie anderen delen plaats 2 | U | M |
| F2-04 | Volgorde binnen een gedeelde plaats | Alfabetisch op naam; naam beïnvloedt de plaats niet | U | M |
| F2-05 | Twee spelers met gelijke W-L maar verschillend saldo | Zelfde plaats (saldo telt niet) | U | M |
| F2-06 | Gepubliceerde tafel-JSON | Bevat `place`, `wins`, `losses`, `games`, `complete`; geen `saldo` | U | M |
| F2-07 | Onvolledige dag (ontbrekend spel, FX-03) | `complete=false`, zichtbaar label, enkel geldige spellen tellen | U | M |
| F2-08 | Spel met één ontbrekende score | Spel telt niet mee; tafel als onvolledig gemarkeerd | U | M |
| F2-09 | Dubbele spelrij (FX-04) | Dubbele rij wordt niet meegeteld; tafel `complete=false` met zichtbare waarschuwing; bronbestand ongewijzigd | U | M |
| F2-10 | Tafel met ≠ 4 deelnemers (FX-04) | Geen rangschikking; duidelijke markering | U | M |
| F2-11 | Gelijke score in bestaande data (FX-05) | Spel telt niet als gewonnen of gespeeld; als ongeldig gemarkeerd; data niet aangepast | U | M |
| F2-12 | Reserve in tafelrangschikking (FX-06) | Gekoppelde reserve met naam; niet-gekoppelde als placeholdertekst zonder link | U | S |
| F2-13 | Tafel waarvan alle spellen leeg zijn | Geen rangschikking; "geen scores" label | U | M |

### 5.2 Gepasseerd-logica (browser, `Europe/Amsterdam`)

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F2-20 | Datum vóór vandaag | Gepasseerd: rangschikking getoond | E | M |
| F2-21 | Datum is vandaag | Actueel: geen rangschikking van gepasseerde dag | E | M |
| F2-22 | Datum in de toekomst | Niet gepasseerd; geen rangschikking | E | M |
| F2-23 | Klok op 23:59:59 en 00:00:00 Amsterdamse tijd | Statuswissel precies om middernacht Amsterdam | E | M |
| F2-24 | Browsertijdzones UTC, America/New_York, Asia/Tokyo bij hetzelfde tijdstip | Zelfde status | E | M |
| F2-25 | Zomer-/wintertijd-overgang | Geen foutieve statuswissel | E | S |

### 5.3 Scorevalidatie in de hoofdapp

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F2-30 | Invoer met gelijke score in de UI | Geweigerd met duidelijke Nederlandse melding | I | M |
| F2-31 | Opslagfunctie direct aangeroepen met gelijke score | Geweigerd (niet alleen in UI) | U | M |
| F2-32 | Bestaande rijen met gelijke score | Gerapporteerd, niet gewijzigd (hash) | I | M |
| F2-33 | Overige validatie | Zie REG-06 | U | M |
| F2-34 | Zelfde berekeningsfunctie in hoofdapp en generator | Eén implementatie; mock-/importtest bevestigt gedeeld gebruik | S | M |

### 5.4 Weergave

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F2-40 | Formaat | Naam gevolgd door W-L, bv. `3-0`; geen saldo zichtbaar | E | M |
| F2-41 | Winst/verlies niet alleen door kleur | Tekst aanwezig | E | M |
| F2-42 | Weergave op 360 px | Geen horizontaal scrollen in de tafelkaart | E | M |
| F2-43 | Speeldagen per tafel | Vier spelers staan elk op een eigen verticale rij; het W-L-resultaat van de speeldag staat naast de juiste naam | E | M |
| F2-44 | Scheiding Speeldagen en Scores | Speeldagen toont geen spel-per-spel-matchups of ruwe scores; Scores blijft alle volledige matchups en scores tonen | E | M |
| F2-45 | Responsieve tafelkaarten | Desktop behoudt auto-grid; op mobiel staan tafels onder elkaar; geen pagina-overflow op 360, 390, 768, 1024 en 1440 px | E | S |

## 6. Fase 3: ID-registry en migratie

### 6.1 Dry-run, mapping en ID's

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F3-01 | Dry-run | Wijzigt niets (hash vóór/na) | I | M |
| F3-02 | Dry-rapport | Onbekende en dubbele namen, hoofdletter-/spatieverschillen, aliasconflicten, ongeldige verwijzingen, gelijke scores, `pairings`-drift, reserve-slotformaat | I | M |
| F3-03 | Voorstelbestand | Staat buiten de actieve datastore; alle ID's botsingsvrij | I | M |
| F3-04 | ID-formaat spelers | Regex `plr_` + 5 tekens uit `abcdefghjkmnpqrstuvwxyz23456789` | U | M |
| F3-05 | ID-formaat locaties | Regex `loc_` + 5 tekens uit hetzelfde alfabet | U | M |
| F3-06 | Alfabet | Bevat geen `0`, `o`, `1`, `l`, `i` | U | M |
| F3-07 | Generatie | Gebruikt een cryptografisch sterke generator uit de stdlib; geen afleiding van de naam | S | M |
| F3-08 | Apply met gewijzigd voorstel (hash komt niet overeen met goedkeuring) | Geweigerd | I | M |
| F3-09 | Herhaalde apply op hetzelfde goedgekeurde voorstel | Dezelfde ID's en inhoud | I | M |
| F3-10 | Nieuwe voorstelrun | Mag nieuwe ID's bevatten; nooit eerder uitgegeven of ingetrokken ID's | U | M |
| F3-11 | Ambigue match (FX-08) | Blokkeert apply; niet automatisch samengevoegd | I | M |
| F3-12 | Fuzzy matching | Komt niet voor: verkorte versus volledige naam blijft ongekoppeld tot handmatige alias | U | M |
| F3-13 | Aliasnormalisatie | Hoofdletter- en spatieverschil leiden naar dezelfde alias | U | M |
| F3-14 | Tombstones | Verwijderde of samengevoegde speler/locatie blijft inactief in het register; ID nooit hergebruikt | U | M |
| F3-15 | Collisiecheck | Bij gesimuleerde botsing wordt opnieuw getrokken | U | M |

### 6.2 Backup, staging en activatie

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F3-20 | Backup vóór wijziging | Unieke volledige backup; bestaande backup nooit overschreven | I | M |
| F3-21 | Backupfout (bv. schrijfbare doelmap ontbreekt) | Migratie stopt vóór enig schrijven | I | M |
| F3-22 | Onvoldoende opslagruimte (gesimuleerd) | Stopt vóór schrijven | I | S |
| F3-23 | Staging | Naast de actieve versie; actieve versie ongewijzigd (hash) tot activatie | I | M |
| F3-24 | Validatie faalt (schema, referentiële integriteit, rijaantallen, baselines) | Geen activatie; actieve versie intact | I | M |
| F3-25 | Proces gestopt tijdens staging | Oude versie actief; incomplete staging niet actief | I | M |
| F3-26 | Proces gestopt direct vóór de manifest-rename | Oude versie actief | I | M |
| F3-27 | Manifest-switch | Via tijdelijk bestand en atomische rename op hetzelfde bestandssysteem; een gelijktijdige lezer ziet nooit een half manifest | I | M |
| F3-28 | `data_paths.py` | Leest enkel de versie waarnaar het manifest wijst | U | M |
| F3-29 | Opstartcontrole | Ontbrekende of inconsistente actieve versie: app start niet met een gemengde dataset, expliciete foutmelding | I | M |
| F3-30 | Oorspronkelijke bestanden in de root | Blijven staan, niet verplaatst of verwijderd (hash) | I | M |
| F3-31 | Wat wordt geversioneerd | Enkel de vastgestelde CSV-lijst; `Scorebladen.xlsx` en `Scorebladen/` niet gekopieerd of gewijzigd | I | M |
| F3-32 | Legacybronnen (`seasons_history.csv`, `seasons_playdays_legacy.csv`) | Ongewijzigd (hash) | I | M |
| F3-33 | Rollback zonder nieuwe data | Manifest atomisch teruggezet naar vorige versie | I | M |
| F3-34 | Rollback met nieuwe data na activatie | Commando meldt de later toegevoegde rijen en weigert zonder expliciete bevestiging | I | M |
| F3-35 | Opschoning | Geen versie wordt automatisch verwijderd | I | M |
| F3-36 | Verouderde root-bestanden | `LEGACY-NOT-ACTIVE.txt` aanwezig; waarschuwing als geversioneerde bestandsnamen in de root na activatie nog wijzigen | I | M |
| F3-37 | Publicatiepaden en grens naar GitHub | NAS-generator `publish_mirror.py` leest uitsluitend de actieve versie via `data_paths.py`; bij verschillende inhoud in root en actieve versie wordt alleen de actieve data verwerkt. `github_publish.py` uploadt alleen de gevalideerde publieke JSON-snapshot, geen bron-CSV's, backups of migratierapporten. GitHub Actions leest geen NAS-datastore en genereert niet uit bron-CSV's | I | M |
| F3-39 | Onderbroken snapshot-upload | Een onvolledige upload activeert geen nieuwe manifestversie en start geen deploy; de vorige publieke snapshot blijft geselecteerd | I | M |
| F3-38 | Docker-entrypoint | Overschrijft nooit bestaande bestanden; nieuwe installatie wordt in een initiële versie geseed; herhaalde start verandert niets | I | M |

### 6.3 Verificatie en schema's

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F3-40 | Klassement per gemapte speler vóór/na | Identiek | U | M |
| F3-41 | Genormaliseerde partnercounts vóór/na | Identiek | U | M |
| F3-42 | Verschil door een expliciete mappingbeslissing (bv. samengevoegde alias) | Enkel toegestaan en verklaard in het verificatierapport | U | M |
| F3-43 | Volledigheid | Elke oude rij is terug te vinden (aantallen, scores, namen via de adapter) | I | M |
| F3-44 | `pairings_history.csv` | Vier tokens in de bestaande pipe-notatie; token is PlayerID of `RESERVE:n`; `Location` is LocationID of leeg | U | M |
| F3-45 | `scores_history.csv` | Twee tokens per team; reservepersoon niet gekopieerd in historische uitslag; koppeling via datumgebonden assignment | U | M |
| F3-46 | `reserve_assignments.csv` | Kolommen `Date`, `Slot`, `PlayerID`; onbekende vrije tekst gerapporteerd en niet automatisch gekoppeld | U | M |
| F3-47 | `RESERVE:n` | n ≥ 1 en niet groter dan het aantal tafels van die speeldag (FX-13); afwijking wordt gemeld | U | M |
| F3-48 | `pairings.csv` | `Player1` en `Player2` bevatten PlayerID's; reserve-placeholders worden niet als persoonspaar geteld | U | M |
| F3-49 | Paarsleutel | `(a,b)` en `(b,a)` geven dezelfde gesorteerde sleutel | U | M |
| F3-50 | Drift (FX-10) | Gerapporteerd, niet automatisch gecorrigeerd | I | M |
| F3-51 | Locaties | LocationID in `pairings_history`; legacynamen via `location_aliases.csv`; legacybron read-only | U | M |
| F3-52 | Onbekend ID of ongeldige verwijzing | Gedetecteerd en gerapporteerd | U | M |
| F3-53 | Dubbele canonieke namen | Gerapporteerd; blokkeert apply | U | M |

## 7. Fase 4: hoofdapp, scoreopslag en Excel op ID's

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F4-01 | Nieuwe speeldag-indeling opslaan | `pairings_history` en `pairings` bevatten ID's; paringen met reserves genegeerd | I | M |
| F4-02 | Indelingsregels op ID-data | REG-05 blijft groen | U | M |
| F4-03 | Scoreopslag | Per tafel op ID's; vervangt alle drie spellen | I | M |
| F4-04 | Speeldag verwijderen | Partnercounts correct gedecrementeerd (alleen echte spelers) | I | M |
| F4-05 | Reservenamen per datum | Koppeling naar bestaand PlayerID; vrije tekst niet geaccepteerd zonder mapping | I | M |
| F4-06 | `Reserve 1` | Heeft geen persoons-ID | U | M |
| F4-07 | Reservepersoon | Wordt alleen via expliciete koppeling herkend | U | M |
| F4-08 | Nieuw gegenereerd Excelscoreblad | Toont namen; geen cel met `plr_` of `loc_`; reserves met afwijkende achtergrond- en tekstkleur | I | M |
| F4-09 | Bestaande Excelbestanden in `Scorebladen/` | Onveranderd (hash) | I | M |
| F4-10 | GUI van de hoofdapp | Toont overal namen; HTML-scan bevat geen ID-patroon | E | M |
| F4-11 | Naamwijziging via het offline commando | Werkt door in hoofdapp, nieuwe Excel en publieke JSON na regeneratie; oude Excel ongewijzigd; ID's en deep links ongewijzigd | I | M |
| F4-12 | Oude naam als alias | Legacybronnen met de oude naam verwijzen nog naar dezelfde PlayerID | U | M |
| F4-13 | Adaptertest | Alle speler-/locatienaam- en ID-resolutie loopt via `ReferenceAdapter`; domeinhelpers mogen hun eigen CSV-bestanden lezen/schrijven en gebruiken de adapter voor referenties | S | M |
| F4-14 | Naamgebaseerde bestanden | Worden niet meer geschreven | S | M |
| F4-15 | `PoolMember=0` | Niet in de standaardpool bij nieuwe indeling; wel meegeteld in statistieken volgens F0-05 | U | M |
| F4-16 | Publieke JSON na een naamwijziging | Eén generatorrun volstaat; geen verouderde naam meer | I | M |
| F4-17 | Hoofdapp op gemigreerde fixture | Alle tabs laden zonder fout | I | M |

## 8. Fase 5: spelersprofielen en links

### 8.1 Links en navigatie

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F5-01 | Alle oppervlakken met namen (Speeldagen-deelnemers, Scores-teams, Tussenstand, Parenhistoriek, awards in Seizoenen, Hall of Fame, tafelrangschikking) | Elke naam van een speler met ID is een `<a>` naar `#/speler/<PlayerID>` | E | M |
| F5-02 | Filterkeuzes | Blijven filters; aparte knop **Open profiel** navigeert | E | M |
| F5-03 | Reserve-placeholder en niet-gekoppelde reserve | Geen link, geen profiel | E | M |
| F5-04 | Onbekende of ongeldige `player`-ID | Vriendelijke melding; geen JavaScript-fout | E | M |
| F5-05 | Speler zonder data (FX-11) | Duidelijke lege status | E | M |
| F5-06 | Hernoemde speler | Oude URL werkt; nieuwe naam getoond | E | M |
| F5-07 | Deep link | Werkt bij direct openen, refresh, delen (nieuwe browsercontext) en back/forward | E | M |

### 8.2 Statistieken (Must)

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F5-10 | Samenvatting: speeldagen, gewonnen, verloren, winstpercentage, saldo | Gelijk aan handberekende fixture, all-time en per seizoen | U | M |
| F5-11 | Speler zonder gespeelde spellen | Geen deling door nul; winstpercentage toont "niet beschikbaar" | U | M |
| F5-12 | Ongeldige (gelijke-score) spellen | Tellen niet mee | U | M |
| F5-13 | Seizoensposities | Enkel bij individuele score- en deelnemersdata; legacy zonder die data toont "niet beschikbaar" | U | M |
| F5-14 | Hall-of-Fame-vermeldingen | Via goedgekeurde alias; gedeeld brons (FX-09) correct voor beide spelers | U | M |
| F5-15 | Hernoemde speler | Statistieken blijven aan hetzelfde ID gekoppeld | U | M |

### 8.3 Statistieken (Should)

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F5-20 | Rankingverloop per speeldag | Reeks gelijk aan handberekening; geen grafiek zonder data | U | S |
| F5-21 | Grafiek | Inline SVG met tabel-/lijstalternatief | E | S |
| F5-22 | Recente vorm | W-L per speeldag over de laatste vijf speeldagen; correct bij minder dan vijf | U | S |
| F5-23 | Aantal 3-0-tafels | Gelijk aan handberekende fixture; geen winstreeks-statistiek op het profiel (buiten scope) | U | S |
| F5-24 | Partneroverzicht | Meest gespeeld en winstpercentage per partner gelijk aan handberekening | U | S |
| F5-25 | Toon | Pagina bevat geen "nemesis" of "slechtste partner"; positieve formulering | S | M |
| F5-26 | Profielpresentatie | Samenvatting staat in compacte label/waarde-kaarten; numerieke seizoenskolomkoppen en waarden zijn beide rechts uitgelijnd | E | S |
| F5-27 | Aanwezigheid per seizoen | Telling en uitklapbare datums/locaties komen overeen met individuele deelnemersregistratie; legacybronnen met alleen aantallen tellen geen personen toe | U/E | M |

### 8.4 Scope en privacy

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F5-30 | Niet-goedgekeurde Could-onderdelen (head-to-head, beste/slechtste speeldag, fun facts, reserve-optredens) | Niet aanwezig in de eerste release, tenzij apart goedgekeurd | S | M |
| F5-31 | Aanwezigheidspercentage bij bron met enkel aantallen | Niet getoond | U | M |
| F5-32 | Profiel-JSON | Bevat enkel publieke velden | S | M |

## 9. Fase 6: opruimen, publicatie en documentatie

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F6-01 | End-to-end publicatie: NAS-knop → JSON-generator → upload van uitsluitend publieke JSON → `workflow_dispatch` → deploy → live site | Slaagt; site bevat de nieuwste volledige snapshot en de workflow heeft geen bron-CSV's nodig | H | M |
| F6-02 | GitHub-publicatie | Gebruikt `GITHUB_TOKEN`, `GITHUB_REPOSITORY`, `GITHUB_WORKFLOW`, optioneel `GITHUB_REF` (standaard `main`); getest met mocks; geen secrets in repo of `docs/` | I | M |
| F6-03 | `docs/` bevat geen interne bestanden | Geen backups, rapporten, migratiestatus, `versions/`, `active-version.json` | S | M |
| F6-04 | Seedlogica | Overschrijft nooit bestaande bestanden (getest met tijdelijk volume) | I | M |
| F6-05 | Shinylive en `mirror_app/` | Verwijderd of naar `legacy/` verplaatst; geen resterende imports of verwijzingen; REG-01 groen | S | M |
| F6-06 | Dependencies | Geen Shinylive meer in de publicatiepijplijn | S | M |
| F6-07 | `README.md` en mirror-README | Beschrijven backup, dry-run, verificatie, rollback (inclusief begrenzing), lokaal testen en naamwijziging | H | M |
| F6-08 | Opruimscript van de oude service worker | Aanwezig tot de geplande verwijderdatum; daarna bewust verwijderd | H | S |
| F6-09 | Volledige regressiesuite en alle fase-tests op de eindstaat | Groen | I | M |

## 9b. Fase 7: NAS-app als beheer-backend

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| F7-01 | Tabstructuur | Alleen Speeldag, Scorebladen, Scores invoeren en Beheer; geen Tussenstand, Speeldagen-overzicht, Seizoenenoverzicht, Hall of Fame of Paringen | E | M |
| F7-02 | Speeldag verwijderen vanuit Beheer | Zelfde bevestiging en partnercount-decrement als voorheen (F4-04 blijft groen) | I | M |
| F7-03 | Publiceren vanuit Beheer | Zelfde publicatiepad (alleen JSON-archief, workflow dispatch); status en link naar de publieke site zichtbaar | I | M |
| F7-04 | Seizoenenbeheer | Nieuw seizoen, afsluiten en heropenen werken zoals voorheen | I | M |
| F7-05 | Rekenhelpers | Snapshotgenerator en bestaande helpertests ongewijzigd groen; alleen UI-rendering verwijderd | U | M |
| F7-06 | Scores invoeren op 360/375/390 px | Geen horizontale overflow, numeriek toetsenbord (`inputmode`), invoer ≥ 16 px, tikdoelen ≥ 44 px, opslaanknop altijd bereikbaar | E | M |
| F7-07 | Validatie per spel | Gelijke score, geen score ≥ 101 en ongeldige getallen worden direct bij het spel gemeld; opslaan geweigerd zoals nu | E | M |
| F7-08 | Tafelstatus | Per tafel 0/3–3/3 en totaal *x van y tafels volledig* klopt met opgeslagen data | E | M |
| F7-09 | Verbroken verbinding | Na verbroken sessie of herladen staan ingetypte, niet-opgeslagen scores terug; na opslaan is het concept gewist | E | M |
| F7-10 | Niet-opgeslagen wijzigingen | Waarschuwing vóór wisselen van tafel of datum | E | S |
| F7-11 | Opslaan en publiceren | Eén actie bewaart en start de publicatie; een publicatiefout laat opgeslagen scores intact | I | M |
| F7-12 | Benaming | UI en README spreken van beheer-app en publieke site; `publish-mirror.yml` en `GITHUB_WORKFLOW` blijven werken | S | M |
| F7-13 | Desktop | Beheer-app op 1280 px gebruikt de breedte (geen uitgerekte gsm-kolom) | E | M |
| F7-14 | Data | Herstructurering wijzigt geen bestaande data (hash van datastore vóór/na zonder gebruikersactie) | I | M |
| F7-15 | Startscherm Vandaag | Toont voor de speeldag van vandaag (of de eerstvolgende) de stappen indeling, scorebladen, scores x/y tafels en gepubliceerd, overeenkomstig de data; zonder speeldag een knop naar Speeldag | E | S |
| F7-16 | Spelersbeheer | Speler toevoegen, poollidmaatschap aan/uit en naam wijzigen (via `rename_player.py`: backup, alias, nieuwe versie) werken vanuit de UI; ID's en historiek blijven behouden | I | S |
| F7-17 | Locatiebeheer | Locatie toevoegen en hernoemen met alias; bestaande speeldagen behouden hun locatie | I | S |

## 10. Dwarsdoorsnijdende tests

### 10.1 Mobiel en toegankelijkheid (Playwright, elke route × 360, 375, 390 en 768 px)

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| MOB-01 | Paginaoverflow | `document.scrollWidth <= innerWidth` | E | M |
| MOB-02 | Touch targets | Navigatie, filters, knoppen en spelerlinks ≥ 44×44 px | E | M |
| MOB-03 | Invoervelden en selects | Berekende lettergrootte ≥ 16 px | E | M |
| MOB-04 | Tabellen | Onder het breakpoint kaartweergave (`data-label`) of scrollcontainer met scrollhint en sticky eerste kolom | E | M |
| MOB-05 | Viewport | Meta met `viewport-fit=cover`; safe-area-regels aanwezig | S | M |
| MOB-06 | Hamburgermenu | Opent en sluit; Escape en buitenklik sluiten; focus terug naar menuknop; maximale hoogte met scroll in landscape (bv. 667×375) | E | M |
| MOB-07 | Toetsenbord | Logische tabvolgorde; zichtbare focus op alle interactieve elementen | E | M |
| MOB-08 | Contrast (licht en donker) | WCAG AA gehaald (axe of Lighthouse) | E | M |
| MOB-09 | Axe-controle | 0 *serious* of *critical* bevindingen | E | M |
| MOB-10 | Semantiek | `th scope`, koppenhiërarchie, `aria-current` op actieve tab, `aria-label`s waar nodig | E | M |
| MOB-11 | Donkere modus (`prefers-color-scheme: dark`) | Alle routes leesbaar | E | M |
| MOB-12 | `prefers-reduced-motion` | Animaties uitgeschakeld | E | S |
| MOB-13 | Grafiek | Responsief; tikken toont waarde; toetsenbordfocus; tabelalternatief aanwezig | E | M |
| MOB-14 | Stresscase FX-12 | Lange namen en 12 spelers veroorzaken geen overflow | E | M |
| MOB-15 | Rotatie portrait ↔ landscape | Geen layoutbreuk | E | S |
| MOB-16 | Paginazoom 200% | Geen verlies van inhoud of functionaliteit | E | S |
| MOB-17 | Systeemfonts | Geen externe fontverzoeken | E | M |

### 10.2 Handmatige test op echte toestellen

Lokaal serveren met `python -m http.server --bind 0.0.0.0` in `docs/` en openen via het lokale netwerk (er is geen service worker meer, dus geen HTTPS nodig). Controleer op minstens één iPhone (Safari) en één Android-toestel (Chrome), plus een tablet indien beschikbaar:

| ID | Controle | Verwacht | Prio |
|---|---|---|---|
| H-01 | Eerste laadtijd op mobiel netwerk | Voelbaar snel; laadindicator zichtbaar | M |
| H-02 | Alle tabs, filters en menu met duim bedienbaar | Geen foutieve taps, geen onverwachte zoom | M |
| H-03 | Profiellink delen (bv. via berichtenapp) en openen | Opent het juiste profiel | M |
| H-04 | Browser-terugknop | Gaat naar vorige weergave, niet uit de site | M |
| H-05 | Notch en landscape | Inhoud niet onder systeembalken | S |
| H-06 | Donkere modus en vergrote systeemtekst | Leesbaar en bruikbaar | S |
| H-07 | Terugkerende bezoeker van de oude site | Ziet na één bezoek de nieuwe site | M |

### 10.3 Privacy en beveiliging

| ID | Test | Verwacht | Type | Prio |
|---|---|---|---|---|
| PRIV-01 | Gepubliceerde bestanden | Alleen goedgekeurde afgeleide JSON en site-assets (zie F1-15 en F6-03) | S | M |
| PRIV-02 | Geheimen | Geen tokens of credentials in repo, `docs/` of logs (patroonscan) | S | M |
| PRIV-03 | XSS | Zie F1-20 | E | M |
| PRIV-04 | Publieke JSON | Alles in `docs/` is publiek opvraagbaar; test gaat niet uit van afscherming door `noindex` | S | M |

## 11. Vastgelegde definities

Deze punten waren in het plan nog open en zijn nu besloten; de tests hierboven toetsen ze.

| Punt | Besluit | Tests |
|---|---|---|
| Dubbele spelrij (zelfde datum, tafel en spelnummer meerdere keren) | Dubbele rij wordt niet meegeteld; tafel gemarkeerd als onvolledig met waarschuwing; bronbestand niet aangepast | F2-09 |
| Speeldag in de toekomst | Niet gepasseerd; geen rangschikking | F2-22 |
| Reserve in de tafelrangschikking | Gekoppelde reserve met naam; niet-gekoppelde als tekst zonder link | F2-12 |
| Reeksen op het profiel | Enkel recente vorm (W-L over de laatste vijf speeldagen) en aantal 3-0-tafels; winstreeksen vallen buiten scope | F5-22, F5-23 |
| Winstpercentage bij 0 spellen | "Niet beschikbaar" | F5-11 |
| Exacte prestatiecijfers | Bevestigen na de meting in Fase 0 (F0-11) | F1-30 t/m F1-33 |

## 12. Dekking per planonderdeel

| Plan | Tests |
|---|---|
| Statische mirror en laadtijd (beslissing 1) | F0-08, F1-01 t/m F1-33 |
| Gedeelde kern (beslissing 2) | F1-16, F1-17, F2-34 |
| `docs/` blijft (beslissing 3) en alleen afgeleide JSON (4) | F1-15, F6-03, PRIV-01 |
| Geen naamexports (5), ID-formaat (6) | F3-04 t/m F3-07, F4-13, F4-14 |
| Tafelrangschikking zonder saldo (7) | F2-03 t/m F2-06, F2-40 |
| Donkere modus en beweging (8) | MOB-11, MOB-12 |
| Toon van profielstatistieken (9) | F5-25 |
| `PoolMember=0` (10) | F0-05, F4-15 |
| Versioned staging en atomische activatie (11) | F3-23 t/m F3-36 |
| Profiel-MoSCoW (12) | F5-10 t/m F5-32 |
| Testtools optioneel (13) | Playwright en Lighthouse enkel lokaal/dev; pytest-tests moeten zonder ze draaien |
| Rollback begrensd, service worker, `RESERVE:n` | F3-33, F3-34, F1-40 t/m F1-44, F3-47 |
| Gelijke scores | F2-11, F2-30 t/m F2-32, F5-12 |
| Hall of Fame gedeeld brons | F1-05, F5-14 |

## 13. Uitvoering

- **pytest-markers:** `unit`, `integration`, `static`. Deze draaien zonder Playwright of Lighthouse en vormen de verplichte basis in elke fase.
- **E-tests (Playwright)** en **L-tests (Lighthouse)** zijn optionele dev-tools (beslissing 13): lokaal uitvoerbaar, CI-installatie niet vereist. De **M**-tests van type E, L en H worden vóór het mergen van de bijbehorende fase uitgevoerd en het resultaat wordt in de pull request genoteerd.
- **Definition of Done per fase:** alle **M**-tests van de fase slagen, REG-01 t/m REG-09 zijn groen, MOB-01 t/m MOB-11 en MOB-14 slagen voor elke nieuwe of gewijzigde route, en het gedrag voldoet aan de vastgelegde definities in §11.
