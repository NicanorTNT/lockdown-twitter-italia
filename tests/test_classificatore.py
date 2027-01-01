import json
from datetime import UTC, datetime

import numpy as np
import pytest

from lockdown import classificatore as c
from lockdown.analisi import RISULTATI
from lockdown.dashboard import leggi

QUOTE = {"filtro": 0.1, "sospetti": 0.1, "altri": 0.8}
POCHI = {"filtro": 2, "sospetti": 3, "altri": 4}


@pytest.fixture
def con(con_da):
    giorno = datetime(2020, 3, 10, 12, tzinfo=UTC)
    frasi = ("il covid numero {}", "in ospedale letto {}", "buongiorno a tutti {}")
    # ogni testo compare due volte, come i tweet copiati
    return con_da(*[(giorno, f.format(k // 2)) for f in frasi for k in range(60)])


def test_prova_ed_esempi_non_hanno_tweet_in_comune(con):
    esito, pesi = c.campione(con, prova=POCHI, esempi=POCHI)
    testi = [t["testo"] for nome in esito for t in esito[nome]]
    assert len(testi) == len(set(testi)) == 18 and sum(pesi.values()) == pytest.approx(1)
    for tweet in esito.values():
        assert {s: sum(t["strato"] == s for t in tweet) for s in c.STRATI} == POCHI
    assert c.campione(con, prova=POCHI, esempi=POCHI)[0] == esito


def test_i_tweet_gia_letti_restano_fuori(con):
    prima = c.campione(con, prova=POCHI, esempi=POCHI)[0]["prova"]
    dopo = c.campione(con, [t["id"] for t in prima], [t["testo"] for t in prima], POCHI, POCHI)[0]
    assert not {t["testo"] for t in prima} & {t["testo"] for nome in dopo for t in dopo[nome]}


def test_se_i_tweet_non_bastano_si_ferma(con):
    with pytest.raises(ValueError, match="solo"):
        c.campione(con, prova=POCHI | {"filtro": 10**6})


def test_chi_legge_vede_solo_numero_e_testo(tmp_path):
    c.scrivi_letture(tmp_path / "x.txt", [{"riga": "1", "testo": "due\nrighe", "strato": "altri", "id": "9"}])
    assert (tmp_path / "x.txt").read_text("utf-8") == "1\tdue righe\n"


def test_punteggi_pesati():
    vere, date = np.array([True, True, False, False]), np.array([True, False, True, False])
    assert [float(x) for x in c.punteggi(vere, date, np.ones(4))] == pytest.approx([0.5, 0.5, 0.5])
    # il tweet sfuggito rappresenta il triplo degli altri
    assert [float(x) for x in c.punteggi(vere, date, np.array([1, 3, 1, 1]))] == pytest.approx([0.5, 0.25, 1 / 3])


def test_i_pesi_ricostruiscono_la_realta():
    strati = ["filtro", "sospetti", "sospetti", "altri"]
    assert c.pesa(strati, QUOTE).tolist() == pytest.approx([0.1, 0.05, 0.05, 0.8])


def test_la_soglia_rispetta_la_precisione_minima():
    vere = np.array([True, True, False, True])
    trovati, probabilita = np.array([True, False, False, False]), np.array([1, 0.9, 0.5, 0.2])
    assert c.soglia_migliore(vere, probabilita, trovati, np.ones(4))[0] == 0.9
    assert c.soglia_migliore(vere, probabilita, trovati, np.ones(4), minima=0.7)[0] == 0.2


def test_senza_una_soglia_valida_resta_il_filtro():
    vere, trovati = np.array([True, False, True]), np.array([True, False, False])
    soglia, f1 = c.soglia_migliore(vere, np.array([1, 0.9, 0.1]), trovati, np.ones(3))
    assert soglia > 1 and f1 == pytest.approx(2 / 3)


def test_la_convalida_impara_solo_da_cio_che_il_filtro_perde():
    pytest.importorskip("sklearn")
    from sklearn.linear_model import LogisticRegression

    x = np.array([[k % 2] for k in range(40)], float)
    vere, trovati = x[:, 0] == 1, np.arange(40) < 10
    esito = c.convalida(LogisticRegression, x, vere, trovati)
    assert (esito[:10] == 1).all() and ((esito[10:] > 0.5) == vere[10:]).all()


def finta_prova(presi_in_piu, falsi):
    """20 tweet trovati dal filtro, 130 sospetti (60 sul Covid) e 250 altri (15 sul Covid)."""
    strati = ["filtro"] * 20 + ["sospetti"] * 130 + ["altri"] * 250
    vere = np.array([True] * 20 + [k < 60 for k in range(130)] + [k < 15 for k in range(250)])
    date = np.array([True] * 20 + [k < presi_in_piu or k >= 130 - falsi for k in range(130)] + [False] * 250)
    return c.intervalli(vere, date, strati, c.pesa(strati, QUOTE), prove=500)


def test_vince_solo_se_il_vantaggio_e_certo_e_preciso():
    assert c.vince(finta_prova(50, 5))
    assert not c.vince(finta_prova(0, 0))  # identico al filtro
    assert not c.vince(finta_prova(60, 70))  # trova tutto, ma con troppi falsi allarmi


def test_dopo_la_prova_finale_il_modello_non_si_cambia(tmp_path):
    file = tmp_path / "prova.json"
    file.write_text(json.dumps({"date": [True, False]}))
    with pytest.raises(SystemExit, match="già stata fatta"):
        c.scegli(tmp_path)
    c.controlla_ripetizione(file, np.array([True, False]))
    with pytest.raises(SystemExit, match="esiti diversi"):
        c.controlla_ripetizione(file, np.array([True, True]))


def test_i_risultati_pubblicati_rispettano_le_regole_fissate_prima():
    righe = leggi(RISULTATI, "a5_classificatore")
    assert c.vince([r for r in righe if r["dubbi"] == "no"]) and c.vince([r for r in righe if r["dubbi"] == "si"])
    assert next(r for r in leggi(RISULTATI, "a5_classificatore_accordo") if r["confronto"] == "senza_dubbi")[
        "kappa"] >= c.KAPPA_MINIMO
