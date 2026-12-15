"""Convert only image-only EPUB spines. No HTML rendering, scripts or external fetches."""

import posixpath
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile, ZipInfo

from defusedxml.ElementTree import fromstring

from archive import COUNT, EXT, TOTAL, check_directory, inspect_zip, require, validate


class ImportProblem(ValueError):
    """Message suitable for display without paths or credentials."""


def xml(z, name):
    if name not in z.namelist() or z.getinfo(name).file_size > 2**20:
        raise ImportProblem("Document XML absent ou trop volumineux")
    return fromstring(z.read(name))


def resolve(parent, href):
    link = urlsplit(href)
    path = unquote(link.path)
    if (
        link.scheme
        or link.netloc
        or not path
        or path.startswith("/")
        or ":" in path
        or "\\" in path
    ):
        raise ImportProblem("Ressource externe interdite")
    path = posixpath.normpath(posixpath.join(posixpath.dirname(parent), path))
    require(".." not in PurePosixPath(path).parts)
    return path


def spine(z):
    if any(
        n.lower() in {"meta-inf/encryption.xml", "meta-inf/rights.xml"}
        for n in z.namelist()
    ):
        raise ImportProblem("Livre protégé ou chiffré, import refusé")
    if (
        "mimetype" not in z.namelist()
        or z.read("mimetype").strip() != b"application/epub+zip"
    ):
        raise ImportProblem("Cet ouvrage n’est pas un EPUB")
    root = xml(z, "META-INF/container.xml").find(".//{*}rootfile")
    require(root is not None)
    package = resolve("", root.attrib["full-path"])
    book = xml(z, package)
    manifest = {i.attrib["id"]: i for i in book.findall("./{*}manifest/{*}item")}
    order = []
    for ref in book.findall("./{*}spine/{*}itemref"):
        if ref.get("linear") == "no":
            continue
        item = manifest[ref.attrib["idref"]]
        name = resolve(package, item.attrib["href"])
        if item.get("media-type") in {"application/xhtml+xml", "image/svg+xml"}:
            doc = xml(z, name)
            body = doc.find(".//{*}body")
            if body is None:
                body = doc
            links = []
            for element in body.iter():
                tag = element.tag.split("}")[-1]
                if tag in {
                    "script",
                    "iframe",
                    "object",
                    "canvas",
                    "video",
                    "audio",
                    "foreignObject",
                }:
                    raise ImportProblem("Contenu interactif non pris en charge")
                if tag in {"img", "image"}:
                    links.append(
                        element.get("src")
                        or element.get("href")
                        or element.get("{http://www.w3.org/1999/xlink}href")
                    )
                if (
                    tag not in {"style", "title", "desc"}
                    and (element.text or "").strip()
                    or (element.tail or "").strip()
                ):
                    raise ImportProblem("EPUB avec texte séparé non pris en charge")
            if len(links) != 1 or not links[0]:
                raise ImportProblem("Une image par page est requise")
            name = resolve(name, links[0])
        require(PurePosixPath(name).suffix.lower() in EXT)
        order.append(name)
    return order


def verify(path, converted=None):
    check_directory(path)
    with ZipFile(path) as z:
        images = inspect_zip(z)
        if converted is not None:
            order = spine(z)
            if not order or len(order) >= COUNT:
                raise ImportProblem("Aucune page compatible ou trop de pages")
            with ZipFile(converted, "w") as out:
                total = 0
                for index, name in enumerate(order, 1):
                    total += z.getinfo(name).file_size
                    require(total <= TOTAL)
                    raw = z.read(name)
                    ext = validate(raw)
                    out.writestr(ZipInfo(f"{index:04}.{ext}"), raw)
            return len(order)
        if not images:
            raise ImportProblem("CBZ sans image JPEG, PNG ou WebP")
        for name in images:
            validate(z.read(name))
        return len(images)
