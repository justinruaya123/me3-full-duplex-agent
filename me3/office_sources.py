"""Read original paragraph text and raster figures from local Office packages."""

import io
import posixpath
from pathlib import PurePosixPath
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

SUFFIXES = {".docx", ".pptx"}
MAX_BYTES = 64 * 1024 * 1024
MAX_PARTS = 4096
MAX_XML_BYTES = 4 * 1024 * 1024


class CollectionLimit(ValueError):
    """An extracted collection exceeded its total Office part budget."""


class _DocumentTree(ET.TreeBuilder):
    def doctype(self, name, pubid, system):
        raise ValueError("Document XML declarations of entities are unsupported")


def _xml(book, part):
    if book.getinfo(part).file_size > MAX_XML_BYTES:
        raise ValueError("Office XML part exceeds 4 MiB")
    return ET.fromstring(book.read(part), parser=ET.XMLParser(target=_DocumentTree()))


def _rels(book, part):
    directory, name = posixpath.split(part)
    relpath = posixpath.join(directory, "_rels", name + ".rels")
    if relpath not in book.NameToInfo:
        return {}
    rels = {}
    for rel in _xml(book, relpath):
        if rel.get("TargetMode") == "External":
            continue
        target = unquote(rel.attrib["Target"])
        resolved = posixpath.normpath(posixpath.join(directory, target))
        rels[rel.attrib["Id"]] = resolved.lstrip("/")
    return rels


def _local(name):
    return name.rsplit("}", 1)[-1]


def _id(node, attr):
    return next(
        (v for k, v in node.attrib.items() if k.startswith("{") and _local(k) == attr),
        None,
    )


def _sections(book, suffix):
    if suffix == ".docx":
        return [("body", "word/document.xml")]
    part = "ppt/presentation.xml"
    rels = _rels(book, part)
    slide_list = _xml(book, part).find("{*}sldIdLst")
    if slide_list is None:
        raise ValueError("Presentation has no slide list")
    slides = [rels[_id(slide, "id")] for slide in slide_list]
    if len(slides) > MAX_PARTS or len(set(slides)) != len(slides):
        raise ValueError("Invalid or oversized presentation slide list")
    return [(f"slide-{number}", part) for number, part in enumerate(slides, 1)]


def extract(data, suffix, image_suffixes, charge):
    """Return named byte strings. Relationships are resolved only inside the ZIP."""
    results = {}
    labels = {}
    try:
        with ZipFile(io.BytesIO(data)) as book:
            infos = book.infolist()
            declared = sum(info.file_size for info in infos)
            charge(declared)
            if (
                len(infos) > MAX_PARTS
                or len(book.NameToInfo) != len(infos)
                or declared > MAX_BYTES
            ):
                raise ValueError("Office package exceeds limits or repeats a part")
            if any(
                info.flag_bits & 1
                or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
                for info in infos
            ):
                raise ValueError("Unsupported Office encryption or compression")
            seen_media = {}
            expanded = 0
            for location, part in _sections(book, suffix):
                tree = _xml(book, part)
                rels = _rels(book, part)
                paragraphs = list(tree.iterfind(".//{*}p"))
                lines = [
                    "".join(t.text or "" for t in p.iterfind(".//{*}t"))
                    for p in paragraphs
                ]
                body = "\n".join(line for line in lines if line.strip()).encode()
                if body:
                    results[f"{location}/text.txt"] = body
                    expanded += len(body)
                positions = {
                    node: index
                    for index, paragraph in enumerate(paragraphs)
                    for node in paragraph.iterfind(".//{*}blip")
                }
                alt = {}
                for drawing in tree.iter():
                    if _local(drawing.tag) in {"pic", "drawing"}:
                        descriptions = [
                            props.get("descr", "") or props.get("title", "")
                            for props in drawing.iter()
                            if _local(props.tag) in {"docPr", "cNvPr"}
                        ]
                        for node in drawing.iterfind(".//{*}blip"):
                            alt.setdefault(node, " ".join(filter(None, descriptions)))
                slide_hint = " ".join(lines)[:1200] if suffix == ".pptx" else ""
                figure = 0
                for node in tree.iterfind(".//{*}blip"):
                    target = rels.get(_id(node, "embed"))
                    if not target:
                        continue
                    ext = PurePosixPath(target).suffix.lower()
                    if ext not in image_suffixes:
                        continue
                    figure += 1
                    if target not in seen_media:
                        seen_media[target] = book.read(target)
                    image = seen_media[target]
                    expanded += len(image)
                    if expanded > MAX_BYTES or len(results) >= MAX_PARTS:
                        raise ValueError("Office figure expansion exceeds limits")
                    key = f"{location}/figure-{figure}{ext}"
                    results[key] = image
                    index = positions.get(node)
                    hint = slide_hint
                    if suffix == ".docx" and index is not None:
                        hint = " ".join(
                            line[:1200] for line in lines[max(0, index - 1) : index + 2]
                        )
                    labels[key] = (alt.get(node, "")[:1200] + " " + hint)[:1200].strip()
            # Retain other original media, including figures in notes and headers.
            prefix = "word/media/" if suffix == ".docx" else "ppt/media/"
            for item in infos:
                if item.filename.startswith(prefix) and item.filename not in seen_media:
                    tail = item.filename.removeprefix(prefix)
                    if tail and "/" not in tail and not tail.startswith("."):
                        results["media/" + tail] = (
                            book.read(item)
                            if PurePosixPath(tail).suffix.lower() in image_suffixes
                            else b""
                        )
                        expanded += len(results["media/" + tail])
            if len(results) > MAX_PARTS or expanded > MAX_BYTES:
                raise ValueError("Office contents exceed limits")
            if not results:
                raise ValueError("No supported document text or media")
    except (BadZipFile, ET.ParseError, KeyError, RecursionError) as exc:
        raise ValueError("Unreadable Office document structure") from exc
    return results, labels
