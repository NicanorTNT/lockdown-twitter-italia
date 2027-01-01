"""Scrive piccoli .RData (formato 3) per provare il lettore senza dati reali."""
import gzip
import struct


def _i(*n):
    return b"".join(struct.pack(">i", x) for x in n)


def carattere(s, livelli=None):
    if s is None:
        return _i(9, -1)
    grezzo = s if isinstance(s, bytes) else s.encode()
    livelli = livelli if livelli is not None else (64 if grezzo.isascii() else 8)
    return _i(9 | livelli << 12, len(grezzo)) + grezzo


def stringhe(valori):
    return _i(16, len(valori)) + b"".join(v if isinstance(v, tuple) else carattere(v) for v in valori)


def simbolo(nome):
    return _i(1) + carattere(nome)


def logici(valori):
    return _i(10, len(valori), *valori)


def reali(valori):
    return _i(14, len(valori)) + b"".join(struct.pack(">d", v) for v in valori)


def reali_compressi(valori):
    """La forma "wrap_real" usata da R per le date."""
    info = _i(2) + simbolo("wrap_real") + _i(254)
    return _i(238) + info + _i(19, 2) + reali(valori) + _i(13, 2, 0, 0) + _i(254)


def lista(elementi):
    return _i(19, len(elementi)) + b"".join(stringhe(e) for e in elementi)


def tabella(colonne):
    corpo = _i(19 | 0x200, len(colonne)) + b"".join(colonne.values())
    return corpo + _i(2 | 0x400) + simbolo("names") + stringhe(list(colonne)) + _i(254)


def scrivi(percorso, oggetti):
    corpo = b"RDX3\nX\n" + _i(3, 0x030601, 0x030500, 6) + b"CP1252"
    for nome, contenuto in oggetti.items():
        corpo += _i(2 | 0x400) + simbolo(nome) + contenuto
    percorso.write_bytes(gzip.compress(corpo + _i(254)))
