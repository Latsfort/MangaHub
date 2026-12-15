"""Read-only Komga client. Only the operator chooses the origin, never an API caller."""

import base64
import json
import os
import re
import tempfile
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPSConnection
from http.client import HTTPException as TransportError
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Query

import db
import imports

router = APIRouter(prefix="/api/komga")


def config():
    origin = os.getenv("KOMGA_URL", "")
    secret = db.config / "komga.secret"
    if not origin:
        raise HTTPException(409, "KOMGA_URL absent · configurer l’adresse côté serveur")
    u = urlsplit(origin)
    if (
        not u.hostname
        or not (
            u.scheme == "https" or (u.scheme == "http" and u.hostname == "127.0.0.1")
        )
        or u.username is not None
        or u.query
        or u.fragment
        or u.path not in ("", "/")
    ):
        raise HTTPException(400, "Origine Komga invalide · HTTPS sans chemin requis")
    if secret.is_symlink() or not secret.is_file():
        raise HTTPException(409, "Clé manquante · vérifier /config/komga.secret")
    user = os.getenv("KOMGA_USER")
    value = secret.read_text(encoding="utf-8").strip()
    if not value or "\n" in value or "\r" in value:
        raise HTTPException(409, "Secret illisible")
    auth = (
        {
            "Authorization": "Basic "
            + base64.b64encode(f"{user}:{value}".encode()).decode()
        }
        if user
        else {"X-API-Key": value}
    )
    return u, auth


@contextmanager
def response(path, body=None):
    conn = None
    try:
        u, headers = config()
        conn = (HTTPSConnection if u.scheme == "https" else HTTPConnection)(
            u.hostname, u.port, timeout=20
        )
        headers["Content-Type"] = "application/json"
        conn.request(
            "GET" if body is None else "POST",
            "/api/v1/books" + path,
            body=body,
            headers=headers,
        )
        res = conn.getresponse()
        if res.status != 200:
            hint = {
                401: "Vérifier la clé ou le compte",
                403: "Autorisation de téléchargement ou de bibliothèque manquante",
                404: "Livre absent ou API incompatible",
                429: "Limite atteinte, réessayer plus tard",
            }.get(
                res.status,
                "Redirection refusée"
                if 300 <= res.status < 400
                else "Vérifier le serveur",
            )
            raise HTTPException(502, f"Komga HTTP {res.status} · {hint}")
        yield res
    except (OSError, TransportError, ValueError) as exc:
        raise HTTPException(
            502,
            "Komga inaccessible · vérifier DNS, certificat, port et délai de réponse",
        ) from exc
    finally:
        if conn:
            conn.close()


def parse(res):
    try:
        raw = res.read(4194305)
        if len(raw) > 4194304:
            raise ValueError
        return json.loads(raw)
    except ValueError as exc:
        raise HTTPException(
            502, "Réponse de catalogue trop grande ou invalide"
        ) from exc


def book_info(b):
    kind = {
        "application/zip": "cbz",
        "application/vnd.comicbook+zip": "cbz",
        "application/x-cbz": "cbz",
        "application/epub+zip": "epub",
    }.get(b["media"]["mediaType"])
    return {
        "id": b["id"],
        "series": b["seriesTitle"],
        "name": b["name"],
        "format": kind,
    }


@router.get("")
def books(page: int = Query(default=0, ge=0, le=100000)):
    with response(f"/list?page={page}&size=40", b"{}") as res:
        data = parse(res)
    try:
        return {
            "books": [book_info(b) for b in data["content"]],
            "pages": data["totalPages"],
        }
    except (KeyError, TypeError) as exc:
        raise HTTPException(502, "Schéma Komga incompatible") from exc


@router.post("/{key}")
def acquire(key: str, title: str, edition: str):
    if not re.fullmatch("[a-zA-Z0-9_-]{1,64}", key):
        raise HTTPException(400, "Identifiant invalide")
    try:
        with response("/" + key) as res:
            book = book_info(parse(res))
    except (KeyError, TypeError) as exc:
        raise HTTPException(502, "Fiche Komga incompatible") from exc
    if not book["format"]:
        raise HTTPException(415, "Ce livre n’est pas un CBZ ou EPUB compatible")
    name = book["name"] + "." + book["format"]
    try:
        imports.valid(title)
        imports.valid(edition)
        imports.file_name(name)
        with tempfile.TemporaryDirectory(
            dir=imports.source.root.parent, prefix=".komga-"
        ) as work:
            path = Path(work) / "book"
            with response("/" + key + "/file") as res, path.open("wb") as out:
                while chunk := res.read(1024**2):
                    if out.tell() + len(chunk) > imports.LIMIT:
                        raise HTTPException(413, "Livre trop volumineux")
                    out.write(chunk)
            with imports.gate:
                return {"message": imports.publish(path, title, edition, name)}
    except (*imports.MEDIA_ERRORS, KeyError, TypeError) as exc:
        raise HTTPException(422, imports.reason(exc)) from exc
