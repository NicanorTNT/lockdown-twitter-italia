import json
import re

import numpy as np
import pytest

from lockdown import emozioni as e
from lockdown.db import connetti


def test_il_campione_e_riproducibile_e_uguale_per_giorno(esempio):
    con = connetti(f"'{esempio.as_posix()}'")
    righe = e.campione(con, 35)
    assert [r["riga"] for r in righe] == list(range(1, 36)) and e.campione(con, 35) == righe
    assert len({r["testo"] for r in righe}) <= len(righe)


def test_la_pagina_da_ricontrollare_non_mostra_le_risposte_gia_date(tmp_path):
    tweet = [[i, "1", f"tweet {i}"] for i in range(1, 41)]
    (tmp_path / "campione.json").write_text(json.dumps(tweet), "utf-8")
    risposte = "".join(f"{i};{'gioia' if i <= 10 else 'nessuna'}\n" for i in range(1, 41))
    (tmp_path / "etichetta.csv").write_text("riga;risposta\n" + risposte, "utf-8")
    pagina = e.ricontrolla(tmp_path, 20).read_text("utf-8")
    scelti = json.loads(re.search(r"^const T=(.*);$", pagina, re.M)[1])
    assert len(scelti) == 20 and sum(riga <= 10 for riga, _ in scelti) == 5 and all(len(t) == 2 for t in scelti)
    assert [r[0] for r in json.loads(re.search(r"^const S=(.*);$", pagina, re.M)[1])] == e.CLASSI
    assert "__" not in re.sub(r"^const T=.*$", "", pagina, flags=re.M)
    with pytest.raises(SystemExit):
        e.ricontrolla(tmp_path, 20)


def test_i_tasti_delle_emozioni_sono_diversi():
    assert len({tasto for _, _, tasto in e.DOMANDA["risposte"]}) == 5


def test_il_dizionario_si_astiene_quando_non_sa_o_e_in_parita(tmp_path):
    file = tmp_path / "elita.txt"
    file.write_text("triste, tristezza, 1\nfesta, gioia, 1\nfesta, amore, 1\nfesta, paura, 0\nmostro, paura, 1\n"
                    "mostro, sorpresa, 1\n😡, rabbia, 1\n", "utf-8")
    testi = ["Che tristi giornate", "Festa! E un mostro", "due feste e un mostro", "niente", "😡😡", "festa, evviva"]
    esito = e.con_elita(testi, e.leggi_elita(file))
    assert esito == ["tristezza", "nessuna", "nessuna", "nessuna", "rabbia", "gioia"]


def test_f1_su_un_caso_contato_a_mano():
    vere, date = np.array([0, 0, 0, 4, 4]), np.array([0, 0, 2, 0, 4])
    assert e.f1(vere, date, 0) == pytest.approx((2 / 3, 2 / 3, 2 / 3))
    assert e.f1(vere, date, 1) == (0, 0, 0)


def test_la_soglia_fa_astenere_il_modello_dove_e_insicuro():
    caso = np.random.default_rng(1)
    vere = caso.integers(0, 5, 400)
    probabilita = np.full((400, 4), 0.2)
    probabilita[np.arange(400), np.where(vere < 4, vere, 0)] = np.where(vere < 4, 0.9, 0.4)
    date, soglie = e.con_soglia(vere, probabilita)
    assert (date == vere).all() and all(0.4 < s <= 0.9 for s in soglie)


def test_la_misura_segnala_che_cosa_si_puo_pubblicare():
    vere = np.array([0, 1, 2, 3, 4] * 40)
    righe = e.misura(vere, {"giusto": vere, "sempre_gioia": np.full(200, 2)}, prove=200)
    assert all(r["pubblicabile"] and r["basso"] == r["alto"] == 1 for r in righe[:4])
    assert [r["pubblicabile"] for r in righe[4:]] == [False] * 4 and righe[6]["richiamo"] == 1
    assert righe[6]["f1"] == pytest.approx(1 / 3)
    assert righe[6]["basso"] < righe[6]["f1"] < righe[6]["alto"]


def test_il_confronto_tra_lettori_conta_chi_vede_emozioni():
    uno = {"1": "nessuna", "2": "gioia", "3": "nessuna", "4": "rabbia", "5": "gioia"}
    due = {"1": "gioia", "2": "gioia", "3": "nessuna", "4": "paura"}
    esito, diverse = e.confronta_lettori(uno, due)
    assert (esito["letti"], esito["uguali"]) == (4, 2)
    assert (esito["con_emozione_primo"], esito["con_emozione_secondo"]) == (2, 3)
    assert [d[0] for d in diverse] == ["1", "4"]
