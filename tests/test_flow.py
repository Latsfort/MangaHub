import json
from io import BytesIO
from time import sleep
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import archive
import automation as auto
import books
import db
import imports
import providers
import worker
from main import app


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.delenv("IMPORT_ROOT", raising=False)
    monkeypatch.delenv("KOMGA_URL", raising=False)
    monkeypatch.delenv("EXPORT_READERS", raising=False)
    monkeypatch.setattr(db, "config", tmp_path / "cfg")
    for module in (db, providers, archive):
        monkeypatch.setattr(module, "library", tmp_path)
    monkeypatch.setattr(providers.source, "root", tmp_path / "inbox")
    db.migrate()
    path = tmp_path / "inbox" / "Atlas" / "FR - A"
    path.mkdir(parents=True)
    return path


def png(color):
    f = BytesIO()
    Image.new("RGB", (25, 25), color).save(f, "PNG")
    return f.getvalue()


def comic_zip(name="1.png", color="red"):
    f = BytesIO()
    with ZipFile(f, "w") as z:
        z.writestr(name, png(color))
    return f.getvalue()


def epub(extra=False, href="../images/2.png"):
    f = BytesIO()
    with ZipFile(f, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr(
            "META-INF/container.xml",
            '<container><rootfiles><rootfile full-path="Book/content.opf"/></rootfiles></container>',
        )
        z.writestr(
            "Book/content.opf",
            '<package xmlns="http://www.idpf.org/2007/opf"><manifest><item id="a" href="images/1.png" media-type="image/png"/><item id="b" href="pages/p.xhtml" media-type="application/xhtml+xml"/></manifest><spine><itemref idref="b"/><itemref idref="a"/></spine></package>',
        )
        z.writestr(
            "Book/pages/p.xhtml",
            f'<html xmlns="http://www.w3.org/1999/xhtml"><body><img src="{href}"/></body></html>',
        )
        z.writestr("Book/images/2.png", png("green"))
        z.writestr("Book/images/1.png", png("red"))
        if extra:
            z.writestr("META-INF/encryption.xml", "<encryption/>")
    return f.getvalue()


def upload(api, name, raw, **headers):
    return api.post(
        "/api/imports/upload",
        params={"title": "Atlas", "edition": "FR - A", "name": name},
        content=raw,
        headers={"content-type": "application/octet-stream", **headers},
    )


def test_upload_conflict(isolated):
    raw = comic_zip()
    with TestClient(app) as api:
        assert upload(api, "1.cbz", raw).is_success
        assert "Déjà présent" in upload(api, "1.cbz", raw).json()["message"]
        assert upload(api, "1.cbz", comic_zip(color="blue")).status_code == 422
        assert upload(api, "../1.cbz", raw).status_code == 422
        assert (
            upload(
                api, "cross.cbz", raw, **{"sec-fetch-site": "cross-site"}
            ).status_code
            == 403
        )
        assert (isolated / "1.cbz").read_bytes() == raw


def test_epub_spine(isolated):
    with TestClient(app) as api:
        assert upload(api, "Tome 1.epub", epub()).is_success
        assert upload(api, "Non.epub", epub(True)).status_code == 422
        assert (
            upload(
                api, "Non.epub", epub(href="https://invalid.example/a.png")
            ).status_code
            == 422
        )
        assert (
            upload(api, "Non.epub", epub(href="../../../../outside")).status_code == 422
        )
        assert not (isolated / "Non.cbz").exists()
        key = providers.catalog()["chapters"][0]["id"]
        assert books.read(key, 1).body == png("green")
        assert books.read(key, 2).body == png("red")


@pytest.mark.parametrize(
    "layout,sub", [("flat", ""), ("series", "Atlas"), ("sources", "Editeur/Atlas")]
)
def test_external_layout(isolated, layout, sub):
    directory = imports.prepare() / "Partage" / sub
    directory.mkdir(parents=True)
    orig = directory / "Chapitre 1 (abcdef).cbz"
    raw = comic_zip()
    orig.write_bytes(raw)
    (directory / "broken.cbz").write_bytes(b"bad")
    row = imports.add(
        imports.Folder(folder="Partage", title="Atlas", edition="FR - A", layout=layout)
    )["folders"][0]
    imports.scan(row)
    assert not providers.catalog()["chapters"]
    db.migrate()
    imports.scan(row)
    assert len(providers.catalog()["chapters"]) == 1
    assert providers.catalog()["chapters"][0]["edition"] == (
        "FR - A - Editeur" if layout == "sources" else "FR - A"
    )
    assert len(imports.overview()["folders"][0]["problems"]) == 1
    imports.manage(row["id"], "stop")
    assert orig.read_bytes() == raw
    assert len(providers.catalog()["chapters"]) == 1


def test_import_validation(isolated):
    with TestClient(app) as api:
        for raw in [comic_zip("../escape.png"), comic_zip("C:/escape.png"), b"invalid"]:
            assert upload(api, "unsafe.cbz", raw).status_code == 422
        assert not list(isolated.iterdir())
        assert (
            api.post(
                "/api/imports",
                json={"layout": "series", "folder": "..", "edition": "FR"},
            ).status_code
            == 422
        )
        assert api.get("/api/komga").status_code == 409


def test_flow(isolated):
    folder = isolated / "2"
    folder.mkdir()
    (folder / "10.png").write_bytes(png("blue"))
    (folder / "2.png").write_bytes(png("red"))
    with ZipFile(isolated / "10.cbz", "w") as z:
        z.writestr("a.png", png("green"))
    (isolated.parent / "EN - B" / "2").mkdir(parents=True)
    with TestClient(app) as api:
        assert api.get("/api/health").json() == {"status": "ok"}
        assert (
            api.post("/api/scan", json={"url": "http://localhost"}).status_code == 422
        )
        rows = api.post("/api/scan", json={}).json()["chapters"]
        assert len(api.get("/api/search?q=At").json()[0]["editions"]) == 2
        assert [r["name"] for r in rows[1:]] == ["2", "10.cbz"]
        ids = [c["id"] for c in rows[1:]]
        for _ in range(2):
            assert api.post("/api/jobs", json={"ids": ids}).is_success
        for _ in range(100):
            result = api.get("/api/catalog").json()["chapters"][1:]
            if all(j["status"] == "done" for j in result):
                break
            sleep(0.05)
        assert all(j["progress"] == 100 for j in result), result
        assert len(list((db.library / "cbz").glob("*.cbz"))) == 2
        with ZipFile(db.library / result[0]["output"]) as z:
            assert z.testzip() is None
            assert z.read("0001.png") == png("red")
        assert (folder / "10.png").exists() and (isolated / "10.cbz").exists()


@pytest.mark.parametrize(
    "name", ["../evil.png", "/absolute.png", "C:/evil.png", "a\\evil.png", "bad.png"]
)
def test_invalid(isolated, name):
    with ZipFile(isolated / "1.cbz", "w") as z:
        z.writestr("1.png", png("blue"))
        z.writestr(name, b"bad" if name == "bad.png" else png("red"))
    if "\\" in name:
        path = isolated / "1.cbz"
        path.write_bytes(path.read_bytes().replace(b"a/evil.png", name.encode()))
    providers.source.scan()
    worker.enqueue([providers.catalog()["chapters"][0]["id"]])
    worker.step()
    assert providers.catalog()["chapters"][0]["status"] == "failed"
    assert not list((db.library / "cbz").iterdir())


def test_resume(isolated):
    (isolated / "1").mkdir()
    (isolated / "1" / "1.png").write_bytes(png("red"))
    providers.source.scan()
    ids = [providers.catalog()["chapters"][0]["id"]]
    worker.enqueue(ids)
    worker.cancel(ids)
    assert not worker.step()
    worker.enqueue(ids)
    with db.db() as c:
        c.execute("update jobs set status='running'")
    worker.recover()
    assert worker.step()
    assert providers.catalog()["chapters"][0]["status"] == "done"


def test_domains(monkeypatch):
    monkeypatch.setenv("PROVIDER_DOMAINS", "example.org")
    with pytest.raises(ValueError):
        providers.allowed_domains()


def test_limit_and_collision(isolated, monkeypatch):
    folder = isolated / "1"
    folder.mkdir()
    (folder / "1.png").write_bytes(png("red"))
    providers.source.scan()
    key = providers.catalog()["chapters"][0]["id"]
    with monkeypatch.context() as m:
        m.setattr(archive, "PAGE", 10)
        worker.enqueue([key])
        worker.step()
        assert providers.catalog()["chapters"][0]["status"] == "failed"
    target = db.library / "cbz" / (key + ".cbz")
    target.write_bytes(b"original")
    worker.enqueue([key])
    worker.step()
    assert target.read_bytes() == b"original"
    assert providers.catalog()["chapters"][0]["status"] == "failed"


def test_cancel_before_publish(isolated, monkeypatch):
    folder = isolated / "1"
    folder.mkdir()
    (folder / "1.png").write_bytes(png("red"))
    providers.source.scan()
    key = providers.catalog()["chapters"][0]["id"]
    validate = archive.validate

    def interrupt(data):
        worker.cancel([key])
        return validate(data)

    monkeypatch.setattr(archive, "validate", interrupt)
    worker.enqueue([key])
    worker.step()
    assert providers.catalog()["chapters"][0]["status"] == "cancelled"
    assert not list((db.library / "cbz").iterdir())


def test_v1_migration(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "config", tmp_path)
    with db.db() as c:
        c.executescript("""
        CREATE TABLE chapters(id TEXT PRIMARY KEY,title TEXT,edition TEXT,name TEXT,path TEXT,available INTEGER);
        CREATE TABLE jobs(id INTEGER PRIMARY KEY,chapter TEXT UNIQUE,status TEXT,progress INTEGER,error TEXT,output TEXT);
        INSERT INTO chapters VALUES('old','Atlas','FR','1','Atlas/FR/1',1);
        INSERT INTO jobs VALUES(1,'old','done',100,NULL,'cbz/old.cbz');
        PRAGMA user_version=1;
        """)
    db.migrate()
    db.migrate()
    assert providers.catalog()["chapters"][0]["output"] == "cbz/old.cbz"


def test_volume_and_reader(isolated):
    from xml.etree import ElementTree as ET

    from books import Assignment, assign, bundle, read

    for n in (10, 2):
        folder = isolated / f"Tome 3 Ch {n}"
        folder.mkdir()
        (folder / "1.png").write_bytes(png("blue" if n == 10 else "red"))
    providers.source.scan()
    chapter = providers.catalog()["chapters"][0]
    assert chapter["volume"] == 3
    choice = Assignment(id=chapter["id"], volume=4)
    assign(choice)
    providers.source.scan()
    assert providers.catalog()["chapters"][0]["volume"] == 4
    choice.volume = 3
    assign(choice)
    bundle(choice)
    worker.step()
    tome = next(c for c in providers.catalog()["chapters"] if c["bundle"])
    assert read(tome["id"], 1).body == png("red")
    with ZipFile(db.library / tome["output"]) as z:
        xml = ET.fromstring(z.read("ComicInfo.xml"))
        assert xml.findtext("PageCount") == "2"
        assert xml.findtext("Volume") == "3"
        assert xml.findtext("LanguageISO") == "fr"
    with TestClient(app) as api:
        assert (
            api.post("/api/position", json={"id": tome["id"], "page": 3}).status_code
            == 422
        )
        assert api.post("/api/position", json={"id": tome["id"], "page": 2}).is_success
        assert api.get("/api/read/" + tome["id"] + "/2").content == png("blue")


def test_permissions_and_cache(monkeypatch):
    from fastapi import HTTPException

    import remote

    for url in [
        "https://localhost/",
        "http://kitsu.io/",
        "https://kitsu.io@127.0.0.1/",
    ]:
        with pytest.raises(HTTPException):
            remote.fetch(url)
    monkeypatch.setattr(
        remote.socket,
        "getaddrinfo",
        lambda *a, **kw: [(0, 0, 0, 0, ("127.0.0.1", 443))],
    )
    with pytest.raises(HTTPException):
        remote.fetch("https://kitsu.io/")
    calls = []

    def deny(url):
        calls.append(url)
        return b'{"isPublicDomain":false}'

    monkeypatch.setattr(remote, "fetch", deny)
    remote.lookup("test")
    remote.lookup("test")
    assert calls == ["test"]
    with pytest.raises(HTTPException) as exc:
        remote.collect(123)
    assert exc.value.status_code == 403
    assert len(calls) == 2


def watch(provider="local", enabled=True):
    return auto.follow(
        auto.Follow(
            title="Atlas",
            edition="FR - A",
            lang="fr",
            provider=provider,
            quality="original",
            auto=enabled,
            minutes=15,
        )
    )["follows"][0]["id"]


def test_watch_restart(isolated):
    key = watch()
    for folder in (isolated / "1", isolated.parent / "EN" / "2"):
        folder.mkdir(parents=True)
        (folder / "1.png").write_bytes(png("blue"))
    assert auto.tick(now=100)
    assert worker.step()
    assert not worker.step()
    db.migrate()
    worker.recover()
    (isolated / "3").mkdir()
    (isolated / "3" / "1.png").write_bytes(png("red"))
    assert not auto.tick(now=999)
    assert auto.tick(now=1000)
    assert len(auto.state()["releases"]) == 2
    assert worker.step() and not worker.step()
    auto.remove(key)
    assert not auto.tick(now=5000)
    assert any(h["detail"] == "done" for h in auto.state()["history"])


def test_feed_retry_calendar(isolated, monkeypatch):
    key = watch("feed", False)
    auto.tick(now=100)
    assert auto.state()["follows"][0]["due"] == 160
    item = {"title": "Atlas", "edition": "FR - A", "met": 57679}
    (db.config / "sorties.json").write_text(
        json.dumps(
            {
                "chapters": [
                    dict(**item, number=1),
                    dict(**item, number=2, day="2099-01-01"),
                ]
            }
        )
    )
    auto.tick(now=160)
    assert {r["state"] for r in auto.state()["releases"]} == {"Prévu", "Disponible"}
    calls = []

    def download(number, path, quality):
        calls.append(number)
        if len(calls) == 1:
            raise OSError
        with ZipFile(path, "w") as z:
            z.writestr("a.png", png("red"))

    monkeypatch.setattr(auto.remote, "import_object", download)
    auto.tick(key, "1", now=200)
    db.migrate()
    assert not auto.tick(now=259)
    assert auto.tick(now=260)
    assert worker.step()
    auto.tick(key, now=261)
    assert calls == [57679, 57679] and not worker.step()


def test_endpoint_safety(monkeypatch):
    from fastapi import HTTPException

    with pytest.raises(HTTPException):
        auto.change(auto.Endpoint(provider="feed", url="https://127.0.0.1/test"))
    monkeypatch.setenv("AUTHORIZED_FEEDS", "https://publisher.example/list.json")
    watch("feed")
    auto.change(
        auto.Endpoint(provider="feed", url="https://publisher.example/list.json")
    )
    assert not auto.state()["follows"][0]["auto"]
    for name in ("..", "A/B", "C:evil"):
        with pytest.raises(ValueError):
            auto.connectors.component(name)


def test_cc0_feed(isolated, monkeypatch):
    import hashlib

    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("1.png", png("blue"))
    raw = buf.getvalue()
    item = {
        "title": "Atlas",
        "edition": "FR - A",
        "number": 2,
        "file": "2.cbz",
        "license": "CC0-1.0",
        "sha256": "0" * 64,
    }
    url = "https://publisher.example/feed.json"
    monkeypatch.setenv("AUTHORIZED_FEEDS", url)
    auto.change(auto.Endpoint(provider="feed", url=url))
    monkeypatch.setattr(
        auto.remote,
        "fetch",
        lambda address, *args, **kwargs: (
            json.dumps({"chapters": [item]}).encode() if address == url else raw
        ),
    )
    key = watch("feed")
    auto.tick(key)
    assert not list(isolated.iterdir())
    item["sha256"] = hashlib.sha256(raw).hexdigest()
    auto.tick(key)
    assert worker.step()
    assert (isolated / "Chapitre 2.cbz").read_bytes() == raw


def test_v2_upgrade(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "config", tmp_path)
    with db.db() as c:
        c.executescript("""CREATE TABLE chapters(id TEXT,title TEXT,name TEXT,edition TEXT);
        CREATE TABLE jobs(status TEXT,error TEXT,chapter TEXT);
        CREATE TABLE reading(chapter TEXT,page INTEGER);
        INSERT INTO reading VALUES('existing',8);
        PRAGMA user_version=2;""")
    db.migrate()
    db.migrate()
    with db.db() as c:
        assert c.execute("select page from reading").fetchone()[0] == 8
        assert c.execute("pragma user_version").fetchone()[0] == 5


def test_retry_delayed(isolated, monkeypatch):
    import errno

    (isolated / "1").mkdir()
    (isolated / "1" / "1.png").write_bytes(png("blue"))
    watch()
    auto.tick()

    def fail(*args):
        raise OSError(errno.EBUSY, "busy")

    with monkeypatch.context() as m:
        m.setattr(worker, "create", fail)
        assert worker.step()
    worker.recover()
    assert not worker.step()
    with db.db() as c:
        assert c.execute("select attempts from jobs").fetchone()[0] == 1
        c.execute("update jobs set retry_at=0")
    assert worker.step()
    assert providers.catalog()["chapters"][0]["status"] == "done"


def test_met_selection(monkeypatch):
    connector = auto.connectors.Sketchbooks()
    title, edition = connector.series
    monkeypatch.setattr(auto.remote, "fetch", lambda url: b'{"objectIDs":[1,2,3,4]}')

    def lookup(url):
        i = int(url.rsplit("/", 1)[1])
        return {
            "objectID": i,
            "title": f"Hokusai Sketchbooks, volume {i}",
            "primaryImage": "cover",
            "artistDisplayName": "Katsushika Hokusai" if i != 2 else "Inconnu",
            "isPublicDomain": i != 3,
        }

    monkeypatch.setattr(auto.remote, "lookup", lookup)
    entries = connector.list({"title": title, "edition": edition})
    assert [r[0] for r in entries] == ["1", "4"]
    assert "04" in entries[1][1]


def test_edition_language_and_quality():
    from fastapi import HTTPException

    prefs = auto.Follow(
        title="Atlas",
        edition="FR - A",
        lang="en",
        provider="local",
        quality="original",
        auto=True,
        minutes=60,
    )
    with pytest.raises(HTTPException):
        auto.follow(prefs)
    prefs.lang = "fr"
    prefs.quality = "compact"
    with pytest.raises(HTTPException):
        auto.follow(prefs)


def test_endpoint_change_invalidates_pending():
    key = watch("feed")
    with db.db() as c:
        c.execute("insert into pending values(?,?)", (key, "1"))
    auto.change(auto.Endpoint(provider="feed", url="local"))
    with db.db() as c:
        assert c.execute("select count(*) from pending").fetchone()[0] == 0


def test_explicit_download_license():
    with pytest.raises(ValueError):
        auto.connectors.Issue(
            title="Atlas",
            edition="FR",
            number=1,
            file="1.cbz",
            sha256="0" * 64,
            license="All rights reserved",
        )
