"""Zrkadlo live telemetrie: stĺpce fillov a spread M1 podľa SMERNICE V2 U2.5 (32_A A21) a migrácia starého súboru."""

from __future__ import annotations

import json
import shutil
import sqlite3

from tradebot.live.store import LiveStore

_STARA_DDL = """
CREATE TABLE instances (id TEXT PRIMARY KEY, agent TEXT NOT NULL DEFAULT '', platform TEXT NOT NULL DEFAULT '',
  account TEXT NOT NULL DEFAULT '', symbol TEXT NOT NULL DEFAULT '', tf INTEGER NOT NULL DEFAULT 0,
  strategy TEXT NOT NULL DEFAULT '', profile TEXT NOT NULL DEFAULT '', host TEXT NOT NULL DEFAULT '',
  hello TEXT NOT NULL DEFAULT '{}', first_seen REAL NOT NULL, last_seen REAL NOT NULL, last_t INTEGER NOT NULL DEFAULT 0,
  last_bar_ms INTEGER NOT NULL DEFAULT 0, last_session TEXT NOT NULL DEFAULT '');
CREATE TABLE events (id INTEGER PRIMARY KEY AUTOINCREMENT, agent TEXT NOT NULL DEFAULT '', instance TEXT NOT NULL,
  session TEXT NOT NULL, seq INTEGER NOT NULL, t INTEGER NOT NULL, kind TEXT NOT NULL, bt INTEGER, body TEXT NOT NULL,
  UNIQUE (instance, session, seq));
"""


def test_migracia_kopie_stareho_zrkadla_nezmaze_data(tmp_path):
    stary = tmp_path / "mirror_stary.sqlite"
    db = sqlite3.connect(stary)
    db.executescript(_STARA_DDL)
    stary_fill = {"k": "fill", "seq": 1, "t": 1000, "ft": 1000, "id": "a", "side": "in", "price": 100.0, "qty": 1, "ready": True}
    novy_fill = {"k": "fill", "seq": 2, "t": 2000, "ft": 1999, "id": "a", "side": "out", "exit": "TP", "price": 101.0,
                 "qty": 1, "ready": True, "ok": "limit", "req": 101.0, "bid": 100.9, "ask": 101.1, "spr": 0.2, "qt": 1998,
                 "sb": 100.0, "sa": 100.2, "sst": 0, "st": 900, "sspr": 0.2}
    m1 = {"k": "m1", "seq": 3, "t": 3000, "bt": 3000, "o": 1, "h": 2, "l": 0.5, "c": 1.5, "v": 10, "sp": 3, "spa": 2.5, "spx": 6}
    for ev in (stary_fill, novy_fill, m1):
        db.execute("INSERT INTO events (instance, session, seq, t, kind, bt, body) VALUES ('i', 's', ?, ?, ?, ?, ?)",
                   (ev["seq"], ev["t"], ev["k"], ev.get("bt"), json.dumps(ev)))
    db.commit()
    db.close()
    kopia = tmp_path / "mirror.sqlite"
    shutil.copy(stary, kopia)                                 # migrácia beží na kópii, originál ostáva
    store = LiveStore(kopia)
    try:
        con = sqlite3.connect(kopia)
        assert con.execute("SELECT COUNT(*) FROM events").fetchone()[0] == 3
        rows = con.execute("SELECT seq, time_msc, order_kind, req_price, bid, ask, spread, send_bid, send_spread "
                           "FROM fills ORDER BY seq").fetchall()
        assert rows[0] == (1, 1000, None, None, None, None, None, None, None)            # starý fill: NULL, nie 0
        assert rows[1] == (2, 1999, "limit", 101.0, 100.9, 101.1, 0.2, 100.0, 0.2)
        assert con.execute("SELECT spread, spread_avg, spread_max FROM m1").fetchone() == (3, 2.5, 6)
        con.close()
    finally:
        store.close()
    assert sqlite3.connect(stary).execute("SELECT COUNT(*) FROM events").fetchone()[0] == 3
