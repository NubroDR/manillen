"""Explain datastore problems in Dutch for the organiser.

The validator and the manifest reader raise short English messages that name
a file and a row. ``explain_data_problem`` turns them into a Dutch sentence and
says whether ``repair_data.py`` can repair the problem. ``dutch_error`` gives a
one-line Dutch message for errors during normal use of the beheer-app.
"""

import re

from manillen_core.safe_write import DataWriteError


REPAIRABLE = "repair"
MANUAL = "manual"

_ENTITY_FILES = {"player": "players.csv", "location": "locations.csv"}
_ALIAS_FILES = {"player": "player_aliases.csv", "location": "location_aliases.csv"}
_ENTITY_LABELS = {"player": "speler", "location": "locatie"}

# (pattern, Dutch text with named groups, kind)
_PATTERNS = [
    (r"Duplicate table in pairing row (?P<row>\d+)",
     "pairings_history.csv, rij {row}: hetzelfde tafelnummer staat twee keer op één datum. "
     "Dit ontstaat als een speeldag twee keer op dezelfde datum bewaard is.", REPAIRABLE),
    (r"Score row has no matching table in row (?P<row>\d+)",
     "scores_history.csv, rij {row}: een score hoort bij een tafel die niet (meer) bestaat. "
     "Dit ontstaat als een speeldag met scores verwijderd is.", REPAIRABLE),
    (r"Invalid reserve assignment in row (?P<row>\d+)",
     "reserve_assignments.csv, rij {row}: een reservenaam hoort bij een reserveplaats die niet "
     "(meer) bestaat, staat dubbel, of verwijst naar een onbekende speler.", REPAIRABLE),
    (r"Score uses an unassigned reserve slot in scores_history\.csv row (?P<row>\d+)",
     "scores_history.csv, rij {row}: een score gebruikt een reserveplaats die op die speeldag "
     "niet bestaat.", REPAIRABLE),
    (r"Reserve slot exceeds table count on (?P<date>[\d-]+)",
     "pairings_history.csv: op {date} is een reservenummer hoger dan het aantal tafels.", MANUAL),
    (r"More than one reserve in pairing row (?P<row>\d+)",
     "pairings_history.csv, rij {row}: er zit meer dan één reserve aan één tafel.", MANUAL),
    (r"Missing playday field in pairing row (?P<row>\d+)",
     "pairings_history.csv, rij {row}: de datum, het tafelnummer of het seizoen ontbreekt.", MANUAL),
    (r"Unknown location in pairing row (?P<row>\d+)",
     "pairings_history.csv, rij {row}: de locatie bestaat niet in locations.csv.", MANUAL),
    (r"Invalid player-token count in (?P<file>[\w.]+) row (?P<row>\d+)",
     "{file}, rij {row}: het aantal spelers klopt niet.", MANUAL),
    (r"Duplicate player token in (?P<file>[\w.]+) row (?P<row>\d+)",
     "{file}, rij {row}: dezelfde speler staat er twee keer in.", MANUAL),
    (r"Unknown player reference in (?P<file>[\w.]+) row (?P<row>\d+)",
     "{file}, rij {row}: een speler bestaat niet in players.csv.", MANUAL),
    (r"Invalid score in scores_history\.csv row (?P<row>\d+)",
     "scores_history.csv, rij {row}: een score is geen geheel getal vanaf 0.", MANUAL),
    (r"Invalid or duplicate pair in row (?P<row>\d+)",
     "pairings.csv, rij {row}: een paar is ongeldig of staat dubbel.", MANUAL),
    (r"Invalid pair count in row (?P<row>\d+)",
     "pairings.csv, rij {row}: de paartelling is geen geheel getal.", MANUAL),
    (r"Invalid or duplicate (?P<entity>player|location) in row (?P<row>\d+)",
     "{entity_file}, rij {row}: een ongeldige of dubbele ID, of een lege naam.", MANUAL),
    (r"Ambiguous normalized (?P<entity>player|location) name in row (?P<row>\d+)",
     "{entity_file}, rij {row}: twee keer dezelfde {entity_label}snaam.", MANUAL),
    (r"(?:Invalid|Conflicting) (?P<entity>player|location) alias in row (?P<row>\d+)",
     "{alias_file}, rij {row}: een alias is leeg, verwijst naar een onbekende {entity_label} "
     "of naar twee verschillende.", MANUAL),
    (r"Invalid player status in row (?P<row>\d+)",
     "players.csv, rij {row}: PoolMember of Active is niet 0 of 1.", MANUAL),
    (r"Invalid location status in row (?P<row>\d+)",
     "locations.csv, rij {row}: Active is niet 0 of 1.", MANUAL),
    (r"Missing season field in row (?P<row>\d+)",
     "seasons.csv, rij {row}: een veld ontbreekt.", MANUAL),
    (r"Invalid season numbers in row (?P<row>\d+)",
     "seasons.csv, rij {row}: het seizoensnummer of beginjaar is geen getal.", MANUAL),
    (r"Invalid season award in row (?P<row>\d+)",
     "season_awards.csv, rij {row}: een vastgelegde prijs verwijst naar een onbekend seizoen "
     "of een onbekende speler, of staat er twee keer.", MANUAL),
    (r"Unexpected schema in (?P<file>[\w.]+)",
     "{file}: de kolommen zijn niet zoals verwacht.", MANUAL),
    (r"Malformed CSV row in (?P<file>[\w.]+)",
     "{file}: een rij is kapot, bijvoorbeeld afgekapt bij een stroomonderbreking.", MANUAL),
    (r"missing required files: (?P<files>.+)",
     "De actieve gegevensversie mist bestanden: {files}.", MANUAL),
    (r"Active data version is missing or outside the datastore",
     "De map van de actieve gegevensversie ontbreekt.", MANUAL),
    (r"(?:Cannot read|Unsupported) active-version manifest|invalid version ID|"
     r"manifest is not a file",
     "Het bestand active-version.json is onleesbaar of ongeldig.", MANUAL),
    (r"No such file or directory|cannot find the file",
     "Een gegevensbestand ontbreekt.", MANUAL),
]


def explain_data_problem(error):
    """Return {"text", "kind", "technical"} for a startup or validation error."""
    technical = str(error)
    for pattern, text, kind in _PATTERNS:
        match = re.search(pattern, technical)
        if not match:
            continue
        values = match.groupdict()
        entity = values.get("entity")
        if entity:
            values.update(
                entity_file=_ENTITY_FILES[entity],
                alias_file=_ALIAS_FILES[entity],
                entity_label=_ENTITY_LABELS[entity],
            )
        return {"text": text.format(**values), "kind": kind, "technical": technical}
    return {
        "text": "De gegevens zijn ongeldig; de technische melding hieronder zegt waar.",
        "kind": MANUAL,
        "technical": technical,
    }


def dutch_error(error):
    """A one-line Dutch message for an error during normal use."""
    if isinstance(error, DataWriteError):
        return str(error)
    technical = str(error)
    unknown = re.search(r"Unknown (player name or alias|location name or alias): (?P<name>.+)",
                        technical)
    if unknown:
        label = "speler" if unknown.group(1).startswith("player") else "locatie"
        return f"'{unknown.group('name')}' is geen bekende {label}. Voeg die eerst toe in Beheer."
    explained = explain_data_problem(error)
    if explained["text"].startswith("De gegevens zijn ongeldig"):
        return f"Er ging iets mis; er is niets gewijzigd. Technische melding: {technical}"
    return f"Niet bewaard, want dit zou de gegevens ongeldig maken: {explained['text']}"
