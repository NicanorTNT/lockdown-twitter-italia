import math
import re
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from lockdown import analisi
from lockdown.db import connetti, vocabolario
from lockdown.privacy import problemi


def t(giorno, ora, minuto=0, mese=3):
    return datetime(2020, mese, giorno, ora, minuto, tzinfo=UTC)


@pytest.mark.parametrize(("testo", "stretto", "largo"), [
    ("Il CORONAVIRUS avanza", True, True),
    ("corona virus", True, True),
    ("fatto il tampone oggi", False, True),
    ("buongiorno a tutti", False, False),
    ("che tamponamento in autostrada", False, False),
])
def test_vocabolari(con_da, testo, stretto, largo):
    con = con_da((t(10, 9), testo))
    esito = con.execute("SELECT regexp_matches(testo, ?), regexp_matches(testo, ?) FROM tweet",
                        [vocabolario("stretto"), vocabolario("largo")]).fetchone()
    assert esito == (stretto, largo)


def test_quota_separa_i_retweet_e_segnala_le_ore_parziali(con_da):
    con = con_da((t(9, 16, 30), "covid"), (t(9, 17, 10), "covid"), (t(9, 17, 20), "ciao"),
                 (t(9, 17, 30), "ciao", {"tipo": "retweet"}))
    q = {(r["ora"].hour, r["gruppo"]): r for r in analisi.quota_oraria(con)}
    assert not q[17, "scritti"]["completa"] and q[18, "scritti"]["completa"]
    assert q[18, "scritti"]["stretto"] == 0.5 and q[18, "retweet"]["stretto"] == 0


def test_quota_per_tipo(con_da):
    con = con_da((t(10, 9), "covid"), (t(10, 9), "ciao"), (t(10, 9), "ciao", {"tipo": "risposta"}))
    assert {r["tipo"]: r["stretto"] for r in analisi.quota_per_tipo(con)} == {"originale": 0.5, "risposta": 0}


def test_la_quota_giornaliera_pesa_le_ore_per_numero_di_tweet():
    ore = [{"ora": datetime(2020, 3, 10, h), "gruppo": "scritti", "n": n, "stretto": s, "largo": s}
           for h, n, s in ((3, 100, 0.0), (21, 300, 0.4))]
    assert analisi.quota_giornaliera(ore)[0]["stretto"] == pytest.approx(0.3)


def test_log_odds_segno_simmetria_e_parole_assenti():
    a, b = {"mascherine": 90, "ciao": 100, "nuova": 50}, {"mascherine": 10, "ciao": 100}
    andata, ritorno = analisi.log_odds(a, b), analisi.log_odds(b, a)
    assert andata["mascherine"] > 0 > andata["ciao"]
    assert andata["mascherine"] == pytest.approx(-ritorno["mascherine"])
    assert math.isfinite(andata["nuova"]) and andata["nuova"] > 0


def test_le_parole_ignorano_link_menzioni_e_ripetizioni(con_da):
    con = con_da((t(10, 9), "Perché @tizio https://t.co/Abc andrà bene bene #hashtag"))
    assert analisi.conta_parole(con, [date(2020, 3, 10)]) == {"perché": (1, 1), "andrà": (1, 1), "bene": (1, 1)}


def test_le_parole_di_pochi_account_e_quelle_escluse_non_si_pubblicano():
    prima = {"comune": (900, 800)}
    dopo = {"comune": (900, 800), "rara": (400, 49), "nome": (400, 300), "nuova": (400, 300)}
    termini = {r["termine"] for r in analisi.parole_cambiate(prima, dopo, esclusi={"nome"})}
    assert termini == {"comune", "nuova"}


def profilo_finto(salto, giorni=14):
    return [
        {"giorno": g, "minuto": f"{h}:{m:02}", "n": 100,
         "x": 0.1 + 0.01 * (g % 3) + (salto if h == 18 else 0) + 0.01 * (-1) ** (g + h)}
        for g in range(giorni) for h, minuti in ((17, range(30, 60)), (18, range(30))) for m in minuti
    ]


def test_effetto_ritrova_un_salto_noto():
    e = analisi.effetto(profilo_finto(0.05), "x")
    assert e["differenza"] == pytest.approx(0.05) and e["basso"] > 0 and e["giorni"] == 14
    assert e["dopo"] - e["prima"] == pytest.approx(e["differenza"])


def test_effetto_nullo():
    e = analisi.effetto(profilo_finto(0), "x")
    assert e["basso"] < 0 < e["alto"]


def test_le_18_italiane_dopo_il_cambio_ora(con_da):
    con = con_da((t(2, 16, 0, mese=4), "guariti"))
    [r] = analisi.profilo_minuti(con, [date(2020, 4, 2)])
    assert r["minuto"] == "18:00" and r["bollettino"] == 1


def test_giornate(con_da):
    con = con_da((t(10, 1), "a"), *[(t(10, 20, m), "a") for m in range(3)], (t(12, 9), "giorno incompleto"))
    [s] = analisi.sintesi_giornate(analisi.profilo_orario(con))
    assert (s["notte"], s["picco"], s["sabato"], s["n"]) == (0.25, 21, False, 4)


def test_tutte_le_tabelle_dell_esempio_sono_pubblicabili(esempio, tmp_path):
    file = analisi.calcola(connetti(f"'{esempio.as_posix()}'"), tmp_path, minimo=1)
    assert len(file) == 10
    assert {f.name: problemi(f"risultati/{f.name}", f.read_bytes()) for f in file} == {f.name: [] for f in file}


def test_scrivi_toglie_i_valori_su_pochi_tweet(tmp_path):
    file = analisi.scrivi("x", [{"k": "a", "n": 99}, {"k": "b", "n": 100}], tmp_path)
    assert file.read_text().split() == ["k,n", "b,100"]


def test_ogni_query_dice_a_quale_domanda_risponde_ed_e_usata():
    codice = Path(analisi.__file__).read_text("utf-8")
    file = sorted(analisi.SQL.glob("*.sql"))
    assert file
    for f in file:
        prima_riga = f.read_text("utf-8").split("\n", 1)[0]
        assert prima_riga.startswith("-- A") and prima_riga.endswith("?"), f.name
        assert f'"{f.stem}"' in codice, f.name


def test_le_query_nel_readme_sono_quelle_vere():
    readme = (analisi.SQL.parent / "README.md").read_text("utf-8")
    esempi = re.findall(r"```sql\n(.*?)\n```", readme, re.DOTALL)
    assert esempi and set(esempi) <= {f.read_text("utf-8").strip() for f in analisi.SQL.glob("*.sql")}
