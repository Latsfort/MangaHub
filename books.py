import hashlib
import json
import re
import time
from xml.etree import ElementTree as ET

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

import db as storage
import worker
from archive import MEDIA_ERRORS, pages, validate
from db import db
from providers import catalog, language, natural, safe, source

router = APIRouter(prefix="/api")


def number(name):
    stem = re.sub(r"(?i)\.cbz$", "", name)
    match = re.search(
        r"(?i)(?:^|[ ._-])(?:chapitre|chapter|ch|c)[ ._-]*([0-9]+(?:[.,][0-9]+)?)\b",
        stem,
    )
    return match[1].replace(",", ".") if match else stem if stem.isdecimal() else None


def comic(job, count):
    with db() as c:
        pref = c.execute(
            "select lang from follows where title=? and edition=?",
            (job["title"], job["edition"]),
        ).fetchone()
        row = c.execute(
            "select record from metadata where title=?", (job["title"],)
        ).fetchone()
    meta = json.loads(row[0]) if row else {}
    root = ET.Element("ComicInfo")
    lang = pref[0] if pref else language(job["edition"])
    for k, v in {
        "Title": job["name"],
        "Series": job["title"],
        "Number": number(job["name"]),
        "Volume": job["volume"],
        "Writer": ", ".join(meta.get("authors", [])),
        "Genre": ", ".join(meta.get("genres", [])),
        "Summary": meta.get("summary"),
        "LanguageISO": lang,
        "Notes": job["edition"],
        "PageCount": count,
        "Manga": "Yes",
    }.items():
        if v:
            ET.SubElement(root, k).text = re.sub(
                r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(v)
            )
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


class Assignment(BaseModel):
    id: str
    volume: int | None = Field(ge=1, le=9999)


@router.post("/assign")
def assign(body: Assignment):
    with db() as c:
        if not c.execute(
            "update chapters set volume=?,manual=1 where id=? and members is null",
            (body.volume, body.id),
        ).rowcount:
            raise HTTPException(404)
    return catalog()


@router.post("/volume")
def bundle(body: Assignment):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute(
            "select title,edition from chapters where id=? and volume=? and members is null",
            (body.id, body.volume),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Association introuvable")
        rows = c.execute(
            "select id,path,name,available from chapters where title=? and edition=? and volume=? and members is null",
            (*row, body.volume),
        ).fetchall()
        if not all(r["available"] for r in rows):
            raise HTTPException(409, "Original manquant")
        nums = [float(number(r["name"])) for r in rows if number(r["name"])]
        if len(nums) != len(set(nums)):
            raise HTTPException(409, "Numéros en double dans ce tome")

        def order(r):
            return (float(number(r["name"]) or "inf"), natural(r["name"]))

        members = json.dumps([r["path"] for r in sorted(rows, key=order)])
        key = hashlib.sha256(f"volume:{body.volume}:{members}".encode()).hexdigest()
        c.execute(
            "insert or ignore into chapters(id,title,edition,name,path,available,volume,members) values(?,?,?,?,?,1,?,?)",
            (key, *row, f"Tome {body.volume}", "", body.volume, members),
        )
    worker.enqueue([key])
    return catalog()


def book(key):
    with db() as c:
        row = c.execute(
            "select output,path,members from chapters left join jobs on chapter=chapters.id where chapters.id=?",
            (key,),
        ).fetchone()
    if not row:
        raise HTTPException(404)
    if row["output"]:
        path = storage.library / row["output"]
        if safe(path) and path.is_file():
            return path
    if row["members"]:
        raise HTTPException(409, "Tome en préparation")
    return source.root / row["path"]


def read(key, index=None):
    try:
        with pages(book(key)) as (names, get):
            if not names:
                raise ValueError
            if index is None:
                return len(names)
            if index < 1 or index > len(names):
                raise HTTPException(404)
            data = get(names[index - 1])
            ext = validate(data)
            return Response(
                data,
                media_type="image/" + ("jpeg" if ext == "jpg" else ext),
                headers={"Cache-Control": "private, max-age=300"},
            )
    except HTTPException:
        raise
    except MEDIA_ERRORS:
        raise HTTPException(
            422, "Lecture impossible, vérifiez l’archive et ses images."
        )


@router.get("/read/{key}")
def info(key: str):
    return {"total": read(key)}


@router.get("/read/{key}/{index}")
def image(key: str, index: int):
    return read(key, index)


class Position(BaseModel):
    id: str
    page: int = Field(ge=1)


@router.post("/position")
def position(body: Position):
    total = read(body.id)
    if body.page > total:
        raise HTTPException(422)
    with db() as c:
        c.execute(
            "insert or replace into reading values(?,?,?,?)",
            (body.id, body.page, total, time.time_ns() // 1000000),
        )
    return {"saved": body.page}
