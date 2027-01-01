"""Temi automatici: un metodo recente (BERTopic) serve davvero più di uno semplice (NMF)?

    python -m lockdown.temi prepara     sceglie i tweet e li trasforma in numeri (serve requirements-modelli.txt)
    python -m lockdown.temi confronta   calcola i temi con i due metodi e li misura
    python -m lockdown.temi nomi        abbina ai temi i nomi scritti in dati/temi/nomi.csv

I due metodi ricevono gli stessi tweet, le stesse parole e lo stesso numero di temi. Le misure:
- coerenza: le parole di un tema compaiono davvero insieme? Si controlla su tweet mai visti (NPMI, da -1 a 1);
- stabilità: rifacendo i calcoli su un altro 80% dei tweet e con un altro seme, i temi restano gli stessi?
- copertura: quanti tweet ricevono un tema;
- varietà: quante parole appartengono a un tema solo.
"""
import csv
import json
import re
import sys
import time
from itertools import combinations

import numpy as np

from .analisi import ACCOUNT_MINIMI, PAROLA, RISULTATI, _righe, scrivi
from .db import CONFIG, DATI, connetti
from .periodi import GIORNI_COMPLETI

CARTELLA = DATI / "temi"
MODELLO = DATI / "modelli" / "minilm"
AL_GIORNO, DI_CONTROLLO = 5_000, 35_000  # con pochi tweet di controllo le coppie di parole non si incontrano mai
TEMI, PAROLE, PROVE, SEME = 20, 10, 5, 42
# Tra i tweet raccolti ce ne sono in spagnolo e portoghese: si tengono quelli con almeno due di queste parole
ITALIANO = r"\b(che|di|il|gli|è|sono|non|della|nella|per|una|anche|più|questo|questa|del|dei|ho|ha|hanno|perché|mi)\b"
PULIZIA = r"https?://\S+|@\w+|&\w+;"


def vuote():
    return set((CONFIG / "parole_vuote.txt").read_text("utf-8").split())


def campione(con, al_giorno, seme=SEME):
    """Tweet originali in italiano, di almeno cinque parole, lo stesso numero per ogni giorno completo."""
    righe = []
    for giorno in GIORNI_COMPLETI:
        righe += _righe(con, """
            WITH puliti AS (
                SELECT id_tweet, utente, lower(regexp_replace(testo, ?, ' ', 'g')) AS testo
                FROM tweet WHERE tipo = 'originale' AND testo IS NOT NULL AND ora_it::DATE = ?
            ), unici AS (
                SELECT any_value(id_tweet ORDER BY id_tweet) AS id_tweet, any_value(utente ORDER BY id_tweet) AS utente,
                    testo FROM puliti GROUP BY testo
            )
            SELECT id_tweet, utente, testo, ?::DATE AS giorno FROM unici
            WHERE len(regexp_extract_all(testo, ?)) >= 2 AND len(regexp_extract_all(testo, ?)) >= 5
            ORDER BY hash(id_tweet, ?), id_tweet LIMIT ?
        """, [PULIZIA, giorno, giorno, ITALIANO, PAROLA, seme, al_giorno])
    return righe


def vocabolario(testi, utenti, minimo=ACCOUNT_MINIMI):
    """Solo parole usate da almeno `minimo` account diversi, senza quelle vuote."""
    account, escluse, parola = {}, vuote(), re.compile(PAROLA)
    for testo, utente in zip(testi, utenti, strict=True):
        for p in set(parola.findall(testo)) - escluse:
            account.setdefault(p, set()).add(utente)
    return sorted(p for p, u in account.items() if len(u) >= minimo)


def con_nmf(testi, _, parole, seme):
    from sklearn.decomposition import NMF
    from sklearn.feature_extraction.text import TfidfVectorizer

    tabella = TfidfVectorizer(vocabulary=parole, token_pattern=PAROLA, sublinear_tf=True).fit_transform(testi)
    modello = NMF(TEMI, init="nndsvda", random_state=seme, max_iter=400)
    pesi = modello.fit_transform(tabella)
    assegnati = np.where(pesi.max(axis=1) > 0, pesi.argmax(axis=1), -1)
    return assegnati, [[parole[i] for i in riga.argsort()[::-1][:PAROLE]] for riga in modello.components_]


def con_bertopic(testi, vettori, parole, seme):
    from bertopic import BERTopic
    from hdbscan import HDBSCAN
    from sklearn.feature_extraction.text import CountVectorizer
    from umap import UMAP

    modello = BERTopic(
        embedding_model=None, language="multilingual",  # con "english" toglierebbe le lettere accentate
        nr_topics=TEMI + 1, top_n_words=PAROLE,  # +1: il gruppo dei tweet senza tema
        umap_model=UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine", random_state=seme),
        hdbscan_model=HDBSCAN(min_cluster_size=max(15, len(testi) // 500), min_samples=10, core_dist_n_jobs=6),
        vectorizer_model=CountVectorizer(vocabulary=parole, token_pattern=PAROLA),
    )
    assegnati, _ = modello.fit_transform(testi, vettori)
    temi = modello.get_topics()
    return np.array(assegnati), [[p for p, _ in temi[k] if p] for k in sorted(temi) if k >= 0]


METODI = {"nmf": con_nmf, "bertopic": con_bertopic}


def coerenza(temi, testi):
    """NPMI medio delle coppie di parole di ogni tema; -1 se due parole non compaiono mai insieme."""
    from sklearn.feature_extraction.text import CountVectorizer

    parole = sorted({p for t in temi for p in t})
    x = CountVectorizer(vocabulary=parole, token_pattern=PAROLA, binary=True).fit_transform(testi).astype(np.int64)
    insieme, posto = (x.T @ x).toarray() / len(testi), {p: i for i, p in enumerate(parole)}

    def npmi(a, b):
        i, j = posto[a], posto[b]
        if (pab := insieme[i, j]) == 0:
            return -1.0
        return float(np.log(pab / (insieme[i, i] * insieme[j, j])) / -np.log(pab)) if pab < 1 else 1.0

    return [float(np.mean([npmi(a, b) for a, b in combinations(t, 2)])) for t in temi]


def somiglianza(uno, due):
    """Abbina ogni tema di una prova al più simile dell'altra; media delle parole in comune (0 = nessuna, 1 = tutte)."""
    from scipy.optimize import linear_sum_assignment

    comuni = np.array([[len(set(a) & set(b)) / len(set(a) | set(b)) for b in due] for a in uno])
    righe, colonne = linear_sum_assignment(-comuni)
    return float(comuni[righe, colonne].sum() / max(len(uno), len(due)))


def varieta(temi):
    tutte = [p for t in temi for p in t]
    return sum(tutte.count(p) == 1 for p in tutte) / len(tutte)


def misura(metodo, testi, vettori, parole, controllo, prove=PROVE):
    """Il modello su tutti i tweet, più alcune prove su un 80% scelto a caso per vedere se i temi cambiano."""
    calcola = METODI[metodo]
    inizio = time.perf_counter()
    assegnati, temi = calcola(testi, vettori, parole, SEME)
    secondi, versioni = time.perf_counter() - inizio, []
    for prova in range(prove):
        scelti = np.sort(np.random.default_rng(prova).choice(len(testi), int(len(testi) * 0.8), replace=False))
        versioni.append(calcola([testi[i] for i in scelti], vettori[scelti], parole, prova)[1])
    simili = [somiglianza(a, b) for a, b in combinations(versioni, 2)]
    coerenze = coerenza(temi, controllo)
    return assegnati, temi, coerenze, {
        "metodo": metodo, "n": len(testi), "temi": len(temi), "coerenza": float(np.mean(coerenze)),
        "stabilita": float(np.mean(simili)), "stabilita_min": min(simili), "stabilita_max": max(simili),
        "copertura": float((assegnati >= 0).mean()), "varieta": varieta(temi), "secondi": secondi,
    }


def prepara(al_giorno=AL_GIORNO):
    import torch
    from sentence_transformers import SentenceTransformer

    CARTELLA.mkdir(parents=True, exist_ok=True)
    # Un'estrazione sola, poi divisa: così i tweet di controllo non sono tra quelli usati per i temi
    righe = campione(connetti(), al_giorno + DI_CONTROLLO // len(GIORNI_COMPLETI))
    usati, controllo, visti = [], [], {}
    for r in righe:
        visti[r["giorno"]] = visti.get(r["giorno"], 0) + 1
        (usati if visti[r["giorno"]] <= al_giorno else controllo).append(r)
    inizio = time.perf_counter()
    modello = SentenceTransformer(str(MODELLO), device="cuda" if torch.cuda.is_available() else "cpu")
    vettori = modello.encode([r["testo"] for r in usati], batch_size=256, normalize_embeddings=True)
    print(f"{len(usati)} tweet trasformati in {time.perf_counter() - inizio:.0f} secondi")
    np.save(CARTELLA / "vettori.npy", vettori)
    dati = {"usati": [[r["testo"], r["utente"], str(r["giorno"])] for r in usati],
            "controllo": [r["testo"] for r in controllo]}
    (CARTELLA / "campione.json").write_text(json.dumps(dati, ensure_ascii=False), "utf-8")


def confronta():
    dati = json.loads((CARTELLA / "campione.json").read_text("utf-8"))
    testi, utenti, _ = (list(c) for c in zip(*dati["usati"], strict=True))
    vettori, parole = np.load(CARTELLA / "vettori.npy"), vocabolario(testi, utenti)
    print(f"{len(testi)} tweet, {len(parole)} parole")
    confronto, uscita = [], {}
    for metodo in METODI:
        assegnati, temi, coerenze, misure = misura(metodo, testi, vettori, parole, dati["controllo"])
        confronto.append(misure)
        print({k: round(v, 3) if isinstance(v, float) else v for k, v in misure.items()}, flush=True)
        uscita[metodo] = {"temi": temi, "coerenza": coerenze, "assegnati": assegnati.tolist()}
    (CARTELLA / "esito.json").write_text(json.dumps(uscita, ensure_ascii=False), "utf-8")
    scrivi("b1_confronto", confronto)


def nomi():
    """I nomi sono scritti da chi legge le parole, mescolate e senza sapere quale metodo le ha prodotte.

    Dalle parole pubblicate si tolgono i nomi di persona, tranne chi aveva un ruolo pubblico nell'emergenza.
    """
    esito = json.loads((CARTELLA / "esito.json").read_text("utf-8"))
    with open(CARTELLA / "nomi.csv", encoding="utf-8") as f:
        scritti = {r["parole"]: r for r in csv.DictReader(f, delimiter=";")}
    esclusi, temi, chiari = set((DATI / "esclusi.txt").read_text("utf-8").split()), [], {}
    for metodo, e in esito.items():
        assegnati = np.array(e["assegnati"])
        suoi = [{
            "metodo": metodo, "nome": scritti[" ".join(parole)]["nome"],
            "chiaro": scritti[" ".join(parole)]["chiaro"] == "si",
            "n": int((assegnati == k).sum()), "quota": float((assegnati == k).mean()), "coerenza": e["coerenza"][k],
            "parole": " ".join(p for p in parole if p not in esclusi),
        } for k, parole in enumerate(e["temi"])]
        buoni = [t for t in suoi if t["chiaro"]]
        chiari[metodo] = {"chiari": len(buoni), "copertura_chiari": sum(t["quota"] for t in buoni),
                          "generico": max((t["quota"] for t in suoi if not t["chiaro"]), default=0.0)}
        temi += suoi
    with open(RISULTATI / "b1_confronto.csv", encoding="utf-8") as f:
        scrivi("b1_confronto", [r | chiari[r["metodo"]] for r in csv.DictReader(f)])
    scrivi("b1_temi", temi)


if __name__ == "__main__":
    comandi = {"prepara": prepara, "confronta": confronta, "nomi": nomi}
    if len(sys.argv) != 2 or sys.argv[1] not in comandi:
        raise SystemExit(__doc__)
    comandi[sys.argv[1]]()
