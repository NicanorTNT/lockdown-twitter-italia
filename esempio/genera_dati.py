"""Crea tweet INVENTATI con la stessa struttura di quelli veri, per provare il programma.

    python esempio/genera_dati.py

Frasi, utenti e quantità sono di fantasia: i risultati non descrivono nulla di reale.
"""
import random
import sys
from datetime import timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).parents[1]))
from lockdown.periodi import PERIODI, fine_esclusa  # noqa: E402

COVID = [
    "Il coronavirus cambia le nostre giornate",
    "Giorno {n} di quarantena e ho finito i libri",
    "Restiamo a casa, passerà anche il covid",
    "Cerco una mascherina in tutta la città",
    "Al bollettino di oggi {n} guariti",
]
ALTRO = [
    "Che bella partita ieri sera, che gol",
    "Oggi lezioni di matematica a scuola, aiuto",
    "Buongiorno a tutti, caffè numero {n}",
    "Ho provato una ricetta nuova con la farina di ceci",
    "Il governo discute il nuovo decreto",
    "Stasera film e divano come sempre",
]
SCHEMA = pa.schema([
    ("id_tweet", pa.int64()), ("creato_utc", pa.timestamp("us", "UTC")), ("utente", pa.string()),
    ("testo", pa.string()), ("hashtag", pa.string()), ("tipo", pa.string()), ("id_rt", pa.int64()),
    ("utente_rt", pa.string()), ("periodo", pa.string()),
])


def genera(al_minuto=2, seme=42):
    caso, righe = random.Random(seme), []
    for posizione, periodo in enumerate(PERIODI):
        quota = 0 if periodo == "P0" else 0.30 - 0.02 * posizione
        istante = PERIODI[periodo][0]
        while istante < fine_esclusa(periodo):
            for _ in range(al_minuto):
                tipo = caso.choices(["originale", "risposta", "citazione", "retweet"], [25, 30, 5, 40])[0]
                retweet = tipo == "retweet"
                righe.append({
                    "id_tweet": len(righe) + 1,
                    "creato_utc": istante + timedelta(seconds=caso.randrange(60)),
                    "utente": f"inventato_{caso.randrange(2000)}",
                    "testo": caso.choice(COVID if caso.random() < quota else ALTRO).format(n=caso.randrange(2, 30)),
                    "hashtag": caso.choice([None, None, "esempio"]),
                    "tipo": tipo,
                    "id_rt": caso.randrange(1, 500) if retweet else None,
                    "utente_rt": f"inventato_{caso.randrange(50)}" if retweet else None,
                    "periodo": periodo,
                })
            istante += timedelta(minutes=1)
    return pa.Table.from_pylist(righe, SCHEMA)


if __name__ == "__main__":
    uscita = Path(__file__).parents[1] / "dati" / "esempio.parquet"
    uscita.parent.mkdir(exist_ok=True)
    pq.write_table(genera(), uscita)
    print(f"Creato {uscita}")
