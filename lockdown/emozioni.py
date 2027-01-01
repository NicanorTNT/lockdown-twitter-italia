"""Emozioni: un modello addestrato (FEEL-IT) le riconosce meglio di un semplice dizionario (ELIta)?

    python -m lockdown.emozioni prepara               sceglie 800 tweet in dati/emozioni/campione.json
    python -m lockdown.emozioni ricontrolla           crea dati/emozioni/ricontrollo.html con 100 tweet
    python -m lockdown.emozioni accordo altre.csv     misura l'accordo tra i due lettori e riprova i metodi
    python -m lockdown.emozioni valuta                misura i metodi (serve requirements-modelli.txt)

I criteri qui sotto sono stati scritti prima di leggere i tweet, e tutti i tweet sono stati letti prima di far girare i
metodi. Le etichette pubblicate sono di Claude (Anthropic), non di una persona. Chi legge non sa che cosa hanno
risposto i metodi, né di che giorno è il tweet.

FEEL-IT conosce solo quattro emozioni e ne assegna sempre una, anche a un tweet che non ne ha. Per questo si prova
anche una versione che può astenersi quando il modello è poco sicuro. L'andamento nel tempo si pubblica solo per le
emozioni con F1 di almeno 0,60.
"""
import json
import random
import re
import sys

import numpy as np

from .analisi import _righe, scrivi
from .db import DATI, connetti
from .periodi import GIORNI_COMPLETI
from .validazione import accordo, da_leggere, da_ricontrollare, leggi_risposte, scrivi_pagina

CARTELLA = DATI / "emozioni"
MODELLI = DATI / "modelli"
QUANTI, SOGLIA_F1 = 800, 0.60
EMOZIONI = {
    "rabbia": "rabbia, indignazione, disgusto, disprezzo, insulti, sarcasmo ostile contro qualcuno",
    "paura": "paura, ansia, preoccupazione per ciò che può succedere",
    "gioia": "gioia, affetto, entusiasmo, divertimento, gratitudine, speranza, orgoglio",
    "tristezza": "tristezza, dolore, nostalgia, delusione, solitudine, scoraggiamento",
    "nessuna": "notizie, informazioni, pubblicità, domande neutre; un'altra emozione, come la sorpresa; emozioni miste "
               "senza una prevalente; testo incomprensibile o in un'altra lingua",
}
CLASSI = list(EMOZIONI)
DOMANDA = {
    "titolo": "Quale emozione esprime chi ha scritto questo tweet?",
    "chiave": "emozioni-__NOME__",
    "risposte": [[c, "Nessuna o altro" if c == "nessuna" else c.capitalize(), c[0]] for c in CLASSI],
    "guida": [f"<strong>{'Nessuna o altro' if c == 'nessuna' else c.capitalize()}:</strong> {d}."
              for c, d in EMOZIONI.items()]
    + ["Conta l'emozione di chi scrive, non quella che il tweet suscita in te: una notizia triste è «nessuna».",
       "Se ce n'è più di una, scegli la più forte. Vai d'istinto."],
}
IN_INGLESE = {"anger": "rabbia", "fear": "paura", "joy": "gioia", "sadness": "tristezza"}
# Le emozioni di ELIta raccolte secondo i criteri qui sopra
DA_ELITA = {"rabbia": "rabbia", "disgusto": "rabbia", "paura": "paura", "gioia": "gioia", "amore": "gioia",
            "tristezza": "tristezza"}


def campione(con, quanti=QUANTI, seme=7):
    """Tweet originali scelti a caso, lo stesso numero per ogni giorno completo. I testi identici valgono una volta."""
    righe = []
    for i, giorno in enumerate(GIORNI_COMPLETI):
        righe += _righe(con, """
            SELECT any_value(id_tweet ORDER BY id_tweet) AS id_tweet, testo FROM tweet
            WHERE tipo = 'originale' AND testo IS NOT NULL AND ora_it::DATE = ?
            GROUP BY testo ORDER BY hash(testo, ?), testo LIMIT ?
        """, [giorno, seme, quanti // len(GIORNI_COMPLETI) + (i < quanti % len(GIORNI_COMPLETI))])
    random.Random(seme).shuffle(righe)
    return [{"riga": i} | r for i, r in enumerate(righe, 1)]


def prepara(con, uscita=CARTELLA, quanti=QUANTI):
    file = uscita / "campione.json"
    if file.exists():
        raise SystemExit(f"{file} esiste già: rifarlo cambierebbe i tweet sotto le etichette già date")
    righe = campione(con, quanti)
    uscita.mkdir(parents=True, exist_ok=True)
    dati = [[r["riga"], str(r["id_tweet"]), da_leggere(r["testo"])] for r in righe]
    file.write_text(json.dumps(dati, ensure_ascii=False), "utf-8")
    return file


def carica(cartella=CARTELLA):
    tweet = json.loads((cartella / "campione.json").read_text("utf-8"))
    return tweet, leggi_risposte(cartella / "etichetta.csv", {str(r) for r, _, _ in tweet}, set(CLASSI))


def ricontrolla(cartella=CARTELLA, quanti=100):
    pagina = cartella / "ricontrollo.html"
    if pagina.exists():
        raise SystemExit(f"{pagina} esiste già: rifarla cambierebbe i tweet sotto le risposte già date")
    tweet, etichette = carica(cartella)
    testi = {str(r): t for r, _, t in tweet}
    scelte = da_ricontrollare(etichette, {"righe": dict.fromkeys(testi, ("tutti", "", ""))}, quanti)
    return scrivi_pagina(pagina, "ricontrollo-emozioni", [[int(r), testi[r]] for r in scelte], DOMANDA)


# I due metodi
def pulito(testo):
    return re.sub(r"\[link\]|@utente", " ", testo).strip()


def leggi_elita(percorso=MODELLI / "elita" / "ELIta_BINARY.txt"):
    dizionario = {}
    for riga in percorso.read_text("utf-8").splitlines():
        parola, emozione, valore = (x.strip() for x in riga.rsplit(",", 2))
        if valore == "1" and emozione in DA_ELITA:
            dizionario.setdefault(radice(parola), set()).add(DA_ELITA[emozione])
    return dizionario


def radice(parola):
    """Toglie la vocale finale delle parole lunghe, così «triste» e «tristi» coincidono."""
    return re.sub(r"[aeiouàèéìòù]$", "", parola) if len(parola) > 4 else parola


def con_elita(testi, dizionario):
    """Ogni parola del dizionario vota per le sue emozioni; vince la più votata, a parità nessuna."""
    esito = []
    for testo in testi:
        voti = dict.fromkeys(CLASSI[:4], 0)
        for pezzo in re.findall(r"[^\W\d_]+|[^\w\s]", testo.lower()):
            for emozione in dizionario.get(radice(pezzo), ()):
                voti[emozione] += 1
        massimo = max(voti.values())
        prime = [e for e, v in voti.items() if v == massimo]
        esito.append(prime[0] if massimo and len(prime) == 1 else "nessuna")
    return esito


def con_feel_it(testi, cartella=MODELLI / "feel-it", gruppo=64):
    """Probabilità delle quattro emozioni, nell'ordine di CLASSI."""
    import torch
    from transformers import AutoModelForSequenceClassification, PreTrainedTokenizerFast

    dove = "cuda" if torch.cuda.is_available() else "cpu"
    # AutoTokenizer di transformers 5 non legge i file di questo modello, che è del 2022
    spezza = PreTrainedTokenizerFast(tokenizer_file=str(cartella / "tokenizer.json"), pad_token="<pad>")
    modello = AutoModelForSequenceClassification.from_pretrained(cartella, weights_only=True).to(dove).eval()
    ordine = [next(i for i, n in modello.config.id2label.items() if IN_INGLESE[n] == c) for c in CLASSI[:4]]
    esito = []
    with torch.inference_mode():
        for i in range(0, len(testi), gruppo):
            pezzi = spezza(testi[i:i + gruppo], padding=True, truncation=True, max_length=128, return_tensors="pt")
            esito.append(modello(**pezzi.to(dove)).logits.softmax(-1)[:, ordine].float().cpu().numpy())
    return np.concatenate(esito)


# Le misure
def f1(vere, date, classe):
    """Precisione, richiamo e F1 di una classe. Accetta anche matrici, una prova per riga."""
    v, d = vere == classe, date == classe
    giusti, trovati, da_trovare = (v & d).sum(-1), d.sum(-1), v.sum(-1)
    return (giusti / np.maximum(trovati, 1), giusti / np.maximum(da_trovare, 1),
            2 * giusti / np.maximum(trovati + da_trovare, 1))


def con_soglia(vere, probabilita, parti=5, seme=42):
    """FEEL-IT che può astenersi. La soglia si sceglie su quattro quinti dei tweet e si prova sull'ultimo."""
    scelte, sicurezza = probabilita.argmax(1), probabilita.max(1)
    parte = np.random.default_rng(seme).permutation(len(vere)) % parti
    esito, soglie = np.empty(len(vere), int), []

    def applica(soglia):
        return np.where(sicurezza >= soglia, scelte, 4)

    for p in range(parti):
        altri = parte != p
        prove = np.unique(np.quantile(sicurezza[altri], np.linspace(0, 0.98, 99)))
        punti = [np.mean([f1(vere[altri], applica(s)[altri], c)[2] for c in range(4)]) for s in prove]
        soglie.append(float(prove[int(np.argmax(punti))]))
        esito[~altri] = applica(soglie[-1])[~altri]
    return esito, soglie


def misura(vere, metodi, prove=2000, seme=42):
    """Una riga per metodo ed emozione, con l'intervallo al 95% dovuto al numero limitato di tweet letti."""
    estratti = np.random.default_rng(seme).integers(0, len(vere), (prove, len(vere)))
    righe = []
    for metodo, date in metodi.items():
        for c in range(4):
            basso, alto = np.quantile(f1(vere[estratti], date[estratti], c)[2], [0.025, 0.975])
            precisione, richiamo, punteggio = (float(x) for x in f1(vere, date, c))
            righe.append({
                "metodo": metodo, "emozione": CLASSI[c], "n": len(vere), "letti": int((vere == c).sum()),
                "assegnati": int((date == c).sum()), "precisione": precisione, "richiamo": richiamo, "f1": punteggio,
                "basso": float(basso), "alto": float(alto), "pubblicabile": punteggio >= SOGLIA_F1,
            })
    return righe


def applica_metodi(tweet, vere):
    testi = [pulito(t) for _, _, t in tweet]
    probabilita = con_feel_it(testi)
    con_astensione, soglie = con_soglia(vere, probabilita)
    print("Soglie scelte:", [round(s, 3) for s in soglie])
    return {
        "feel_it": probabilita.argmax(1), "feel_it_soglia": con_astensione,
        "elita": np.array([CLASSI.index(e) for e in con_elita(testi, leggi_elita())]),
    }


def tutti_e_solo_emozioni(vere, metodi):
    """Le misure su tutti i tweet e poi nel terreno dei metodi: solo i tweet che un'emozione ce l'hanno."""
    con_emozione = vere < 4
    solo = misura(vere[con_emozione], {m: d[con_emozione] for m, d in metodi.items()})
    # la regola per pubblicare vale solo su tutti i tweet, cioè come il modello verrebbe usato
    return [{"su": "tutti"} | r for r in misura(vere, metodi)] + [
        {"su": "con_emozione"} | r | {"pubblicabile": False} for r in solo
    ]


def valuta():
    tweet, etichette = carica()
    vere = np.array([CLASSI.index(etichette[str(r)]) for r, _, _ in tweet])
    metodi = applica_metodi(tweet, vere)
    righe = tutti_e_solo_emozioni(vere, metodi)
    allarmi = [
        {"metodo": m, "n": int((vere == 4).sum()), "falsi_allarmi": float((d[vere == 4] < 4).mean()),
         "giusti": float((d == vere).mean())} for m, d in metodi.items()
    ]
    for r in righe[:12]:
        print(f"{r['metodo']:15}{r['emozione']:10} letti {r['letti']:3}  assegnati {r['assegnati']:3}  prec "
              f"{r['precisione']:.2f}  rich {r['richiamo']:.2f}  F1 {r['f1']:.2f} ({r['basso']:.2f}-{r['alto']:.2f})")
    print(*allarmi, sep="\n")
    scrivi("b2_misure", righe)
    scrivi("b2_falsi_allarmi", allarmi)


def confronta_lettori(uno, due):
    """Quanto concordano sull'emozione, e quanti tweet ne hanno una secondo ciascuno."""
    esito, diverse = accordo(uno, due)
    return esito[0] | {
        "confronto": "emozioni", "con_emozione_primo": sum(uno[r] != "nessuna" for r in due),
        "con_emozione_secondo": sum(e != "nessuna" for e in due.values()),
    }, diverse


def riprova(due):
    """Gli stessi metodi misurati con le risposte del secondo lettore, sui soli tweet che ha letto."""
    tweet, etichette = carica()
    metodi = applica_metodi(tweet, np.array([CLASSI.index(etichette[str(r)]) for r, _, _ in tweet]))
    letti = np.array([str(r) in due for r, _, _ in tweet])
    vere = np.array([CLASSI.index(due[str(r)]) for r, _, _ in tweet if str(r) in due])
    return tutti_e_solo_emozioni(vere, {m: d[letti] for m, d in metodi.items()})


def main(argomenti):
    if argomenti == ["prepara"]:
        print(f"Creato {prepara(connetti())}")
    elif argomenti == ["ricontrolla"]:
        print(f"Creata {ricontrolla()}")
    elif argomenti == ["valuta"]:
        valuta()
    elif len(argomenti) == 2 and argomenti[0] == "accordo":
        pagina = (CARTELLA / "ricontrollo.html").read_text("utf-8")
        attese = {str(t[0]) for t in json.loads(re.search(r"^const T=(.*);$", pagina, re.M)[1])}
        uno, due = carica()[1], leggi_risposte(argomenti[1], attese, set(CLASSI))
        esito, diverse = confronta_lettori(uno, due)
        print(esito, *diverse, sep="\n")
        scrivi("b2_accordo", [esito])
        scrivi("b2_misure_ricontrollate", riprova(due), minimo=1)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
