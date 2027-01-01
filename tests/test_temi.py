import numpy as np
import pytest

from lockdown import temi as t
from lockdown.db import connetti


def test_il_vocabolario_tiene_solo_parole_di_molti_account():
    testi = ["la scuola chiude", "la scuola riapre", "scuola chiude chiude"]
    assert t.vocabolario(testi, ["a", "b", "c"], 2) == ["chiude", "scuola"]
    assert t.vocabolario(testi, ["a", "a", "a"], 2) == []


def test_il_campione_scarta_le_altre_lingue_e_i_tweet_corti(esempio, monkeypatch):
    monkeypatch.setattr(t, "GIORNI_COMPLETI", t.GIORNI_COMPLETI[:1])
    con = connetti(f"'{esempio.as_posix()}'")
    testi = {r["testo"] for r in t.campione(con, 100)}
    assert testi and all(len(x.split()) >= 5 for x in testi) and "stasera film e divano come sempre" not in testi


def test_la_coerenza_premia_parole_che_stanno_insieme():
    pytest.importorskip("sklearn")
    testi = ["pane forno"] * 30 + ["gol partita"] * 30 + ["pane gol"] * 5 + ["sole mare"] * 35
    vicine, miste, mai = t.coerenza([["pane", "forno"], ["pane", "gol"], ["forno", "partita"]], testi)
    assert 0 < vicine <= 1 and miste < 0 and mai == -1


def test_la_somiglianza_ignora_l_ordine_dei_temi():
    pytest.importorskip("scipy")
    uno, due = [["a", "b"], ["c", "d"]], [["d", "c"], ["b", "a"]]
    assert t.somiglianza(uno, due) == 1 and t.somiglianza(uno, [["x", "y"], ["z", "w"]]) == 0
    assert t.somiglianza(uno, [["a", "b"]]) == 0.5


def test_varieta():
    assert t.varieta([["a", "b"], ["a", "c"]]) == 0.5


def test_nmf_separa_due_argomenti(monkeypatch):
    pytest.importorskip("sklearn")
    monkeypatch.setattr(t, "TEMI", 2)
    monkeypatch.setattr(t, "PAROLE", 2)
    testi = ["pane forno", "forno pane pane", "gol partita", "partita gol gol", "altro"] * 10
    assegnati, temi = t.con_nmf(testi, None, ["forno", "gol", "pane", "partita"], 1)
    assert {frozenset(x) for x in temi} == {frozenset({"pane", "forno"}), frozenset({"gol", "partita"})}
    assert assegnati[0] == assegnati[1] != assegnati[2] == assegnati[3] and assegnati[4] == -1
    assert np.array_equal(assegnati[:5], assegnati[5:10])


def test_bertopic_non_perde_le_parole_accentate():
    pytest.importorskip("bertopic")
    caso = np.random.default_rng(0)
    testi = ["città sanità contagi"] * 150 + ["partita gol stadio"] * 150
    vettori = np.repeat([[1.0, 0, 0, 0], [0, 1.0, 0, 0]], 150, axis=0) + caso.normal(0, 0.05, (300, 4))
    assegnati, temi = t.con_bertopic(testi, vettori, ["città", "contagi", "gol", "partita", "sanità", "stadio"], 1)
    assert {"città", "sanità"} <= {p for tema in temi for p in tema} and len(assegnati) == 300
