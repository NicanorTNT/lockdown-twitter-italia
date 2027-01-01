"""Le quattro analisi. Ogni funzione restituisce solo conteggi e quote, mai testi o utenti.

Le query sono in sql/, una per file. Qui ci sono i parametri e i calcoli che vengono dopo.

    python -m lockdown.analisi             con i tweet veri
    python -m lockdown.analisi --esempio   con quelli inventati
"""
import csv
import json
import math
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from .db import CONFIG, DATI, connetti, vocabolario
from .periodi import GIORNI_BOLLETTINO, GIORNI_COMPLETI, PERIODI, ore_complete

RISULTATI = Path(__file__).parents[1] / "risultati"
SQL = Path(__file__).parents[1] / "sql"
TWEET_MINIMI = 100
ACCOUNT_MINIMI = 50
PAROLE_PER_PERIODO = 500_000
TERMINI_BOLLETTINO = r"(?i)\b(morti|decessi|guariti|contagiati|contagi|bollettino|borrelli)\b"
PAROLA = "[a-zàèéìíòóùú]{3,}"


def _righe(con, query, parametri=None):
    cursore = con.execute(query, parametri or [])
    nomi = [d[0] for d in cursore.description]
    return [dict(zip(nomi, r, strict=True)) for r in cursore.fetchall()]


def _interroga(con, nome, **parametri):
    """Esegue sql/<nome>.sql. I nomi dei parametri sono quelli scritti nel file con il $ davanti."""
    return _righe(con, (SQL / f"{nome}.sql").read_text("utf-8"), parametri)


def _giorni(giorni):
    """Per le query di rete.py e validazione.py."""
    return ",".join(f"DATE '{g}'" for g in giorni)


# A1 - Quanto spazio ha occupato il Covid?
def quota_oraria(con):
    """Le ore coperte solo in parte sono segnalate: altrimenti sembrerebbero un crollo dei tweet."""
    righe = _interroga(con, "a1_quota_oraria", stretto=vocabolario("stretto"), largo=vocabolario("largo"))
    complete = {o for p in PERIODI for o in ore_complete(p)}
    return [r | {"completa": r["ora"] in complete} for r in righe]


def quota_giornaliera(orarie):
    """Media sui giorni completi, dove tutte le 24 ore sono coperte."""
    gruppi = {}
    for r in orarie:
        if r["ora"].date() in GIORNI_COMPLETI:
            gruppi.setdefault((r["ora"].date(), r["gruppo"]), []).append(r)
    return [
        {"giorno": g, "gruppo": gruppo, "n": (n := sum(r["n"] for r in righe))}
        | {v: sum(r[v] * r["n"] for r in righe) / n for v in ("stretto", "largo")}
        for (g, gruppo), righe in sorted(gruppi.items())
    ]


def quota_per_tipo(con):
    return _interroga(con, "a1_quota_per_tipo", giorni=GIORNI_COMPLETI, stretto=vocabolario("stretto"),
                      largo=vocabolario("largo"))


# A2 - Che cosa è sparito e che cosa è arrivato?
def conta_parole(con, giorni):
    """In quanti tweet compare ogni parola e quanti account la usano, su un campione fisso di tweet scritti."""
    righe = _interroga(con, "a2_parole", giorni=giorni, quanti=PAROLE_PER_PERIODO, parola=PAROLA)
    return {r["termine"]: (r["n"], r["account"]) for r in righe}


def log_odds(a, b, alfa0=1000):
    """Quanto una parola è più tipica di `a` che di `b`, tenendo conto dell'incertezza sulle parole rare.

    Metodo di Monroe, Colaresi e Quinn (2008): z positivo = più usata in `a`.
    """
    tot_a, tot_b = sum(a.values()), sum(b.values())
    z = {}
    for t in a.keys() | b.keys():
        x, y = a.get(t, 0), b.get(t, 0)
        alfa = alfa0 * (x + y) / (tot_a + tot_b)
        delta = math.log((x + alfa) / (tot_a + alfa0 - x - alfa)) - math.log((y + alfa) / (tot_b + alfa0 - y - alfa))
        z[t] = delta / math.sqrt(1 / (x + alfa) + 1 / (y + alfa))
    return z


def parole_cambiate(prima, dopo, esclusi=(), quante=40):
    """Solo parole usate da almeno 50 account, per non esporre singole persone."""
    z = log_odds({t: v[0] for t, v in dopo.items()}, {t: v[0] for t, v in prima.items()})
    vuoto = (0, 0)
    ammesse = [
        t for t in z
        if max(prima.get(t, vuoto)[1], dopo.get(t, vuoto)[1]) >= ACCOUNT_MINIMI and t not in esclusi
    ]
    ammesse.sort(key=lambda t: z[t])
    scelte = [(t, "calo") for t in ammesse[:quante]] + [(t, "crescita") for t in ammesse[::-1][:quante]]
    return [
        {"termine": t, "verso": v, "z": z[t], "prima": prima.get(t, vuoto)[0], "dopo": dopo.get(t, vuoto)[0]}
        for t, v in scelte
    ]


def famiglie(con):
    with open(CONFIG / "famiglie.csv", encoding="utf-8") as f:
        temi = list(csv.DictReader(f, delimiter=";"))
    righe = [r for t in temi for r in _interroga(con, "a2_famiglie", giorni=GIORNI_COMPLETI, **t)]
    return sorted(righe, key=lambda r: r["giorno"])  # dentro ogni giorno resta l'ordine di famiglie.csv


# A3 - Il bollettino delle 18
def profilo_minuti(con, giorni=GIORNI_BOLLETTINO):
    return _interroga(con, "a3_minuti", giorni=giorni, stretto=vocabolario("stretto"),
                      bollettino=TERMINI_BOLLETTINO)


def effetto(profilo, colonna, taglio="18:00", seme=42, prove=5000):
    """Mezz'ora dopo il taglio meno mezz'ora prima. L'intervallo si ottiene ricampionando i giorni interi."""
    ora = datetime.strptime(taglio, "%H:%M")
    prima, dopo = ((ora + timedelta(minutes=m)).strftime("%H:%M") for m in (-30, 30))
    giorni = {}
    for r in profilo:
        lato = "a" if prima <= r["minuto"] < taglio else "b" if taglio <= r["minuto"] < dopo else None
        if lato:
            giorni.setdefault(r["giorno"], {"a": [], "b": []})[lato].append(r)

    def media(righe):
        return sum(r[colonna] * r["n"] for r in righe) / sum(r["n"] for r in righe)

    coppie = [(media(g["a"]), media(g["b"])) for g in giorni.values() if g["a"] and g["b"]]
    differenze = [b - a for a, b in coppie]
    caso = random.Random(seme)
    medie = sorted(sum(caso.choices(differenze, k=len(differenze))) / len(differenze) for _ in range(prove))
    return {
        "taglio": taglio,
        "misura": colonna,
        "prima": sum(a for a, _ in coppie) / len(coppie),
        "dopo": sum(b for _, b in coppie) / len(coppie),
        "differenza": sum(differenze) / len(differenze),
        "basso": medie[int(prove * 0.025)],
        "alto": medie[int(prove * 0.975)],
        "giorni": len(differenze),
        "giorni_in_aumento": sum(d > 0 for d in differenze),
    }


def annuncio_9_marzo(con):
    return _interroga(con, "a3_annuncio_9_marzo", stretto=vocabolario("stretto"),
                      inizio=datetime(2020, 3, 9, 20), fine=datetime(2020, 3, 9, 23, 30))


# A4 - Come sono cambiate le giornate?
def profilo_orario(con):
    return _interroga(con, "a4_orario", giorni=GIORNI_COMPLETI)


def sintesi_giornate(profilo):
    giornate = {}
    for r in profilo:
        giornate.setdefault((r["giorno"], r["gruppo"]), []).append(r)
    return [
        {
            "giorno": g,
            "gruppo": gruppo,
            "n": sum(r["n"] for r in righe),
            "notte": sum(r["quota"] for r in righe if r["ora"] < 6),
            "picco": max(righe, key=lambda r: r["n"])["ora"],
            "sabato": g.weekday() == 5,
        }
        for (g, gruppo), righe in giornate.items()
    ]


def scrivi(nome, righe, uscita=RISULTATI, minimo=TWEET_MINIMI):
    """Le righe calcolate su meno di 100 tweet non vengono pubblicate."""
    righe = [r for r in righe if int(r.get("n", minimo)) >= minimo]
    if not righe:
        raise ValueError(f"{nome}: nessuna riga pubblicabile")
    uscita.mkdir(exist_ok=True)
    with open(uscita / f"{nome}.csv", "w", encoding="utf-8", newline="") as f:
        tabella = csv.DictWriter(f, righe[0])
        tabella.writeheader()
        tabella.writerows({k: f"{v:.6g}" if isinstance(v, float) else v for k, v in r.items()} for r in righe)
    print(f"{nome}: {len(righe)} righe", flush=True)
    return uscita / f"{nome}.csv"


def calcola(con, uscita=RISULTATI, esclusi=(), minimo=TWEET_MINIMI):
    marzo = [date(2020, 3, 10), date(2020, 3, 11)]
    aprile = [date(2020, 4, 2), date(2020, 4, 3)]
    orarie = quota_oraria(con)
    minuti = profilo_minuti(con)
    scritti = [r for r in minuti if r["gruppo"] == "scritti"]
    orario = profilo_orario(con)
    # 17:30 e 18:30 sono tagli di confronto: se saltano anche lì, l'effetto non dipende dal bollettino
    effetti = [effetto(scritti, m, t) for m in ("bollettino", "covid") for t in ("17:30", "18:00", "18:30")]
    tabelle = {
        "a1_quota_oraria": orarie,
        "a1_quota_giornaliera": quota_giornaliera(orarie),
        "a1_quota_per_tipo": quota_per_tipo(con),
        "a2_parole": parole_cambiate(conta_parole(con, marzo), conta_parole(con, aprile), esclusi),
        "a2_famiglie": famiglie(con),
        "a3_minuti": minuti,
        "a3_effetto": effetti,
        "a3_annuncio_9_marzo": annuncio_9_marzo(con),
        "a4_orario": orario,
        "a4_giornate": sintesi_giornate(orario),
    }
    return [scrivi(nome, righe, uscita, minimo) for nome, righe in tabelle.items()]


def main(esempio=False):
    if esempio:  # i tweet inventati sono pochi: qui la soglia non serve, e i risultati veri non vengono toccati
        calcola(connetti(f"'{(DATI / 'esempio.parquet').as_posix()}'"), DATI / "risultati_esempio", minimo=1)
        return
    raccolta = json.loads((DATI / "pulizia.json").read_text("utf-8"))
    scrivi("a0_raccolta", [{"periodo": p} | r for p, r in raccolta.items()], RISULTATI)
    # I nomi propri da non pubblicare stanno in dati/: elencarli qui li renderebbe pubblici
    file = DATI / "esclusi.txt"
    calcola(connetti(), esclusi=set(file.read_text("utf-8").split()) if file.exists() else set())


if __name__ == "__main__":
    main("--esempio" in sys.argv)
