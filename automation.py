import logging
import time
from datetime import UTC, datetime
from threading import Lock

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

import connectors
import remote
import worker
from db import db
from providers import language

router = APIRouter(prefix="/api")
lock = Lock()
logger = logging.getLogger(__name__)


class Follow(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    edition: str = Field(min_length=1, max_length=255)
    lang: str = Field(pattern="^[a-z]{2,3}$")
    provider: str
    quality: str
    auto: bool
    minutes: int = Field(ge=15, le=10080)


def event(c, label, detail):
    c.execute("insert into history(label,detail) values(?,?)", (label, detail))


@router.post("/follow")
def follow(body: Follow):
    adapter = connectors.CONNECTORS.get(body.provider)
    if not adapter or body.quality not in adapter.qualities:
        raise HTTPException(422, "Source ou qualité incompatible")
    if language(body.edition) not in ("und", body.lang):
        raise HTTPException(422, "La langue doit correspondre à l’édition")
    if (
        body.provider == "sketchbooks"
        and (body.title, body.edition) != connectors.Sketchbooks.series
    ):
        raise HTTPException(422, "Collection inconnue")
    with lock, db() as c:
        old = c.execute(
            "select * from follows where title=? and edition=?",
            (body.title, body.edition),
        ).fetchone()
        if old and old["provider"] != body.provider:
            c.execute("delete from pending where follow=?", (old["id"],))
            c.execute("delete from releases where follow=?", (old["id"],))
        c.execute(
            """insert into follows(title,edition,lang,provider,quality,auto,minutes) values(:title,:edition,:lang,:provider,:quality,:auto,:minutes)
        on conflict(title,edition) do update set lang=:lang,provider=:provider,quality=:quality,auto=:auto,minutes=:minutes,due=0,failures=0,note=''""",
            body.model_dump(),
        )
        event(c, body.title + " · " + body.edition, "Suivi enregistré")
    return state()


@router.post("/unfollow/{key}")
def remove(key: int):
    with lock, db() as c:
        row = c.execute("select * from follows where id=?", (key,)).fetchone()
        if row:
            c.execute("delete from pending where follow=?", (key,))
            c.execute("delete from releases where follow=?", (key,))
            c.execute("delete from follows where id=?", (key,))
            event(c, row["title"] + " · " + row["edition"], "Suivi arrêté")
    return state()


class Endpoint(BaseModel):
    provider: str
    url: str


@router.post("/endpoint")
def change(body: Endpoint):
    if body.url not in connectors.options().get(body.provider, []):
        raise HTTPException(403, "Adresse non approuvée")
    with lock, db() as c:
        c.execute(
            "insert or replace into endpoints values(?,?)", (body.provider, body.url)
        )
        if body.provider == "feed":
            c.execute(
                "delete from pending where follow in (select id from follows where provider='feed')"
            )
            c.execute("update follows set auto=0,due=0 where provider='feed'")
            c.execute(
                "delete from releases where follow in (select id from follows where provider='feed')"
            )
        event(c, body.provider, "Adresse modifiée")
    return state()


@router.get("/feed")
def feed():
    try:
        return connectors.editions()
    except (ValueError, OSError) as exc:
        raise HTTPException(422, "Flux invalide ou inaccessible") from exc


@router.get("/automation")
def state():
    with db() as c:

        def rows(sql):
            return [dict(r) for r in c.execute(sql)]

        return {
            "follows": rows("select * from follows order by title,edition"),
            "releases": rows(
                """select releases.*,f.title,f.edition,c.id as chapter
                from releases join follows f on follow=f.id
                left join chapters c on c.title=f.title and c.edition=f.edition
                  and c.name=releases.name and c.available and c.members is null
                order by day is null, day, f.title,length(releases.name), releases.name"""
            ),
            "history": rows("select * from history order by id desc limit 100"),
            "options": connectors.options(),
            "current": connectors.current(),
            "diagnostics": remote.sources(),
            "metrics": remote.metrics.copy(),
        }


@router.post("/probe/{provider}")
def probe(provider: str):
    if provider == "local":
        note = connectors.source.healthcheck()
    elif provider == "feed":
        note = f"{len(feed())} édition(s) disponible(s)"
    else:
        urls = {
            "met": remote.MET + "v1/objects/57679",
            "kitsu": connectors.current()["kitsu"] + "/api/edge/manga/1",
            "open": "https://openlibrary.org/works/OL8755980W.json",
            "jikan": "https://api.jikan.moe/v4/manga/11",
        }
        if provider not in urls:
            raise HTTPException(404)
        import json

        try:
            data = json.loads(remote.fetch(urls[provider]))
        except ValueError as exc:
            raise HTTPException(502, "Réponse non JSON") from exc
        if not isinstance(data, dict) or not data:
            raise HTTPException(502, "Réponse inattendue")
        note = "Réponse JSON reçue"
    with db() as c:
        event(c, provider, note)
    return {**state(), "probe": provider + " · " + note}


def check(w, now, selected=None):
    adapter = connectors.CONNECTORS[w["provider"]]()
    label = w["title"] + " · " + w["edition"]
    if selected is not None:
        with db() as c:
            c.execute(
                "insert or ignore into pending select follow,ref from releases where follow=? and ref=? and state='Disponible'",
                (w["id"], selected),
            )
    items = adapter.list(w)
    today = datetime.fromtimestamp(now, UTC).date()
    with db() as c:
        pending = {
            r[0]
            for r in c.execute("select ref from pending where follow=?", (w["id"],))
        }
        previous = {
            r["ref"]: r["state"]
            for r in c.execute("select * from releases where follow=?", (w["id"],))
        }
        # A disappeared original may be acquired again. Never remove the existing archive.
        if w["provider"] != "local":
            present = {
                r["name"]
                for r in connectors.source.list_chapters(w["title"], w["edition"])
            }
            for ref, name, _ in items:
                if name not in present and previous.get(ref) == "Acquis":
                    previous.pop(ref)
        pending.intersection_update(
            ref for ref, _, day in items if not day or day <= today
        )
        c.execute("delete from releases where follow=?", (w["id"],))
        for ref, name, day in items:
            status = "Prévu" if day and day > today else "Disponible"
            if previous.get(ref) == "Acquis":
                status = "Acquis"
            if ref not in previous:
                event(c, label, name + " · " + status)
            c.execute(
                "insert into releases values(?,?,?,?,?)",
                (w["id"], ref, name, day.isoformat() if day else None, status),
            )
    errors = []
    acquired = 0
    for ref, name, day in items:
        if (day and day > today) or previous.get(ref) == "Acquis":
            continue
        if not w["auto"] and ref not in pending:
            continue
        if (
            w["provider"] != "local"
            and (acquired >= 1 or pending)
            and ref not in pending
        ):
            continue
        try:
            key = adapter.acquire(w, ref)
        except (HTTPException, OSError, ValueError) as exc:
            with db() as c:
                event(c, label, name + " · échec de récupération")
            errors.append(exc)
            if isinstance(exc, HTTPException) and exc.status_code in (429, 502, 503):
                break
            continue
        with db() as c:
            existing = c.execute(
                "select status from jobs where chapter=?", (key,)
            ).fetchone()
        if not existing or ref in pending:
            worker.enqueue([key])
        with db() as c:
            c.execute("delete from pending where follow=? and ref=?", (w["id"], ref))
            c.execute(
                "update releases set state='Acquis' where follow=? and ref=?",
                (w["id"], ref),
            )
            event(c, label, name + " · original disponible")
        acquired += 1
    if errors:
        raise errors[0]
    return (
        f"{len(items)} extrait(s) référencé(s)"
        if w["provider"] == "sketchbooks"
        else f"{len(items)} chapitre(s) vérifié(s)"
    )


def tick(key=None, selected=None, now=None):
    now = int(time.time()) if now is None else now
    with lock:
        with db() as c:
            w = (
                c.execute("select * from follows where id=?", (key,)).fetchone()
                if key is not None
                else c.execute(
                    "select * from follows where due<=? order by due,id limit 1", (now,)
                ).fetchone()
            )
        if not w:
            return
        delay = w["minutes"] * 60
        failures = 0
        try:
            note = check(w, now, selected)
        except Exception as exc:  # noqa: BLE001 - isolate adapter failures without logging response data
            failures = w["failures"] + 1
            if failures <= 3:
                delay = (60, 300, 900)[failures - 1]
            note = (
                exc.detail
                if isinstance(exc, HTTPException)
                else "Échec de lecture ou de validation"
            )
            logger.warning("Suivi %s : %s", w["id"], type(exc).__name__)
        with db() as c:
            c.execute(
                "update follows set due=?,note=?,failures=? where id=?",
                (now + delay, note, failures, w["id"]),
            )
            event(c, w["title"] + " · " + w["edition"], note)
        return True


@router.post("/check/{key}")
def manual(key: int, ref: str | None = None):
    if not tick(key, ref):
        raise HTTPException(404)
    return state()


def run(stop):
    while not stop.is_set():
        try:
            if not tick():
                stop.wait(5)
        except Exception:
            logger.exception("Planification suspendue")
            stop.wait(30)
