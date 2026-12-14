from io import BytesIO
from time import sleep
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import archive
import db
import providers
import worker
from main import app


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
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
