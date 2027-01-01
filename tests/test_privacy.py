import pytest

from lockdown.privacy import esamina, problemi

ID = "1" * 19
CODICE = "ab12" * 4


@pytest.mark.parametrize(("percorso", "contenuto"), [
    ("x/6.RData", ""),
    ("risultati/a.parquet", ""),
    ("risultati/a.csv", "testo,n\nciao,1"),
    ("risultati/a.csv", f"k,n\n{ID},1"),
    ("risultati/a.csv", f"k,n\n{CODICE},1"),
    ("powerbi/a.pbix", ""),
    ("powerbi/a.tmdl", f"valore {CODICE}"),
    ("README.md", "come scrive " + "@" + "mario_rossi"),
])
def test_blocca(percorso, contenuto):
    assert problemi(percorso, contenuto.encode())


@pytest.mark.parametrize(("percorso", "contenuto"), [
    ("risultati/a1.csv", "ora,n,quota\n2020-03-10 09:00:00,90000,0.12345678901234567"),
    ("config/eventi.csv", "data;ora;evento;fonte"),
    ("docs/index.html", "@media(max-width:600px){}"),
])
def test_accetta(percorso, contenuto):
    assert problemi(percorso, contenuto.encode()) == []


def test_guarda_le_sottocartelle_ma_non_quelle_escluse(tmp_path):
    for cartella in ("risultati/vecchi", "dati/puliti"):
        (tmp_path / cartella).mkdir(parents=True)
        (tmp_path / cartella / "a.csv").write_text("testo,n\nciao,1", "utf-8")
    assert esamina(tmp_path) == {"risultati/vecchi/a.csv": ["colonne con dati personali"]}


def test_la_cartella_e_pubblicabile():
    assert esamina() == {}
