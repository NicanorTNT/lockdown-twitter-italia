"""Controlla che nella cartella non ci siano dati personali da pubblicare.

    python -m lockdown.privacy

Esamina tutto quello che finirebbe su GitHub, cioè ogni file fuori da dati/,
dagli ambienti Python e dalle cartelle .pbi (copie locali di Power BI).
"""
import os
import re
from pathlib import Path

RADICE = Path(__file__).parents[1]
ESCLUSE = {"dati", ".venv", ".git", "__pycache__", ".pytest_cache", ".ruff_cache", ".pbi"}
VIETATI = {".rdata", ".parquet", ".duckdb", ".db", ".sqlite", ".xlsx", ".bin", ".tmp", ".pbix", ".abf"}
DA_LEGGERE = {".csv", ".json", ".md", ".html", ".txt", ".ipynb", ".sql", ".tmdl", ".pbip", ".pbir", ".pbism"}
COLONNE_VIETATE = {"testo", "id_tweet", "utente", "id_rt", "utente_rt"}
ID_TWEET = re.compile(r"(?<![\d.])\d{17,19}(?!\d)")
CODICE_UTENTE = re.compile(r"(?<![0-9a-f])(?=[0-9a-f]*[a-f])(?=[0-9a-f]*\d)[0-9a-f]{16}(?![0-9a-f])")
REGOLE_CSS = "media|import|keyframes|supports|font|layer|container|property|page"
MENZIONE = re.compile(rf"(?<![\w/.])@(?!(?:{REGOLE_CSS})\b)[A-Za-z_]\w{{2,}}")
MASSIMO = 5_000_000


def problemi(percorso, contenuto):
    percorso, trovati = Path(percorso), []
    if percorso.suffix.lower() in VIETATI:
        return ["tipo di file che può contenere tweet"]
    if len(contenuto) > MASSIMO:
        trovati.append("file troppo grande")
    if percorso.suffix not in DA_LEGGERE:
        return trovati
    testo = contenuto.decode("utf-8", "replace")
    if percorso.suffix == ".csv" and COLONNE_VIETATE & set(re.split("[,;]", testo.split("\n", 1)[0].strip())):
        trovati.append("colonne con dati personali")
    for nome, schema in (("ID di tweet", ID_TWEET), ("codice utente", CODICE_UTENTE), ("menzione", MENZIONE)):
        if schema.search(testo):
            trovati.append(nome)
    return trovati


def esamina(radice=RADICE):
    esito = {}
    for cartella, sotto, file in os.walk(radice):
        sotto[:] = [s for s in sotto if s not in ESCLUSE]  # non ci entra: contengono decine di migliaia di file
        for nome in file:
            f = Path(cartella) / nome
            if p := problemi(f.relative_to(radice), f.read_bytes()):
                esito[f.relative_to(radice).as_posix()] = p
    return esito


if __name__ == "__main__":
    trovati = esamina()
    for file, elenco in trovati.items():
        print(f"{file}: {', '.join(elenco)}")
    raise SystemExit("NON pubblicare: correggi i file elencati" if trovati else print("Nessun dato personale trovato"))
