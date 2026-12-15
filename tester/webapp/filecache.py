"""Odvodené údaje zo súborov v sqlite — aby karta Stratégie nemusela pri každom skladaní otvárať tisíce súborov.

- Súbor: `tester/runs/.index/files.sqlite3` vedľa indexu behov; je odvodený, gitignored a kedykoľvek zahoditeľný.
- Dôvod: katalóg otvára ~2 300 súborov (profily, vysvetlivky, analytiky, register, krivky behov) a pri studenom
  disku stojí jedno otvorenie ~19 ms, takže prvé otvorenie karty trvalo ~70 s.
- Riadok drží druh údaja, cestu, `(mtime_ns, veľkosť)` súboru a odvodenú hodnotu ako JSON.
- Každé čítanie spraví len `stat`; súbor sa otvorí, len keď sa jeho `(mtime_ns, veľkosť)` zmenil.
- Disk ostáva pravda: zmena súboru (aj cez `git pull`) zmení podpis a hodnota sa vypočíta znova.
- Hodnota prejde JSON aj pri výpočte, takže z cache aj zo súboru vyjde presne to isté.
- Chyba sqlite znamená len stratu rýchlosti: cache potom drží hodnoty iba v pamäti procesu.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any, Callable

__all__ = ["FileCache"]

#: Zvýš pri zmene schémy alebo pri zmene výpočtu niektorého druhu údaja — cache sa zahodí a postaví znova.
SCHEMA = 1

_DDL = """
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS files (
    kind TEXT NOT NULL,
    path TEXT NOT NULL,
    mtime INTEGER NOT NULL,
    size INTEGER NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY (kind, path)
);
"""


class FileCache:
    """Hodnota odvodená zo súboru podľa `(druh, cesta)`; platí, kým sa nezmení `(mtime_ns, veľkosť)` súboru."""

    def __init__(self, db_path: Path) -> None:
        self.path = Path(db_path)
        self._conn: sqlite3.Connection | None = None
        self._ok = True
        self._lock = threading.Lock()
        #: druh -> cesta -> (mtime_ns, veľkosť, JSON hodnoty); druh sa zo sqlite načíta celý pri prvom použití
        self._mem: dict[str, dict[str, tuple[int, int, str]]] = {}
        self._dirty: dict[tuple[str, str], tuple[int, int, str]] = {}
        self._pruned = False

    # -- spojenie ----------------------------------------------------------- #

    def _db(self) -> sqlite3.Connection | None:
        if not self._ok:
            return None
        if self._conn is not None:
            return self._conn
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(self.path, check_same_thread=False, timeout=10.0)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")    # cache je odvodená, fsync netreba
            verzia = conn.execute("SELECT v FROM meta WHERE k='schema'").fetchone() \
                if conn.execute("SELECT name FROM sqlite_master WHERE name='meta'").fetchone() else None
            if verzia is not None and int(verzia[0]) != SCHEMA:
                conn.executescript("DROP TABLE IF EXISTS files; DROP TABLE IF EXISTS meta;")
            conn.executescript(_DDL)
            conn.execute("INSERT OR REPLACE INTO meta(k, v) VALUES ('schema', ?)", (str(SCHEMA),))
            conn.commit()
        except (sqlite3.Error, OSError, ValueError):
            self._ok = False
            return None
        self._conn = conn
        return conn

    def _kind(self, kind: str) -> dict[str, tuple[int, int, str]]:
        """Riadky jedného druhu v pamäti; pri prvom použití sa načítajú zo sqlite jedným dopytom."""
        rows = self._mem.get(kind)
        if rows is None:
            rows = {}
            conn = self._db()
            if conn is not None:
                try:
                    for path, mtime, size, data in conn.execute(
                            "SELECT path, mtime, size, data FROM files WHERE kind = ?", (kind,)):
                        rows[path] = (int(mtime), int(size), data)
                except sqlite3.Error:
                    self._ok = False
            self._mem[kind] = rows
        return rows

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                except sqlite3.Error:
                    pass
                self._conn = None

    # -- čítanie a zápis ---------------------------------------------------- #

    def get(self, kind: str, path: Path | str, compute: Callable[[], Any]) -> Any:
        """Hodnota `compute()` pre súbor `path`. `compute` sa volá, len keď sa súbor od posledného výpočtu zmenil.

        Chýbajúci súbor sa nezapisuje: `compute()` sa zavolá vždy a sám povie, čo chýbajúci súbor znamená."""
        p = str(path)
        try:
            st = os.stat(p)
        except OSError:
            return _roundtrip(compute())
        podpis = (st.st_mtime_ns, st.st_size)
        with self._lock:
            hit = self._kind(kind).get(p)
        if hit is not None and hit[:2] == podpis:
            return json.loads(hit[2])
        # `stat` je pred čítaním: keď sa súbor zmení počas výpočtu, ďalší `stat` dá iný podpis a výpočet sa zopakuje
        data = json.dumps(compute(), ensure_ascii=False, default=str)
        riadok = (podpis[0], podpis[1], data)
        with self._lock:
            self._kind(kind)[p] = riadok
            self._dirty[(kind, p)] = riadok
        return json.loads(data)

    def flush(self) -> None:
        """Zapíše nové a zmenené hodnoty do sqlite jednou transakciou. Pri prvom zápise v procese zmaže riadky
        súborov, ktoré už nie sú na disku (archivované behy, premenované profily)."""
        with self._lock:
            conn = self._db()
            if conn is None:
                self._dirty.clear()
                return
            try:
                if self._dirty:
                    conn.executemany(
                        "INSERT OR REPLACE INTO files (kind, path, mtime, size, data) VALUES (?, ?, ?, ?, ?)",
                        [(k, p, *r) for (k, p), r in self._dirty.items()])
                if not self._pruned:
                    stare = [(k, p) for k, p in conn.execute("SELECT kind, path FROM files")
                             if not os.path.exists(p)]
                    conn.executemany("DELETE FROM files WHERE kind = ? AND path = ?", stare)
                    for k, p in stare:
                        self._mem.get(k, {}).pop(p, None)
                    self._pruned = True
                conn.commit()
            except sqlite3.Error:
                self._ok = False
            self._dirty.clear()


def _roundtrip(value: Any) -> Any:
    """Tá istá hodnota, ako by vyšla z cache (JSON tam aj späť)."""
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))
