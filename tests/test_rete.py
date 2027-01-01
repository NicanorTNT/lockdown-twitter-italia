import csv
from datetime import UTC, datetime

import numpy as np
import pytest

from lockdown import rete
from lockdown.db import connetti
from lockdown.privacy import problemi


def due_gruppi(quanti=2000, ponte=0.05, seme=1):
    """Due gruppi di 100 account che si ritwittano quasi solo al loro interno."""
    caso = np.random.default_rng(seme)
    lato = caso.integers(0, 2, quanti)
    altrove = caso.random(quanti) < ponte
    da = lato * 100 + caso.integers(0, 100, quanti)
    a = np.where(altrove, 1 - lato, lato) * 100 + caso.integers(0, 100, quanti)
    return da[da != a], a[da != a]


def test_concentrazione():
    a = np.array([0] * 100 + list(range(1, 100)))  # 100 account, il primo riceve 100 retweet su 199
    esito = rete.concentrazione(a)
    assert esito == {"ritwittati": 100, "quota_1_per_cento": pytest.approx(100 / 199), "account_per_meta": 1}


def test_il_grafo_somma_i_retweet_nelle_due_direzioni():
    g, da, a = rete.grafo(np.array([10, 20, 10]), np.array([20, 10, 30]))
    assert (g.vcount(), g.ecount(), sorted(g.es["weight"])) == (3, 2, [1, 2])
    assert da.max() < 3 and a.max() < 3


def test_la_rete_casuale_conserva_i_retweet_ricevuti():
    da, a = np.arange(1000), np.arange(1000, 2000) % 50 + 1000
    finto_da, finto_a = rete.a_caso(da, a, 1)
    assert (np.bincount(finto_a) == np.bincount(a)).all() and (finto_da == da).all() and (finto_a != a).any()


def test_riconosce_due_gruppi_separati(monkeypatch):
    monkeypatch.setattr(rete, "ACCOUNT_PER_GRUPPO", 50)
    m, _ = rete.misura(*due_gruppi(), semi=3, casuali=2)
    assert m["gruppi_grandi"] == 2 and m["account_nei_grandi"] == pytest.approx(1, abs=0.02)
    assert m["tra_gruppi"] < 0.1 and m["separazione"] > m["separazione_caso"] + 0.2
    assert m["stabilita"] > 0.9


def test_descrive_solo_i_gruppi_grandi():
    gruppo = np.array([0] * 30 + [1] * 25 + [2] * 5)
    da, a = np.array([0, 1, 30, 31, 55]), np.array([1, 30, 31, 32, 56])
    argomenti = np.zeros((5, 9), bool)
    argomenti[0, 0] = True
    righe, legami = rete.descrivi(gruppo, da, a, argomenti, minimo=20)
    assert [(r["gruppo"], r["account"], r["n"], r["covid"], r["interni"]) for r in righe] == [
        ("G1", 30, 2, 0.5, 0.5), ("G2", 25, 2, 0.0, 1.0),
    ]
    assert legami == [{"da": "G1", "a": "G2", "n": 1}, {"da": "G2", "a": "G1", "n": 0}]


def test_il_pubblico_di_un_solo_account_non_e_un_gruppo():
    """Un tweet virale: 40 account ritwittano tutti la stessa persona."""
    gruppo = np.array([0] * 41 + [1] * 30)
    da = np.concatenate([np.arange(1, 41), np.arange(41, 71)])
    a = np.concatenate([np.zeros(40, int), np.arange(70, 40, -1)])
    diversi = da != a
    da, a = da[diversi], a[diversi]
    assert rete.intorno_a_uno(gruppo, da, a)[0] == 1
    righe, _ = rete.descrivi(gruppo, da, a, np.zeros((len(da), 9), bool), minimo=20)
    assert [r["account"] for r in righe] == [30]


def test_il_nucleo_conta_gli_autori_diversi_non_i_retweet():
    da, a = np.array([0, 0, 0, 1, 1, 1, 2]), np.array([5, 6, 7, 5, 5, 5, 5])
    assert rete.nel_nucleo(da, a).tolist() == [True] * 3 + [False] * 4


def test_ignora_chi_ritwitta_se_stesso_e_gli_altri_giorni(con_da):
    def rt(giorno, da, a, id_rt):
        campi = {"tipo": "retweet", "utente": da, "utente_rt": a, "id_rt": id_rt}
        return datetime(2020, 3, giorno, 12, tzinfo=UTC), "coronavirus" if id_rt == 7 else "ciao", campi

    con = con_da(rt(10, "u", "v", 7), rt(10, "z", "v", 8), rt(10, "v", "v", 7), rt(11, "u", "v", 7))
    giorno = datetime(2020, 3, 10).date()
    rete.prepara(con, [giorno])
    da, a, argomenti = rete.estrai(con, giorno)
    assert len(da) == 2 and len(set(a)) == 1 and sorted(argomenti[:, 0]) == [False, True]


def test_il_calcolo_completo_non_scrive_utenti(esempio, tmp_path):
    file = rete.calcola(connetti(f"'{esempio.as_posix()}'"), tmp_path, minimo=5, soglia=1)
    assert [f.stem for f in file] == ["c1_rete", "c2_rete_argomenti", "c3_gruppi", "c3_legami"]
    for f in file:
        assert "inventato_" not in f.read_text("utf-8") and not problemi(f.name, f.read_bytes())
    with open(file[0], encoding="utf-8") as f:
        righe = list(csv.DictReader(f))
    assert len(righe) == 14 and len({(r["rete"], r["n"]) for r in righe}) == 2
    assert not list((rete.DATI / "tmp").glob("rete_*.npz"))
