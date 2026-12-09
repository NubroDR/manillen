# Review met frisse blik: bevindingen

Uitvoering van [REVIEWPLAN_FRISSE_BLIK.md](./REVIEWPLAN_FRISSE_BLIK.md).

**Status (2026-12-03): afgerond.** Er is geen code gewijzigd en niets gepubliceerd of gepusht. Alle tests en scenario's draaiden op tijdelijke kopieën van `preview_data/`: één legacykopie en één ID-versie, gemaakt via de README-pijplijn (migreren, goedkeuren, stagen, activeren). `data/`, de NAS, `docs/`, de preview-repository en de workflows zijn niet aangeraakt. Dit rapport bevat geen spelersnamen; voorbeeldnamen zijn verzonnen. Volgende stap: uitvoering volgens [UITVOERINGSPLAN_REVIEW.md](./UITVOERINGSPLAN_REVIEW.md).

## Samenvatting

De twee kritieke bevindingen hebben dezelfde kern. De beheer-app kan zelf een ongeldige ID-versie schrijven, en een ongeldige versie legt de hele app plat, ook na een herstart. Dat gebeurt in twee gevallen, allebei zonder waarschuwing:

- een speeldag verwijderen die al scores heeft;
- een tweede speeldag bewaren op een datum die al een speeldag heeft.

Daarnaast zijn er zes bevindingen met ernst *hoog*. Ze geven foute gegevens of blokkeren de organisator op de speelavond:

- reservenamen komen bij een andere speeldag terecht;
- bij 5 of meer tafels kunnen geen scorebladen gemaakt worden;
- een niet-geregistreerde gast kan geen reserve zijn;
- prijzen kloppen niet meer na een hernoeming of nadat iemand de pool verlaat;
- bij ongeldige gegevens is er geen herstelpad.

De publieke site is snel, toegankelijk en responsief. De bevindingen daar zijn klein.

| Ernst | Aantal | ID's |
|---|---|---|
| kritiek | 2 | R-01, R-02 |
| hoog | 6 | R-03 – R-08 |
| middel | 12 | R-09 – R-20 |
| laag | 11 | R-21 – R-31 |

## Werkwijze en metingen

- **Code review** per gebied, met de scenario's uit het plan op twee niveaus: als Python-functie en in de echte beheer-app. De app draaide lokaal (Shiny) op een tijdelijke kopie en werd bediend met Playwright 1.65 in Chromium.
- **GUI-review van beide sites** op 360, 375, 390, 768 en 1280 px, in licht en donker thema:
  - beheer-app: de vijf tabbladen en het menu;
  - publieke site: zeven routes (inclusief een profiel) en het menu.
- **Per combinatie gecontroleerd:** overloop over de hele paginabreedte, tikdoelen kleiner dan 44×44 px en invoervelden met tekst kleiner dan 16 px.
- **axe-core** (via axe-playwright-python) op 390 en 1280 px, in licht en donker.
- **Screenshots** staan in de lokale scratch-map van de reviewsessie, niet in de repository.
- **Lighthouse 12** met Chromium; `local.adguard.org` was geblokkeerd.

| Meting | Resultaat |
|---|---|
| pytest | 179 geslaagd en 2 overgeslagen, in 19,7 s. De 2 overgeslagen entrypoint-tests slagen wel (3/3) als Git voor Windows vooraan in `PATH` staat (zie R-19). |
| Tafelverdeling (`allocate_tables`, 5 opties, synthetische paartellingen) | 8 spelers: 5 ms · 12: 16 ms · 16: 46 ms · 20: 86 ms · 24: 129 ms · 32: 284 ms · 40: 477 ms |
| Beheer-app: "Genereer indeling" met 21 spelers, gemeten in de browser | 0,14–0,18 s |
| Beheer-app: pagina laden tot Shiny klaar is | ongeveer 1,0 s (lokaal) |
| Publicatiecontrole | 0,06–0,57 s in de UI. `snapshot_build_id`: 0,22 s voor de ID-versie (54 keer een `ReferenceAdapter` aangemaakt), 0,05 s voor legacy. |
| Site bouwen (`build_static_site.py`) | 0,27 s (legacy) en 0,45 s (ID); 46 bestanden, 245 KB samen |
| Lighthouse, preview-site, mobiel | Prestaties 99, toegankelijkheid 100, best practices 100. SEO 60 door de bewuste `noindex`. FCP/LCP 1,7 s, CLS 0, TBT 0 ms, 26 KiB. |
| Lighthouse, preview-site, desktop | 100 / 100 / 100 / 60; FCP/LCP 0,4 s |
| axe | Publieke site: geen overtredingen. Beheer-app: alleen `landmark-one-main`, `page-has-heading-one` en `region` (moderate), zie R-27. |
| Layout | Geen overloop op 360–1280 px, in beide sites en beide thema's. Geen echte tikdoelen onder 44 px en geen invoer onder 16 px; zie R-27 voor twee schijnmeldingen. |

## Bevindingen

Elke bevinding heeft een ID, een ernst en een gebied in de kop. Daaronder staan steeds de plaats in de code, wat er misgaat, hoe je het reproduceert (invoer → verwacht → feitelijk), een voorstel met omvang S, M of L, en de zekerheid.

### Kritiek

#### R-01 · kritiek · Data, Beheer · Een speeldag met scores verwijderen maakt de data ongeldig; daarna start de beheer-app niet meer
- **Plaats:**
  - `manillen_functions.py:411-474` (`delete_pairings_by_date`);
  - `app.py:1791-1809` (`confirm_delete`);
  - bevestigingsvenster `app.py:1705`;
  - validatie `versioned_data.py:173`.
- **Wat gaat mis:** verwijderen haalt alleen de tafels uit `pairings_history.csv` en verlaagt de paartellingen. De scores en reservenamen van die datum blijven staan. In een ID-versie is dat een verwijzingsfout. Elke leesactie valideert de hele versie, dus daarna mislukt alles.
- **Reproductie:**
  - *Invoer:* in een ID-versie: Beheer → Speeldagen → "Verwijder" bij een speeldag met minstens één opgeslagen score → "Ja, verwijder".
  - *Verwacht:* de speeldag verdwijnt samen met de scores, of het verwijderen wordt geweigerd met uitleg.
  - *Feitelijk:* elk tabblad toont "Active data version failed validation: Score row has no matching table in row N.", ook na herladen. Een herstart van de app stopt met een `RuntimeError` (exitcode 1). Snapshot en publicatie mislukken ook. Het bevestigingsvenster zegt alleen "Dit verlaagt ook de paartellingen."
- **Voorstel (M):**
  - Verwijder de tafels, scores en reservenamen van die datum in één transactie. Of weiger zolang er scores zijn, en toon in het venster hoeveel scores er zijn.
  - Schrijf alle bestanden eerst als tijdelijke bestanden, valideer de nieuwe versie en vervang ze daarna atomisch.
  - Voeg tests toe voor verwijderen met scores en met reservenamen.
- **Zekerheid:** bevestigd, op functieniveau, in de UI en bij herstart.

#### R-02 · kritiek · Data, Speeldag · Een tweede speeldag op dezelfde datum wordt zonder waarschuwing bewaard; daarna is de data ongeldig en start de app niet meer
- **Plaats:**
  - `app.py:1353-1410` (`request_confirmation`, `save_config`);
  - `manillen_functions.py:90-128` (`save_pairings_history` voegt altijd rijen toe);
  - `manillen_functions.py:348-408`;
  - validatie `versioned_data.py:147`.
- **Wat gaat mis:** niemand controleert of er op die datum al een speeldag is. De tafels worden opnieuw toegevoegd (opnieuw tafel 1, 2, …) en de paartellingen worden dubbel verhoogd.
- **Reproductie:**
  - *Invoer:* Speeldag → 7 spelers → Genereer → datum 2026-12-10 → Bevestig en bewaar. Daarna opnieuw 7 spelers → Genereer → dezelfde datum → bewaren.
  - *Verwacht:* een waarschuwing, met de keuze om te vervangen of te annuleren.
  - *Feitelijk:*
    - Het venster waarschuwt niet en de status zegt "Speeldag 2026-12-10 is bewaard.".
    - De geschiedenis heeft 4 tafelrijen voor 2 tafels.
    - Elk scherm toont "Active data version failed validation: Duplicate table in pairing row N." en de app start niet meer.
    - In de legacyvorm blijft de app werken, maar de scorebladen geven "Duplicate table entry for table 1".
  - Dit gebeurt makkelijk per ongeluk: de datum staat standaard op vandaag, en Escape in het datumveld zet een getypte datum terug.
- **Voorstel (S–M):**
  - Controleer in `save_config` en in `update_pairs_in_csv` of de datum al bestaat.
  - Toon in het bevestigingsvenster "Er is al een speeldag op … (n tafels, m scores)", met de knoppen Annuleren en Vervangen. Vervangen voert de transactie uit R-01 uit en bewaart dan de nieuwe indeling; alleen toegestaan zolang er geen scores zijn.
  - Laat `save_pairings_history` weigeren als de datum al bestaat.
- **Zekerheid:** bevestigd, op functieniveau, in de UI en bij herstart.

### Hoog

#### R-03 · hoog · Data, Scores · "Opslaan en publiceren" bewaart reservenamen van een andere speeldag
- **Plaats:**
  - `app.py:1533-1551` (`run_publication` gebruikt `input.score_date()` en `rendered_reserve_assignments`);
  - `app.py:1811-1826`;
  - `app.py:1053-1073` (`refresh_date_choices` wijzigt `score_date` terwijl het tabblad Scorebladen verborgen is).
- **Wat gaat mis:** in een verborgen tabblad tekent Shiny de reservevelden van Scorebladen niet opnieuw. Ze houden dus de waarden van de vorige datum. Publiceren bewaart die waarden onder de datum die op Scorebladen gekozen is, en dat schrijven gebeurt ook als de publicatie daarna mislukt.
- **Reproductie:**
  - *Invoer:* Scorebladen → speeldag A met 2 ingevulde reserves → Speeldag → nieuwe speeldag B bewaren (7 spelers, 1 reserve) → Scores invoeren voor B → één spel invullen → Opslaan en publiceren, zonder token.
  - *Verwacht:* de reservenamen van B blijven ongewijzigd (leeg).
  - *Feitelijk:* B krijgt in `reserve_assignments.csv` reserve 1 van A. Die speler krijgt daardoor de reservescores van B ("Naam*"). De publicatie mislukt zelf netjes ("GITHUB_TOKEN ontbreekt"), maar de reservenaam is dan al geschreven.
- **Voorstel (S):** laat publiceren geen reservenamen meer bewaren; dat gebeurt al via Scorebladen. Of bewaar ze alleen als de velden aantoonbaar bij dezelfde datum horen: geef de datum mee bij het tekenen en vergelijk. Gebruik vanuit het tabblad Scores in elk geval niet `score_date`.
- **Zekerheid:** bevestigd in de UI.

#### R-04 · hoog · Speeldag, Scorebladen · Vanaf 17 spelers (5 of meer tafels) kunnen geen scorebladen gemaakt worden; de standaardselectie geeft al 6 tafels
- **Plaats:**
  - `manillen_functions.py:187-188` ("Invalid table number");
  - `manillen_functions.py:240-286` (het sjabloon heeft alleen de tabbladen "Tafel 1" tot "Tafel 4");
  - `app.py:1939` (melding met "ERROR:").
- **Wat gaat mis:** een indeling met 5 of 6 tafels wordt gegenereerd, bewaard en gevalideerd, maar het scoreblad weigert alles boven tafel 4.
  - Standaard staat de hele pool geselecteerd: 21 spelers geeft 6 tafels ("3 reserve nodig").
  - In de voorbeelddata telt de pool 20 tot 22 spelers; de hoogste historische opkomst was 16.
- **Reproductie:**
  - *Invoer:* Speeldag → 18 spelers → Genereer → bewaren op 2026-12-24 → Scorebladen → Genereer scorebladen.
  - *Verwacht:* 5 scorebladen, of vooraf een duidelijke melding.
  - *Feitelijk:* "ERROR: Invalid table number 5 in history". Scores invoeren werkt wel voor 5 tafels.
- **Voorstel (M):** kopieer in `fill_scorebladen` het sjabloonblad voor extra tafels (openpyxl `copy_worksheet`). Of waarschuw al bij "Genereer indeling" als er meer tafels zijn dan het sjabloon aankan. Geef de melding in het Nederlands.
- **Zekerheid:** bevestigd, op functieniveau en in de UI.

#### R-05 · hoog · Publieke site, Prijzen · Na het hernoemen van een speler met historische prijzen staat die speler twee keer in de Hall of Fame en verdwijnen de prijzen uit het profiel
- **Plaats:**
  - `generate_static_snapshot.py:315-360` (`build_snapshot`);
  - `manillen_core/season_helpers.py:228-245` (`_canonical_player`);
  - de prijzen in een profiel worden op de exacte naam gekoppeld.
- **Wat gaat mis:** de legacybronnen (`seasons_history.csv`) bevatten namen. Na een hernoeming wordt de oude naam niet via de aliassen naar de PlayerID vertaald.
- **Reproductie:**
  - *Invoer:* ID-versie → Beheer → hernoem een poolspeler met legacymedailles → bouw de snapshot.
  - *Verwacht:* één rij onder de nieuwe naam met dezelfde prijzen, en het profiel toont die prijzen.
  - *Feitelijk:* de Hall of Fame gaat van 24 naar 25 rijen: de oude naam met de prijzen en de nieuwe naam zonder. Het profiel gaat van 3 prijzen naar 0. Ook zichtbaar in de gebouwde site.
- **Voorstel (M):** vertaal legacynamen via `ReferenceAdapter` (naam of alias → PlayerID → huidige naam) voordat de prijzen worden opgeteld, en voeg een test toe. Los R-17 meteen mee op.
- **Zekerheid:** bevestigd, op functieniveau en in de gebouwde site.

#### R-06 · hoog · Prijzen · De prijzen van een afgesloten seizoen veranderen als de pool verandert
- **Plaats:** `generate_static_snapshot.py:327` en `:357` (`compute_closed_season_awards` met `adapter.player_pool()`).
- **Wat gaat mis:** de eindprijzen van seizoenen uit de tool worden bij elke publicatie opnieuw berekend, met de huidige pool.
- **Reproductie:**
  - *Invoer:* seizoen afsluiten → de goudwinnaar uit de pool halen → snapshot bouwen.
  - *Verwacht:* het goud blijft bij dezelfde speler.
  - *Feitelijk:* het goud gaat naar iemand anders.
  - Dit is nog latent. Het wordt een echte fout zodra het eerste seizoen uit de tool is afgesloten en daarna iemand de pool verlaat.
- **Voorstel (M):** leg de prijzen vast op het moment van afsluiten, bijvoorbeeld in `seasons.csv` of in een prijzenbestand per seizoen. Of bepaal de pool per seizoen uit de speeldagen van dat seizoen.
- **Zekerheid:** bevestigd op functieniveau.

#### R-07 · hoog · Scorebladen · Een niet-geregistreerde gast als reserve blokkeert de reservenamen én de scorebladen, met een Engelse foutmelding
- **Plaats:**
  - `reserve_assignments.py:84-115`;
  - `manillen_core/reference_adapter.py:108`;
  - `app.py:1891-1905` en `app.py:1912-1939` (Genereer scorebladen bewaart eerst de reservenamen).
- **Reproductie:**
  - *Invoer:* Scorebladen → speeldag met een reserveplaats → "Onbekende Gast" invullen → Bewaar reservenamen.
  - *Verwacht:* de naam wordt bewaard, of een Nederlandse uitleg over wat je moet doen.
  - *Feitelijk:* "Unknown player name or alias: <naam>". Genereer scorebladen gebruikt dezelfde aanroep en mislukt dan met "ERROR: Unknown player name or alias…".
  - Ter vergelijking: een geregistreerde speler die niet in de pool zit, werkt wel. Een naam uit de pool geeft een nette waarschuwing.
- **Voorstel (S–M):**
  - Geef een Nederlandse melding met de oplossing, bijvoorbeeld "Voeg … eerst toe in Beheer > Spelers".
  - Of bied een knop "als gast toevoegen" aan, die de gast toevoegt als actieve speler buiten de pool.
  - Laat het maken van scorebladen niet mislukken op een onbekende naam.
- **Zekerheid:** bevestigd in de UI voor bewaren; voor genereren bevestigd door de code.

#### R-08 · hoog · Robuustheid · Bij ongeldige data is er geen herstelpad: de app weigert te starten en toont alleen Engelse technische meldingen
- **Plaats:**
  - `data_paths.py:60-75` (`validate_active_data` geeft een `RuntimeError`);
  - de import van `app.py` (`REFERENCE_ADAPTER`);
  - de validatie bij elke nieuwe `ReferenceAdapter`.
- **Wat gaat mis:** fail-closed is een bewuste keuze. Maar de app kan zelf ongeldige data maken (R-01, R-02, R-15), en dan is er in de UI geen weg terug. De organisator ziet alleen Engelse tekst, en na een herstart van de NAS draait de container niet meer.
- **Reproductie:** zie R-01 en R-02; daarna `shiny run` → exitcode 1.
- **Voorstel (M):** valideer vóór het schrijven, op een tijdelijke kopie, in plaats van erna. Laat de app bij ongeldige data starten in een veilige modus, met een Nederlandse uitleg van wat er mis is (bestand en rij) en de stap om terug te draaien (`data_versions.py`).
- **Zekerheid:** bevestigd.

### Middel

#### R-09 · middel · Scores · Een oud concept op het ene toestel overschrijft een nieuwere score van een ander toestel
- **Plaats:** `www/score_entry.js:89-110` (`restoreDrafts`). Concepten worden per datum bewaard, zonder vervaldatum (`:13-35`).
- **Reproductie:**
  - *Invoer:* toestel A typt een score zonder op te slaan. Toestel B slaat voor hetzelfde spel een andere score op. Daarna herlaadt A.
  - *Verwacht:* A ziet de nieuwe score, of een melding dat er een conflict is.
  - *Feitelijk:* de oude waarde van A staat weer in het veld, met de melding "Niet-opgeslagen scores van dit toestel zijn teruggezet. Vergeet niet op te slaan.". Slaat A op, dan wordt de score van B overschreven.
- **Voorstel (S–M):** bewaar bij elk concept ook de serverwaarde van dat moment. Zet het concept alleen terug als die serverwaarde intussen niet veranderd is; toon anders een conflictmelding. Laat concepten vervallen, bijvoorbeeld na 2 dagen.
- **Zekerheid:** bevestigd met twee browsercontexten.

#### R-10 · middel · Scorebladen · Na het wisselen van speeldag biedt de downloadknop nog het scoreblad van de vorige datum aan
- **Plaats:** `app.py:996` (`scoreblad_path`), `app.py:1878-1888` en `app.py:1941-1960`.
- **Reproductie:**
  - *Invoer:* Scorebladen → speeldag A → Genereer → speeldag B kiezen.
  - *Verwacht:* geen download, of de download van B.
  - *Feitelijk:* "Gemaakt: scorebladen<A>.xlsx" blijft staan en Download levert het bestand van A.
- **Voorstel (S):** koppel het pad van het gegenereerde bestand aan de datum, of wis het bij elke datumwissel.
- **Zekerheid:** bevestigd in de UI.

#### R-11 · middel · Speeldag · Zolang er al een locatie gekozen is, kun je geen nieuwe locatie typen
- **Plaats:** `app.py:835-847` (`play_location`), en ook `app.py:1731-1741` (locatie wijzigen).
- **Wat gaat mis:** selectize blokkeert typen zolang er een waarde gekozen is; je moet eerst Backspace drukken. Na bewaren blijft bovendien de vorige locatie geselecteerd.
- **Reproductie:**
  - *Invoer:* kies een bestaande locatie → klik in het veld → typ "Testzaal" → Enter.
  - *Verwacht:* er komt een nieuwe locatie.
  - *Feitelijk:* er verschijnt geen tekst. De oude locatie blijft staan en wordt zo bewaard. In een leeg veld typen werkt wel.
- **Voorstel (S):** voeg een wisknop toe (de selectize-plugin `clear_button`) of maak het veld leeg na bewaren. Of pas de hint aan: "wis eerst de huidige locatie".
- **Zekerheid:** bevestigd in de UI.

#### R-12 · middel · Namen · Namen die alleen in accenten verschillen worden allebei aanvaard; links breken en publiceren kan blokkeren
- **Plaats:**
  - `manillen_core/reference_helpers.py:16-18` (accenten worden niet genegeerd);
  - `manillen_core/registry_admin.py:82` (`_clean_name`);
  - `generate_static_snapshot.py:564` ("Player profile slug collision").
  - `README.md:220` zegt dat "accenten tellen niet".
- **Reproductie:**
  - *Invoer:* Beheer → "Rene Test" en "René Test" toevoegen.
  - *Verwacht:* de tweede naam wordt geweigerd als dubbel.
  - *Feitelijk:*
    - Beide namen worden aanvaard.
    - De snapshot maakt geen route voor de gedeelde slug, dus naamlinks in tabellen geven "Speler niet gevonden".
    - Wordt daarna een van beide hernoemd, dan botst een alias met een slug: de snapshot mislukt en publiceren kan niet meer. De publicatiecontrole meldt dan een internetprobleem (zie R-18).
- **Voorstel (S–M):**
  - Negeer accenten bij de controle op dubbele namen (NFKD, combinerende tekens weg), net zoals bij de slug.
  - Laat een botsing tussen alias en slug geen exception geven: sla de aliasroute over en meld het.
  - Zet de README recht.
- **Zekerheid:** bevestigd op functieniveau; het toevoegen ook in de UI.

#### R-13 · middel · Seizoenen · "Seizoen heropenen" kan nooit slagen
- **Plaats:** `manillen_core/season_helpers.py:198-207`, `app.py:1512-1531`.
- **Reproductie:**
  - *Invoer:* Beheer → Nieuw seizoen starten → bevestigen → bij "Afgesloten seizoen heropenen" het vorige seizoen kiezen → Heropen.
  - *Verwacht:* het seizoen is weer open, bijvoorbeeld na een vergissing.
  - *Feitelijk:* "Heropenen kan niet zolang een opvolgend seizoen actief is." Een afgesloten seizoen bestaat alleen als er al een opvolger actief is, dus de functie weigert altijd. Een per ongeluk gestart seizoen is daardoor niet terug te draaien.
- **Voorstel (S):** sta heropenen toe zolang het volgende seizoen nog geen speeldagen heeft; verwijder dat lege seizoen dan of zet het terug. Leg in de andere gevallen uit wat wel kan.
- **Zekerheid:** bevestigd in de UI.

#### R-14 · middel · Namen, Beveiliging · Spelersnamen worden te weinig gecontroleerd: `</script>` breekt de spelerskiezer, en formules worden aanvaard
- **Plaats:** `app.py:580-659` (`json.dumps` in een inline `<script>`), `manillen_core/registry_admin.py:82`.
- **Context:** alleen wie toegang heeft tot de beheer-app (LAN of Tailscale) kan namen invoeren.
- **Reproductie:**
  - *Invoer:* Beheer → speler "Test</script><img src=x>" toevoegen → Speeldag openen.
  - *Verwacht:* de naam wordt geweigerd, of veilig getoond.
  - *Feitelijk:* JavaScript-fouten ("Invalid or unexpected token"), 0 spelers in de kiezer, zodat Speeldag onbruikbaar is, en het `<img>`-element komt in de pagina terecht.
  - Ook een naam als "=1+1" wordt aanvaard. In het Excel-scoreblad kan zo'n waarde als formule worden geschreven; dat is niet getest.
- **Voorstel (S):** escape `<`, `>` en `&` in de JSON (als `<` enzovoort), of geef de lijst door via een data-attribuut. Weiger `<` en `>` in namen, en namen die beginnen met `=`, `+`, `-` of `@`.
- **Zekerheid:** bevestigd in de UI; het formuleprobleem in Excel is een vermoeden.

#### R-15 · middel · Data · Belangrijke schrijfacties zijn niet atomisch en schrijven meerdere bestanden na elkaar
- **Plaats:**
  - `manillen_functions.py:392` (`pairings.csv` wordt geopend met `'w'`);
  - `manillen_functions.py:114` (de geschiedenis wordt aangevuld);
  - `manillen_functions.py:411-474` (verwijderen);
  - `score_functions.py:141` en `:213`;
  - `reserve_assignments.py:115`.
- **Wat gaat mis:**
  - Valt de stroom uit of herstart de container tijdens het schrijven, dan kan er een afgekapt CSV-bestand achterblijven (met de gevolgen van R-08).
  - `update_pairs_in_csv` schrijft eerst de paartellingen en dan de geschiedenis. Mislukt de tweede stap, dan zijn de tellingen verhoogd zonder dat er een speeldag is.
- **Voorstel (M):** gebruik overal het patroon dat al bestaat in `registry_admin` en `season_helpers`: eerst een tijdelijk bestand, dan `os.replace`. Bij meerdere bestanden: eerst alles als tijdelijk bestand schrijven, dan valideren, dan vervangen.
- **Zekerheid:** vermoeden; volgt uit de code, niet gereproduceerd.

#### R-16 · middel · Publieke site · Medailles en de rode lantaarn in de tussenstand worden per rijnummer toegekend, ook aan reservespelers
- **Plaats:** `site/app.js:472-489`.
- **Reproductie:**
  - *Invoer:* Tussenstand → speeldag 2026-09-19 (voorbeelddata).
  - *Verwacht:* dezelfde regels als bij de seizoensprijzen, die alleen naar poolspelers gaan.
  - *Feitelijk:* twee reservespelers ("Naam*") krijgen een medaille-emoji. De lantaarn gaat naar de laatste rij met gespeelde spellen, ongeacht status of aantal spellen.
- **Voorstel (S):** sla reserves, en wie niet meedingt, over bij het toekennen van de emoji's. Of sta het bewust alleen in de dagstand toe en vermeld dat op de pagina. Hier is een beslissing nodig.
- **Zekerheid:** bevestigd in de gebouwde site.

#### R-17 · middel · Prijzen, Onderhoud · De legacyprijzen gebruiken hardgecodeerde naamvertalingen en een losse naamheuristiek
- **Plaats:** `manillen_core/season_helpers.py:228-243` (`_canonical_player`).
- **Wat gaat mis:**
  - Voor drie specifieke spelers staat een naamvertaling in de code.
  - Een heuristiek laat het laatste woord van een naam weg. Een nieuwe speler met dezelfde voornaam kan zo historische prijzen erven.
  - Persoonsnamen staan daardoor in publieke code, en dit past niet bij de regel "geen fuzzy matching".
- **Voorstel (S–M):** zet deze koppelingen als aliassen in `player_aliases.csv` (bron "legacy") en verwijder de heuristiek. Los R-05 meteen mee op.
- **Zekerheid:** bevestigd door de code.

#### R-18 · middel · Meldingen · Foutmeldingen zijn Engels, technisch of misleidend
- **Plaats:** onder meer `data_paths.py:75`, `app.py:1939`, `manillen_core/reference_adapter.py:108`, `app.py:1562-1566`, `app.py:1016-1025` met `:253-257`, en de tooltip van het datumveld.
- **Voorbeelden:**
  - "Active data version failed validation: …";
  - "ERROR: Invalid table number 5 in history";
  - "Unknown player name or alias";
  - de tooltip "Date format: yyyy-mm-dd";
  - "GitHub-publicatie mislukt door een onverwachte fout.", getoond bij elke fout die niet van GitHub komt;
  - "Controleer de internetverbinding van de NAS.", ook als de lokale snapshot mislukt (bijvoorbeeld door R-12);
  - "GITHUB_TOKEN ontbreekt" is wel Nederlands, maar technisch.
- **Voorstel (S–M):** vertaal bekende fouten naar Nederlandse meldingen die zeggen wat je moet doen. Maak onderscheid tussen "de lokale gegevens kloppen niet" en "GitHub is niet bereikbaar".
- **Zekerheid:** de eerste vier zijn bevestigd in de UI. Dat de internetmelding ook bij een lokale fout verschijnt, is een vermoeden op basis van de code.

#### R-19 · middel · Tests · Er is geen CI-testrun, en de entrypoint-tests worden lokaal stil overgeslagen
- **Plaats:** `.github/workflows/` (bevat alleen `deploy-pages.yml` en `publish-mirror.yml`), `tests/test_deployment_startup.py:9-18`.
- **Wat gaat mis:**
  - Tests draaien alleen als iemand ze lokaal start.
  - Hier vindt `shutil.which("git")` een MSYS2-git (`/ucrt64`). Daardoor wordt Git Bash niet gevonden en worden 2 tests overgeslagen ("skipped").
  - Staat Git voor Windows vooraan in `PATH`, dan slagen ze (3/3).
- **Voorstel (S):** voeg een workflow `tests.yml` toe die `pytest` draait op ubuntu, bij elke push en pull request. Laat de test Git Bash ook op de standaardlocatie zoeken, en maak het overslaan zichtbaar.
- **Zekerheid:** bevestigd.

#### R-20 · middel · Deployment · De afhankelijkheden zijn niet vastgepind; elke herinstallatie op de NAS haalt de nieuwste Shiny binnen
- **Plaats:** `requirements.txt:1-2`, `Dockerfile:1` en `:9`, `docker-compose.yml:8` (`pull_policy: build`).
- **Wat gaat mis:** de app leunt op specifiek Shiny-gedrag: outputs in verborgen tabbladen worden opgeschort, en hij gebruikt `name in input` en `update_navset`. Een nieuwe hoofdversie kan de beheer-app breken bij de volgende herinstallatie op de NAS, zonder dat er code is veranderd.
- **Voorstel (S):** pin de geteste versies (shiny 1.7.0, openpyxl 3.1.5, htmltools 0.7.0) en de tag van de basisimage. Upgrade bewust en met tests.
- **Zekerheid:** de configuratie is bevestigd; dat een upgrade de app breekt, is een vermoeden.

### Laag

#### R-21 · laag · Publicatie · `publish-mirror.yml` heeft geen concurrency-groep
- **Plaats:** `.github/workflows/publish-mirror.yml`.
- **Wat gaat mis:** twee publicaties kort na elkaar starten twee runs die allebei naar `docs/` pushen. Dan mislukt één push, of komt een oudere snapshot als laatste binnen.
- **Voorstel (S):** voeg `concurrency: { group: publish-mirror, cancel-in-progress: false }` toe.
- **Zekerheid:** vermoeden; de workflows zijn volgens de afspraken niet gestart.

#### R-22 · laag · Beveiliging · De container draait als root en zonder healthcheck, en de app heeft geen authenticatie
- **Plaats:** `Dockerfile` (geen `USER` en geen `HEALTHCHECK`), `docker-compose.yml:11-12`.
- **Wat gaat mis:** de toegang hangt volledig af van LAN of Tailscale (`README.md:267`). Wie de poort bereikt, kan data wijzigen en publiceren.
- **Voorstel (M):** gebruik een gebruiker zonder rootrechten (let op de rechten van het NAS-volume), voeg een `HEALTHCHECK` toe, en zet eventueel basisauthenticatie op een reverse proxy.
- **Zekerheid:** bevestigd in de configuratie.

#### R-23 · laag · Scores · Scores zonder 101 punten worden zonder bevestiging bewaard
- **Plaats:** `www/score_entry.js:48-49` (geeft alleen een waarschuwing), `app.py:1594-1666`.
- **Reproductie:**
  - *Invoer:* 10–5 invullen → Opslaan.
  - *Verwacht:* een vraag om bevestiging, omdat geen van beide scores 101 haalt.
  - *Feitelijk:* "1 spel opgeslagen". Een tikfout zoals 10 in plaats van 101 gaat zo ongemerkt mee.
- **Voorstel (S):** vraag één keer om bevestiging bij spellen zonder 101.
- **Zekerheid:** bevestigd in de UI.

#### R-24 · laag · Speeldag · In het datumveld zet Escape een getypte datum terug, en een leeg veld valt terug op de serverdatum
- **Plaats:** `app.py:834`, `app.py:1388-1404`, `manillen_functions.py:99-100`.
- **Wat gaat mis:**
  - Escape herstelt de vorige datum zonder melding; zo werkt de datepicker standaard.
  - Een leeg datumveld geeft "None" in de melding, en de speeldag krijgt `date.today()` van de container. Dat is UTC, tenzij er een tijdzone is ingesteld.
- **Voorstel (S):** maak de datum verplicht (knop uitgeschakeld zolang het veld leeg is) en stel de tijdzone expliciet in. Het bevestigingsvenster toont de gekozen datum al.
- **Zekerheid:** het gedrag van Escape is bevestigd in de UI; het lege veld is een vermoeden op basis van de code.

#### R-25 · laag · Speeldag (UX) · Kleine punten
- "Beste indeling (score 0)": de score is het hoogste aantal keer dat twee tafelgenoten al samen speelden. Voor een organisator is dat onduidelijk; beter is bijvoorbeeld "niemand speelde al samen" of "max. 2× samen".
- "3 reserve nodig" moet "3 reserves nodig" zijn. Bij 1, 2 of 5 spelers verschijnt de uitleg pas na "Genereer".
- Na "Locatie wijzigen" in Beheer verschijnt geen bevestiging (`app.py:1775`).
- In het bevestigingsvenster wordt de locatie dubbel ge-escaped (`app.py:1365`: `html.escape` binnen `ui.p`). Een "&" verschijnt dan als "&amp;"; dit is een vermoeden op basis van de code.
- Op desktop (1280 px) blijft Speeldag een smalle kolom, met de rechterhelft leeg. De indeling zou naast het formulier kunnen staan.
- **Voorstel (S):** pas de teksten aan, en gebruik vanaf ongeveer 992 px twee kolommen.
- **Zekerheid:** bevestigd in de UI, behalve de dubbele escaping.

#### R-26 · laag · Publieke site (mobiel) · Hoge kop en verborgen saldokolom
- **Plaats:** `site/index.html`, `site/styles.css`.
- **Wat gaat mis:** op 390 px begint de tabel pas op ongeveer 494 px van de 844 px schermhoogte. Voor, Tegen en Saldo zie je alleen door horizontaal te scrollen in de tabel, en niets wijst daarop.
- **Voorstel (S):** maak de kop kleiner op mobiel, of toon de slogan alleen op de startpagina. Maak de eerste kolommen sticky, of verberg Voor en Tegen onder ongeveer 480 px.
- **Zekerheid:** bevestigd met screenshots.

#### R-27 · laag · Beheer-app (toegankelijkheid) · Er is geen `<main>`-landmark en geen `<h1>`
- **Plaats:** `app.py` (opbouw van de pagina).
- **Wat gaat mis:** axe meldt op elk tabblad, in licht en donker: `landmark-one-main`, `page-has-heading-one` en `region` (moderate). Er zijn geen contrastfouten.
- **Schijnmeldingen:** de eigen controle op tikdoelen meldde nog twee elementen, maar die zijn in orde:
  - het selectize-invoerveld (24 px hoog) zit in een veld van 44 px;
  - het selectievakje "In de pool" (15 px) heeft een label van 44 px.
- **Voorstel (S):** zet de inhoud in `<main>` en maak van de tabtitel een `<h1>`.
- **Zekerheid:** bevestigd met axe.

#### R-28 · laag · Publieke site · Het donkere thema kan eerst licht flitsen, en het manifest wordt zonder cache-busting geladen
- **Plaats:** `site/index.html` (geen themascript in `<head>`; `app.js` is een module), `site/app.js:1120`.
- **Wat gaat mis:**
  - Zonder `app.js` blijft de pagina licht, ook als "donker" is opgeslagen. Zolang het module-script nog niet gedraaid heeft, ziet een bezoeker dus het lichte thema. Het commentaar in `app.py:76-77` beweert het tegendeel.
  - `manifest.json` wordt zonder `?v=` geladen, en GitHub Pages cachet bestanden 10 minuten.
- **Voorstel (S):** zet het themascript van de beheer-app ook in `site/index.html`, en haal `manifest.json` op met `cache: "no-cache"`.
- **Zekerheid:** het mechanisme is bevestigd; de flits zelf is niet waargenomen.

#### R-29 · laag · Efficiëntie · Elke nieuwe `ReferenceAdapter` valideert de hele versie opnieuw
- **Plaats:** `manillen_core/reference_adapter.py:55`.
- **Wat gaat mis:** één snapshot maakt ongeveer 54 adapters aan (3,3 ms per stuk), samen 0,22 s. Dat groeit mee met het aantal speeldagen en de hoeveelheid data, en het gebeurt ook bij elke actie in de UI.
- **Voorstel (S):** cache de validatie per pad en wijzigingstijd (of hash), en valideer alleen opnieuw na een wijziging.
- **Zekerheid:** bevestigd door meting.

#### R-30 · laag · Onderhoud · Kandidaten om op te ruimen
- **Dubbele code:**
  - `_score_date` bestaat twee keer: `score_functions.py:45` en `manillen_core/score_helpers.py:44`.
  - `build_static_site.py` en `publish_mirror.py` hebben bijna dezelfde CLI.
- **Dode code:**
  - `DEFAULT_SCORES_FILE` (`manillen_core/score_helpers.py:20`) wijst naar een map die niet bestaat.
  - Er staan nog `try/except ImportError`-shims.
  - `data_paths.py:68-71` bevat overbodige `return`s.
- **Verouderd:** `rename_player.py` is vervangen door de UI. Het is riskant zolang de container draait, want de app blijft dan naar de oude versie schrijven.
- **Back-upbestand in git:** `data/pairings_history.csv.bak-pre-seasons` wordt meegetrackt.
- **Reserves op twee manieren herkend:** met `startswith("reserve ")` in `manillen_functions.py:311` en in `generate_static_snapshot.py:192` en `:227`, en elders met `is_reserve_reference`.
- **Legacy:** `load_pair_counts` (`manillen_functions.py:84`) overschrijft een eerdere rij voor hetzelfde paar, in plaats van de tellingen op te tellen.
- **Encoding:** `_read_legacy_players` (`manillen_core/reference_adapter.py:20`) leest met `utf-8` in plaats van `utf-8-sig`, waardoor een BOM uit Excel misgaat.
- **Voorstel:** per punt omvang S.
- **Zekerheid:** bevestigd door de code.

#### R-31 · laag · Documentatie · De README spreekt zichzelf tegen
- `README.md:14` zegt dat de NAS sinds 2026-12-02 op een ID-versie draait. `README.md:194` zegt: "Niet op de echte NAS-datastore toepassen … Productieactivatie blijft geblokkeerd".
- `README.md:220`: "accenten tellen niet" klopt niet (zie R-12).
- `app.py:76-77`: het commentaar over het themascript van de publieke site klopt niet (zie R-28).
- **Voorstel (S):** werk de README bij samen met de fixes.
- **Zekerheid:** bevestigd.

## Wat goed zit

### Publieke site
- **Snel:** Lighthouse 99–100 en 26 KiB.
- **Toegankelijk:** axe vindt geen overtredingen en Lighthouse geeft 100 voor toegankelijkheid.
- **Responsief:** geen overloop op 360–1280 px, tikdoelen van minstens 44 px en invoertekst van minstens 16 px, in licht en donker. Op desktop wordt de breedte benut (vier tafels naast elkaar).
- **Veilig en privé:**
  - alle tekst gaat via `textContent`;
  - de site heeft `noindex`;
  - PlayerID's staan alleen in bestandsnamen.
- **Navigatie werkt:**
  - routes en filters staan in de URL;
  - profielen openen via naam, via een oude ID-link en via een alias, met doorverwijzing naar de naam-URL;
  - een datumlink opent Speeldagen;
  - de terugknop en de themakeuze werken.

### Beheer-app
- Het overzicht "Vandaag" is duidelijk en toont de stappen.
- Bij 1, 2 of 5 spelers volgt een heldere Nederlandse uitleg.
- De tafelverdeling is deterministisch en snel.
- Scores invoeren is goed doordacht voor mobiel:
  - controle tijdens het typen;
  - gelijke scores worden ook door de server geweigerd;
  - je kunt een deel opslaan;
  - concepten worden bewaard;
  - tafelknoppen en een vaste opslaanbalk.
- Geen overloop op 360–1280 px, in beide thema's, en het contrast is in orde.

### Data
- Schrijfacties met validatie en herstel zijn atomisch in `registry_admin`, `set_playday_location`, `seasons.csv` en het manifest.
- De pijplijn voor backup, staging en activering werkt met hashes.
- Dubbele namen die alleen in hoofdletters of spaties verschillen, worden geweigerd.
- Hernoemen bewaart de oude naam als alias.
- De entrypoint vult alleen ontbrekende bestanden aan (3/3 tests geslaagd).

### Beveiliging
- Het token komt alleen uit de omgeving en verschijnt nooit in een melding.
- Een publicatie bevat alleen afgeleide JSON, met een controle op de paden.
- Publiceren zonder token geeft een nette melding, en de opgeslagen scores blijven staan.

### Tests
- 179 tests slagen in ongeveer 20 s.

## Voorgestelde volgorde

1. **Ongeldige versies voorkomen:** R-02 en R-01, samen met R-08.
   - Controleer de datum bij bewaren.
   - Verwijder als één transactie, of weiger.
   - Valideer vóór het schrijven.
   - Geef een Nederlands herstelpad.
   - Voeg regressietests toe.
2. **Goedkope vangnetten:**
   - R-20 (S): versies vastpinnen, zodat een herinstallatie niets onverwachts breekt.
   - R-19 (S): een CI-testrun.
3. **R-03 (S):** reservenamen niet meer via publiceren bewaren.
4. **Blokkades op de speelavond:** R-04 (scorebladen voor 5 of meer tafels) en R-07 (gasten als reserve).
5. **Prijzen:** R-05, R-17 en R-06. Koppel prijzen via ID's en aliassen, en leg ze vast bij het afsluiten van een seizoen.
6. **Overige middel-punten:** R-09, R-10, R-11, R-12, R-13, R-14, R-15.
7. **De rest:** R-16, R-18 en de punten met ernst laag. Werk de README bij samen met elke fix.

## Wat niet gecontroleerd kon worden

- **De NAS en de echte `data/`:** volgens de afspraken uitgesloten. Alles draaide op kopieën van `preview_data/`, dus het gedrag met echte aantallen is niet gemeten.
- **Docker:** build, run, rechten, healthcheck en herinstallatie op de NAS zijn niet uitgevoerd. De entrypoint is alleen gecontroleerd met de pytest-tests (via Git Bash).
- **GitHub-publicatie en workflows** (`publish-mirror`, `deploy-pages`): niet gestart. Alleen het pad zonder token is geoefend; R-21 is daarom een vermoeden.
- **De live productiesite:** niet geopend, om geen echte namen te verwerken.
  - Lighthouse draaide alleen-lezend op de publieke preview-site.
  - Op de lokaal gebouwde site lukte Lighthouse niet, omdat de lokale server de verbindingen verbrak.
- **Echte toestellen** (iOS Safari, Android Chrome), touch-emulatie en schermlezers: niet getest. Alleen Chromium met verschillende viewportbreedtes, en axe.
- **Twee toestellen die tegelijk op de server opslaan:** niet getest; alleen het scenario met concepten (R-09).
- **Het afgedrukte Excel-scoreblad en de opmaak ervan:** niet bekeken.
- **Twee keer op dezelfde datum bewaren in de legacyvorm:** alleen op functieniveau getest (R-02).
