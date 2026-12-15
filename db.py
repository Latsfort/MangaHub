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
        if c.execute("pragma user_version").fetchone()[0] == 2:
            c.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE follows(id INTEGER PRIMARY KEY, title TEXT NOT NULL, edition TEXT NOT NULL, lang TEXT NOT NULL, provider TEXT NOT NULL, quality TEXT NOT NULL, auto INTEGER NOT NULL, minutes INTEGER NOT NULL, due INTEGER DEFAULT 0, failures INTEGER DEFAULT 0, note TEXT DEFAULT '', UNIQUE(title,edition));
            CREATE TABLE releases(follow INTEGER, ref TEXT, name TEXT, day TEXT, state TEXT, PRIMARY KEY(follow,ref));
            CREATE TABLE history(id INTEGER PRIMARY KEY, stamp INTEGER DEFAULT (unixepoch()), label TEXT NOT NULL, detail TEXT NOT NULL);
            CREATE TABLE endpoints(provider TEXT PRIMARY KEY, url TEXT NOT NULL);
            CREATE TABLE pending(follow INTEGER,ref TEXT, PRIMARY KEY(follow,ref));
            CREATE TRIGGER job_event AFTER UPDATE OF status ON jobs WHEN OLD.status!=NEW.status BEGIN
              INSERT INTO history(label,detail) SELECT title||' · '||edition||' · '||name,NEW.status||coalesce(' · '||NEW.error,'') FROM chapters WHERE id=NEW.chapter;
            END;
            CREATE TRIGGER trim_history AFTER INSERT ON history BEGIN
              DELETE FROM history WHERE id<=NEW.id-2000;
            END;
            PRAGMA user_version=3;
            COMMIT;
            """)
        if c.execute("pragma user_version").fetchone()[0] == 3:
            c.executescript("""
            BEGIN IMMEDIATE;
            ALTER TABLE jobs ADD COLUMN retry_at INTEGER NOT NULL DEFAULT 0;
            ALTER TABLE jobs ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0;
            CREATE INDEX job_queue ON jobs(status,retry_at);
            CREATE INDEX by_edition ON chapters(title,edition,name);
            PRAGMA user_version=4;
            COMMIT;
            """)
        if c.execute("pragma user_version").fetchone()[0] == 4:
            c.executescript("""
            BEGIN IMMEDIATE;
            CREATE TABLE folders(id INTEGER PRIMARY KEY AUTOINCREMENT, folder TEXT NOT NULL UNIQUE,
              layout TEXT NOT NULL, title TEXT NOT NULL, edition TEXT NOT NULL,
              due INTEGER DEFAULT 0, checked INTEGER DEFAULT 0, note TEXT DEFAULT '');
            CREATE TABLE observations(folder INTEGER, path TEXT, signature TEXT, status TEXT, detail TEXT,
              PRIMARY KEY(folder,path));
            PRAGMA user_version=5;
            COMMIT;
            """)
