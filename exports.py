"""Read-only consumer layout. Never overwrite an existing directory entry."""

import hashlib
import os
import re

import db as storage
from books import number
from providers import safe


def clean(value):
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")[:32] or "Série"


def expose(row):
    if os.getenv("EXPORT_READERS") != "1":
        return
    path = storage.library / row["output"]
    if not safe(path) or not path.is_file():
        raise ValueError
    root = storage.library / "exports"
    kind = root / ("Tomes" if row["members"] else "Chapitres")
    digest = hashlib.sha256(
        (row["title"] + "\n" + row["edition"]).encode()
    ).hexdigest()[:8]
    series = f"{clean(row['title'])} - {clean(row['edition'])} [{digest}]"
    folder = kind / series
    for part in (root, kind, folder):
        if not safe(part):
            raise ValueError
        part.mkdir(exist_ok=True)
    suffix = (
        "v" + str(row["volume"])
        if row["members"]
        else "c" + str(number(row["name"]) or clean(row["name"]))
    )
    target = folder / f"{series} {suffix[:35]}.cbz"
    if not safe(target):
        raise ValueError
    if target.exists() and not target.samefile(path):
        target = folder / f"{series} {suffix[:35]} [{path.stem[:8]}].cbz"
    if not safe(target):
        raise ValueError
    if not target.exists():
        os.link(path, target)
    if not target.samefile(path):
        raise FileExistsError


def refresh(chapter=None):
    if os.getenv("EXPORT_READERS") != "1":
        return
    with storage.db() as c:
        rows = c.execute(
            """select title,edition,name,volume,members,output from chapters join jobs on chapters.id=jobs.chapter
        where status='done' and (? is null or chapter=?)""",
            (chapter, chapter),
        ).fetchall()
    for row in rows:
        try:
            expose(row)
        except (OSError, ValueError):
            with storage.db() as c:
                c.execute(
                    "insert into history(label,detail) values(?,?)",
                    (
                        row["title"],
                        "Export lecteur impossible, vérifier chemins et permissions",
                    ),
                )
