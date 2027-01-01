import json
import re

import pytest

from lockdown import validazione as v
from lockdown.db import connetti


@pytest.fixture
def con(esempio):
    return connetti(f"'{esempio.as_posix()}'")


def finta(si_inizio, si_fine):
    """Una chiave da 300 tweet e risposte con un numero scelto di «sì» in ogni strato."""
    righe, risposte = {}, {}
    for blocco, si in (("inizio", si_inizio), ("fine", si_fine)):
        for (strato, quanti), positivi in zip(v.QUANTI.items(), si, strict=True):
            for k in range(quanti):
                riga = str(len(righe) + 1)
                righe[riga], risposte[riga] = [blocco, strato, "0"], "si" if k < positivi else "no"
    pesi = {"inizio": {"stretto": 0.10, "solo_largo": 0.02, "sospetti": 0.10, "altri": 0.78},
            "fine": {"stretto": 0.05, "solo_largo": 0.01, "sospetti": 0.10, "altri": 0.84}}
    return risposte, {"righe": righe, "pesi": pesi}


def test_il_campione_e_bilanciato_e_riproducibile(con):
    righe, pesi = v.campione(con)
    assert len(righe) == 300 and [r["riga"] for r in righe] == list(range(1, 301))
    for blocco in v.BLOCCHI:
        for strato, quanti in v.QUANTI.items():
            assert sum(r["blocco"] == blocco and r["strato"] == strato for r in righe) == quanti
        assert sum(pesi[blocco].values()) == pytest.approx(1)
    assert v.campione(con)[0] == righe


def test_la_pagina_non_rivela_il_giudizio_del_filtro(con, tmp_path):
    pagina = v.prepara(con, tmp_path).read_text("utf-8")
    tweet = json.loads(re.search(r"^const T=(.*);$", pagina, re.M)[1])
    assert len(tweet) == 300 and all(len(t) == 2 for t in tweet)
    assert not re.search("solo_largo|stretto|sospett|inizio", pagina)
    assert not re.search(r"""(src|href)=["']https?:""", pagina)


def test_non_sovrascrive_una_verifica_iniziata(con, tmp_path):
    v.prepara(con, tmp_path)
    with pytest.raises(SystemExit):
        v.prepara(con, tmp_path)


def test_da_leggere_toglie_utenti_e_link():
    assert v.da_leggere("@tizio_1 guarda https://t.co/abc &lt;3") == "@utente guarda [link] <3"


def test_la_stima_ricompone_gli_strati_secondo_il_peso():
    _, quote = v.stima(*finta((25, 5, 0, 0), (5, 0, 7, 8)))
    valori = {q["misura"]: q["valore"] for q in quote}
    assert valori["quota_inizio"] == pytest.approx(0.10 + 0.02 / 2)
    assert valori["quota_fine"] == pytest.approx(0.05 / 5 + 0.10 / 5 + 0.84 / 10)
    assert all(q["basso"] < q["alto"] for q in quote)


def test_se_il_filtro_ne_perde_di_piu_alla_fine_il_calo_non_e_confermato():
    _, quote = v.stima(*finta((25, 10, 0, 0), (25, 10, 7, 8)))
    assert quote[2]["basso"] < 0


def test_i_dubbi_si_possono_contare_nei_due_modi():
    risposte, chiave = finta((25, 0, 0, 0), (25, 0, 0, 0))
    risposte["1"] = "dubbio"
    severa, larga = (v.stima(risposte, chiave, dubbio_vale=d)[1][0]["valore"] for d in (False, True))
    assert larga - severa == pytest.approx(0.10 / 25)


def test_segnala_risposte_mancanti_o_sbagliate(tmp_path):
    _, chiave = finta((0, 0, 0, 0), (0, 0, 0, 0))
    file = tmp_path / "risposte.csv"
    file.write_text("riga;risposta\n1;si\n", "utf-8")
    with pytest.raises(ValueError, match="mancano 299"):
        v.leggi_risposte(file, chiave["righe"].keys())
    file.write_text("riga;risposta\n1;forse\n", "utf-8")
    with pytest.raises(ValueError, match="non previste"):
        v.leggi_risposte(file, chiave["righe"].keys())


def test_valuta_riporta_i_dubbi_in_entrambi_i_modi(tmp_path):
    risposte, chiave = finta((25, 5, 5, 2), (25, 5, 5, 2))
    risposte["1"] = "dubbio"
    (tmp_path / "chiave.json").write_text(json.dumps(chiave), "utf-8")
    file = tmp_path / "risposte.csv"
    file.write_text("riga;risposta\n" + "".join(f"{k};{r}\n" for k, r in risposte.items()), "utf-8")
    strati, quote = v.valuta(file, tmp_path)
    assert len(strati) == 8 and [q["dubbi"] for q in quote] == ["no"] * 3 + ["si"] * 3
    assert quote[0]["valore"] < quote[3]["valore"]


def test_il_ricontrollo_e_proporzionato_e_rispetta_gli_esclusi():
    risposte, chiave = finta((25, 10, 25, 0), (25, 10, 5, 0))
    scelte = v.da_ricontrollare(risposte, chiave, esclusi={"1"})
    assert len(set(scelte)) == 50 and "1" not in scelte
    assert sum(risposte[r] == "si" for r in scelte) == pytest.approx(50 * 99 / 299, abs=1)
    assert scelte == v.da_ricontrollare(risposte, chiave, esclusi={"1"})


def test_la_pagina_del_ricontrollo_non_rivela_le_prime_risposte(con, tmp_path):
    v.prepara(con, tmp_path)
    chiave = json.loads((tmp_path / "chiave.json").read_text("utf-8"))
    file = tmp_path / "risposte.csv"
    righe = [f"{r};{'si' if int(r) % 2 else 'no'}" for r in chiave["righe"]]
    file.write_text("\n".join(["riga;risposta", *righe]), "utf-8")
    pagina = v.ricontrolla(file, tmp_path).read_text("utf-8")
    tweet = json.loads(re.search(r"^const T=(.*);$", pagina, re.M)[1])
    assert len(tweet) == 50 and all(len(t) == 2 for t in tweet)
    assert "__" not in pagina and "ricontrollo.csv" in pagina and "automatic" not in pagina


def test_kappa():
    assert v.kappa([("si", "si"), ("no", "no")]) == 1
    # esempio da manuale: 20 si/si, 5 si/no, 10 no/si, 15 no/no -> accordo 0,70, atteso 0,50
    coppie = [("si", "si")] * 20 + [("si", "no")] * 5 + [("no", "si")] * 10 + [("no", "no")] * 15
    assert v.kappa(coppie) == pytest.approx(0.4)


def test_accordo_elenca_le_differenze_e_separa_i_dubbi():
    esito, diverse = v.accordo({"1": "si", "2": "no", "3": "dubbio", "9": "si"}, {"1": "si", "2": "si", "3": "no"})
    assert [(e["letti"], e["uguali"]) for e in esito] == [(3, 1), (2, 1)]
    assert diverse == [("2", "no", "si"), ("3", "dubbio", "no")]
