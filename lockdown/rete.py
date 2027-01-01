"""Rete dei retweet: quanto è concentrata l'attenzione e quanto sono separati i gruppi. Solo misure aggregate.

    python -m lockdown.rete             con i tweet veri
    python -m lockdown.rete --esempio   con quelli inventati

Ogni nodo è un account, ogni collegamento indica chi ritwitta chi. Queste misure dipendono dalla grandezza della rete,
quindi ogni giorno, e ogni argomento, si confronta con lo stesso numero di retweet estratti a caso.

Un tweet virale crea un finto gruppo: migliaia di account che hanno in comune solo quel retweet. Per questo ogni misura
è ripetuta sul «nucleo», cioè su chi nella giornata ha ritwittato almeno tre autori diversi. Gruppi e argomenti si
studiano solo lì.

I nomi non servono mai: gli account diventano numeri progressivi e la rete non viene salvata. Un gruppo è descritto
solo dai temi di cui parla, se ha almeno 1.000 account e non ruota intorno a una sola persona.
"""
import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, permutations

import igraph as ig
import leidenalg
import numpy as np

from .analisi import RISULTATI, _giorni, scrivi
from .db import CONFIG, DATI, connetti, vocabolario
from .periodi import GIORNI_COMPLETI

RETWEET = {"tutti": 700_000, "nucleo": 500_000}
RETWEET_ARGOMENTO = 80_000
AUTORI_NUCLEO = 3
ACCOUNT_PER_GRUPPO = 1_000
QUOTA_UNA_PERSONA = 0.5
SEMI = 3
RETI_CASUALI = 2


def temi():
    with open(CONFIG / "famiglie.csv", encoding="utf-8") as f:
        return {r["famiglia"]: "(?i)" + r["espressione"] for r in csv.DictReader(f, delimiter=";")}


def prepara(con, giorni):
    """Lo stesso tweet può essere ritwittato migliaia di volte: le parole si cercano una volta sola."""
    espressioni = [vocabolario("stretto"), *temi().values()]
    colonne = ", ".join(f"regexp_matches(testo, ?) AS t{i}" for i in range(len(espressioni)))
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE rt AS
        SELECT id_tweet, id_rt, hash(utente) AS da, hash(utente_rt) AS a, ora_it::DATE AS giorno
        FROM tweet WHERE tipo = 'retweet' AND utente_rt IS NOT NULL AND utente <> utente_rt
            AND ora_it::DATE IN ({_giorni(giorni)})
    """)
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE argomenti AS
        SELECT id_rt, {colonne} FROM (
            SELECT id_rt, coalesce(min(testo), '') AS testo FROM tweet
            WHERE tipo = 'retweet' AND ora_it::DATE IN ({_giorni(giorni)}) GROUP BY id_rt
        )
    """, espressioni)


def estrai(con, giorno, seme=42):
    """I retweet di un giorno in ordine casuale: chi ritwitta, chi è ritwittato, di che cosa si parla."""
    argomenti = [f"t{i}" for i in range(len(temi()) + 1)]
    r = con.execute(f"""
        SELECT da, a, {", ".join(argomenti)} FROM rt JOIN argomenti USING (id_rt)
        WHERE giorno = ? ORDER BY hash(id_tweet, ?), id_tweet
    """, [giorno, seme]).fetchnumpy()
    n = len(r["da"])
    _, codici = np.unique(np.concatenate([r["da"], r["a"]]), return_inverse=True)
    return codici[:n], codici[n:], np.column_stack([np.asarray(r[t], bool) for t in argomenti])


def nel_nucleo(da, a, autori=AUTORI_NUCLEO):
    """Vero per i retweet fatti da chi ha ritwittato almeno `autori` account diversi."""
    coppie = np.unique(da.astype(np.int64) * (int(a.max()) + 1) + a)
    diversi = np.bincount(coppie // (int(a.max()) + 1), minlength=int(da.max()) + 1)
    return diversi[da] >= autori


def intorno_a_uno(gruppo, da, a):
    """Per ogni gruppo, la quota dei suoi retweet che va al solo account più ritwittato."""
    esito = np.zeros(gruppo.max() + 1)
    coppie, volte = np.unique(gruppo[da] * len(gruppo) + a, return_counts=True)
    np.maximum.at(esito, coppie // len(gruppo), volte)
    return esito / np.maximum(1, np.bincount(gruppo[da], minlength=len(esito)))


def concentrazione(a):
    """Quota ricevuta dall'1% di account più ritwittati, e quanti account bastano per arrivare a metà dei retweet."""
    ricevuti = np.sort(np.bincount(a)[np.unique(a)])[::-1]
    primi = max(1, round(len(ricevuti) / 100))
    meta = int(np.searchsorted(np.cumsum(ricevuti), ricevuti.sum() / 2)) + 1
    return {"ritwittati": len(ricevuti), "quota_1_per_cento": ricevuti[:primi].sum() / len(a), "account_per_meta": meta}


def grafo(da, a):
    """Rete non orientata: il peso di un collegamento è il numero di retweet tra i due account."""
    nodi, codici = np.unique(np.concatenate([da, a]), return_inverse=True)
    da, a = codici[: len(da)], codici[len(da):]
    coppie, pesi = np.unique(np.minimum(da, a) * len(nodi) + np.maximum(da, a), return_counts=True)
    g = ig.Graph(n=len(nodi), edges=np.column_stack([coppie // len(nodi), coppie % len(nodi)]))
    g.es["weight"] = pesi.tolist()
    return g, da, a


def dividi(g, seme):
    """Algoritmo di Leiden. La modularità va da 0 (nessun gruppo) a 1 (gruppi del tutto separati)."""
    p = leidenalg.find_partition(g, leidenalg.ModularityVertexPartition, weights="weight", seed=seme, n_iterations=2)
    return p.membership, p.modularity


def a_caso(da, a, seme):
    """Ogni account fa e riceve tanti retweet quanti nella rete vera, ma da chi capita."""
    mescolati = np.random.default_rng(seme).permutation(a)
    diversi = da != mescolati
    return da[diversi], mescolati[diversi]


def misura(da, a, semi=SEMI, casuali=RETI_CASUALI):
    g, da, a = grafo(da, a)
    prove = [dividi(g, s) for s in range(semi)]
    migliore = np.array(max(prove, key=lambda p: p[1])[0])
    grandezza = np.bincount(migliore)
    grandi, di_uno = grandezza >= ACCOUNT_PER_GRUPPO, intorno_a_uno(migliore, da, a) > QUOTA_UNA_PERSONA
    finte = [dividi(grafo(*a_caso(da, a, s))[0], s)[1] for s in range(casuali)]
    simili = [ig.compare_communities(x[0], y[0], method="nmi") for x, y in combinations(prove, 2)]
    return {
        "n": len(da), "account": g.vcount(), **concentrazione(a),
        "separazione": max(p[1] for p in prove), "separazione_caso": sum(finte) / len(finte),
        "stabilita": sum(simili) / len(simili) if simili else 1.0,
        "tra_gruppi": float((migliore[da] != migliore[a]).mean()),
        "gruppi_grandi": int((grandi & ~di_uno).sum()), "gruppi_di_uno": int((grandi & di_uno).sum()),
        "account_nei_grandi": int(grandezza[grandi & ~di_uno].sum()) / g.vcount(),
    }, (migliore, da, a)


def descrivi(gruppo, da, a, argomenti, minimo=ACCOUNT_PER_GRUPPO):
    """Una riga per gruppo e una per ogni coppia (chi ritwitta, chi è ritwittato).

    I temi sono quote dei retweet fatti dal gruppo.
    """
    grandezza, nomi = np.bincount(gruppo), ["covid", *temi()]
    adatti = (grandezza >= minimo) & (intorno_a_uno(gruppo, da, a) <= QUOTA_UNA_PERSONA)
    scelti = [g for g in np.argsort(-grandezza, kind="stable") if adatti[g]]
    sigle = {g: f"G{i}" for i, g in enumerate(scelti, 1)}
    righe = []
    for g in scelti:
        suoi = gruppo[da] == g
        righe.append({
            "gruppo": sigle[g], "account": int(grandezza[g]), "n": int(suoi.sum()),
            "interni": float((gruppo[a[suoi]] == g).mean()) if suoi.any() else 0.0,
            **{nome: float(argomenti[suoi, i].mean()) if suoi.any() else 0.0 for i, nome in enumerate(nomi)},
        })
    collegamenti = [
        {"da": sigle[g], "a": sigle[h], "n": int(((gruppo[da] == g) & (gruppo[a] == h)).sum())}
        for g, h in permutations(scelti, 2)
    ]
    return righe, collegamenti


def lavoro(file, giorno, nome, quanti, minimo=None):
    """Una rete: `tutti`, `nucleo`, oppure i retweet del nucleo su un argomento (`covid`, `altro`)."""
    with np.load(file) as f:
        da, a, argomenti, nucleo = (f[k] for k in ("da", "a", "argomenti", "nucleo"))
    scelti = {"tutti": np.ones(len(da), bool), "nucleo": nucleo, "covid": nucleo & argomenti[:, 0],
              "altro": nucleo & ~argomenti[:, 0]}[nome]
    scelti = np.flatnonzero(scelti)[:quanti]
    misure, (gruppo, x, y) = misura(da[scelti], a[scelti])
    righe, legami = descrivi(gruppo, x, y, argomenti[scelti], minimo) if minimo else ([], [])
    return {"giorno": giorno, "rete": nome} | misure, *([{"giorno": giorno} | r for r in t] for t in (righe, legami))


def calcola(con, uscita=RISULTATI, giorni=GIORNI_COMPLETI, minimo=ACCOUNT_PER_GRUPPO, soglia=None):
    prepara(con, giorni)
    cartella = DATI / "tmp"
    cartella.mkdir(parents=True, exist_ok=True)
    file, disponibili = {}, {k: [] for k in ("tutti", "nucleo", "covid", "altro")}
    try:
        for g in giorni:
            da, a, argomenti = estrai(con, g)
            nucleo = nel_nucleo(da, a)
            file[g] = cartella / f"rete_{os.getpid()}_{g}.npz"
            np.savez(file[g], da=da, a=a, argomenti=argomenti, nucleo=nucleo)
            conteggi = (len(da), nucleo.sum(), (nucleo & argomenti[:, 0]).sum(), (nucleo & ~argomenti[:, 0]).sum())
            for k, n in zip(disponibili, conteggi, strict=True):
                disponibili[k].append(int(n))
        print("retweet disponibili:", disponibili, flush=True)
        quanti = {k: min(n, *disponibili[k]) for k, n in RETWEET.items()}
        per_argomento = min(RETWEET_ARGOMENTO, *disponibili["covid"], *disponibili["altro"])
        quanti |= {"covid": per_argomento, "altro": per_argomento}
        con.close()
        with ProcessPoolExecutor(max_workers=max(1, min(4, (os.cpu_count() or 1) // 2))) as gruppo:
            lavori = [
                gruppo.submit(lavoro, file[g], g, k, quanti[k], minimo if k == "nucleo" and g in estremi else None)
                for estremi in [(giorni[0], giorni[-1])] for k in quanti for g in giorni
            ]
            misure, gruppi, legami = zip(*(x.result() for x in lavori), strict=True)
    finally:  # la rete non deve restare su disco
        for f in file.values():
            f.unlink(missing_ok=True)
    opzioni = {} if soglia is None else {"minimo": soglia}
    tabelle = {
        "c1_rete": [m for m in misure if m["rete"] in RETWEET],
        "c2_rete_argomenti": [m for m in misure if m["rete"] not in RETWEET],
        "c3_gruppi": [r for t in gruppi for r in t],
        "c3_legami": [r for t in legami for r in t],
    }
    return [scrivi(t, righe, uscita, **opzioni) for t, righe in tabelle.items()]


if __name__ == "__main__":
    if "--esempio" in sys.argv:
        calcola(connetti(f"'{(DATI / 'esempio.parquet').as_posix()}'"), DATI / "risultati_esempio", minimo=5, soglia=1)
    else:
        calcola(connetti())
