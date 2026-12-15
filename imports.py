"""Read-only external sources and direct browser imports."""

import hashlib
import os
import stat
import tempfile
import threading
from pathlib import Path
from typing import Literal
from zipfile import BadZipFile

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from archive import MEDIA_ERRORS, TOTAL
from bookfiles import ImportProblem, verify
from connectors import component
from db import db
from providers import safe, source

router = APIRouter(prefix="/api/imports")
gate = threading.Lock()
LIMIT = TOTAL + 2**20
SUFFIXES = {".cbz", ".epub"}


def root():
    return (
        Path(os.environ["IMPORT_ROOT"])
        if os.getenv("IMPORT_ROOT")
        else source.root.parent / "drop"
    )


def prepare():
    base = root()
    if not os.getenv("IMPORT_ROOT"):
        base.mkdir(exist_ok=True)
    inbox = source.root.resolve()
    if (
        base.is_symlink()
        or base.is_junction()
        or not base.is_dir()
        or base.resolve().is_relative_to(inbox)
        or inbox.is_relative_to(base.resolve())
    ):
        raise ImportProblem("Racine absente, liée ou en conflit avec inbox")
    return base


def children(parent):
    for p in parent.iterdir():
        if p.name.startswith(".") or p.is_symlink() or p.is_junction():
            continue
        if not p.resolve().is_relative_to(root().resolve()):
            continue
        yield p


def valid(s):
    if not s.strip() or Path(s).is_reserved():
        raise ImportProblem("Nom vide ou réservé")
    try:
        return component(s)
    except ValueError as exc:
        raise ImportProblem(
            "Nom invalide · 100 caractères maximum, sans séparateur ni caractère réservé"
        ) from exc


def file_name(s):
    valid(s)
    if Path(s).suffix.lower() not in SUFFIXES:
        raise ImportProblem("Format attendu : CBZ ou EPUB")
    return Path(s).stem + ".cbz"


def reason(exc):
    if isinstance(exc, PermissionError):
        return "Accès refusé · vérifier les droits de lecture et d’écriture"
    if isinstance(exc, FileExistsError):
        return "Conflit · une archive différente existe déjà sous ce nom"
    if isinstance(exc, BadZipFile):
        return "Archive ZIP illisible ou incomplète"
    if isinstance(exc, OSError):
        return "Erreur de fichier · vérifier le montage, les images et l’espace libre"
    if isinstance(exc, ImportProblem):
        return str(exc)
    return "Archive invalide · vérifier le format, la taille et la structure des pages"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def publish(path, title, edition, name):
    folder = source.root / valid(title) / valid(edition)
    target = folder / file_name(name)
    for p in (source.root, folder.parent, folder):
        if not safe(p):
            raise ImportProblem("Dossier non autorisé")
    if not safe(target):
        raise ImportProblem("Chemin cible refusé")
    with tempfile.TemporaryDirectory(dir=source.root.parent, prefix=".book-") as work:
        output = Path(work) / "pages.cbz" if name.lower().endswith(".epub") else None
        count = verify(path, output)
        verified = output or path
        folder.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == "nt":
                os.rename(verified, target)
            else:
                os.link(verified, target)
            result = "Importé"
        except FileExistsError:
            if (
                not safe(target)
                or not target.is_file()
                or target.stat().st_size != verified.stat().st_size
                or digest(verified) != digest(target)
            ):
                raise
            result = "Déjà présent"
        source.scan((title, edition))
        return f"{result} · {count} page(s)"


class Folder(BaseModel):
    folder: str
    layout: Literal["flat", "series", "sources"]
    title: str = ""
    edition: str


def location(name):
    base = prepare()
    if name == "":
        return base
    valid(name)
    selected = base / name
    if (
        not selected.is_dir()
        or selected.is_symlink()
        or selected.is_junction()
        or not selected.resolve().is_relative_to(base.resolve())
    ):
        raise ImportProblem("Dossier introuvable ou non autorisé")
    return selected


def candidates(row):
    directory = location(row["folder"])

    def walk(folder, depth, edition):
        for p in children(folder):
            if p.is_dir() and depth:
                yield from walk(
                    p, depth - 1, edition + " - " + p.name if depth == 2 else edition
                )
            elif depth == 0 and p.is_file() and p.suffix.lower() in SUFFIXES:
                yield (
                    p,
                    row["title"] if row["layout"] == "flat" else folder.name,
                    edition,
                )

    yield from walk(
        directory, {"flat": 0, "series": 1, "sources": 2}[row["layout"]], row["edition"]
    )


def signature(p):
    s = p.stat()
    if not stat.S_ISREG(s.st_mode) or not 0 < s.st_size <= LIMIT:
        raise ImportProblem("Fichier vide ou trop volumineux")
    return f"{s.st_size}:{s.st_mtime_ns}"


def copy_import(p, stamp, title, edition):
    with tempfile.TemporaryDirectory(dir=source.root.parent, prefix=".source-") as work:
        path = Path(work) / "book"
        with (
            os.fdopen(
                os.open(
                    p,
                    os.O_RDONLY
                    | getattr(os, "O_BINARY", 0)
                    | getattr(os, "O_NOFOLLOW", 0),
                ),
                "rb",
            ) as src,
            path.open("wb") as out,
        ):
            while chunk := src.read(1024**2):
                if out.tell() + len(chunk) > LIMIT:
                    raise ImportProblem("Fichier trop volumineux")
                out.write(chunk)
        if signature(p) != stamp:
            raise ImportProblem("Copie en cours, réessayer")
        return publish(path, title, edition, p.name)


def scan(row, manual=False):
    key = row["id"]
    ok = failed = waiting = 0
    with db() as c:
        known = {
            r["path"]: r
            for r in c.execute("select * from observations where folder=?", (key,))
        }
    try:
        for i, (p, title, edition) in enumerate(candidates(row)):
            if i >= 10000:
                raise ImportProblem("Limite de 10 000 archives par dossier")
            rel = p.relative_to(root()).as_posix()
            prev = known.pop(rel, None)
            stamp = ""
            try:
                stamp = signature(p)
                same = prev and prev["signature"] == stamp
                if same and prev["status"] == "ok":
                    ok += 1
                    continue
                if same and prev["status"] == "error" and not manual:
                    failed += 1
                    continue
                if not manual and not same:
                    status, detail = "waiting", "Stabilité à vérifier"
                    waiting += 1
                else:
                    detail = copy_import(p, stamp, title, edition)
                    status = "ok"
                    ok += 1
            except (*MEDIA_ERRORS, KeyError, TypeError) as exc:
                status, detail = "error", reason(exc)
                failed += 1
            with db() as c:
                c.execute(
                    "insert or replace into observations values(?,?,?,?,?)",
                    (key, rel, stamp, status, detail),
                )
                if status != "waiting":
                    c.execute(
                        "insert into history(label,detail) values(?,?)", (rel, detail)
                    )
        with db() as c:
            c.executemany(
                "delete from observations where folder=? and path=?",
                [(key, path) for path in known],
            )
        note = f"{ok} importée(s) · {waiting} en attente · {failed} erreur(s)"
        if not ok + failed + waiting:
            note = (
                "Aucune archive · vérifier la structure, les droits et les extensions"
            )
    except (OSError, ValueError) as exc:
        note = reason(exc)
    with db() as c:
        c.execute(
            "update folders set note=?,checked=unixepoch(),due=unixepoch()+60 where id=?",
            (note, key),
        )


@router.get("")
def overview():
    with db() as c:
        folders = [dict(r) for r in c.execute("select * from folders")]
        for row in folders:
            row["problems"] = [
                dict(r)
                for r in c.execute(
                    "select path,detail from observations where folder=? and status='error' limit 20",
                    (row["id"],),
                )
            ]
    try:
        choices = sorted(p.name for p in children(prepare()) if p.is_dir())
        return {"folders": folders, "choices": ["", *choices], "issue": None}
    except (ValueError, OSError) as exc:
        return {"folders": folders, "choices": [], "issue": reason(exc)}


@router.post("")
def add(body: Folder):
    try:
        location(body.folder)
        valid(body.edition)
        if body.layout == "flat":
            valid(body.title)
    except (OSError, ValueError) as exc:
        raise HTTPException(422, reason(exc)) from exc
    with gate, db() as c:
        if c.execute(
            "select 1 from folders where folder=? or folder='' or ?=''",
            (body.folder, body.folder),
        ).fetchone():
            raise HTTPException(409, "Ce dossier est déjà couvert par une surveillance")
        c.execute(
            "insert into folders(folder,layout,title,edition) values(:folder,:layout,:title,:edition)",
            body.model_dump(),
        )
    return overview()


@router.post("/{key:int}/{action}")
def manage(key: int, action: Literal["scan", "stop"]):
    with gate:
        with db() as c:
            row = c.execute("select * from folders where id=?", (key,)).fetchone()
            if not row:
                raise HTTPException(404)
            if action == "stop":
                c.execute("delete from observations where folder=?", (key,))
                c.execute("delete from folders where id=?", (key,))
        if action == "scan":
            scan(row, True)
    return overview()


@router.post("/upload")
async def upload(request: Request, title: str, edition: str, name: str):
    try:
        file_name(name)
        valid(title)
        valid(edition)
        if request.headers.get("content-type") != "application/octet-stream":
            raise HTTPException(415)
        if int(request.headers.get("content-length", "0")) > LIMIT:
            raise HTTPException(413, "Archive trop volumineuse")
        with tempfile.TemporaryDirectory(
            dir=source.root.parent, prefix=".upload-"
        ) as work:
            path = Path(work) / "archive"
            with path.open("wb") as f:
                async for chunk in request.stream():
                    if f.tell() + len(chunk) > LIMIT:
                        raise HTTPException(413, "Archive trop volumineuse")
                    await run_in_threadpool(f.write, chunk)

            def import_one():
                with gate:
                    return publish(path, title, edition, name)

            return {"message": await run_in_threadpool(import_one)}
    except (*MEDIA_ERRORS, KeyError, TypeError) as exc:
        raise HTTPException(422, reason(exc)) from exc


def run(stop):
    while not stop.wait(3):
        try:
            with gate:
                with db() as c:
                    row = c.execute(
                        "select * from folders where due<=unixepoch() order by due,id limit 1"
                    ).fetchone()
                if row:
                    scan(row)
        except Exception:
            import logging

            logging.getLogger(__name__).exception(
                "Vérification des dossiers interrompue"
            )
