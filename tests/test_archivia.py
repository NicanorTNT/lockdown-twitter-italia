import json

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from rdata_finto import _i, lista, logici, reali, scrivi, stringhe, tabella

from lockdown import archivia


@pytest.fixture
def archivio(tmp_path):
    piena = tabella({"testo": stringhe(["Perché? 😷", None, ""]), "voti": reali([1.5, -2.0, 0.0]),
                     "vero": logici([1, 0, -(2**31)]), "tag": lista([["a", "b"], [None], []]),
                     "luogo": stringhe(["x"] * 3)})
    vuota = tabella({"testo": stringhe(["z", "z", "z"]), "voti": reali([1.0, 1.0, 1.0]), "vero": logici([1, 1, 1]),
                     "tag": lista([["c"], ["c"], ["c"]]), "luogo": logici([-(2**31)] * 3)})
    (tmp_path / "7").mkdir()
    origine = tmp_path / "7" / "prova.RData"
    scrivi(origine, {".Random.seed": _i(13, 2, 1, 2), "a": piena, "Inizio.1": vuota})
    parti = tmp_path / "archivio" / "parti"
    parti.mkdir(parents=True)
    fatti = [archivia.prepara((origine, parti))]
    tabelle = archivia.unisci(fatti, parti)
    (tmp_path / "archivio" / "indice.json").write_text(json.dumps(tabelle), "utf-8")
    return tmp_path / "archivio"


def test_nessun_valore_si_perde(archivio):
    righe = pq.read_table(archivio / "tweet_originali.parquet").to_pylist()
    assert [r["testo"] for r in righe] == ["Perché? 😷", None, "", "z", "z", "z"]
    assert [r["vero"] for r in righe[:3]] == [1, 0, None] and [r["voti"] for r in righe[:3]] == [1.5, -2.0, 0.0]
    assert [r["tag"] for r in righe[:3]] == [["a", "b"], [None], []]
    assert [r["luogo"] for r in righe] == ["x", "x", "x", None, None, None]
    assert {(r["file_origine"], r["tabella"]) for r in righe} == {("7/prova.RData", "a"), ("7/prova.RData", "Inizio.1")}


def test_la_verifica_passa_e_scopre_un_valore_cambiato(archivio):
    assert archivia.verifica(archivio) == []
    indice = json.loads((archivio / "indice.json").read_text("utf-8"))
    indice[0]["impronta"]["voti"][1] = "altro"
    (archivio / "indice.json").write_text(json.dumps(indice), "utf-8")
    assert archivia.verifica(archivio) == ["7/prova.RData a"]


def test_l_impronta_vede_lo_scambio_di_due_valori():
    assert archivia.impronta(pa.table({"x": ["ab", "c"]})) != archivia.impronta(pa.table({"x": ["a", "bc"]}))
    assert archivia.impronta(pa.table({"x": [None, 0.0]})) != archivia.impronta(pa.table({"x": [0.0, None]}))
