import json

import pyarrow.parquet as pq
import pytest
from rdata_finto import _i, carattere, lista, logici, reali_compressi, scrivi, stringhe, tabella

from lockdown.converti import COLONNE, converti

CHIAVE = b"prova"


def raccolta(**cambi):
    vuota = stringhe([None] * 3)
    colonne = {f"altra_{i}": vuota for i in range(54)}
    nomi = list(colonne)
    base = {
        "user_id": stringhe(["100", "200", "100"]),
        "status_id": stringhe(["1238176904609443840", "2", "3"]),
        "created_at": reali_compressi([1583786400.0, 1583786401.0, 1583786402.0]),
        "text": stringhe(["Perché? 😷", None, "ciao"]),
        "reply_to_status_id": stringhe([None, "9", "9"]),
        "is_quote": logici([0, 1, 0]),
        "is_retweet": logici([0, 1, 0]),
        "hashtags": lista([["IoRestoACasa", "covid19"], [None], ["x"]]),
        "retweet_status_id": stringhe([None, "1", None]),
        "retweet_user_id": stringhe([None, "100", None]),
    } | cambi
    return tabella({COLONNE.get(i, n): base.get(COLONNE.get(i), vuota) for i, n in enumerate(nomi)})


@pytest.fixture
def convertita(tmp_path):
    (tmp_path / "7").mkdir()
    origine = tmp_path / "7" / "prova.RData"
    scrivi(origine, {".Random.seed": _i(13, 2, 1, 2), "a": raccolta(), "Inizio.1": raccolta(), "Inizio.2": raccolta()})
    converti(origine, tmp_path, CHIAVE)
    return tmp_path


def righe(cartella):
    return pq.read_table(cartella / "7_prova__Inizio.1.parquet").to_pylist()


def test_testo_id_e_date_restano_intatti(convertita):
    prima, seconda, _ = righe(convertita)
    assert prima["testo"] == "Perché? 😷" and seconda["testo"] is None
    assert prima["id_tweet"] == 1238176904609443840
    assert prima["creato_utc"].isoformat() == "2020-03-09T20:40:00+00:00"
    assert prima["hashtag"] == "iorestoacasa covid19" and seconda["hashtag"] is None


def test_un_retweet_di_una_citazione_e_un_retweet(convertita):
    assert [r["tipo"] for r in righe(convertita)] == ["originale", "retweet", "risposta"]


def test_gli_utenti_diventano_codici_coerenti(convertita):
    prima, seconda, terza = righe(convertita)
    assert len(prima["utente"]) == 16 and prima["utente"] != seconda["utente"]
    assert prima["utente"] == terza["utente"] == seconda["utente_rt"]


def test_legge_tutte_le_raccolte_e_ignora_il_resto(convertita):
    assert json.loads((convertita / "7_prova.json").read_text()) == {"Inizio.1": 3, "Inizio.2": 3}
    assert len(list(convertita.glob("*.parquet"))) == 2


def test_una_raccolta_vuota_viene_saltata(tmp_path):
    (tmp_path / "7").mkdir()
    origine = tmp_path / "7" / "prova.RData"
    scrivi(origine, {"Inizio.vuota": tabella({}), "Inizio.1": raccolta()})
    assert converti(origine, tmp_path, CHIAVE) == {"Inizio.1": 3}


def test_un_file_interrotto_viene_rifatto(convertita):
    (convertita / "7_prova.json").unlink()
    (convertita / "7_prova__Inizio.1.parquet").write_bytes(b"incompleto")
    converti(convertita / "7" / "prova.RData", convertita, CHIAVE)
    assert len(righe(convertita)) == 3


def test_accenti_nella_codifica_di_windows(tmp_path):
    testo = _i(16, 3) + carattere("è così".encode("cp1252"), livelli=0) + carattere("a") + carattere("b")
    (tmp_path / "7").mkdir()
    scrivi(tmp_path / "7" / "prova.RData", {"Inizio.1": raccolta(text=testo)})
    converti(tmp_path / "7" / "prova.RData", tmp_path, CHIAVE)
    assert righe(tmp_path)[0]["testo"] == "è così"


def test_si_ferma_se_le_colonne_non_sono_quelle_attese(tmp_path):
    origine = tmp_path / "prova.RData"
    scrivi(origine, {"Inizio.1": tabella({f"c{i}": stringhe(["1"]) for i in range(54)})})
    with pytest.raises((ValueError, KeyError)):
        converti(origine, tmp_path, CHIAVE)
