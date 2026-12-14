import os
import stat
import struct
import zlib
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile, ZipInfo

from PIL import Image

MEDIA_ERRORS = (
    OSError,
    ValueError,
    RuntimeError,
    SyntaxError,
    EOFError,
    BadZipFile,
    struct.error,
    zlib.error,
    Image.DecompressionBombError,
)

from db import library
from providers import natural, safe, source

PAGE = 32 * 1024**2
TOTAL = 512 * 1024**2
COUNT = 2000
FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
EXT = {".jpg", ".jpeg", ".png", ".webp"}


def require(ok):
    if not ok:
        raise ValueError("Format, chemin ou limite de sécurité invalide")


def validate(data):
    require(0 < len(data) <= PAGE)
    with Image.open(BytesIO(data), formats=list(FORMATS)) as im:
        require(
            im.width * im.height <= 20000000 and not getattr(im, "is_animated", False)
        )
        ext = FORMATS[im.format]
        im.verify()
    with Image.open(BytesIO(data), formats=list(FORMATS)) as im:
        im.load()
    return ext


def check_directory(path):
    # Standard single-disk ZIP only. Bound central directory before ZipFile allocates entries.
    size = path.stat().st_size
    require(22 <= size <= TOTAL + 2**20)
    with path.open("rb") as f:
        f.seek(-min(size, 65557), 2)
        tail = f.read()
        i = tail.rfind(b"PK\x05\x06")
        require(i >= 0)
        _, disk, start, n, count, length, offset, comment = struct.unpack_from(
            "<4s4H2LH", tail, i
        )
        require(
            disk == start == 0
            and n == count <= COUNT
            and length <= 2**20
            and offset + length + 22 + comment == size
        )
        require(tail[max(0, i - 20) : i - 16] != b"PK\x06\x07")


@contextmanager
def pages(path):
    require(path.is_relative_to(library))
    require(all(safe(p) for p in (path, *path.parents) if p.is_relative_to(library)))
    if path.is_dir():
        items = {}
        for p in path.iterdir():
            require(safe(p) and p.is_file())
            if p.suffix.lower() in EXT:
                items[p.name] = p
                require(len(items) <= COUNT)

        def read(name):
            with items[name].open("rb") as f:
                return f.read(PAGE + 1)

        yield sorted(items, key=natural), read
    else:
        require(path.is_file() and path.suffix.lower() == ".cbz")
        check_directory(path)
        with ZipFile(path) as z:
            names = set()
            images = []
            total = 0
            require(len(z.filelist) <= COUNT)
            for entry in z.infolist():
                name = entry.filename
                part = PurePosixPath(name)
                total += entry.file_size
                require(
                    name == entry.orig_filename
                    and not part.is_absolute()
                    and ".." not in part.parts
                    and ":" not in name
                    and "\\" not in name
                    and name.casefold() not in names
                )
                names.add(name.casefold())
                require(
                    not stat.S_ISLNK(entry.external_attr >> 16)
                    and not entry.flag_bits & 1
                    and entry.compress_type in (ZIP_STORED, ZIP_DEFLATED)
                )
                require(
                    total <= TOTAL
                    and entry.file_size <= PAGE
                    and entry.file_size <= 200 * max(1, entry.compress_size)
                )
                if not entry.is_dir() and part.suffix.lower() in EXT:
                    images.append(name)
            yield sorted(images, key=natural), z.read


def create(job, progress, publish):
    folder = library / "cbz"
    require(safe(folder))
    folder.mkdir(exist_ok=True)
    target = folder / (job["chapter"] + ".cbz")
    temp = None
    try:
        import json

        from books import comic

        paths = json.loads(job["members"]) if job["members"] else [job["path"]]
        with NamedTemporaryFile(dir=folder, delete=False, suffix=".part") as f:
            temp = Path(f.name)
            with ZipFile(f, "w") as out:
                total = 0
                i = 0
                for j, rel in enumerate(paths):
                    with pages(source.root / rel) as (names, read):
                        require(len(names) > 0 and i + len(names) < COUNT)
                        for n, name in enumerate(names):
                            i += 1
                            progress(int((j + n / len(names)) * 95 / len(paths)))
                            data = read(name)
                            total += len(data)
                            require(total <= TOTAL)
                            ext = validate(data)
                            out.writestr(ZipInfo(f"{i:04}.{ext}"), data)
                xml = comic(job, i)
                require(total + len(xml) <= TOTAL)
                out.writestr(ZipInfo("ComicInfo.xml"), xml)
            f.flush()
            os.fsync(f.fileno())
        progress(95)
        with ZipFile(temp) as z:
            require(z.testzip() is None)
        publish(temp, target)
    finally:
        if temp:
            temp.unlink(missing_ok=True)
