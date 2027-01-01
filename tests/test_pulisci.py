from datetime import UTC, datetime, timedelta

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from lockdown.db import connetti
from lockdown.pulisci import controlla, pulisci

INIZIO = datetime(2020, 3, 26, 9, 47, tzinfo=UTC)
MINUTI = 1394


@pytest.fixture
def con():
    return connetti("(SELECT NULL::TIMESTAMPTZ AS creato_utc, NULL AS tipo)")


def salva(cartella, minuti, ids=None):
    file = cartella / "grezzi.parquet"
    pq.write_table(pa.table({
        "id_tweet": ids or list(minuti),
        "creato_utc": pa.array([INIZIO + timedelta(minutes=m) for m in minuti], pa.timestamp("us", "UTC")),
    }), file)
    return file.as_posix()


def test_i_tweet_raccolti_due_volte_contano_una_volta(con, tmp_path):
    grezzi = salva(tmp_path, [0, 1, 1, 2], [1, 2, 2, 3])
    assert pulisci(con, grezzi, (tmp_path / "p.parquet").as_posix(), "P4") == {
        "entrate": 4, "uscite": 3, "duplicati": 1,
    }


def test_un_periodo_continuo_supera_i_controlli(con, tmp_path):
    assert controlla(con, salva(tmp_path, range(0, MINUTI, 4)), "P4") == []


@pytest.mark.parametrize("minuti", [
    [m for m in range(0, MINUTI, 4) if not 600 < m < 610],  # in mezzo
    range(20, MINUTI, 4),  # all'inizio
    range(0, MINUTI - 20, 4),  # alla fine
])
def test_segnala_i_buchi(con, tmp_path, minuti):
    assert "buco" in controlla(con, salva(tmp_path, minuti), "P4")[0]


def test_segnala_gli_id_ripetuti(con, tmp_path):
    minuti = list(range(0, MINUTI, 4))
    assert controlla(con, salva(tmp_path, minuti, [0, *minuti[:-1]]), "P4")[0].endswith("ID ripetuti")
