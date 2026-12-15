"""Only fixed catalogue endpoints and approved image hosts can be contacted."""

import hashlib
import ipaddress
import json
import os
import socket
import ssl
import threading
import time
from http.client import HTTPException as TransportError
from http.client import HTTPSConnection
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

import db as storage
from archive import MEDIA_ERRORS, validate
from db import db
from providers import catalog, safe, source

router = APIRouter(prefix="/api")
MET = "https://collectionapi.metmuseum.org/public/collection/"
HOSTS = {
    "collectionapi.metmuseum.org",
    "images.metmuseum.org",
    "openlibrary.org",
    "covers.openlibrary.org",
    "api.jikan.moe",
    "cdn.myanimelist.net",
}
gate = threading.Lock()
HOSTS.update({"kitsu.io", "kitsu.app", "media.kitsu.app"})
KITSU_HOST = os.getenv("KITSU_HOST", "kitsu.io")
if KITSU_HOST not in {"kitsu.io", "kitsu.app"}:
    raise ValueError("Adresse Kitsu inconnue")
last = {}
diagnostics = {}
metrics = {}


def fetch(url, limit=4000000, *, allowed=None):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or u.netloc not in (HOSTS if allowed is None else allowed)
        or u.fragment
    ):
        raise HTTPException(400, "Adresse non autorisée")
    host = u.netloc
    with gate:
        wait = last.get(host, 0) + 1.2 - time.monotonic()
        if wait > 2:
            raise HTTPException(429, "Source temporairement suspendue")
        time.sleep(max(0, wait))
        last[host] = time.monotonic()
    context = ssl.create_default_context()
    start = time.monotonic()
    conn = HTTPSConnection(host, timeout=12, context=context)
    try:
        ips = [
            item[4][0]
            for item in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
        ]
        if not ips or any(
            not ipaddress.ip_address(i).is_global
            or ipaddress.ip_address(i).is_multicast
            for i in ips
        ):
            raise HTTPException(403, "Adresse privée refusée")
        # Connect to the checked address, retaining TLS hostname verification.
        ip = next((x for x in ips if ":" not in x), ips[0])
        with socket.create_connection((ip, 443), timeout=10) as sock:
            conn.sock = context.wrap_socket(sock, server_hostname=host)
            conn.request(
                "GET",
                quote(u.path, safe="/%") + ("?" + u.query if u.query else ""),
                headers={
                    "User-Agent": "MangaHub/0.2 (https://github.com/Latsfort/MangaHub)"
                },
            )
            res = conn.getresponse()
            if res.status != 200:
                if res.status in (403, 429):
                    last[host] = time.monotonic() + 60
                raise HTTPException(
                    502,
                    f"{host} · HTTP {res.status}. Accès refusé, adresse modifiée ou service indisponible. Aucun suivi automatique.",
                )
            data = res.read(limit + 1)
            if len(data) > limit:
                raise HTTPException(413, "Réponse trop volumineuse")
            diagnostics[host] = "Disponible"
            return data
    except (OSError, TransportError) as e:
        diagnostics[host] = "Indisponible"
        raise HTTPException(503, f"{host} indisponible. Réessayez plus tard.") from e
    except HTTPException as e:
        diagnostics[host] = e.detail
        raise
    finally:
        conn.close()
        metrics[host] = {
            "stamp": int(time.time()),
            "ms": round((time.monotonic() - start) * 1000),
            "status": diagnostics.get(host, "Réponse invalide"),
        }


def cached(key):
    with db() as c:
        return c.execute(
            "select value,updated from cache where key=?", (key,)
        ).fetchone()


def save(key, value):
    with db() as c:
        c.execute(
            "insert or replace into cache values(?,?,unixepoch())",
            (key, json.dumps(value)),
        )


def lookup(url):
    row = cached(url)
    if row and row[1] > time.time() - 86400:
        return json.loads(row[0])
    try:
        d = json.loads(fetch(url))
    except HTTPException:
        if row:
            return json.loads(row[0])
        raise
    except ValueError:
        raise HTTPException(502, "Réponse de catalogue illisible")
    save(url, d)
    return d


def records(provider, q):
    term = quote(q, safe="")
    if provider == "jikan":
        for r in lookup("https://api.jikan.moe/v4/manga?q=" + term + "&limit=5")[
            "data"
        ]:
            yield {
                "key": "mal-" + str(r["mal_id"]),
                "title": r["title"],
                "aliases": [t["title"] for t in r["titles"]],
                "authors": [a["name"] for a in r["authors"]],
                "genres": [g["name"] for g in r["genres"]],
                "status": r["status"],
                "summary": r["synopsis"],
                "image": r["images"]["jpg"]["large_image_url"],
            }
    elif provider == "kitsu":
        result = lookup(
            endpoint("kitsu", f"https://{KITSU_HOST}")
            + "/api/edge/manga?filter%5Btext%5D="
            + term
            + "&page%5Blimit%5D=5&include=genres"
        )
        genres = {
            g["id"]: g["attributes"]["name"]
            for g in result.get("included", [])
            if g["type"] == "genres"
        }
        for item in result["data"]:
            a = item["attributes"]
            poster = a.get("posterImage") or {}
            yield {
                "key": "kitsu-" + item["id"],
                "title": a["canonicalTitle"],
                "aliases": [
                    s
                    for s in [
                        *a["titles"].values(),
                        *(a.get("abbreviatedTitles") or []),
                    ]
                    if s
                ],
                "genres": [
                    genres[g["id"]]
                    for g in item["relationships"]["genres"]["data"]
                    if g["id"] in genres
                ],
                "status": a.get("status"),
                "summary": a.get("synopsis"),
                "image": poster.get("original") or poster.get("large"),
            }
    elif provider == "open":
        for r in lookup(
            "https://openlibrary.org/search.json?q="
            + term
            + "&limit=5&fields=key,title,author_name,cover_i,language,edition_count,subject"
        )["docs"]:
            key = r["key"].split("/")[-1]
            yield {
                "key": key,
                "title": r["title"],
                "authors": r.get("author_name", []),
                "languages": r.get("language", []),
                "editions": r.get("edition_count"),
                "genres": r.get("subject", [])[:5],
                "image": f"https://covers.openlibrary.org/b/id/{r['cover_i']}-L.jpg?default=false"
                if r.get("cover_i")
                else None,
            }
    elif provider == "met":
        for number in (
            lookup(MET + "v1.1/search?hasImages=true&q=" + term + "&limit=5").get(
                "objectIDs"
            )
            or []
        ):
            r = lookup(MET + "v1/objects/" + str(int(number)))
            if r.get("isPublicDomain") is True and r.get("primaryImage"):
                yield {
                    "key": "met-" + str(number),
                    "title": r["title"],
                    "authors": [r["artistDisplayName"]],
                    "summary": r["objectDate"],
                    "image": r["primaryImage"],
                    "rights": "CC0",
                    "link": r["objectURL"],
                }
    else:
        raise HTTPException(400, "Catalogue inconnu")


@router.get("/discover")
def discover(provider: str, q: str = Query(min_length=1, max_length=150)):
    try:
        results = list(records(provider, q))
        for record in results:
            record["provider"] = provider
            save("record:" + record["key"], record)
        return results
    except (KeyError, TypeError, ValueError, AttributeError):
        raise HTTPException(502, "Format de catalogue modifié")


@router.get("/sources")
def sources():
    return diagnostics.copy()


def endpoint(provider, default):
    with db() as c:
        row = c.execute(
            "select url from endpoints where provider=?", (provider,)
        ).fetchone()
    return row[0] if row else default


def record_for(key):
    row = cached("record:" + key)
    if not row:
        raise HTTPException(404, "Notice inconnue")
    return json.loads(row[0])


def cover_path(key):
    return storage.config / (
        "cover-" + hashlib.sha256(key.encode()).hexdigest() + ".jpg"
    )


def download(record):
    path = cover_path(record["key"])
    if not path.exists():
        raw = fetch(record["image"], 16000000)
        try:
            if validate(raw) != "jpg":
                raise ValueError
        except MEDIA_ERRORS:
            raise HTTPException(422, "Image non valide ou trop grande")
        with NamedTemporaryFile(dir=storage.config, delete=False) as f:
            f.write(raw)
        os.replace(f.name, path)
    return path


@router.get("/cover/{key}")
def cover(key: str):
    from fastapi.responses import FileResponse

    path = cover_path(key)
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path)


class Link(BaseModel):
    title: str
    key: str
    aliases: list[str] = []


@router.post("/metadata")
def link(body: Link):
    record = record_for(body.key)
    with db() as c:
        if not c.execute(
            "select 1 from chapters where title=?", (body.title,)
        ).fetchone():
            raise HTTPException(404)
    if record["provider"] == "open":
        import re

        if not re.fullmatch("OL[0-9]+W", body.key):
            raise HTTPException(400)
        work = lookup("https://openlibrary.org/works/" + body.key + ".json")
        desc = work.get("description", "")
        record["summary"] = desc.get("value") if isinstance(desc, dict) else desc
        record["aliases"] = work.get("alternative_titles", [])
        try:
            editions = lookup(
                "https://openlibrary.org/works/" + body.key + "/editions.json?limit=30"
            )
            record["translations"] = [
                {
                    "title": e["title"],
                    "languages": [
                        lang["key"].split("/")[-1] for lang in e.get("languages", [])
                    ],
                    "publisher": ", ".join(e.get("publishers", [])),
                    "isbn": (e.get("isbn_13") or e.get("isbn_10") or [""])[0],
                }
                for e in editions["entries"]
                if e.get("title")
            ]
            record["aliases"] = [
                *(record["aliases"] or []),
                *[e["title"] for e in record["translations"]],
            ]
        except (HTTPException, KeyError, TypeError):
            record["warning"] = "Détails des éditions indisponibles"
    record["aliases"] = list(
        dict.fromkeys([*(record.get("aliases") or []), *body.aliases])
    )
    if record.get("image"):
        try:
            download(record)
            record["cover"] = body.key
        except HTTPException as e:
            record["warning"] = e.detail
    with db() as c:
        c.execute(
            "insert or replace into metadata values(?,?)",
            (body.title, json.dumps(record)),
        )
    return catalog()


@router.post("/collect/{number}")
def collect(number: int):
    return import_object(number)


def import_object(number, destination=None, quality="original"):
    from zipfile import ZipFile

    if number < 1:
        raise HTTPException(400)
    # Check rights again before each import, independent of the search cache.
    r = json.loads(fetch(MET + "v1/objects/" + str(number)))
    if (
        r.get("isPublicDomain") is not True
        or not r.get("primaryImage")
        or r["objectID"] != number
    ):
        raise HTTPException(403, "Le Met ne confirme pas le domaine public.")
    urls = list(dict.fromkeys([r["primaryImage"], *r.get("additionalImages", [])]))
    if len(urls) > 30:
        raise HTTPException(413, "Plus de 30 images")
    title = f"The Met · {number}"
    folder = (
        destination.parent if destination else source.root / title / "UND - The Met CC0"
    )
    for parent in (source.root, folder.parent, folder):
        if not safe(parent):
            raise HTTPException(400)
        parent.mkdir(exist_ok=True)
    target = destination or folder / "Planches.cbz"
    if target.exists():
        raise HTTPException(409, "Déjà importé")
    temp = None
    try:
        with NamedTemporaryFile(dir=folder, delete=False, suffix=".part") as f:
            temp = Path(f.name)
            with ZipFile(f, "w") as out:
                for i, url in enumerate(urls, 1):
                    if urlsplit(url).netloc != "images.metmuseum.org":
                        raise HTTPException(403, "Domaine image modifié")
                    raw = fetch(url, 16000000)
                    try:
                        ext = validate(raw)
                    except MEDIA_ERRORS:
                        raise HTTPException(422, "Planche invalide ou trop grande")
                    if quality == "compact":
                        from io import BytesIO

                        from PIL import Image

                        with Image.open(BytesIO(raw)) as im:
                            im.thumbnail((1400, 2000))
                            buf = BytesIO()
                            im.convert("RGB").save(buf, "JPEG", quality=85)
                            raw, ext = buf.getvalue(), "jpg"
                    out.writestr(f"{i:04}.{ext}", raw)
        if os.name == "nt":
            os.rename(temp, target)
        else:
            os.link(temp, target)
    finally:
        if temp:
            temp.unlink(missing_ok=True)
    if destination:
        return
    source.scan()
    key = "met-" + str(number)
    if not cached("record:" + key):
        save(
            "record:" + key,
            {
                "key": key,
                "title": r["title"],
                "provider": "met",
                "image": r["primaryImage"],
                "authors": [r["artistDisplayName"]],
                "rights": "CC0",
            },
        )
    return link(Link(title=title, key=key))
