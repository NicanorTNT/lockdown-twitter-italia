import re
from pathlib import Path

from lockdown.analisi import RISULTATI

TABELLE = Path(__file__).parents[1] / "powerbi/Lockdown.SemanticModel/definition/tables"


def test_il_report_legge_solo_le_tabelle_pubblicate():
    letti = []
    for f in TABELLE.glob("*.tmdl"):
        testo = f.read_text("utf-8")
        file = re.findall(r'File\.Contents\(Cartella & "([\w.]+)"\)', testo)
        assert len(file) == testo.count("File.Contents"), f.name
        letti += file
    assert sorted(letti) == ["a1_quota_giornaliera.csv", "a2_famiglie.csv", "a3_minuti.csv"]
    assert all((RISULTATI / nome).exists() for nome in letti)
