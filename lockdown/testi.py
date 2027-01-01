"""Testi della dashboard.

I numeri sono calcolati dalle tabelle. Le conclusioni sono scritte a mano, quindi `verifica` ferma il programma se
con dati nuovi una di esse non è più vera.
"""

LIMITI = [
    "<strong>Non c'è un vero «prima».</strong> Di dicembre 2019 ho solo circa 10 ore di tweet, quasi tutte notturne. "
    "Si vede come cambia la conversazione durante il lockdown, non quanto cambia a causa del lockdown.",
    "<strong>Mancano dei giorni.</strong> I dati coprono sette periodi tra il 9 marzo e l'8 aprile. I confronti usano "
    "solo i sette giorni completi; al 2 aprile mancano i primi 15 minuti.",
    "<strong>Twitter non è l'Italia.</strong> Chi twitta non rappresenta tutta la popolazione, e pochi account molto "
    "attivi pesano parecchio.",
    "<strong>Non esistono giorni senza bollettino</strong> con cui confrontare le 18. Il salto però è improvviso, e "
    "mezz'ora prima non si vede.",
    "<strong>Un retweet non è un'approvazione,</strong> e un gruppo trovato da un algoritmo non è per forza una "
    "comunità reale. Ripetendo il calcolo si ottengono divisioni simili, non identiche.",
    "<strong>I nomi propri di persona sono stati tolti</strong> dall'elenco delle parole, tranne quelli di chi aveva "
    "un ruolo pubblico nell'emergenza.",
]


def it(x, decimali=0):
    """Formato italiano: 1234.5 -> '1.234,5'"""
    return f"{x:,.{decimali}f}".translate(str.maketrans(",.", ".,"))


def pct(x, decimali=1):
    return it(100 * x, decimali) + "%"


def verifica(condizione, conclusione):
    if not condizione:
        raise ValueError(f"i dati non confermano più «{conclusione}»: aggiorna testi.py")


def elenco(voci):
    return "".join(f"<li>{v}</li>" for v in voci)


def totale(dati, esempio):
    return "pochi" if esempio else it(sum(r["uscite"] for r in dati["raccolta"] if r["periodo"] != "P0"))


def verificate(d, dubbi="no"):
    """Quote stimate rileggendo un campione di tweet: contano anche quelli che parlano di Covid senza nominarlo."""
    return {r["misura"]: r for r in d["verifica"] if r["dubbi"] == dubbi}


def limiti(d):
    primo = (
        "<strong>Il filtro vede solo chi nomina il Covid.</strong> Un tweet conta se contiene almeno una parola "
        "dell'elenco: chi ne parla senza nominarlo sfugge."
    )
    if d["verifica"]:
        inizio, fine = (verificate(d)[k] for k in ("quota_inizio", "quota_fine"))
        verifica(all(verificate(d, x)["calo"]["basso"] > 0 for x in ("no", "si")), "il calo resta anche rileggendo")
        primo += (
            " Per misurare quanti ne sfuggono, Claude (un'intelligenza artificiale) ha letto 300 tweet scritti, senza "
            f"sapere che cosa aveva deciso il filtro. La quota stimata è {pct(inizio['valore'], 0)} il 10-11 marzo "
            f"(tra {pct(inizio['basso'], 0)} e {pct(inizio['alto'], 0)}) e {pct(fine['valore'], 0)} il 2-3 aprile (tra "
            f"{pct(fine['basso'], 0)} e {pct(fine['alto'], 0)}). Il calo quindi c'è, ma le percentuali dei grafici "
            "sono più basse di quelle reali. I retweet non sono stati verificati."
        )
    if d["accordo"]:
        a = next(r for r in d["accordo"] if r["confronto"] == "senza_dubbi")
        verifica(a["kappa"] >= 0.6, "i due lettori sono abbastanza d'accordo")
        cali = [r for r in d["ricontrollo"] if r["misura"] == "calo"]
        verifica(all(r["basso"] > 0 for r in cali), "il calo resta anche con le risposte del secondo lettore")
        primo += (
            f" Io ne ho ricontrollati 50: tolti i casi dubbi, i giudizi coincidono in {a['uguali']} "
            f"su {a['letti']} (kappa {it(a['kappa'], 2)})."
        )
    return [primo, *LIMITI, *([modelli] if (modelli := limite_modelli(d)) else [])]


def limite_modelli(d):
    if not d["emozioni"]:
        return ""
    testo = (
        "<strong>I giudizi sui modelli sono di un'intelligenza artificiale.</strong> Claude ha letto gli 800 tweet "
        "delle emozioni prima di far girare i modelli, e ha deciso quali temi sono chiari su una lista mescolata. "
        "Un'altra persona potrebbe vedere più emozioni, o temi diversi. Paura e tristezza sono rare nel campione, "
        "quindi i loro valori sono molto incerti."
    )
    for a in d["accordo_emozioni"]:
        verifica(a["kappa"] < 0.6, "i due lettori delle emozioni non sono d'accordo")
        testo += (
            f" Io ho riletto {a['letti']} di quei tweet e i giudizi coincidono solo in {a['uguali']} casi "
            f"(kappa {it(a['kappa'], 2)}, sotto lo 0,60 fissato prima): vedo un'emozione in "
            f"{a['con_emozione_secondo']} tweet, Claude in {a['con_emozione_primo']}. I numeri "
            "sulle emozioni sono quindi incerti."
        )
    return testo


class Riepilogo:
    """Scorciatoie per i numeri citati nei testi."""

    def __init__(self, d):
        self.d, self.primo, self.ultimo = d, d["primo"], d["ultimo"]
        self.tipi = {(r["giorno"], r["tipo"]): r for r in d["tipi"]}
        self.giorni = {(r["giorno"], r["gruppo"]): r for r in d["giorni"]}
        self.temi = {t["nome"]: dict(t["giorni"]) for t in d["temi"]}
        self.effetti = {(r["misura"], r["taglio"]): r for r in d["effetto"]}
        self.sera = [r for r in d["annuncio"] if r["gruppo"] == "scritti"]
        self.reti = {(r["giorno"], r["rete"]): r for r in d["rete"] + d["argomenti"]}
        self.notti = {r["giorno"]: r["notte"] for r in d["giornate"] if r["gruppo"] == "scritti"}

    def prima_e_dopo(self, gruppo, elenco="stretto"):
        return tuple(self.giorni[g, gruppo][elenco] for g in (self.primo, self.ultimo))


# Nella pagina di esempio i tweet sono inventati: i titoli non dicono conclusioni
TITOLI_ESEMPIO = {
    "COVID": "Quanto si nomina il Covid", "GIORNI": "Giorno per giorno",
    "SERA": "La sera del 9 marzo", "BOLLETTINO": "L'effetto delle 18",
    "PAROLE": "Le parole che cambiano", "TEMI": "I temi", "RETE": "Chi rilancia chi", "EMOZIONI": "Le emozioni",
    "CLASSIFICATORE": "Un modello al posto delle parole",
}
SOLO_TESTO = ("TIPI", "NOTTE", "ATTENZIONE", "MODELLI")


def segnaposto(d, esempio=False):
    """Titolo (T) e testo (P) di ogni parte della pagina."""
    if esempio:
        voci = {k: (t, "I risultati veri sono nel README.") for k, t in TITOLI_ESEMPIO.items()}
        voci |= dict.fromkeys(SOLO_TESTO, (None, ""))
    else:
        voci = risultati(d)
    titoli = {f"__T{k}__": t for k, (t, _) in voci.items() if t is not None}
    return titoli | {f"__P{k}__": p for k, (_, p) in voci.items() if p is not None and k != "COVID"}


def uno_su(quota):
    return round(1 / quota)


def risultati(d):
    """Le conclusioni: {nome: (titolo, testo)}. Uno dei due manca se la pagina non lo usa."""
    r = Riepilogo(d)

    scritti, retweet = r.prima_e_dopo("scritti"), r.prima_e_dopo("retweet")
    for gruppo in ("scritti", "retweet"):
        for parole in ("stretto", "largo"):
            a, b = r.prima_e_dopo(gruppo, parole)
            verifica(b < 0.65 * a, "la quota di tweet sul Covid cala di oltre un terzo")
    verifica(r.giorni[r.ultimo, "scritti"]["n"] > r.giorni[r.primo, "scritti"]["n"], "i tweet scritti non diminuiscono")
    verifica(retweet[1] < 0.55 * retweet[0], "nei retweet la quota si dimezza")
    inizio, fine = (verificate(d)[k]["valore"] for k in ("quota_inizio", "quota_fine"))
    covid = (
        f"A inizio lockdown un tweet su {uno_su(scritti[0])} nominava il Covid. Dopo 24 giorni, uno su "
        f"{uno_su(scritti[1])}",
        None,
    )
    giorni = (
        "Nei retweet la quota si dimezza",
        f"Tra i retweet il Covid passa dal {pct(retweet[0])} al {pct(retweet[1])}. Tra i tweet scritti, cioè tutti "
        f"gli altri, dal {pct(scritti[0])} al {pct(scritti[1])}. Non si twittava di meno: si parlava d'altro.</p>"
        "<p>Molti però ne parlano senza nominarlo. Rileggendo un campione, la quota reale tra i tweet scritti è circa "
        f"il {pct(inizio, 0)} all'inizio e il {pct(fine, 0)} alla fine: più alta, ma in calo allo stesso modo.",
    )

    prima = [x["n"] for x in r.sera if "21:00" <= x["ora"] < "21:30"]
    base, picco = sum(prima) / len(prima), max(r.sera, key=lambda x: x["n"])
    acuto = max(r.sera, key=lambda x: x["covid"])
    verifica("21:30" <= acuto["ora"] <= picco["ora"] <= "22:10", "il picco segue l'annuncio del 9 marzo")
    verifica(uno_su(acuto["covid"]) == 5, "alle 21:40 un tweet su cinque nomina il Covid")
    sera = (
        "La sera di «Io resto a casa»",
        "Il 9 marzo il presidente del Consiglio Conte annuncia che tutta l'Italia chiude. Prima dell'annuncio "
        f"arrivano circa {it(round(base, -2))} tweet ogni cinque minuti, alle {picco['ora']} sono {it(picco['n'])}. "
        f"Alle {acuto['ora']} uno su cinque nomina il Covid.",
    )

    e, controllo = r.effetti["bollettino", "18:00"], r.effetti["bollettino", "17:30"]
    verifica(e["basso"] > 5 * abs(controllo["differenza"]), "alle 18 c'è un salto che alle 17:30 non c'è")
    verifica(e["giorni_in_aumento"] == e["giorni"], "il salto delle 18 si vede tutti i giorni")
    verifica(e["dopo"] > 2 * e["prima"], "dopo le 18 i tweet sul bollettino raddoppiano")
    bollettino = (
        "Ogni giorno, alle 18, si guardavano i numeri",
        "A quell'ora la Protezione Civile comunicava contagi, guariti e morti. Nella mezz'ora successiva i tweet che "
        f"ne parlano passano in media dall'{pct(e['prima'])} al {pct(e['dopo'])}. È successo in tutti i "
        f"{e['giorni']} giorni osservati.",
    )

    calcio, soldi = r.temi["Calcio"], r.temi["Soldi e aiuti"]
    verse = {x["termine"]: x["verso"] for x in d["parole"]}
    verifica(all(verse.get(x) == "calo" for x in ("chiudere", "supermercati", "zona", "rossa")), "parole di marzo")
    verifica(all(verse.get(x) == "crescita" for x in ("inps", "telegram", "pasqua", "spoiler")), "parole di aprile")
    parole = (
        "Prima i supermercati, poi l'INPS e la Pasqua",
        "A inizio marzo si parla di che cosa chiude e di che cosa resta aperto. A inizio aprile arrivano la richiesta "
        "dei 600 euro all'INPS, lo scandalo dei gruppi Telegram, gli spoiler delle serie TV e la Pasqua in casa.",
    )

    cambio = {nome: g[r.ultimo] / g[r.primo] for nome, g in r.temi.items()}
    verifica(all(cambio[t] < 0.7 for t in ("Calcio", "Spesa", "Politica")), "calcio, spesa e politica calano")
    verifica(max(soldi, key=soldi.get) == "2020-04-02", "si parla di aiuti soprattutto il 2 aprile")
    temi = (
        "Meno calcio, meno spesa, meno politica",
        f"Con il campionato fermo, il calcio scende dall'{pct(calcio[r.primo])} allo {pct(calcio[r.ultimo])} dei tweet "
        "scritti. Crescono un po' le mascherine e i soldi, con un massimo il 2 aprile. Qui i temi sono otto elenchi di "
        "parole scelti a mano: non coprono tutto quello di cui si parlava.",
    )
    verifica(cambio["Mascherine"] > 1.1 and cambio["Soldi e aiuti"] > 1.1, "mascherine e aiuti crescono")

    tutti, nucleo, sul_covid, altro = (
        [q for (_, rete), q in sorted(r.reti.items()) if rete == nome] for nome in ("tutti", "nucleo", "covid", "altro")
    )
    verifica(nucleo[-1]["tra_gruppi"] < 0.8 * nucleo[0]["tra_gruppi"], "i gruppi si rilanciano meno tra loro")
    verifica(sul_covid[-1]["tra_gruppi"] < 0.8 * sul_covid[0]["tra_gruppi"], "succede anche per i retweet sul Covid")
    verifica(all(q["separazione"] > 2 * q["separazione_caso"] for q in nucleo), "i gruppi non sono dovuti al caso")
    verifica(
        all(c["tra_gruppi"] > 1.5 * a["tra_gruppi"] for c, a in zip(sul_covid, altro, strict=True)),
        "il Covid passa da un gruppo all'altro più degli altri argomenti",
    )
    rete = (
        "Ognuno rilancia sempre più il proprio gruppo",
        f"All'inizio {it(100 * nucleo[0]['tra_gruppi'])} retweet su 100 andavano a un gruppo diverso dal proprio, alla "
        f"fine {it(100 * nucleo[-1]['tra_gruppi'], 1)}. I retweet sul Covid escono dal gruppo più degli altri, ma "
        "anche lì la quota cala.",
    )

    t = {tipo: r.tipi[r.primo, tipo]["stretto"] for tipo in ("retweet", "originale", "risposta")}
    for g in {g for g, _ in r.tipi}:
        risposte, originali = (r.tipi[g, tipo]["stretto"] for tipo in ("risposta", "originale"))
        verifica(risposte < 0.2 * originali, "nelle risposte lo si nomina poco")
    tipi = (
        f"Il 10 marzo nomina il Covid il {pct(t['retweet'])} dei retweet e il {pct(t['originale'])} dei tweet "
        f"originali, ma solo il {pct(t['risposta'])} delle risposte. Nelle risposte però se ne parla spesso senza "
        "nominarlo, quindi il divario reale è più piccolo."
    )

    marzo, dopo = [r.notti["2020-03-10"], r.notti["2020-03-11"]], [q for g, q in r.notti.items() if g > "2020-03-11"]
    verifica(min(dopo) > max(marzo), "di notte si twitta un po' di più")
    notte = (
        f"Un po' sì. I tweet scritti tra mezzanotte e le 6 sono il {pct(min(marzo))}-{pct(max(marzo))} il 10 e 11 "
        f"marzo, e tra il {pct(min(dopo))} e il {pct(max(dopo))} nei giorni successivi."
    )

    verifica(all(0.4 < q["quota_1_per_cento"] < 0.5 for q in tutti), "l'1% riceve quasi metà dei retweet ogni giorno")
    attenzione = (
        "L'1% di account più ritwittati riceve quasi metà dei retweet: il "
        f"{pct(tutti[0]['quota_1_per_cento'])} il 10 marzo e il {pct(tutti[-1]['quota_1_per_cento'])} il 3 aprile."
    )
    emozioni, metodi = modelli(d)
    return {
        "COVID": covid, "GIORNI": giorni, "SERA": sera, "BOLLETTINO": bollettino, "PAROLE": parole, "TEMI": temi,
        "RETE": rete, "CLASSIFICATORE": classificatore(d), "EMOZIONI": emozioni, "TIPI": (None, tipi),
        "NOTTE": (None, notte), "ATTENZIONE": (None, attenzione), "MODELLI": (None, metodi),
    }


def classificati(d, dubbi="no"):
    return {(r["metodo"], r["misura"]): r for r in d["classificatore"] if r["dubbi"] == dubbi}


def classificatore(d):
    """Il modello che cerca i tweet sul Covid sfuggiti alle parole."""
    for dubbi in ("no", "si"):
        m = classificati(d, dubbi)
        verifica(m["vantaggio", "f1"]["basso"] > 0 and m["modello", "precisione"]["valore"] >= 0.8,
                 "il modello batte il filtro di parole")
    m = classificati(d)
    parole, modello, precisione = (it(100 * m[k]["valore"]) for k in (
        ("filtro", "richiamo"), ("modello", "richiamo"), ("modello", "precisione")))
    a = next(r for r in d["accordo_classificatore"] if r["confronto"] == "senza_dubbi")
    verifica(a["kappa"] >= 0.6, "chi ha letto la prova finale è abbastanza d'accordo con l'autore")
    return (
        f"Le parole trovano {parole} tweet sul Covid su 100, un modello {modello}",
        "Molti parlano del Covid senza nominarlo: «state a casa», «quando finirà tutto questo». Ho aggiunto alle "
        "parole un modello che guarda il significato della frase. Ne trova molti di più, ma ogni tanto sbaglia: su "
        f"100 tweet che segnala, {precisione} sono giusti.</p><p>L'ho provato su {m['modello', 'f1']['n']} tweet "
        "mai usati prima, con regole decise in anticipo. Li ha letti un'intelligenza artificiale, non una persona: "
        f"sui tweet che avevo letto anch'io, tolti i dubbi, ha risposto come me {a['uguali']} volte su "
        f"{a['letti']}. Gli altri grafici usano ancora solo le parole.",
    )


def modelli(d):
    """Le due conclusioni sui modelli automatici."""
    claude, autore = ([x for x in d[k] if x["su"] == "tutti"] for k in ("emozioni", "riprova"))
    verifica(not any(x["pubblicabile"] for x in claude + autore), "nessuna emozione è abbastanza affidabile")
    accordo = d["accordo_emozioni"][0]
    verifica(accordo["uguali"] < accordo["letti"] / 2, "i due lettori concordano su meno di metà dei tweet")
    emozioni = (
        "Rabbia, paura, gioia: il modello non è abbastanza affidabile",
        "Volevo mostrare come cambiavano le emozioni. Prima ho messo alla prova FEEL‑IT, un modello addestrato sui "
        "tweet italiani, e avevo deciso che sotto 0,60 non l'avrei usato. Nessuna emozione ci arriva, quindi quel "
        f"grafico non c'è.</p><p>Anche tra chi legge c'è poco accordo: su {accordo['letti']} tweet, io e Claude (l'"
        f"intelligenza artificiale che mi ha aiutato) abbiamo dato la stessa risposta solo in {accordo['uguali']}.",
    )
    b, n = (next(x for x in d["confronto"] if x["metodo"] == m) for m in ("bertopic", "nmf"))
    verifica(b["chiari"] > n["chiari"] and b["copertura_chiari"] > n["copertura_chiari"], "BERTopic è più leggibile")
    verifica(n["stabilita_min"] > b["stabilita_max"] and n["coerenza"] > b["coerenza"], "NMF è più stabile e coerente")
    metodi = (
        f"BERTopic, il più recente, trova {b['chiari']} temi chiari su 20; NMF, che conta solo le parole, ne trova "
        f"{n['chiari']}. Però i temi di BERTopic cambiano di più se si rifanno i calcoli (stabilità "
        f"{it(b['stabilita'], 2)} contro {it(n['stabilita'], 2)}), e il {pct(1 - b['copertura'], 0)} dei tweet resta "
        "senza tema. Un tema chiaro di BERTopic ha meno di 100 tweet, quindi non è elencato. Quali temi sono chiari "
        "l'ha deciso Claude."
    )
    return emozioni, metodi


def numeri(d):
    """I numeri che il README deve riportare uguali."""
    r = Riepilogo(d)
    e = r.effetti["bollettino", "18:00"]
    notti = [[q for g, q in r.notti.items() if (g > "2020-03-11") == tardi] for tardi in (False, True)]
    return [
        totale(d, False),
        it(sum(x["entrate"] for x in d["raccolta"])),
        it(sum(x["duplicati"] for x in d["raccolta"])),
        *(pct(x) for gruppo in ("scritti", "retweet") for x in r.prima_e_dopo(gruppo)),
        *(pct(x) for gruppo in ("scritti", "retweet") for x in r.prima_e_dopo(gruppo, "largo")),
        *(pct(r.tipi[r.primo, t]["stretto"]) for t in ("originale", "risposta")),
        pct(e["prima"]),
        pct(e["dopo"]),
        *(it(100 * e[k], 2) for k in ("differenza", "basso", "alto")),
        it(max(x["n"] for x in r.sera)),
        pct(max(x["covid"] for x in r.sera)),
        *(pct(r.temi["Calcio"][g]) for g in (r.primo, r.ultimo)),
        *(pct(estremo(n)) for n in notti for estremo in (min, max)),
        *(pct(verificate(d)[k][v], 0) for k in ("quota_inizio", "quota_fine") for v in ("valore", "basso", "alto")),
        *(pct(r.reti[g, "tutti"]["quota_1_per_cento"]) for g in (r.primo, r.ultimo)),
        *(it(r.reti[r.primo, "tutti"][k]) for k in ("account_per_meta", "ritwittati")),
        *(pct(r.reti[g, x]["tra_gruppi"]) for x in ("nucleo", "covid", "altro") for g in (r.primo, r.ultimo)),
        *(it(r.reti[g, "nucleo"][k], 2) for k in ("separazione", "separazione_caso") for g in (r.primo, r.ultimo)),
        *(f"{r['uguali']} su {r['letti']}" for r in d["accordo"]),
        *(it(r[k], 2) for r in d["accordo"] for k in ("kappa", "basso", "alto")),
        *(pct(r["valore"], 0) for r in d["ricontrollo"] if r["dubbi"] == "no" and r["misura"] != "calo"),
        *(pct(classificati(d)[m, x]["valore"], 0) for m in ("filtro", "modello") for x in ("precisione", "richiamo")),
        *(it(classificati(d)[m, "f1"][k], 2) for m in ("filtro", "modello", "vantaggio")
          for k in ("valore", "basso", "alto")),
        *(pct(classificati(d, "si")[m, "richiamo"]["valore"], 0) for m in ("filtro", "modello")),
        *(f"{r['uguali']} su {r['letti']}" for r in d["accordo_classificatore"]),
        *(it(r[k], 2) for r in d["accordo_classificatore"] for k in ("kappa", "basso", "alto")),
        *(it(x["f1"], 2) for k in ("emozioni", "riprova") for x in d[k] if x["su"] == "tutti"),
        *(it(x["f1"], 2) for k in ("emozioni", "riprova") for x in d[k]
          if (x["su"], x["metodo"]) == ("con_emozione", "feel_it") and x["emozione"] in ("rabbia", "gioia")),
        *(pct(x["falsi_allarmi"], 0) for x in d["allarmi"]),
        *(str(x["n"]) for x in d["allarmi"]),
        *(it(x[k], 2) for x in d["confronto"] for k in ("stabilita", "coerenza")),
        *(pct(x[k], 0) for x in d["confronto"] for k in ("copertura", "copertura_chiari", "generico")),
        *(f"{x['chiari']} su {x['temi']}" for x in d["confronto"]),
        *(it(x[k], 2) for x in d["accordo_emozioni"] for k in ("kappa", "basso", "alto")),
        *(str(x[k]) for x in d["accordo_emozioni"] for k in ("uguali", "con_emozione_primo", "con_emozione_secondo")),
    ]
