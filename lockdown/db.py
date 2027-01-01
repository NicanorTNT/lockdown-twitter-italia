"""Connessione ai tweet ripuliti."""
from pathlib import Path

import duckdb

DATI = Path(__file__).parents[1] / "dati"
CONFIG = Path(__file__).parents[1] / "config"
VISTA = """
    CREATE OR REPLACE VIEW tweet AS
    SELECT *,
        timezone('Europe/Rome', creato_utc) AS ora_it,
        CASE WHEN tipo = 'retweet' THEN 'retweet' ELSE 'scritti' END AS gruppo
    FROM {origine}
"""


def connetti(origine=None):
    con = duckdb.connect(config={"memory_limit": "4GB", "threads": 6, "temp_directory": str(DATI / "tmp")})
    con.execute("SET TimeZone = 'UTC'")
    if origine is None:
        origine = f"'{(DATI / 'puliti').as_posix()}/*.parquet'"
    con.execute(VISTA.format(origine=origine))
    return con


ELENCHI = {"stretto": ["stretto"], "largo": ["stretto", "largo"], "sospetti": ["sospetti"]}


def vocabolario(nome):
    """`stretto` contiene solo termini inequivocabili, `largo` aggiunge quelli che possono avere altri significati.

    `sospetti` non serve a contare: aiuta la verifica a mano a cercare i tweet sfuggiti.
    """
    file = [f"covid_{f}.txt" for f in ELENCHI[nome]]
    termini = [t for f in file for t in (CONFIG / f).read_text("utf-8").split("\n") if t]
    return "(?i)" + "|".join(termini)
