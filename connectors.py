"""Adapters return dated releases, without implying permission to download."""

import hashlib
import os
import re
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Protocol
from urllib.parse import urlsplit

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator

import db as storage
import remote
from archive import pages, validate
from providers import language, safe, source


def approved_feeds():
    result = []
    for url in os.getenv("AUTHORIZED_FEEDS", "").split(","):
        if not url:
            continue
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or not re.fullmatch(r"[a-z0-9.-]+", parsed.netloc)
            or parsed.query
            or parsed.fragment
            or not parsed.path.endswith(".json")
        ):
            raise ValueError("Adresse de flux invalide")
        result.append(url)
    return result


def component(s):
    if (
        not s
        or len(s) > 100
        or re.search(r'[<>:"/\\|?*\x00-\x1f]', s)
        or s.startswith(".")
        or s.endswith((" ", "."))
    ):
        raise ValueError("Nom de dossier invalide")
    return s


class Issue(BaseModel):
    title: str
    edition: str
    number: int = Field(gt=0, le=999999)
    day: date | None = None
    met: int | None = Field(default=None, gt=0)
    file: str | None = None
    sha256: str | None = None
    license: str = ""

    @model_validator(mode="after")
    def check(self):
        component(self.title)
        component(self.edition)
        if self.met:
            if self.file:
                raise ValueError("Source ambiguë")
        elif (
            self.license != "CC0-1.0"
            or not re.fullmatch(r"[A-Za-z0-9_-]+\.cbz", self.file or "")
            or not re.fullmatch("[a-f0-9]{64}", self.sha256 or "")
        ):
            raise ValueError("Licence ou empreinte manquante")
        return self


class Feed(BaseModel):
    chapters: list[Issue] = Field(max_length=1000)


class Connector(Protocol):
    qualities: tuple[str, ...]

    def list(self, watch): ...
    def acquire(self, watch, ref): ...


class Inbox:
    qualities = ("original",)

    def list(self, watch):
        source.scan()
        return [
            (c["id"], c["name"], None)
            for c in source.list_chapters(watch["title"], watch["edition"])
        ]

    def acquire(self, watch, ref):
        return ref


class Publisher:
    qualities = ("original", "compact")

    def __init__(self):
        self.items = {}
        self.url = remote.endpoint("feed", "local")

    def index(self):
        if self.url == "local":
            path = storage.config / "sorties.json"
            if not path.is_file() or path.is_symlink() or path.stat().st_size > 1000000:
                raise HTTPException(
                    400, "Déposez un fichier sorties.json valide dans la configuration."
                )
            raw = path.read_bytes()
        else:
            if self.url not in approved_feeds():
                raise HTTPException(403, "Flux retiré de la liste autorisée")
            raw = remote.fetch(self.url, 1000000, allowed={urlsplit(self.url).netloc})
        items = Feed.model_validate_json(raw).chapters
        if len({(i.title, i.edition, i.number) for i in items}) != len(items):
            raise ValueError("Doublon")
        if self.url == "local" and any(i.file for i in items):
            raise ValueError("Le fichier local accepte uniquement les objets du Met")
        return items

    def list(self, watch):
        self.items = {
            str(i.number): i
            for i in self.index()
            if (i.title, i.edition) == (watch["title"], watch["edition"])
        }
        if not self.items:
            raise HTTPException(404, "Édition absente du flux")
        return [
            (ref, f"Chapitre {ref}.cbz", item.day) for ref, item in self.items.items()
        ]

    def acquire(self, watch, ref):
        item = self.items[ref]
        folder = source.root / item.title / item.edition
        target = folder / f"Chapitre {ref}.cbz"
        for parent in (source.root, folder.parent, folder):
            if not safe(parent):
                raise ValueError
            parent.mkdir(exist_ok=True)
        if not safe(target):
            raise ValueError
        if not target.exists():
            if item.met:
                remote.import_object(item.met, target, watch["quality"])
            else:
                if watch["quality"] != "original":
                    raise HTTPException(400, "Ce CBZ exige la qualité originale")
                raw = remote.fetch(
                    self.url.rsplit("/", 1)[0] + "/" + item.file,
                    32 * 1024**2,
                    allowed={urlsplit(self.url).netloc},
                )
                if hashlib.sha256(raw).hexdigest() != item.sha256:
                    raise ValueError("Empreinte invalide")
                temp = None
                try:
                    with NamedTemporaryFile(
                        dir=folder, prefix=".", suffix=".cbz", delete=False
                    ) as f:
                        temp = Path(f.name)
                        f.write(raw)
                    with pages(temp) as (names, get):
                        if not names:
                            raise ValueError
                        for name in names:
                            validate(get(name))
                    if os.name == "nt":
                        os.rename(temp, target)
                    else:
                        os.link(temp, target)
                finally:
                    if temp:
                        temp.unlink(missing_ok=True)
        if not target.is_file():
            raise ValueError
        source.scan()
        return hashlib.sha256(
            target.relative_to(source.root).as_posix().encode()
        ).hexdigest()


CONNECTORS = {"local": Inbox, "feed": Publisher}


def options():
    return {
        "kitsu": ["https://kitsu.io", "https://kitsu.app"],
        "feed": ["local", *approved_feeds()],
    }


def current():
    return {
        k: remote.endpoint(
            k, "https://" + remote.KITSU_HOST if k == "kitsu" else "local"
        )
        for k in options()
    }


def editions():
    return [
        {"title": t, "edition": e, "lang": language(e), "count": n}
        for (t, e), n in counts().items()
    ]


def counts():
    from collections import Counter

    return Counter((i.title, i.edition) for i in Publisher().index())
