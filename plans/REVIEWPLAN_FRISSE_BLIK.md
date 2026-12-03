# Reviewplan: frisse blik op Manillen

Plak dit volledige bestand als eerste bericht in een nieuwe chat. Jij bent daar de **reviewer**: je hebt niet meegebouwd en kijkt onbevangen naar het geheel.

## Jouw opdracht

Beoordeel de hele repository en beide sites op:

1. **Bugs en foute randgevallen** in code en data-afhandeling.
2. **Datarisico's**: kan iets gebruikersdata kwijtraken, half wegschrijven of dubbel tellen?
3. **Efficiëntie**: onnodig werk, trage paden, dubbele code, dode code.
4. **Onderhoudbaarheid**: verwarrende structuur, misleidende namen, ontbrekende of te zwakke tests.
5. **Gebruiksvriendelijkheid (GUI)**: is alles op de beheer-app en de publieke site duidelijk en intuïtief, op gsm én desktop, in licht én donker thema?
6. **Veiligheid en privacy**: geen tokens of privédata in code, logs, UI of publieke JSON.

**Lever bevindingen, geen wijzigingen.** Pas geen code aan, behalve tijdelijke scripts in je eigen scratchmap. Fixes gebeuren later, na akkoord van de eigenaar.

Communiceer in het **Nederlands**.

## Context (lees eerst)

- `README.md`: projectoverzicht, de canonieke context.
- `CLAUDE.md` en `.claude/rules/*.md`: projectregels; `.claude/skills/gui-responsive-review/SKILL.md` en `.claude/skills/manillen-testing/SKILL.md`: gebruik deze skills.
- `plans/IMPLEMENTATIEPLAN_PROFIELEN_IDS_MOBIEL_v3.md` (alle fasen 0–8 zijn uitgevoerd) en `plans/TESTPLAN_ACCEPTATIE_v3.md`: wat bedoeld was en wat al getest is. Lees ze om te weten wat er bedoeld is, niet als bewijs dat het klopt.

Kort:

- **Beheer-app** (`app.py`, Shiny for Python, `www/`): draait in Docker op een NAS, voor de organisator. Tabbladen *Vandaag*, *Speeldag*, *Scorebladen*, *Scores invoeren*, *Beheer* (publiceren, speeldagen incl. locatie, spelers, locaties, seizoenen). Schrijft CSV's.
- **Publieke site** (`site/`, statisch vanilla JS): live op <https://nubrodr.github.io/manillen/>, preview op <https://nubrodr.github.io/manillen-preview/>. Leest alleen afgeleide JSON uit `generate_static_snapshot.py`.
- **Datamodel**: een datastore is óf legacy (naam-CSV's in de root) óf heeft een actieve ID-versie (`active-version.json` → `versions/<id>/`, met `players.csv`, `locations.csv`, aliassen en ID-verwijzingen). Productie draait sinds 2026-12-02 op een ID-versie. Zie `data_paths.py`, `versioned_data.py`, `data_versions.py`, `manillen_core/reference_adapter.py`, `manillen_core/registry_admin.py`.
- **Tafelverdeling**: `manillen_core/table_allocation.py` (lokaal zoeken, herschreven in Fase 8), aangeroepen via `make_groups_greedy` in `manillen_functions.py`.
- **Publicatie**: `github_publish.py` → workflow `publish-mirror.yml` → `docs/` → Pages (`deploy-pages.yml`).

## Harde grenzen

- `data/` is echte gebruikersdata: **niet wijzigen, niet verwijderen, niet publiceren**. Werk altijd op een tijdelijke kopie via `MANILLEN_DATA_DIR`.
- Geen NAS-data, geen productie-acties: niet publiceren, niets pushen naar `main`, niets naar `docs/` of de preview-repository, geen workflows starten.
- Geen afhankelijkheden installeren zonder te vragen.
- Geen namen of persoonsgegevens van spelers in je rapport als dat niet nodig is; de repository is publiek.
- Lees tokens of geheimen nooit uit en toon ze niet.

## Werkwijze

### 1. Oriëntatie (kort)

- Lees README, regels en plannen. Bekijk `git log --oneline -30` en de mappenstructuur.
- Draai de testsuite: `.venv/Scripts/python -m pytest -q tests` (Windows; Git Bash of PowerShell). Noteer resultaat en overgeslagen tests.

### 2. Code-review per gebied

Lees de code zelf, niet alleen de tests. Let per gebied op:

| Gebied | Bestanden | Aandachtspunten |
|---|---|---|
| Data en versies | `data_paths.py`, `versioned_data.py`, `data_versions.py`, `migrate_ids.py`, `stage_ids.py`, `rename_player.py` | atomisch schrijven, validatie, rollback, wat gebeurt er bij een onderbreking halverwege |
| Referenties | `manillen_core/reference_adapter.py`, `reference_helpers.py`, `registry_admin.py` | naamnormalisatie, aliassen, dubbele namen, reserves (`Reserve n` / `RESERVE:n`), herladen na wijziging |
| Speeldag en paren | `manillen_functions.py` (bewaren, verwijderen, locatie, scorebladen), `reserve_assignments.py` | tellingen in `pairings.csv` blijven consistent met `pairings_history.csv`, ook bij fouten en herhaalde klikken |
| Tafelverdeling | `manillen_core/table_allocation.py` | juistheid incrementele berekening, randgevallen (3–8 spelers, veel reserves), determinisme, snelheid bij 40+ spelers |
| Scores en klassement | `score_functions.py`, `manillen_core/score_helpers.py`, `season_helpers.py`, `profile_helpers.py` | gelijke stand, reserves, seizoensovergang, lege data |
| Snapshot en publicatie | `generate_static_snapshot.py`, `build_static_site.py`, `publish_mirror.py`, `github_publish.py`, `.github/workflows/*.yml` | alleen afgeleide JSON, geen privédata, profielroutes (naam-slug, achtervoegsel bij dubbele naam, ID-links), buildId-determinisme |
| Beheer-app | `app.py`, `www/*.js`, `www/manillen.css` | reactieve stromen, foutmeldingen, dubbele klikken, verouderde state na wijzigingen, HTML-escaping van namen |
| Publieke site | `site/app.js`, `site/index.html`, `site/styles.css` | routing, filters, foutafhandeling bij ontbrekende JSON, toegankelijkheid |
| Opstart en deploy | `Dockerfile`, `docker-entrypoint.sh`, `docker-compose.yml`, `.dockerignore` | seed overschrijft nooit data, alle nodige modules in de image |
| AI-instructies | `.claude/` ↔ `.github/`, `sync_ai_instructions.py` | kloppen ze nog met de code? |

### 3. Functioneel uitproberen

**Publieke site lokaal** (publieke testdata, legacy-vorm):

```powershell
.venv/Scripts/python build_static_site.py --data-dir preview_data --output "<nieuwe lege map>"
```

Lokale `http.server`-verbindingen worden op deze pc soms gereset (AdGuard). Serveer de bestanden dan via Playwright `page.route` in plaats van een lokale server. Bekijk ook de live site en de preview (alleen lezen).

**Beheer-app lokaal** op een tijdelijke kopie:

```powershell
Copy-Item preview_data "<tijdelijke map>" -Recurse
$env:MANILLEN_DATA_DIR = "<tijdelijke map>"; $env:GITHUB_TOKEN = ""; .venv/Scripts/python -m shiny run --port 8021 app.py
```

`preview_data` is legacy. Spelers- en locatiebeheer werken alleen met een ID-versie. Maak er een op een tweede tijdelijke kopie, met de pijplijn uit de README (`migrate_ids.py` → voorstel goedkeuren → `stage_ids.py` → `data_versions.py activate`), of kijk hoe `tests/test_data_versions.py::_make_staging` dat doet.

Doorloop minstens deze scenario's en noteer wat onduidelijk of fout gaat:

1. Een speeldag opmaken: spelers kiezen, 1/2/5/7/21 spelers, indeling genereren, alternatief kiezen, bewaren met een nieuwe en een bestaande locatie.
2. Scorebladen maken met reservenamen; scores invoeren (fouten, gelijke score, herladen halverwege, *Opslaan en publiceren* zonder token).
3. Beheer: een speeldag verwijderen, de locatie wijzigen, een speler toevoegen, hernoemen, op inactief zetten, een locatie toevoegen en hernoemen, een nieuw seizoen starten en een seizoen heropenen.
4. Publieke site: elke route, alle filters, een profiel openen via naam, via oude ID-link en via alias; een profieldatum → Speeldagen-filter; terugknop; licht/donker.

### 4. GUI-review (beide sites)

Volg `.claude/skills/gui-responsive-review/SKILL.md`. Minstens op **360, 375, 390, 768 en 1280 px**, in **licht en donker**:

- geen horizontale overflow op paginaniveau;
- tikdoelen van ongeveer 44×44 px; invoervelden met minstens 16 px tekst;
- leesbaar contrast (axe via `axe-playwright-python`, al geïnstalleerd in `.venv`);
- duidelijkheid voor een niet-technische organisator en voor familieleden die de site bekijken: begrijp je zonder uitleg wat elke knop doet, wat de volgende stap is en wat een score of status betekent?
- consistentie tussen beheer-app en publieke site (kleuren, kop, menu, termen);
- op desktop: wordt de extra breedte goed gebruikt?

Maak screenshots in je scratchmap als bewijs. Vermeld welke breedtes je echt hebt gecontroleerd.

### 5. Efficiëntie

Meet in plaats van te gokken: laadtijd en grootte van de publieke site (Lighthouse kan via `npx lighthouse@12`; blokkeer `*local.adguard.org*`), reactietijd van de beheer-app bij genereren en bewaren, en de snelheid van de tafelverdeling bij 20 en 40 spelers.

## Rapport

Schrijf het resultaat naar `plans/REVIEW_BEVINDINGEN.md` (zonder spelersnamen) en vat het samen in de chat.

Per bevinding:

- **ID** (R-01, R-02, …) en **ernst**: *kritiek* (dataverlies, privacy, crash), *hoog* (foute resultaten, blokkerende UX), *middel*, *laag* (kleine verbetering of stijl);
- **gebied** en **plaats** (`bestand:regel` of scherm en breedte);
- **wat er misgaat** en **hoe je het reproduceert** (concreet: invoer → verwacht → feitelijk);
- **voorstel** voor de oplossing en de geschatte omvang (S/M/L);
- **zekerheid**: *bevestigd* (gereproduceerd of in code aangetoond) of *vermoeden*.

Sorteer op ernst. Sluit af met:

- wat goed zit (kort, zodat dat niet per ongeluk wordt afgebroken);
- een voorgestelde volgorde om de bevindingen op te lossen;
- wat je niet hebt kunnen controleren, en waarom.
