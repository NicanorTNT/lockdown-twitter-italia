import pyarrow as pa
import pytest
from genera_dati import SCHEMA, genera

from lockdown.db import connetti
from lockdown.periodi import periodo_di


@pytest.fixture
def con_da():
    """Una connessione che contiene solo le righe indicate: (istante UTC, testo[, campi])."""

    def crea(*righe):
        pronte = []
        for i, (istante, testo, *campi) in enumerate(righe):
            base = {"id_tweet": i, "creato_utc": istante, "utente": f"u{i}", "testo": testo, "tipo": "originale"}
            pronte.append(base | {"periodo": periodo_di(istante)} | (campi[0] if campi else {}))
        con = connetti("(SELECT NULL::TIMESTAMPTZ AS creato_utc, NULL AS tipo)")
        con.register("righe", pa.Table.from_pylist(pronte, SCHEMA))
        con.execute("CREATE TABLE prova AS SELECT * FROM righe")
        from lockdown.db import VISTA

        con.execute(VISTA.format(origine="prova"))
        return con

    return crea


@pytest.fixture(scope="session")
def esempio(tmp_path_factory):
    import pyarrow.parquet as pq

    file = tmp_path_factory.mktemp("esempio") / "esempio.parquet"
    pq.write_table(genera(), file)
    return file
