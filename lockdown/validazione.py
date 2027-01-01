"""Verifica: le parole sul Covid riconoscono davvero i tweet che ne parlano?

    python -m lockdown.validazione prepara                crea dati/verifica/etichetta.html
    python -m lockdown.validazione valuta risposte.csv    confronta le risposte con il filtro
    python -m lockdown.validazione ricontrolla risposte.csv         crea dati/verifica/ricontrollo.html con 50 tweet
    python -m lockdown.validazione accordo risposte.csv altre.csv   misura quanto concordano due lettori

I tweet si leggono uno per uno, senza sapere che cosa ha deciso il filtro. Le risposte pubblicate sono di Claude
(Anthropic), non di una persona.

Si confrontano l'inizio (10-11 marzo) e la fine (2-3 aprile), perché la conclusione da verificare è il calo tra i due.
I tweet scritti sono divisi in quattro strati: trovati dall'elenco stretto, trovati solo dal largo, non trovati ma con
parole sospette, tutti gli altri. Così i tweet sfuggiti si cercano dove è più facile che siano, e a parità di letture la
stima è più precisa. Gli «altri» restano i più letti, perché sono la gran parte dei tweet.
"""
import csv
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

from .analisi import _giorni, _righe, scrivi
from .db import DATI, connetti, vocabolario
from .periodi import GIORNI_COMPLETI

VERIFICA = DATI / "verifica"
MODELLO = Path(__file__).parents[1] / "web" / "etichetta.html"
BLOCCHI = {"inizio": GIORNI_COMPLETI[:2], "fine": GIORNI_COMPLETI[-2:]}
QUANTI = {"stretto": 25, "solo_largo": 10, "sospetti": 35, "altri": 80}
RISPOSTE = {"si", "no", "dubbio"}
COVID = {
    "titolo": "Questo tweet parla del Covid o delle sue conseguenze?",
    "chiave": "covid-__NOME__",
    "risposte": [["si", "Sì", "s"], ["no", "No", "n"], ["dubbio", "Non si capisce", "d"]],
    "guida": [
        "<strong>Sì:</strong> virus, contagi, ospedali, quarantena, chiusure, decreti sull'emergenza, mascherine, "
        "aiuti economici per l'emergenza, vita in casa <em>a causa</em> del lockdown.",
        "<strong>No:</strong> tutto il resto, anche se il tweet è di quei giorni. Vale anche per i tweet in un'altra "
        "lingua che non ne parlano.",
        "<strong>Non si capisce:</strong> potrebbe parlarne, ma senza la conversazione intorno non si può dire.",
        "Giudica solo da ciò che è scritto, senza cercare il tweet. Vai d'istinto: il primo "
        "giudizio di solito è quello giusto.",
    ],
}


def campione(con, seme=42):
    """Restituisce i tweet da leggere, mescolati, e quanto pesa ogni strato nella popolazione."""
    righe, pesi = [], {}
    for blocco, giorni in BLOCCHI.items():
        con.execute(f"""
            CREATE OR REPLACE TEMP TABLE strati AS
            SELECT id_tweet, testo, CASE
                WHEN regexp_matches(testo, ?) THEN 'stretto' WHEN regexp_matches(testo, ?) THEN 'solo_largo'
                WHEN regexp_matches(testo, ?) THEN 'sospetti' ELSE 'altri' END AS strato
            FROM tweet WHERE gruppo = 'scritti' AND testo IS NOT NULL AND ora_it::DATE IN ({_giorni(giorni)})
        """, [vocabolario(v) for v in ("stretto", "largo", "sospetti")])
        conteggi = dict(con.execute("SELECT strato, count(*) FROM strati GROUP BY 1").fetchall())
        pesi[blocco] = {s: conteggi.get(s, 0) / sum(conteggi.values()) for s in QUANTI}
        for strato, quanti in QUANTI.items():
            scelti = _righe(con, """
                SELECT id_tweet, testo, strato FROM strati WHERE strato = ?
                ORDER BY hash(id_tweet, ?), id_tweet LIMIT ?
            """, [strato, seme, quanti])
            if len(scelti) < quanti:
                raise ValueError(f"{blocco}, {strato}: solo {len(scelti)} tweet su {quanti}")
            righe += [r | {"blocco": blocco} for r in scelti]
    random.Random(seme).shuffle(righe)
    return [{"riga": i} | r for i, r in enumerate(righe, 1)], pesi


def da_leggere(testo):
    """Per giudicare non serve sapere a chi si scrive."""
    testo = re.sub(r"https?://\S+", "[link]", testo)
    return re.sub(r"(?<!\w)@\w+", "@utente", testo).replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")


def prepara(con, uscita=VERIFICA):
    pagina = uscita / "etichetta.html"
    if pagina.exists():
        raise SystemExit(f"{pagina} esiste già: rifarla cambierebbe i tweet sotto le risposte già date")
    righe, pesi = campione(con)
    uscita.mkdir(parents=True, exist_ok=True)
    chiave = {"pesi": pesi, "righe": {r["riga"]: [r["blocco"], r["strato"], str(r["id_tweet"])] for r in righe}}
    (uscita / "chiave.json").write_text(json.dumps(chiave), "utf-8")
    # Alla pagina arrivano solo numero e testo: chi legge non deve sapere che cosa ha deciso il filtro
    return scrivi_pagina(pagina, "risposte", [[r["riga"], da_leggere(r["testo"])] for r in righe])


def scrivi_pagina(pagina, nome, tweet, domanda=COVID):
    dati = json.dumps(tweet, ensure_ascii=False).replace("<", "\\u003c")
    modello = MODELLO.read_text("utf-8").replace("__TITOLO__", domanda["titolo"])
    modello = modello.replace("__CHIAVE__", domanda["chiave"]).replace("__NOME__", nome)
    modello = modello.replace("__RISPOSTE__", json.dumps(domanda["risposte"], ensure_ascii=False))
    modello = modello.replace("__GUIDA__", "\n".join(f"<li>{g}</li>" for g in domanda["guida"]))
    pagina.write_text(modello.replace("__TWEET__", dati), "utf-8", newline="\n")
    return pagina


def da_ricontrollare(risposte, chiave, quanti=50, esclusi=(), seme=42):
    """Sceglie a caso, in proporzione alle risposte già date e ai due momenti, e mescola."""
    caso, gruppi = random.Random(seme), {}
    for riga, (blocco, _, _) in chiave["righe"].items():
        if riga not in esclusi:
            gruppi.setdefault((blocco, risposte[riga]), []).append(riga)
    totale = sum(map(len, gruppi.values()))
    quote = {g: quanti * len(r) / totale for g, r in gruppi.items()}
    posti = {g: int(q) for g, q in quote.items()}
    for g in sorted(quote, key=lambda g: (posti[g] - quote[g], g))[: quanti - sum(posti.values())]:
        posti[g] += 1
    scelte = [riga for g in sorted(gruppi) for riga in caso.sample(gruppi[g], posti[g])]
    caso.shuffle(scelte)
    return scelte


def ricontrolla(percorso, cartella=VERIFICA, esclusi=()):
    pagina = cartella / "ricontrollo.html"
    if pagina.exists():
        raise SystemExit(f"{pagina} esiste già: rifarla cambierebbe i tweet sotto le risposte già date")
    chiave = json.loads((cartella / "chiave.json").read_text("utf-8"))
    risposte = leggi_risposte(percorso, chiave["righe"].keys())
    prima = (cartella / "etichetta.html").read_text("utf-8")
    testi = {str(riga): testo for riga, testo in json.loads(re.search(r"^const T=(.*);$", prima, re.M)[1])}
    scelte = da_ricontrollare(risposte, chiave, esclusi=esclusi)
    # Il numero originale resta fuori dalla vista: serve solo a riabbinare le risposte
    return scrivi_pagina(pagina, "ricontrollo", [[int(riga), testi[riga]] for riga in scelte])


def kappa(coppie):
    """Kappa di Cohen: 0 = d'accordo quanto per caso, 1 = sempre d'accordo."""
    n = len(coppie)
    uguali = sum(a == b for a, b in coppie) / n
    primo, secondo = (Counter(c) for c in zip(*coppie, strict=True))
    attesi = sum(primo[r] * secondo[r] for r in primo) / n**2
    return 1.0 if attesi == 1 else (uguali - attesi) / (1 - attesi)


def accordo(uno, due, prove=4000, seme=42):
    """Confronta due lettori sui tweet letti da entrambi: con tutte e tre le risposte, e solo dove nessuno ha dubbi."""
    caso, comuni = random.Random(seme), sorted(uno.keys() & due.keys(), key=int)
    tutte = [(uno[r], due[r]) for r in comuni]
    esito = []
    for nome, coppie in (("tre_risposte", tutte), ("senza_dubbi", [c for c in tutte if "dubbio" not in c])):
        if not coppie:
            continue
        valori = sorted(kappa(caso.choices(coppie, k=len(coppie))) for _ in range(prove))
        esito.append({
            "confronto": nome, "letti": len(coppie), "uguali": sum(a == b for a, b in coppie), "kappa": kappa(coppie),
            "basso": valori[prove // 40], "alto": valori[-prove // 40],
        })
    return esito, [(r, uno[r], due[r]) for r in comuni if uno[r] != due[r]]


def leggi_risposte(percorso, attese, ammesse=RISPOSTE):
    with open(percorso, encoding="utf-8-sig") as f:
        risposte = {r["riga"]: r["risposta"] for r in csv.DictReader(f, delimiter=";")}
    if sbagliate := set(risposte.values()) - ammesse:
        raise ValueError(f"risposte non previste: {sorted(sbagliate)}")
    if mancanti := attese - risposte.keys():
        raise ValueError(f"mancano {len(mancanti)} risposte su {len(attese)}")
    return risposte


def stima(risposte, chiave, dubbio_vale=False, prove=4000, seme=42):
    """Quota vera di tweet sul Covid nei due momenti, con l'incertezza dovuta al campione piccolo.

    In ogni strato la quota di «sì» è incerta: si estrae molte volte da una distribuzione Beta (prior di Jeffreys) e si
    ricompone il totale secondo il peso dello strato.
    """
    caso = random.Random(seme)
    si = {(b, s): 0 for b in BLOCCHI for s in QUANTI}
    letti = dict.fromkeys(si, 0)
    for riga, (blocco, strato, _) in chiave["righe"].items():
        letti[blocco, strato] += 1
        si[blocco, strato] += risposte[riga] == "si" or (dubbio_vale and risposte[riga] == "dubbio")
    pesi = chiave["pesi"]

    def estrai(b):
        return sum(
            pesi[b][s] * caso.betavariate(si[b, s] + 0.5, letti[b, s] - si[b, s] + 0.5) for s in QUANTI if pesi[b][s]
        )

    coppie = [(estrai("inizio"), estrai("fine")) for _ in range(prove)]

    def riassumi(misura, valore, valori):
        valori = sorted(valori)
        return {"misura": misura, "valore": valore, "basso": valori[prove // 40], "alto": valori[-prove // 40]}

    esito = {b: sum(pesi[b][s] * si[b, s] / letti[b, s] for s in QUANTI) for b in BLOCCHI}
    strati = [
        {"blocco": b, "strato": s, "peso": pesi[b][s], "letti": letti[b, s], "sul_covid": si[b, s]} for b, s in si
    ]
    return strati, [
        riassumi("quota_inizio", esito["inizio"], [a for a, _ in coppie]),
        riassumi("quota_fine", esito["fine"], [b for _, b in coppie]),
        riassumi("calo", esito["inizio"] - esito["fine"], [a - b for a, b in coppie]),
    ]


def due_stime(risposte, chiave):
    """La stima con i dubbi contati come no e poi come sì."""
    return [q | {"dubbi": d} for d in ("no", "si") for q in stima(risposte, chiave, dubbio_vale=d == "si")[1]]


def valuta(percorso, cartella=VERIFICA):
    chiave = json.loads((cartella / "chiave.json").read_text("utf-8"))
    risposte = leggi_risposte(percorso, chiave["righe"].keys())
    strati, quote = stima(risposte, chiave)[0], due_stime(risposte, chiave)
    for s in strati:
        print(f"{s['blocco']:7} {s['strato']:11} {s['sul_covid']:3} sul Covid su {s['letti']}  (peso {s['peso']:.1%})")
    for titolo, righe in (("Dubbi contati come no", quote[:3]), ("Dubbi contati come sì", quote[3:])):
        print(titolo)
        for q in righe:
            print(f"  {q['misura']:12} {q['valore']:6.1%}  tra {q['basso']:.1%} e {q['alto']:.1%}")
    regge = all(q["basso"] > 0 for q in (quote[2], quote[5]))
    print("Il calo è confermato" if regge else "Il campione non basta per confermare il calo: servono altri tweet")
    return strati, quote


def main(argomenti):
    if argomenti == ["prepara"]:
        print(f"Creata {prepara(connetti())}")
    elif len(argomenti) == 2 and argomenti[0] == "valuta":
        strati, quote = valuta(argomenti[1])
        scrivi("a1_verifica_strati", strati)
        scrivi("a1_verifica_quote", quote)
    elif len(argomenti) >= 2 and argomenti[0] == "ricontrolla":
        print(f"Creata {ricontrolla(argomenti[1], esclusi=argomenti[2:])}")
    elif len(argomenti) == 3 and argomenti[0] == "accordo":
        pagina = (VERIFICA / "ricontrollo.html").read_text("utf-8")
        attese = {str(t[0]) for t in json.loads(re.search(r"^const T=(.*);$", pagina, re.M)[1])}
        uno, due = (leggi_risposte(p, attese) for p in argomenti[1:])
        esito, diverse = accordo(uno, due)
        for e in esito:
            print(f"{e['confronto']}: {e['uguali']} uguali su {e['letti']}, kappa {e['kappa']:.2f} "
                  f"(tra {e['basso']:.2f} e {e['alto']:.2f})")
        print("Risposte diverse (riga, primo, secondo):", *diverse, sep="\n  ")
        scrivi("a1_verifica_accordo", esito)
        # Prova: dove hanno letto entrambi vale il secondo lettore. Il calo resta?
        chiave = json.loads((VERIFICA / "chiave.json").read_text("utf-8"))
        scrivi("a1_verifica_quote_ricontrollate", due_stime(uno | due, chiave))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
