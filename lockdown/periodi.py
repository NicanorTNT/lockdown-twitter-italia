"""Periodi coperti dai dati. Fuori da questi intervalli non è stato raccolto nulla."""
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

ROMA = ZoneInfo("Europe/Rome")


def _utc(*parti):
    return datetime(*parti, tzinfo=UTC)


# Inizio e fine in UTC, minuto finale compreso
PERIODI = {
    "P0": (_utc(2019, 12, 3, 22, 25), _utc(2019, 12, 4, 8, 2)),
    "P1": (_utc(2020, 3, 9, 16, 22), _utc(2020, 3, 12, 19, 20)),
    "P2": (_utc(2020, 3, 18, 17, 24), _utc(2020, 3, 20, 20, 47)),
    "P3": (_utc(2020, 3, 22, 19, 19), _utc(2020, 3, 24, 11, 9)),
    "P4": (_utc(2020, 3, 26, 9, 47), _utc(2020, 3, 27, 9, 0)),
    "P5": (_utc(2020, 3, 27, 21, 44), _utc(2020, 3, 29, 19, 40)),
    "P6": (_utc(2020, 4, 1, 22, 15), _utc(2020, 4, 4, 16, 57)),
    "P7": (_utc(2020, 4, 7, 22, 16), _utc(2020, 4, 8, 20, 36)),
}

GIORNI_COMPLETI = [date(2020, 3, g) for g in (10, 11, 19, 23, 28)] + [date(2020, 4, g) for g in (2, 3)]
GIORNI_BOLLETTINO = [date(2020, 3, g) for g in (9, 10, 11, 12, 19, 20, 23, 26, 28, 29)] + [
    date(2020, 4, g) for g in (2, 3, 4, 8)
]


def fine_esclusa(periodo):
    return PERIODI[periodo][1] + timedelta(minutes=1)


def periodo_di(istante):
    for nome, (inizio, _) in PERIODI.items():
        if inizio <= istante < fine_esclusa(nome):
            return nome
    return None


def ore_complete(periodo):
    """Ore italiane (senza fuso) coperte dal primo all'ultimo minuto."""
    inizio, fine = PERIODI[periodo][0], fine_esclusa(periodo)
    ora = inizio.replace(minute=0)
    if ora < inizio:
        ora += timedelta(hours=1)
    ore = []
    while ora + timedelta(hours=1) <= fine:
        ore.append(ora.astimezone(ROMA).replace(tzinfo=None))
        ora += timedelta(hours=1)
    return ore
