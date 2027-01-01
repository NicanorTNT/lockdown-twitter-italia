from datetime import UTC, datetime

from lockdown.periodi import GIORNI_BOLLETTINO, GIORNI_COMPLETI, ore_complete, periodo_di


def test_periodo_di():
    assert periodo_di(datetime(2020, 3, 9, 20, 30, tzinfo=UTC)) == "P1"
    assert periodo_di(datetime(2020, 3, 15, 12, 0, tzinfo=UTC)) is None


def test_la_notte_del_cambio_ora_non_ha_le_due():
    ore = ore_complete("P5")
    assert datetime(2020, 3, 29, 2) not in ore
    assert datetime(2020, 3, 29, 1) in ore and datetime(2020, 3, 29, 3) in ore


def test_le_ore_parziali_ai_bordi_sono_escluse():
    ore = ore_complete("P1")  # comincia alle 17:22 e finisce alle 20:20 italiane
    assert ore[0] == datetime(2020, 3, 9, 18) and ore[-1] == datetime(2020, 3, 12, 19)


def test_i_giorni_completi_lo_sono_davvero():
    ore = {o for p in ("P1", "P2", "P3", "P4", "P5", "P6", "P7") for o in ore_complete(p)}
    for giorno in GIORNI_COMPLETI:
        presenti = sum(o.date() == giorno for o in ore)
        assert presenti >= 23, giorno  # il 2 aprile comincia alle 00:15
    assert len(GIORNI_BOLLETTINO) == 14
