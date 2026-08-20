from pathlib import Path
import sqlite3
ROOT = Path(__file__).resolve().parents[3]
DB_PATH = ROOT / 'data' / 'nifty100.db'
def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c
def rows(cur): return [dict(r) for r in cur.fetchall()]
def one(cur):
    r = cur.fetchone(); return dict(r) if r else None
