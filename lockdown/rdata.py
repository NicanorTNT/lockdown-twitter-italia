"""Legge le tabelle dei file .RData senza R.

Il file è un flusso compresso: si scorre dall'inizio alla fine e si tengono in memoria solo le colonne richieste.
In R i nomi delle colonne vengono scritti dopo i dati, quindi le colonne si scelgono per posizione e il nome si
controlla alla fine.
"""
import struct
import zlib

import numpy as np

_INT = struct.Struct(">i").unpack_from
NULLO, SIMBOLO, LISTA_COPPIE, AMBIENTE, CARATTERI = 254, 1, 2, 4, 9
LOGICO, INTERO, REALE, COMPLESSO, STRINGHE, LISTA, ESPRESSIONE, BYTE = 10, 13, 14, 15, 16, 19, 20, 24
SPECIALI = {254, 253, 252, 251, 250, 242, 241}
COPPIE = {2, 3, 5, 6, 17, 239, 240}
_UTF8_O_ASCII = 8 | 64


class Nodo:
    __slots__ = ("attributi", "tipo", "valore")

    def __init__(self, tipo, valore=None, attributi=None):
        self.tipo, self.valore, self.attributi = tipo, valore, attributi or {}


def _testo(grezzo, livelli):
    """R segna la codifica di ogni stringa: senza indicazione vale quella di Windows (CP1252)."""
    if livelli & _UTF8_O_ASCII:
        return grezzo.decode("utf-8", "replace")
    try:
        return grezzo.decode("ascii")
    except UnicodeDecodeError:
        return grezzo.decode("cp1252", "replace")


class Lettore:
    def __init__(self, percorso):
        self.file = open(percorso, "rb")  # noqa: SIM115 - chiuso da `tabelle`
        self.gzip = zlib.decompressobj(31)
        self.dati, self.pos, self.riferimenti = b"", 0, []
        if self.byte(7) not in (b"RDX2\nX\n", b"RDX3\nX\n"):
            raise ValueError(f"{percorso}: formato non riconosciuto")
        versione = self.intero()
        self.byte(8)
        if versione == 3:
            self.byte(self.intero())

    def _carica(self, minimo):
        pezzi = [self.dati[self.pos:]]
        presenti = len(pezzi[0])
        while presenti < max(minimo, 1 << 22):
            blocco = self.file.read(1 << 20)
            if not blocco:
                break
            pezzo = self.gzip.decompress(blocco)
            pezzi.append(pezzo)
            presenti += len(pezzo)
        self.dati, self.pos = b"".join(pezzi), 0
        if presenti < minimo:
            raise EOFError("file troncato")

    def byte(self, n):
        if len(self.dati) - self.pos < n:
            self._carica(n)
        self.pos += n
        return self.dati[self.pos - n:self.pos]

    def intero(self):
        if len(self.dati) - self.pos < 4:
            self._carica(4)
        self.pos += 4
        return _INT(self.dati, self.pos - 4)[0]

    def lunghezza(self):
        n = self.intero()
        return n if n != -1 else (self.intero() << 32) + (self.intero() & 0xFFFFFFFF)

    def stringhe(self, n, tieni):
        valori = [None] * n if tieni else None
        for i in range(n):
            if len(self.dati) - self.pos < 8:
                self._carica(8)
            lunga = _INT(self.dati, self.pos + 4)[0]
            livelli = _INT(self.dati, self.pos)[0] >> 12 if tieni else 0
            self.pos += 8
            if lunga <= 0:
                if tieni and lunga == 0:
                    valori[i] = ""
                continue
            if len(self.dati) - self.pos < lunga:
                self._carica(lunga)
            if tieni:
                valori[i] = _testo(self.dati[self.pos:self.pos + lunga], livelli)
            self.pos += lunga
        return valori

    def coppie(self, indicatori):
        """Lista concatenata di R, usata anche per gli attributi."""
        valori = {}
        while indicatori & 255 != NULLO:
            if indicatori & 255 not in COPPIE:
                self.oggetto(indicatori=indicatori)
                break
            if indicatori & 0x200:
                self.oggetto()
            nome = self.oggetto().valore if indicatori & 0x400 else None
            valori[nome or len(valori)] = self.oggetto(tieni=True)
            indicatori = self.intero()
        return valori

    def oggetto(self, tieni=False, indicatori=None):
        ind = self.intero() if indicatori is None else indicatori
        tipo = ind & 255
        if tipo in SPECIALI:
            return Nodo(tipo)
        if tipo == 255:
            return self.riferimenti[(ind >> 8 or self.intero()) - 1]
        if tipo == CARATTERI:
            n = self.intero()
            return Nodo(tipo, None if n < 0 else _testo(self.byte(n), ind >> 12))
        if tipo == SIMBOLO:
            nodo = Nodo(tipo, self.oggetto().valore)
            self.riferimenti.append(nodo)
            return nodo
        if tipo in COPPIE:
            return Nodo(tipo, self.coppie(ind))
        if tipo == AMBIENTE:
            nodo = Nodo(tipo)
            self.riferimenti.append(nodo)
            self.intero()
            for _ in range(4):
                self.oggetto()
            return nodo
        if tipo == 238:  # vettore "compresso" di R: il contenuto vero è il primo elemento dello stato
            self.oggetto()
            stato, attributi = self.oggetto(tieni=True), self.oggetto()
            interno = next(iter(stato.valore.values()), None) if isinstance(stato.valore, dict) else None
            if isinstance(stato.valore, list) and stato.valore:
                interno = stato.valore[0]
            return Nodo(
                interno.tipo if interno else tipo,
                interno.valore if interno else None,
                attributi.valore if isinstance(attributi.valore, dict) else None,
            )
        n = self.lunghezza()
        if tipo in (LOGICO, INTERO):
            valore = np.frombuffer(self.byte(4 * n), ">i4") if tieni else self.byte(4 * n) and None
        elif tipo == REALE:
            valore = np.frombuffer(self.byte(8 * n), ">f8") if tieni else self.byte(8 * n) and None
        elif tipo == COMPLESSO:
            valore = self.byte(16 * n) and None
        elif tipo == BYTE:
            valore = self.byte(n) and None
        elif tipo == STRINGHE:
            valore = self.stringhe(n, tieni)
        elif tipo in (LISTA, ESPRESSIONE):
            valore = self.lista(n, tieni)
        else:
            raise ValueError(f"tipo R {tipo} non previsto")
        return Nodo(tipo, valore, self.coppie(self.intero()) if ind & 0x200 else None)

    def lista(self, n, tieni):
        valori = [] if tieni else None
        for _ in range(n):
            nodo = self.oggetto(tieni)
            if tieni:
                valori.append(nodo)
        return valori


def tabelle(percorso, colonne, accetta):
    """Genera (nome, {colonna: valori}) per ogni tabella il cui nome è accettato.

    `colonne` associa la posizione al nome atteso. Le liste di stringhe diventano testo separato da spazi.
    """
    lettore = Lettore(percorso)
    trovate = []

    def visita(nome, ind):
        if ind & 255 != LISTA or not accetta(nome):
            lettore.oggetto(indicatori=ind)
            return
        lette = {}
        for i in range(lettore.lunghezza()):
            nodo = lettore.oggetto(tieni=i in colonne)
            if i in colonne:
                lette[colonne[i]] = (
                    [" ".join(x for x in e.valore or [] if x) or None for e in nodo.valore]
                    if nodo.tipo == LISTA
                    else nodo.valore
                )
        nomi = lettore.coppie(lettore.intero())["names"].valore
        if not nomi:  # una ricerca senza risultati: R salva una tabella senza colonne
            return
        for i, atteso in colonne.items():
            if nomi[i] != atteso:
                raise ValueError(f"{percorso}, {nome}: la colonna {i} è «{nomi[i]}», attesa «{atteso}»")
        trovate.append((nome, lette))

    with lettore.file:
        indicatori = lettore.intero()
        while indicatori & 255 == LISTA_COPPIE:
            if indicatori & 0x200:
                lettore.oggetto()
            nome = lettore.oggetto().valore if indicatori & 0x400 else None
            visita(nome, lettore.intero())
            while trovate:
                yield trovate.pop()
            indicatori = lettore.intero()
