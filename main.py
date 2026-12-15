from contextlib import asynccontextmanager
from threading import Event, Thread

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

import automation
import books
import exports
import imports
import komga
import remote
import worker
from db import db, migrate
from providers import allowed_domains, catalog, source


@asynccontextmanager
async def lifespan(app):
    migrate()
    allowed_domains()
    if not source.root.exists():
        source.root.mkdir()
    worker.recover()
    exports.refresh()
    stop = Event()
    thread = Thread(target=worker.run, args=(stop,), daemon=True)
    thread.start()
    scheduler = Thread(target=automation.run, args=(stop,), daemon=True)
    scheduler.start()
    watcher = Thread(target=imports.run, args=(stop,), daemon=True)
    watcher.start()
    try:
        yield
    finally:
        stop.set()
        watcher.join(timeout=15)
        scheduler.join(timeout=15)
        thread.join()


app = FastAPI(lifespan=lifespan)
app.include_router(remote.router)
app.include_router(books.router)
app.include_router(automation.router)
app.include_router(imports.router)
app.include_router(komga.router)


@app.get("/api/health")
def health():
    with db() as c:
        c.execute("select 1 from chapters")
    return {"status": "ok"}


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


@app.middleware("http")
async def local_only(request: Request, call_next):
    from starlette.responses import Response

    if request.url.hostname not in ("localhost", "127.0.0.1", "testserver") or (
        request.method == "POST"
        and (
            request.headers.get("content-type")
            != (
                "application/octet-stream"
                if request.url.path == "/api/imports/upload"
                else "application/json"
            )
            or request.headers.get("sec-fetch-site", "same-origin") != "same-origin"
        )
    ):
        return Response(status_code=403)
    if (
        request.url.path.startswith("/api/")
        and request.headers.get("sec-fetch-site") == "cross-site"
    ):
        return Response(status_code=403)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.get("/api/catalog")
def index():
    return catalog()


@app.get("/api/search")
def search(q: str = ""):
    return [source.get_series(t) for t in source.search(q)]


@app.post("/api/scan")
def scan(body: Empty):
    try:
        source.scan()
    except (OSError, ValueError) as e:
        raise HTTPException(
            400, "Import impossible, vérifiez les chemins et permissions."
        ) from e
    return catalog()


class Selection(Empty):
    ids: list[str] = Field(min_length=1, max_length=20000)


@app.post("/api/jobs")
def jobs(body: Selection):
    try:
        worker.enqueue(body.ids)
    except ValueError:
        raise HTTPException(404, "Chapitre indisponible")
    return catalog()


@app.post("/api/cancel")
def cancel(body: Selection):
    worker.cancel(body.ids)
    return catalog()


app.mount("/", StaticFiles(directory="dist", html=True, check_dir=False))
