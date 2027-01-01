import json
import re
from pathlib import Path

import pytest

from lockdown import analisi, dashboard, rete, testi
from lockdown.db import connetti

RADICE = Path(__file__).parents[1]


@pytest.fixture(scope="session")
def tabelle(esempio, tmp_path_factory):
    cartella = tmp_path_factory.mktemp("risultati")
    analisi.calcola(connetti(f"'{esempio.as_posix()}'"), cartella, minimo=1)
    rete.calcola(connetti(f"'{esempio.as_posix()}'"), cartella, minimo=5, soglia=1)
    return cartella


def dati_della(pagina):
    return json.loads(re.search(r"^const D=(.*);$", pagina, re.M)[1])


def test_la_pagina_contiene_tutti_i_dati(tabelle):
    pagina = dashboard.crea(tabelle, esempio=True)
    dati = dati_della(pagina)
    assert "Dati inventati" in pagina and not re.search(r"__[A-Z]+__", pagina)
    assert len(dati["giorni"]) == 14 and len(dati["temi"]) == 8
    assert (dati["primo"], dati["ultimo"]) == ("2020-03-10", "2020-04-03")
    assert all(r["periodo"] != "P0" and r["completa"] for r in dati["ore"])


def test_la_pagina_non_carica_nulla_da_internet(tabelle):
    assert not re.search(r"""(src|href)=["'](https?:)?//""", dashboard.crea(tabelle, esempio=True))


def test_un_giorno_con_piu_tweet_non_pesa_di_piu():
    righe = [{"gruppo": "scritti", "minuto": "18:00", "n": n, "bollettino": b} for n, b in ((100, 0.1), (9000, 0.3))]
    assert dashboard.media_dei_giorni(righe)[0]["bollettino"] == 0.2


def test_le_fasce_di_cinque_minuti_pesano_i_tweet_e_scartano_quelle_incomplete():
    righe = [{"gruppo": "scritti", "giorno": "g", "minuto": f"18:0{i}", "n": n, "bollettino": b}
             for i, (n, b) in enumerate([(100, 0.1)] * 4 + [(400, 0.3), (100, 0.9)])]
    assert dashboard.fasce(righe) == [{"gruppo": "scritti", "giorno": "g", "punti": [[1082, 0.2]]}]


def test_una_parola_non_puo_chiudere_lo_script(tabelle, monkeypatch):
    originale = dashboard.raccogli
    monkeypatch.setattr(dashboard, "raccogli", lambda c: originale(c) | {"parole": [{"termine": "</script>"}]})
    assert dashboard.crea(tabelle, esempio=True).count("</script>") == 1


def test_le_conclusioni_reggono_sui_risultati_pubblicati():
    """`testi.risultati` si ferma se un numero non conferma più la frase che lo accompagna."""
    voci = testi.risultati(dashboard.raccogli(RADICE / "risultati"))
    assert len(voci) == 13 and not any("{" in testo for voce in voci.values() for testo in voce if testo)


def test_i_titoli_dei_grafici_reggono_sui_risultati_pubblicati():
    d = dashboard.raccogli(RADICE / "risultati")
    assert all(g["interni"] > 0.6 for g in d["gruppi"])  # «si ritwittano soprattutto tra loro»
    for gruppo in ("scritti", "retweet"):  # il calo c'è anche con l'elenco largo
        primo, *_, ultimo = (r for r in d["giorni"] if r["gruppo"] == gruppo)
        assert ultimo["stretto"] < primo["stretto"] and ultimo["largo"] < primo["largo"]
    nove = next(dict(f["punti"]) for f in d["fasce"] if (f["gruppo"], f["giorno"]) == ("scritti", "2020-03-09"))
    mezzore = [[v for t, v in nove.items() if a <= t < a + 30] for a in (1050, 1080, 1110)]
    prima, dopo, poi = (sum(v) / len(v) for v in mezzore)
    assert poi - dopo > 5 * (dopo - prima)  # «Il 9 marzo l'aumento arriva soprattutto dopo le 18:30»


def test_nessuna_emozione_sotto_soglia_viene_pubblicata():
    """La regola decisa prima: niente andamento nel tempo sotto F1 0,60, e nessun giudizio sul singolo tweet."""
    d = dashboard.raccogli(RADICE / "risultati")
    assert len(d["emozioni"]) == len(d["riprova"]) == 24
    for r in d["emozioni"] + d["riprova"]:
        assert r["pubblicabile"] == (r["su"] == "tutti" and r["f1"] >= 0.6)
    assert not any("giorno" in r for r in d["emozioni"] + d["riprova"] + d["automatici"])


def test_i_temi_chiari_elencati_sono_uno_in_meno_come_dice_la_pagina():
    d = dashboard.raccogli(RADICE / "risultati")
    mancano = {c["metodo"]: c["chiari"] - sum(t["metodo"] == c["metodo"] and t["chiaro"] for t in d["automatici"])
               for c in d["confronto"]}
    assert mancano == {"bertopic": 1, "nmf": 0}


def test_i_temi_pubblicati_non_contengono_nomi_di_persona():
    file = RADICE / "dati" / "esclusi.txt"
    if not file.exists():
        pytest.skip("l'elenco dei nomi resta privato")
    parole = {p for t in dashboard.raccogli(RADICE / "risultati")["automatici"] for p in t["parole"].split()}
    assert not parole & set(file.read_text("utf-8").split())


def test_la_pagina_pubblicata_e_aggiornata():
    assert (RADICE / "docs" / "index.html").read_text("utf-8") == dashboard.crea(RADICE / "risultati")


def test_file_e_numeri_del_readme():
    readme = (RADICE / "README.md").read_text("utf-8")
    for percorso in re.findall(r"\]\((?!https?:|#)([^)#]+)\)", readme):
        assert (RADICE / percorso).exists(), percorso
    for numero in testi.numeri(dashboard.raccogli(RADICE / "risultati")):
        assert numero in readme, f"nel README manca o è vecchio: {numero}"
