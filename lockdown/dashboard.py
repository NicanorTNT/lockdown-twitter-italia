"""Crea la pagina HTML dalle tabelle di risultati/: non servono i tweet.

    python -m lockdown.dashboard             crea docs/index.html
    python -m lockdown.dashboard --esempio   usa i tweet inventati
"""
import csv
import json
import re
import sys
from pathlib import Path

from . import testi
from .analisi import PAROLE_PER_PERIODO

RADICE = Path(__file__).parents[1]
AVVISO = '<p class="avviso"><strong>Dati inventati.</strong> Questa pagina mostra solo come funziona il programma.</p>'


def leggi(cartella, nome):
    def valore(x):
        try:
            return int(x) if re.fullmatch(r"-?\d+", x) else float(x)
        except ValueError:
            return {"True": True, "False": False}.get(x, x)

    with open(cartella / f"{nome}.csv", encoding="utf-8") as f:
        return [{k: valore(v) for k, v in r.items()} for r in csv.DictReader(f)]


def media_dei_giorni(minuti):
    """Ogni giorno pesa uguale, altrimenti conterebbero di più quelli con più tweet."""
    gruppi = {}
    for r in minuti:
        gruppi.setdefault((r["gruppo"], r["minuto"]), []).append(r["bollettino"])
    return [{"gruppo": g, "minuto": m, "bollettino": round(sum(v) / len(v), 5)} for (g, m), v in sorted(gruppi.items())]


def fasce(minuti, passo=5):
    """Ogni giorno a fasce di cinque minuti, solo se complete: minuto per minuto un giorno solo è troppo irregolare."""
    gruppi = {}
    for r in minuti:
        tempo = int(r["minuto"][:2]) * 60 + int(r["minuto"][3:])
        gruppi.setdefault((r["gruppo"], r["giorno"]), {}).setdefault(tempo // passo * passo, []).append(r)
    return [
        {"gruppo": g, "giorno": d, "punti": [
            [t + passo // 2, round(sum(r["bollettino"] * r["n"] for r in v) / sum(r["n"] for r in v), 5)]
            for t, v in sorted(tempi.items()) if len(v) == passo
        ]} for (g, d), tempi in sorted(gruppi.items())
    ]


def raccogli(cartella):
    minuti, temi = leggi(cartella, "a3_minuti"), {}
    for r in leggi(cartella, "a2_famiglie"):
        temi.setdefault(r["famiglia"], []).append([r["giorno"], r["quota"]])
    giornate, giorni = leggi(cartella, "a4_giornate"), leggi(cartella, "a1_quota_giornaliera")
    ore = [r for r in leggi(cartella, "a1_quota_oraria") if r["completa"]]

    def se_esiste(nome):
        return leggi(cartella, nome) if (cartella / f"{nome}.csv").exists() else []

    return {
        "rete": leggi(cartella, "c1_rete"),
        "argomenti": leggi(cartella, "c2_rete_argomenti"),
        "gruppi": leggi(cartella, "c3_gruppi"),
        "legami": leggi(cartella, "c3_legami"),
        "raccolta": se_esiste("a0_raccolta"),
        "verifica": se_esiste("a1_verifica_quote"),
        "ricontrollo": se_esiste("a1_verifica_quote_ricontrollate"),
        "accordo": se_esiste("a1_verifica_accordo"),
        "classificatore": se_esiste("a5_classificatore"),
        "accordo_classificatore": se_esiste("a5_classificatore_accordo"),
        "confronto": se_esiste("b1_confronto"),
        "automatici": se_esiste("b1_temi"),
        "emozioni": se_esiste("b2_misure"),
        "riprova": se_esiste("b2_misure_ricontrollate"),
        "allarmi": se_esiste("b2_falsi_allarmi"),
        "accordo_emozioni": se_esiste("b2_accordo"),
        "ore": [r | {"ora": r["ora"][:16]} for r in ore if r["periodo"] != "P0"],
        "dicembre": [r for r in ore if r["periodo"] == "P0"],
        "giorni": giorni,
        "tipi": leggi(cartella, "a1_quota_per_tipo"),
        "parole": leggi(cartella, "a2_parole"),
        # le parole sono contate su un campione della stessa grandezza nei due periodi
        "campione": min(PAROLE_PER_PERIODO, *(
            sum(r["n"] for r in giorni if r["gruppo"] == "scritti" and r["giorno"] in coppia)
            for coppia in (("2020-03-10", "2020-03-11"), ("2020-04-02", "2020-04-03"))
        )),
        "temi": [{"nome": n, "giorni": g} for n, g in temi.items()],
        "minuti": media_dei_giorni(minuti),
        "fasce": fasce(minuti),
        "effetto": leggi(cartella, "a3_effetto"),
        "annuncio": [r | {"ora": r["ora"][11:16]} for r in leggi(cartella, "a3_annuncio_9_marzo")],
        "orario": leggi(cartella, "a4_orario"),
        "giornate": giornate,
        "primo": min(r["giorno"] for r in giornate),
        "ultimo": max(r["giorno"] for r in giornate),
    }


def riempi(modello, parti):
    """Sostituisce i segnaposto in un solo passaggio, senza toccare i testi appena inseriti."""
    presenti = set(re.findall(r"__[A-Z]+__", modello))
    if presenti != parti.keys():
        raise ValueError(f"segnaposto non corrispondenti: {sorted(presenti ^ parti.keys())}")
    return re.sub(r"__[A-Z]+__", lambda m: parti[m.group()], modello)


def crea(cartella, esempio=False):
    dati, web = raccogli(cartella), RADICE / "web"
    return riempi((web / "template.html").read_text("utf-8"), {
        "__CSS__": (web / "stile.css").read_text("utf-8"),
        "__JS__": (web / "app.js").read_text("utf-8"),
        "__AVVISO__": AVVISO if esempio else "",
        "__TOTALE__": testi.totale(dati, esempio),
        "__BOLL__": str(max(r["giorni"] for r in dati["effetto"])),
        **testi.segnaposto(dati, esempio),
        "__LIM__": testi.elenco(testi.limiti(dati)),
        # "<" va protetto: una parola con "</script>" chiuderebbe il blocco dei dati
        "__DATA__": json.dumps(dati, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c"),
    })


def main(esempio=False):
    cartella = RADICE / ("dati/risultati_esempio" if esempio else "risultati")
    uscita = RADICE / ("dati/dashboard_esempio.html" if esempio else "docs/index.html")
    uscita.write_text(crea(cartella, esempio), "utf-8", newline="\n")
    print(f"Creata {uscita} ({uscita.stat().st_size / 1e3:.0f} KB)")


if __name__ == "__main__":
    main("--esempio" in sys.argv)
