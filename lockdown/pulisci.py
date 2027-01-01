"""Toglie i tweet raccolti due volte e divide i dati per periodo.

    python -m lockdown.pulisci
"""
import json

from .db import DATI, connetti
from .periodi import PERIODI, fine_esclusa

BUCO_MASSIMO = 5  # minuti


def pulisci(con, grezzi, uscita, periodo):
    """Le raccolte si sovrappongono solo dentro lo stesso periodo, quindi si lavora un periodo alla volta."""
    inizio, fine = PERIODI[periodo][0].isoformat(), fine_esclusa(periodo).isoformat()
    filtro = f"creato_utc >= '{inizio}' AND creato_utc < '{fine}'"
    entrate = con.execute(f"SELECT count(*) FROM read_parquet('{grezzi}') WHERE {filtro}").fetchone()[0]
    con.execute(f"""
        COPY (
            SELECT DISTINCT ON (id_tweet) *, '{periodo}' AS periodo
            FROM read_parquet('{grezzi}') WHERE {filtro}
            ORDER BY id_tweet
        ) TO '{uscita}' (FORMAT parquet, COMPRESSION zstd)
    """)
    uscite = con.execute(f"SELECT count(*) FROM '{uscita}'").fetchone()[0]
    return {"entrate": entrate, "uscite": uscite, "duplicati": entrate - uscite}


def controlla(con, pulito, periodo):
    """Elenco dei problemi: vuoto se i dati del periodo sono in ordine."""
    problemi = []
    righe, unici = con.execute(f"SELECT count(*), count(DISTINCT id_tweet) FROM '{pulito}'").fetchone()
    if righe != unici:
        problemi.append(f"{righe - unici} ID ripetuti")
    inizio, fine = PERIODI[periodo][0].isoformat(), fine_esclusa(periodo).isoformat()
    buco = con.execute(f"""
        SELECT max(date_diff('second', prima, dopo)) / 60.0 FROM (
            SELECT creato_utc AS dopo, lag(creato_utc) OVER (ORDER BY creato_utc) AS prima FROM (
                SELECT creato_utc FROM '{pulito}'
                UNION ALL SELECT TIMESTAMPTZ '{inizio}' UNION ALL SELECT TIMESTAMPTZ '{fine}'
            )
        )
    """).fetchone()[0]
    if buco > BUCO_MASSIMO:
        problemi.append(f"buco di {buco:.0f} minuti")
    return problemi


def main():
    con = connetti("(SELECT NULL::TIMESTAMPTZ AS creato_utc, NULL AS tipo)")
    grezzi, puliti = (DATI / "convertiti").as_posix() + "/*.parquet", DATI / "puliti"
    puliti.mkdir(exist_ok=True)
    rapporto = {}
    for periodo in PERIODI:
        uscita = (puliti / f"{periodo}.parquet").as_posix()
        rapporto[periodo] = pulisci(con, grezzi, uscita, periodo)
        problemi = controlla(con, uscita, periodo)
        print(periodo, rapporto[periodo], problemi or "ok", flush=True)
        if problemi:
            raise SystemExit(f"{periodo}: {problemi}")
    totale = con.execute(f"SELECT count(*) FROM read_parquet('{grezzi}')").fetchone()[0]
    fuori = totale - sum(r["entrate"] for r in rapporto.values())
    print(f"Righe raccolte {totale}, fuori dai periodi {fuori}")
    if fuori:
        raise SystemExit("ci sono tweet fuori dai periodi: controlla periodi.py")
    (DATI / "pulizia.json").write_text(json.dumps(rapporto, indent=1), "utf-8")


if __name__ == "__main__":
    main()
