import hashlib
import os
import re
from collections.abc import Iterable
from pathlib import Path
from typing import Protocol

from db import db, library


class Provider(Protocol):
    capabilities: frozenset[str]
    requests_per_minute: int

    def search(self, query: str) -> list[str]: ...
    def get_series(self, title: str) -> dict: ...
    def list_editions(self, title: str) -> list[str]: ...
    def list_chapters(self, title: str, edition: str) -> list[dict]: ...
    def healthcheck(self) -> str: ...
    def fetch_authorized_pages(self, chapter: str) -> Iterable[bytes]: ...


def language(edition):
    match = re.match(r"^([a-zA-Z]{2,3})(?:\s+[-·]|$)", edition)
    return match[1].lower() if match else "und"


def natural(name):
    return (
        [
            int(s) if s.isdigit() and s.isascii() else s.casefold()
            for s in re.split("([0-9]+)", name)
        ],
        name,
    )


def safe(path: Path):
    return (
        not path.is_symlink()
        and not path.is_junction()
        and path.resolve().is_relative_to(library.resolve())
    )


def children(folder):
    for path in folder.iterdir():
        if safe(path) and not path.name.startswith("."):
            yield path


class Local:
    capabilities = frozenset({"catalog", "local_import"})
    requests_per_minute = 0
    root = library / "inbox"

    def healthcheck(self):
        return (
            "Catalogue disponible"
            if safe(self.root) and self.root.is_dir()
            else "Dossier inbox indisponible"
        )

    def fetch_authorized_pages(self, chapter):
        raise PermissionError("Téléchargement interdit")

    def search(self, query):
        with db() as c:
            return sorted(
                [
                    r[0]
                    for r in c.execute(
                        "select distinct title from chapters where available"
                    )
                    if query.casefold() in r[0].casefold()
                ],
                key=natural,
            )

    def get_series(self, title):
        return {
            "title": title,
            "editions": [
                {"name": e, "language": language(e)} for e in self.list_editions(title)
            ],
        }

    def list_editions(self, title):
        with db() as c:
            return [
                r[0]
                for r in c.execute(
                    "select distinct edition from chapters where title=? and available order by edition",
                    (title,),
                )
            ]

    def list_chapters(self, title, edition):
        with db() as c:
            return sorted(
                [
                    dict(r)
                    for r in c.execute(
                        "select id,name from chapters where title=? and edition=? and available and members is null",
                        (title, edition),
                    )
                ],
                key=lambda r: natural(r["name"]),
            )

    def scan(self, scope=None):
        if not safe(self.root):
            raise ValueError("Dossier inbox refusé")
        self.root.mkdir(exist_ok=True)
        rows = []
        for title in children(self.root):
            if scope and title.name != scope[0]:
                continue
            if not title.is_dir():
                continue
            for edition in children(title):
                if scope and edition.name != scope[1]:
                    continue
                if not edition.is_dir():
                    continue
                for p in children(edition):
                    if p.is_dir() or (p.is_file() and p.suffix.lower() == ".cbz"):
                        rel = p.relative_to(self.root).as_posix()
                        rows.append(
                            (
                                hashlib.sha256(rel.encode()).hexdigest(),
                                title.name,
                                edition.name,
                                p.name,
                                rel,
                            )
                        )
                        if len(rows) > 20000:
                            raise ValueError("Limite de 20 000 chapitres dépassée")
        with db() as c:
            if scope:
                c.execute(
                    "update chapters set available=0 where members is null and title=? and edition=?",
                    scope,
                )
                if (
                    len(rows)
                    + c.execute(
                        "select count(*) from chapters where members is null and available"
                    ).fetchone()[0]
                    > 20000
                ):
                    raise ValueError("Limite de catalogue")
            else:
                c.execute("update chapters set available=0 where members is null")
            for job in c.execute(
                "select jobs.id,output from jobs join chapters on chapters.id=jobs.chapter where status='done' and (? is null or (title=? and edition=?))",
                (scope[0], *scope) if scope else (None, None, None),
            ).fetchall():
                output = library / job["output"]
                if not safe(output) or not output.is_file():
                    c.execute(
                        "update jobs set status='failed',progress=0,output=null,error='Archive absente, relancez la création' where id=?",
                        (job["id"],),
                    )
            c.executemany(
                "insert into chapters(id,title,edition,name,path,available) values(?,?,?,?,?,1) on conflict(id) do update set available=1",
                rows,
            )
            for key, _, _, name, _ in rows:
                match = re.search(
                    r"(?i)(?:^|[ ._-])(?:tome|vol(?:ume)?|t|v)[ ._-]*([0-9]{1,4})(?![0-9])",
                    name,
                )
                if match:
                    c.execute(
                        "update chapters set volume=? where id=? and manual=0",
                        (int(match[1]) or None, key),
                    )


source = Local()


def catalog():
    import json

    with db() as c:
        metadata = {
            r[0]: json.loads(r[1])
            for r in c.execute("select title,record from metadata")
        }
        rows = [
            dict(r, language=language(r["edition"]))
            for r in c.execute(
                """select chapters.id,title,edition,name,available,volume,manual,members is not null as bundle,status,progress,error,output,page,total,updated from chapters left join jobs on jobs.chapter=chapters.id left join reading on reading.chapter=chapters.id where available or status is not null"""
            )
        ]
    return {
        "source": source.healthcheck(),
        "metadata": metadata,
        "chapters": sorted(
            rows,
            key=lambda r: tuple(natural(r[k]) for k in ("title", "edition", "name")),
        ),
    }


def allowed_domains():
    # Custom hosts cannot extend the approved list in remote.py.
    domains = os.getenv("PROVIDER_DOMAINS", "").split(",")
    if any(d.strip() for d in domains):
        raise ValueError("Aucun domaine personnalisé autorisé")
    return frozenset()
