"""Riunisce i file .RData in un solo file Parquet, con tutte le righe e tutte le colonne.

    python -m lockdown.archivia "D:/Scrapping Tweeter/Scrapping Tweeter" "D:/Scrapping Tweeter/archivio"
    python -m lockdown.archivia verifica "D:/Scrapping Tweeter/archivio"

Il risultato contiene nomi, biografie e testi: resta sul proprio computer e non va mai pubblicato.
I file originali vengono solo letti. Se il programma si interrompe, riparte dai file già fatti.
"""
import hashlib
import json
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from .converti import CARTELLE
from .rdata import INTERO, LISTA, LISTA_COPPIE, LOGICO, REALE, STRINGHE, Lettore

INTERO_MANCANTE = -(2**31)
RIGHE_PER_BLOCCO = 250_000


def colonna(nodo):
    """Da colonna di R a colonna Arrow, senza perdere i valori mancanti."""
    if set(nodo.attributi) - {"class", "tzone", "names"}:
        raise ValueError(f"attributi non previsti: {sorted(nodo.attributi)}")
    if nodo.tipo == STRINGHE:
        return pa.array(nodo.valore, pa.string())
    if nodo.tipo == REALE:
        return pa.array(nodo.valore.astype("f8"))
    if nodo.tipo in (INTERO, LOGICO):
        valori = nodo.valore.astype("i4")
        return pa.array(valori, mask=valori == INTERO_MANCANTE)
    if nodo.tipo == LISTA:
        if all(e.tipo in (STRINGHE, LOGICO) for e in nodo.valore) and any(e.tipo == STRINGHE for e in nodo.valore):
            return pa.array([e.valore if e.tipo == STRINGHE else [None] * len(e.valore) for e in nodo.valore],
                            pa.list_(pa.string()))
        return pa.array([[None if v == INTERO_MANCANTE else float(v) for v in e.valore] if e.tipo in (INTERO, LOGICO)
                         else e.valore.astype("f8").tolist() for e in nodo.valore], pa.list_(pa.float64()))
    raise ValueError(f"colonna di tipo {nodo.tipo} non prevista")


def oggetti(percorso):
    """Genera (nome, tabella) per ogni oggetto del file; `None` al posto della tabella se è altro."""
    lettore = Lettore(percorso)
    with lettore.file:
        indicatori = lettore.intero()
        while indicatori & 255 == LISTA_COPPIE:
            if indicatori & 0x200:
                lettore.oggetto()
            nome = lettore.oggetto().valore if indicatori & 0x400 else None
            tipo = lettore.intero()
            if tipo & 255 != LISTA:
                lettore.oggetto(indicatori=tipo)
                yield nome, None
            else:
                colonne = []
                for _ in range(lettore.lunghezza()):
                    nodo = lettore.oggetto(tieni=True)
                    colonne.append(colonna(nodo) if nodo.tipo in (STRINGHE, REALE, INTERO, LOGICO, LISTA) else None)
                    del nodo
                attributi = lettore.coppie(lettore.intero()) if tipo & 0x200 else {}
                lunghezze = {-1 if c is None else len(c) for c in colonne}
                e_tabella = "names" in attributi and len(lunghezze) == 1 and lunghezze != {-1}
                yield nome, pa.table(colonne, names=attributi["names"].valore) if e_tabella else None
            indicatori = lettore.intero()


def impronta(tabella):
    """Per ogni colonna: valori presenti e una somma che cambia se cambia anche un solo valore o il suo posto."""
    esito = {}
    for nome in tabella.column_names:
        c = tabella[nome].combine_chunks()
        c = c.chunk(0) if isinstance(c, pa.ChunkedArray) else c
        lunghezze = b""
        presenti = len(c) - c.null_count
        if pa.types.is_list(c.type):
            lunghezze, c = np.asarray(pc.fill_null(pc.list_value_length(c), -1)).tobytes(), c.flatten()
        if len(c) == c.null_count:  # il tipo di una colonna tutta vuota può cambiare nell'unione
            lunghezze, dati = lunghezze + b"\xff" * len(c), b""
        elif pa.types.is_string(c.type):
            lunghezze += np.asarray(pc.fill_null(pc.binary_length(c), -1)).astype("i8").tobytes()
            dati = b"".join(pc.fill_null(c, "").cast(pa.binary()).to_pylist())
        else:
            lunghezze += np.asarray(c.is_null()).tobytes()
            dati = np.asarray(pc.fill_null(c, 0)).astype("f8").tobytes()
        esito[nome] = [presenti, hashlib.blake2b(lunghezze + b"|" + dati, digest_size=12).hexdigest()]
    return esito


def prepara(argomenti):
    """Un file .RData diventa un Parquet per tabella; il rapporto è scritto per ultimo."""
    origine, uscita = map(Path, argomenti)
    base = f"{origine.parent.name}_{origine.stem}"
    rapporto = uscita / f"{base}.json"
    if rapporto.exists():
        return base, json.loads(rapporto.read_text("utf-8")), 0
    inizio, esito = time.time(), {"tabelle": [], "altro": []}
    for i, (nome, tabella) in enumerate(oggetti(origine)):
        if tabella is None:
            esito["altro"].append(nome)
            continue
        parte = f"{base}__{i}.parquet"
        pq.write_table(tabella, uscita / parte, compression="zstd", compression_level=1)
        esito["tabelle"].append({"parte": parte, "file": f"{origine.parent.name}/{origine.name}", "tabella": nome,
                                 "righe": tabella.num_rows, "impronta": impronta(tabella)})
        del tabella
    provvisorio = rapporto.with_suffix(".tmp")
    provvisorio.write_text(json.dumps(esito), "utf-8")
    os.replace(provvisorio, rapporto)
    return base, esito, time.time() - inizio


def schema_comune(schemi):
    """Se in una tabella una colonna è tutta vuota, R la salva come logica: vale il tipo delle altre tabelle."""
    ordine = [pa.int32(), pa.float64(), pa.string(), pa.list_(pa.float64()), pa.list_(pa.string())]
    campi = {}
    for schema in schemi:
        for campo in schema:
            tipo = campo.type if not pa.types.is_list(campo.type) else pa.list_(campo.type.value_type)
            campi[campo.name] = max(campi.get(campo.name, tipo), tipo, key=ordine.index)
    return pa.schema([("file_origine", pa.string()), ("tabella", pa.string()), *campi.items()])


def adatta(tabella, schema, file, nome):
    colonne = []
    for campo in schema:
        if campo.name in ("file_origine", "tabella"):
            valore = file if campo.name == "file_origine" else nome
            colonne.append(pa.array([valore], pa.string()).take(pa.array(np.zeros(len(tabella), "i4"))))
        elif campo.name not in tabella.column_names:
            colonne.append(pa.nulls(len(tabella), campo.type))
        elif (c := tabella[campo.name]).type == campo.type:
            colonne.append(c)
        elif c.null_count == len(c):
            colonne.append(pa.nulls(len(tabella), campo.type))
        elif pa.types.is_floating(campo.type) or pa.types.is_list(c.type) and pa.types.is_list(campo.type):
            colonne.append(c.cast(campo.type))
        else:
            raise ValueError(f"{file}, {nome}: «{campo.name}» è {c.type}, attesa {campo.type}")
    return pa.table(colonne, schema=schema)


def unisci(parti, uscita):
    """Le tabelle finiscono una dopo l'altra in un solo file, a blocchi."""
    tabelle = [t for _, esito, _ in parti for t in esito["tabelle"]]
    schema = schema_comune(pq.read_schema(uscita / t["parte"]) for t in tabelle)
    provvisorio = uscita.parent / "tweet_originali.tmp"
    with pq.ParquetWriter(provvisorio, schema, compression="zstd", compression_level=9) as scrittore:
        for i, t in enumerate(tabelle, 1):
            tabella = adatta(pq.read_table(uscita / t["parte"]), schema, t["file"], t["tabella"])
            scrittore.write_table(tabella, row_group_size=RIGHE_PER_BLOCCO)
            print(f"unita {i}/{len(tabelle)} {t['file']} {t['tabella']} {t['righe']} righe", flush=True)
    os.replace(provvisorio, uscita.parent / "tweet_originali.parquet")
    return tabelle


def verifica(cartella):
    """Rilegge l'archivio finito e lo confronta, tabella per tabella, con quanto letto dagli originali."""
    cartella, inizio, diverse = Path(cartella), 0, []
    archivio = pq.ParquetFile(cartella / "tweet_originali.parquet")
    tabelle = json.loads((cartella / "indice.json").read_text("utf-8"))
    blocco = 0
    for t in tabelle:
        fine = blocco + -(-t["righe"] // RIGHE_PER_BLOCCO)
        letta = archivio.read_row_groups(list(range(blocco, fine)))
        blocco, inizio = fine, inizio + letta.num_rows
        trovata = impronta(letta.select(list(t["impronta"])))
        nomi = set(pc.unique(letta["tabella"]).to_pylist())
        if trovata != t["impronta"] or letta.num_rows != t["righe"] or nomi - {t["tabella"]}:
            diverse.append(f"{t['file']} {t['tabella']}")
    if blocco != archivio.num_row_groups:
        diverse.append("blocchi in più")
    print(f"Controllate {inizio} righe in {len(tabelle)} tabelle. Diverse: {diverse or 'nessuna'}")
    return diverse


def main(origine, uscita, processi=2):
    uscita = Path(uscita)
    parti = uscita / "parti"
    parti.mkdir(parents=True, exist_ok=True)
    file = [f for c in CARTELLE for f in (Path(origine) / c).glob("*.RData") if f.stat().st_size > 1e6]
    file.sort(key=lambda f: -f.stat().st_size)
    fatti = []
    with Pool(processi, maxtasksperchild=1) as gruppo:
        for r in gruppo.imap_unordered(prepara, [(f, parti) for f in file]):
            fatti.append(r)
            righe = sum(t["righe"] for t in r[1]["tabelle"])
            print(f"letto {len(fatti)}/{len(file)} {r[0]} {righe} righe {r[2]:.0f}s", flush=True)
    tabelle = unisci(sorted(fatti), parti)
    (uscita / "indice.json").write_text(json.dumps(tabelle), "utf-8")
    print(f"Totale: {sum(t['righe'] for t in tabelle)} righe in {len(tabelle)} tabelle")


if __name__ == "__main__":
    if sys.argv[1] == "verifica":
        sys.exit(bool(verifica(sys.argv[2])))
    main(sys.argv[1], sys.argv[2])
