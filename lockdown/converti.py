"""Da .RData a Parquet, sostituendo subito gli utenti con un codice.

    python -m lockdown.converti "D:/Scrapping Tweeter/Scrapping Tweeter"

I file originali vengono solo letti. Nomi, biografie e località non vengono mai copiati.
"""
import hashlib
import hmac
import json
import os
import secrets
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from .rdata import tabelle

DATI = Path(__file__).parents[1] / "dati"
CARTELLE = ("1", "3", "4", "5", "6", "7")  # la 2 è una copia della 1
COLONNE = {
    0: "user_id",
    1: "status_id",
    2: "created_at",
    4: "text",
    7: "reply_to_status_id",
    10: "is_quote",
    11: "is_retweet",
    16: "hashtags",
    47: "retweet_status_id",
    53: "retweet_user_id",
}


def accetta(nome):
    """Solo le raccolte `lang:it`: la tabella `a` viene da uno streaming in tutte le lingue."""
    return nome.startswith("Inizio.") or nome in ("primaUna", "primaOtto", "ultimo")


def codificatore(chiave):
    """Stesso utente, stesso codice; senza la chiave non si risale all'utente."""
    noti = {None: None}

    def codifica(utente):
        if utente not in noti:
            noti[utente] = hmac.new(chiave, utente.encode(), hashlib.sha256).hexdigest()[:16]
        return noti[utente]

    return codifica


def in_tabella(c, codifica):
    retweet, citazione = c["is_retweet"] == 1, c["is_quote"] == 1
    risposta = np.array([x is not None for x in c["reply_to_status_id"]])
    tipo = np.select([retweet, citazione, risposta], ["retweet", "citazione", "risposta"], "originale")
    return pa.table(
        {
            "id_tweet": pa.array([int(x) for x in c["status_id"]], pa.int64()),
            "creato_utc": pa.array((c["created_at"] * 1e6).astype("int64"), pa.timestamp("us", "UTC")),
            "utente": pa.array(map(codifica, c["user_id"]), pa.string()),
            "testo": pa.array(c["text"], pa.string()),
            "hashtag": pa.array((h and h.lower() for h in c["hashtags"]), pa.string()),
            "tipo": pa.array(tipo.tolist(), pa.string()),
            "id_rt": pa.array((x and int(x) for x in c["retweet_status_id"]), pa.int64()),
            "utente_rt": pa.array(map(codifica, c["retweet_user_id"]), pa.string()),
        }
    )


def converti(origine, uscita, chiave):
    """Il rapporto .json viene scritto per ultimo: se manca, il file va rifatto."""
    origine, uscita = Path(origine), Path(uscita)
    base = f"{origine.parent.name}_{origine.stem}"
    rapporto = uscita / f"{base}.json"
    if rapporto.exists():
        return json.loads(rapporto.read_text("utf-8"))
    righe, codifica = {}, codificatore(chiave)
    for nome, colonne in tabelle(origine, COLONNE, accetta):
        tabella = in_tabella(colonne, codifica)
        finale = uscita / f"{base}__{nome}.parquet"
        provvisorio = finale.with_suffix(".tmp")
        pq.write_table(tabella, provvisorio, compression="zstd")
        os.replace(provvisorio, finale)
        righe[nome] = tabella.num_rows
    rapporto.write_text(json.dumps(righe), "utf-8")
    return righe


def leggi_chiave(percorso):
    if not percorso.exists():
        percorso.write_bytes(secrets.token_bytes(32))
    return percorso.read_bytes()


def _uno(argomenti):
    inizio = time.time()
    return argomenti[0], converti(*argomenti), time.time() - inizio


def main(origine, processi=4):
    uscita = DATI / "convertiti"
    uscita.mkdir(parents=True, exist_ok=True)
    chiave = leggi_chiave(DATI / "chiave.bin")
    file = [f for c in CARTELLE for f in (Path(origine) / c).glob("*.RData") if f.stat().st_size > 1e6]
    file.sort(key=lambda f: -f.stat().st_size)
    totale = 0
    with Pool(processi) as gruppo:
        lavori = gruppo.imap_unordered(_uno, [(f, uscita, chiave) for f in file])
        for i, (f, righe, secondi) in enumerate(lavori, 1):
            totale += sum(righe.values())
            print(f"{i}/{len(file)} {f.parent.name}/{f.name} {righe} {secondi:.0f}s", flush=True)
    print(f"Totale: {totale} righe")


if __name__ == "__main__":
    main(sys.argv[1])
