import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

config = Path(os.getenv("CONFIG", "config"))
library = Path(os.getenv("LIBRARY", "library"))


@contextmanager
def db():
    c = sqlite3.connect(config / "hub.db", timeout=10)
    c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()


def migrate():
    config.mkdir(parents=True, exist_ok=True)
    library.mkdir(parents=True, exist_ok=True)
    with db() as c:
        if c.execute("pragma user_version").fetchone()[0] == 0:
            c.executescript("""
   BEGIN;
   CREATE TABLE chapters(id TEXT PRIMARY KEY,title TEXT,edition TEXT,name TEXT,path TEXT,available INTEGER);
   CREATE TABLE jobs(id INTEGER PRIMARY KEY,chapter TEXT UNIQUE REFERENCES chapters(id),status TEXT DEFAULT 'queued',progress INTEGER DEFAULT 0,error TEXT,output TEXT);
   PRAGMA user_version=1;
   COMMIT;
   """)
        if c.execute("pragma user_version").fetchone()[0] == 1:
            c.executescript("""
            BEGIN IMMEDIATE;
            ALTER TABLE chapters ADD COLUMN volume INTEGER;
            ALTER TABLE chapters ADD COLUMN manual INTEGER DEFAULT 0;
            ALTER TABLE chapters ADD COLUMN members TEXT;
            CREATE TABLE metadata(title TEXT PRIMARY KEY,record TEXT NOT NULL);
            CREATE TABLE cache(key TEXT PRIMARY KEY, value TEXT NOT NULL, updated INTEGER);
            CREATE TABLE reading(chapter TEXT PRIMARY KEY,page INTEGER,total INTEGER,updated INTEGER);
            PRAGMA user_version=2;
            COMMIT;
            """)
