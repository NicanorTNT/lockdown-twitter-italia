"""Classificatore: un modello riconosce i tweet sul Covid meglio del filtro di parole?

    python -m lockdown.classificatore prepara     sceglie i tweet da leggere, in dati/classificatore/
    python -m lockdown.classificatore scegli      confronta i modelli sugli esempi e congela il migliore
    python -m lockdown.classificatore prova       lo misura sui tweet tenuti da parte; ripetibile con gli stessi esiti

Servono le librerie di requirements-modelli.txt. Criteri di lettura, metrica e soglie sono stati scritti prima di
leggere i tweet e di vedere i risultati.

Il modello non sostituisce il filtro: i tweet che il filtro trova restano «sì», perché nella verifica erano tutti
giusti, e il modello cerca tra gli altri. Gli esempi sono etichettati in automatico; la prova finale con una
seconda etichettatura automatica, che non conosceva il filtro né le prime risposte (del progetto aveva visto solo un
breve indice di appunti). Tra i suoi tweet erano mescolati i 50 già letti da una persona, per sapere quanto concorda
con lei.
"""
import json
import random
import re
import sys

import numpy as np

from .analisi import RISULTATI, _giorni, _righe, scrivi
from .db import DATI, connetti, vocabolario
from .periodi import GIORNI_COMPLETI
from .validazione import VERIFICA, accordo, da_leggere, leggi_risposte

CARTELLA = DATI / "classificatore"
MINILM = DATI / "modelli" / "minilm"
STRATI = ("filtro", "sospetti", "altri")
PROVA = {"filtro": 20, "sospetti": 130, "altri": 250}
ESEMPI = {"filtro": 0, "sospetti": 400, "altri": 400}
PRECISIONE_MINIMA, KAPPA_MINIMO = 0.80, 0.60
CRITERI = """Domanda: questo tweet parla del Covid o delle sue conseguenze?
I tweet sono in gran parte italiani, scritti tra il 10 marzo e il 3 aprile 2020, durante il lockdown.

si = dal testo si capisce che parla di almeno una di queste cose, anche senza nominare il virus:
  - virus, contagi, malati, morti dell'epidemia, ospedali e medici impegnati nell'emergenza, mascherine, tamponi;
  - decreti, divieti, controlli, autocertificazioni, chiusure di negozi, scuole, confini, campionati;
  - aiuti, crisi economica, scelte del governo o dell'Europa per l'emergenza;
  - la vita in casa per obbligo: «restate a casa», «non si può uscire», «quando tutto questo finirà», canzoni dai
    balconi, lezioni a distanza, file al supermercato, noia o nostalgia dovute all'isolamento;
  - battute, insulti e polemiche su uno di questi argomenti.
no = tutto il resto, anche se è di quei giorni:
  - politica, sport, televisione, amore, lavoro senza un legame visibile con l'emergenza;
  - stare in casa, uscire, annoiarsi, ammalarsi in un senso che varrebbe in qualunque altro anno;
  - saluti, frasi generiche e testi in un'altra lingua che non ne parlano.
dubbio = c'è un indizio concreto, ma il testo da solo ammette davvero le due letture. Se l'unico motivo per pensare al
  Covid è la data, la risposta è no, non dubbio.

Conta solo ciò che è scritto. [link] e @utente sostituiscono indirizzi e nomi."""


# I tweet da leggere
def campione(con, esclusi=(), testi_esclusi=(), prova=PROVA, esempi=ESEMPI, seme=2020):
    """Prima la prova finale, poi gli esempi, che non ripetono mai un testo della prova. Restituisce anche i pesi."""
    con.execute(f"""
        CREATE OR REPLACE TEMP TABLE divisi AS
        SELECT id_tweet, testo, CASE WHEN regexp_matches(testo, ?) THEN 'filtro'
            WHEN regexp_matches(testo, ?) THEN 'sospetti' ELSE 'altri' END AS strato
        FROM tweet WHERE gruppo = 'scritti' AND testo IS NOT NULL AND ora_it::DATE IN ({_giorni(GIORNI_COMPLETI)})
    """, [vocabolario("largo"), vocabolario("sospetti")])
    conteggi = dict(con.execute("SELECT strato, count(*) FROM divisi GROUP BY 1").fetchall())
    pesi = {s: conteggi.get(s, 0) / sum(conteggi.values()) for s in STRATI}
    esito, visti = {"prova": [], "esempi": []}, set(testi_esclusi)
    esclusi, avanzati = set(map(str, esclusi)), {}
    for strato in STRATI:
        # un margine per i testi ripetuti, che si saltano
        quanti = 1000 + 2 * (prova[strato] + esempi[strato]) + len(esclusi)
        avanzati[strato] = iter(_righe(con, """
            SELECT id_tweet, testo, strato FROM divisi WHERE strato = ? ORDER BY hash(id_tweet, ?), id_tweet LIMIT ?
        """, [strato, seme, quanti]))
    for nome, posti in (("prova", prova), ("esempi", esempi)):
        for strato in STRATI:
            presi = 0
            while presi < posti[strato]:
                if (r := next(avanzati[strato], None)) is None:
                    raise ValueError(f"{nome}, {strato}: solo {presi} tweet su {posti[strato]}")
                testo = da_leggere(r["testo"])
                if str(r["id_tweet"]) not in esclusi and testo not in visti:
                    visti.add(testo)
                    esito[nome].append({"id": str(r["id_tweet"]), "testo": testo, "strato": strato})
                    presi += 1
        random.Random(seme).shuffle(esito[nome])
    return esito, pesi


def gia_letti(cartella=VERIFICA):
    """I 300 tweet della verifica: {riga: (id, strato, testo)}."""
    chiave = json.loads((cartella / "chiave.json").read_text("utf-8"))["righe"]
    pagina = (cartella / "etichetta.html").read_text("utf-8")
    testi = {str(r): t for r, t in json.loads(re.search(r"^const T=(.*);$", pagina, re.M)[1])}
    nomi = {"stretto": "filtro", "solo_largo": "filtro"}
    return {r: (i, nomi.get(s, s), testi[r]) for r, (_, s, i) in chiave.items()}


def scrivi_letture(file, tweet):
    """Chi legge riceve solo numero e testo."""
    file.write_text("\n".join(f"{t['riga']}\t{' '.join(t['testo'].split())}" for t in tweet) + "\n", "utf-8")


def prepara(con, cartella=CARTELLA, verifica=VERIFICA, seme=2020):
    if (cartella / "chiave.json").exists():
        raise SystemExit(f"{cartella} è già pronta: rifarla cambierebbe i tweet sotto le risposte già date")
    vecchi = gia_letti(verifica)
    esito, pesi = campione(con, [i for i, _, _ in vecchi.values()], [t for _, _, t in vecchi.values()], seme=seme)
    ricontrollo = (verifica / "ricontrollo.csv").read_text("utf-8-sig").splitlines()[1:]
    umani = [{"id": vecchi[r][0], "testo": vecchi[r][2], "strato": vecchi[r][1], "vecchia_riga": r}
             for r in (riga.split(";")[0] for riga in ricontrollo if riga)]
    # I 50 letti da una persona si confondono con gli altri; restano fuori dalla misura del modello
    esito["prova"] += umani
    random.Random(seme + 1).shuffle(esito["prova"])
    cartella.mkdir(parents=True, exist_ok=True)
    for nome, tweet in esito.items():
        for riga, t in enumerate(tweet, 1):
            t["riga"] = str(riga)
        scrivi_letture(cartella / f"{nome}.txt", tweet)
    (cartella / "criteri.txt").write_text(CRITERI + "\n", "utf-8")
    (cartella / "chiave.json").write_text(json.dumps({"pesi": pesi} | esito, ensure_ascii=False), "utf-8")
    return cartella


# I modelli
def prepara_testo(testo):
    return re.sub(r"\[link\]|@utente", " ", testo).strip()


def con_parole(testi, seme=42):
    """Conta gruppi di 3-5 lettere: «chiuso», «chiusi» e «chiusura» si assomigliano."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    def nuovo(c):
        return make_pipeline(TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True),
                             LogisticRegression(C=c, class_weight="balanced", max_iter=2000, random_state=seme))
    return nuovo, np.array(testi, dtype=object)


def con_significato(testi, seme=42):
    """MiniLM trasforma ogni tweet in 384 numeri: frasi di significato simile ricevono numeri simili."""
    import torch
    from sentence_transformers import SentenceTransformer
    from sklearn.linear_model import LogisticRegression

    modello = SentenceTransformer(str(MINILM), device="cuda" if torch.cuda.is_available() else "cpu")

    def nuovo(c):
        return LogisticRegression(C=c, class_weight="balanced", max_iter=2000, random_state=seme)
    return nuovo, modello.encode(testi, batch_size=256, normalize_embeddings=True)


MODELLI = {"parole": con_parole, "significato": con_significato}
FORZE = (0.1, 0.3, 1, 3, 10, 30)


# Le misure
def punteggi(vere, date, pesi):
    """Precisione, richiamo e F1 pesati come nella realtà. Accetta anche matrici, una prova per riga."""
    giusti, trovati, da_trovare = ((pesi * x).sum(-1) for x in (vere & date, date, vere))
    return (giusti / np.maximum(trovati, 1e-12), giusti / np.maximum(da_trovare, 1e-12),
            2 * giusti / np.maximum(trovati + da_trovare, 1e-12))


def pesa(strati, quote):
    """Ogni tweet rappresenta una parte uguale del suo strato."""
    strati = np.array(strati)
    return np.array([quote[s] / (strati == s).sum() for s in strati])


def soglia_migliore(vere, probabilita, trovati, pesi, minima=PRECISIONE_MINIMA):
    """La soglia con l'F1 più alto tra quelle con abbastanza segnalati giusti. Senza nessuna, si tiene il filtro."""
    prove = np.unique(probabilita[~trovati])[:, None]
    precisione, _, f1 = punteggi(vere, trovati | (probabilita >= prove), pesi)
    f1 = np.where(precisione >= minima, f1, -1)
    i = int(f1.argmax())
    return (float(prove[i, 0]), float(f1[i])) if f1[i] >= 0 else (2.0, float(punteggi(vere, trovati, pesi)[2]))


def convalida(nuovo, x, vere, trovati, parti=5, seme=42):
    """Probabilità di ogni tweet secondo un modello che non lo ha mai visto. Impara solo da ciò che il filtro perde."""
    from sklearn.model_selection import StratifiedKFold

    altri, esito = np.flatnonzero(~trovati), np.ones(len(vere))
    for impara, controlla in StratifiedKFold(parti, shuffle=True, random_state=seme).split(altri, vere[altri]):
        modello = nuovo().fit(x[altri[impara]], vere[altri[impara]])
        esito[altri[controlla]] = modello.predict_proba(x[altri[controlla]])[:, 1]
    return esito


def intervalli(vere, date, strati, pesi, prove=4000, seme=42):
    """Filtro e modello sugli stessi tweet, con gli intervalli al 95%: si riestrae dentro ogni strato."""
    caso, strati, trovati = np.random.default_rng(seme), np.array(strati), np.array(strati) == "filtro"
    posti = [np.flatnonzero(strati == s) for s in STRATI if (strati == s).any()]
    i = np.concatenate([p[caso.integers(0, len(p), (prove, len(p)))] for p in posti], axis=1)
    righe, valori = [], {}
    for metodo, scelte in (("filtro", trovati), ("modello", date)):
        valori[metodo] = (punteggi(vere, scelte, pesi), punteggi(vere[i], scelte[i], pesi[i]))
    valori["vantaggio"] = tuple([m - f for f, m in zip(valori["filtro"][k], valori["modello"][k], strict=True)]
                                for k in (0, 1))
    for metodo, (punti, estratti) in valori.items():
        for misura, punto, e in zip(("precisione", "richiamo", "f1"), punti, estratti, strict=True):
            basso, alto = np.quantile(e, [0.025, 0.975])
            righe.append({"metodo": metodo, "misura": misura, "n": len(vere), "valore": float(punto),
                          "basso": float(basso), "alto": float(alto)})
    return righe


def vince(righe):
    valori = {(r["metodo"], r["misura"]): r for r in righe}
    return valori["vantaggio", "f1"]["basso"] > 0 and valori["modello", "precisione"]["valore"] >= PRECISIONE_MINIMA


# I passi
def carica_esempi(cartella=CARTELLA, verifica=VERIFICA):
    """Gli 800 nuovi e i 300 della verifica: testi, strati e risposte."""
    chiave = json.loads((cartella / "chiave.json").read_text("utf-8"))
    nuove = leggi_risposte(cartella / "esempi.csv", {t["riga"] for t in chiave["esempi"]})
    righe = [(t["testo"], t["strato"], nuove[t["riga"]]) for t in chiave["esempi"]]
    vecchi = gia_letti(verifica)
    vecchie = leggi_risposte(verifica / "risposte_automatiche.csv", vecchi.keys())
    righe += [(testo, strato, vecchie[r]) for r, (_, strato, testo) in vecchi.items()]
    testi, strati, risposte = zip(*righe, strict=True)
    return [prepara_testo(t) for t in testi], list(strati), np.array(risposte), chiave["pesi"]


def scegli(cartella=CARTELLA):
    """Confronta i modelli con la convalida incrociata e scrive la scelta: da qui in poi non si tocca più."""
    if (cartella / "prova.json").exists():
        raise SystemExit("La prova finale è già stata fatta: cambiare modello adesso la renderebbe inutile")
    testi, strati, risposte, quote = carica_esempi(cartella)
    vere, trovati, pesi = risposte == "si", np.array(strati) == "filtro", pesa(strati, quote)
    esito = [{"modello": "filtro", "forza": 0, "soglia": 2.0, "f1": float(punteggi(vere, trovati, pesi)[2])}]
    for nome, crea in MODELLI.items():
        nuovo, x = crea(testi)
        for forza in FORZE:
            probabilita = convalida(lambda c=forza, n=nuovo: n(c), x, vere, trovati)
            soglia, f1 = soglia_migliore(vere, probabilita, trovati, pesi)
            esito.append({"modello": nome, "forza": forza, "soglia": soglia, "f1": f1})
    for e in esito:
        print(f"{e['modello']:12} C {e['forza']:<5} soglia {e['soglia']:.2f}  F1 {e['f1']:.3f}")
    scelto = max((e for e in esito if e["modello"] != "filtro"), key=lambda e: e["f1"])
    (cartella / "scelta.json").write_text(json.dumps({"scelto": scelto, "confronto": esito}, indent=1), "utf-8")
    return scelto


def controlla_ripetizione(file, date):
    if file.exists() and json.loads(file.read_text("utf-8"))["date"] != date.tolist():
        raise SystemExit("La prova finale rifatta dà esiti diversi: i risultati pubblicati non sono riproducibili")


def prova(cartella=CARTELLA, verifica=VERIFICA, uscita=RISULTATI):
    """Il modello scelto, addestrato su tutti gli esempi, sui tweet della seconda etichettatura.

    Dopo la prima volta `scegli` si blocca, quindi rifarla può solo confermare gli stessi esiti.
    """
    file = cartella / "prova.json"
    scelta = json.loads((cartella / "scelta.json").read_text("utf-8"))
    scelto = scelta["scelto"]
    chiave = json.loads((cartella / "chiave.json").read_text("utf-8"))
    lette = leggi_risposte(cartella / "prova.csv", {t["riga"] for t in chiave["prova"]})
    finali = [t for t in chiave["prova"] if "vecchia_riga" not in t]
    testi, strati, risposte, quote = carica_esempi(cartella, verifica)
    nuovo, x = MODELLI[scelto["modello"]](testi + [prepara_testo(t["testo"]) for t in finali])
    altri = np.flatnonzero(np.array(strati) != "filtro")
    modello = nuovo(scelto["forza"]).fit(x[altri], (risposte == "si")[altri])
    strati = [t["strato"] for t in finali]
    probabilita = modello.predict_proba(x[len(testi):])[:, 1]
    date, pesi = (np.array(strati) == "filtro") | (probabilita >= scelto["soglia"]), pesa(strati, quote)
    risposte = np.array([lette[t["riga"]] for t in finali])
    righe = [{"dubbi": d} | r for d, si in (("no", ["si"]), ("si", ["si", "dubbio"]))
             for r in intervalli(np.isin(risposte, si), date, strati, pesi)]
    # La seconda etichettatura e la persona sugli stessi 50 tweet
    umane = leggi_risposte(verifica / "ricontrollo.csv", {t["vecchia_riga"] for t in chiave["prova"]
                                                          if "vecchia_riga" in t})
    automatiche = {t["vecchia_riga"]: lette[t["riga"]] for t in chiave["prova"] if "vecchia_riga" in t}
    concordi = accordo(automatiche, umane)[0]
    dettaglio = [{"strato": s, "peso": quote[s], "letti": strati.count(s),
                  "sul_covid": int(((np.array(strati) == s) & (risposte == "si")).sum()),
                  "segnalati": int(((np.array(strati) == s) & date).sum()),
                  "giusti": int(((np.array(strati) == s) & date & (risposte == "si")).sum())} for s in STRATI]
    controlla_ripetizione(file, date)
    file.write_text(json.dumps({"scelto": scelto, "vince": bool(vince(righe[:9])),
                                "date": date.tolist(), "probabilita": probabilita.tolist()}), "utf-8")
    migliori = {e["modello"]: e for e in sorted(scelta["confronto"], key=lambda e: e["f1"])}
    scrivi("a5_classificatore_scelta", [{"modello": m, "n": len(testi), "f1": e["f1"]} for m, e in migliori.items()],
           uscita)
    scrivi("a5_classificatore", righe, uscita)
    scrivi("a5_classificatore_strati", dettaglio, uscita)
    scrivi("a5_classificatore_accordo", concordi, uscita)
    print(*righe, *dettaglio, *concordi, sep="\n")
    print("Il modello batte il filtro" if vince(righe[:9]) else "Il modello non batte il filtro")
    return righe


def main(argomenti):
    if argomenti == ["prepara"]:
        print(f"Creata {prepara(connetti())}")
    elif argomenti == ["scegli"]:
        print("Scelto:", scegli())
    elif argomenti == ["prova"]:
        prova()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
