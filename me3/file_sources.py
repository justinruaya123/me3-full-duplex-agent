"""Bounded UTF-8 source reads for a locally selected file, tree or ZIP."""

import hashlib
import os
import stat
from contextlib import ExitStack, contextmanager
from pathlib import Path, PureWindowsPath
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from me3 import office_sources
from me3.file_visual import IMAGE_SUFFIXES, VISUAL_SUFFIXES

SUFFIXES = (
    VISUAL_SUFFIXES
    | office_sources.SUFFIXES
    | {
        ".org",
        ".adoc",
        ".text",
        ".log",
        ".json",
        ".jsonl",
        ".yaml",
        ".yml",
        ".html",
        ".htm",
        ".xml",
        ".toml",
        ".ipynb",
        ".tex",
        ".md",
        ".markdown",
        ".txt",
        ".rst",
        ".csv",
        ".tsv",
    }
)
FILE_BYTES = 4 * 1024 * 1024
TOTAL_BYTES = 64 * 1024 * 1024
MAX_ENTRIES = 4096
if os.name == "nt":
    from me3.windows_sources import regular_stream, source_handle
else:
    DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def file_limit(name):
    return (
        TOTAL_BYTES
        if Path(name).suffix.lower() in {".pdf", ".pptx", ".docx"}
        else FILE_BYTES
    )


def selected_path(path):
    path = Path(path).expanduser().absolute()
    if path.is_symlink() or (os.name == "nt" and path.is_junction()):
        raise ValueError("Select a regular file or directory, rather than a link")
    return path.resolve(strict=True)


def name_issue(name):
    parts = name.split("/")
    if (
        not name.isprintable()
        or "\\" in name
        or PureWindowsPath(name).drive
        or (os.name == "nt" and any(os.path.isreserved(part) for part in parts))
        or any(not part or part.startswith(".") for part in parts)
    ):
        return "hidden or unsafe path"
    if Path(name).suffix.lower() not in SUFFIXES and Path(name).name.upper() not in {
        "README",
        "LICENSE",
        "NOTES",
        "CHANGELOG",
        "AUTHORS",
    }:
        return "unsupported format"
    return ""


@contextmanager
def regular_file(name, *, directory=None):
    if os.name == "nt":
        opened = regular_stream(directory / name if directory is not None else name)
    else:
        flags = os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW
        opened = os.fdopen(os.open(name, flags, dir_fd=directory), "rb")
    with opened as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("Source must be a regular file with one hard link")
        yield stream, info


class Source:
    def __init__(self, path, stack):
        self.path = path
        self.directory = None
        self.archive = None
        self.office_key = None
        self.office_parts = {}
        self.office_labels = {}
        self.office_byte_count = 0
        self.indexing = False
        self.office_digest = None
        self.input_bytes = 0
        if path.is_dir():
            if os.name == "nt":
                stack.enter_context(source_handle(path, directory=True))
                self.directory = path
            else:
                self.directory = os.open(path, DIR_FLAGS)
                stack.callback(os.close, self.directory)
        elif path.suffix.lower() == ".zip":
            stream, info = stack.enter_context(regular_file(path))
            if info.st_size > TOTAL_BYTES:
                raise ValueError("ZIP exceeds the 64 MiB archive limit")
            self.archive = stack.enter_context(ZipFile(stream))
            if len(self.archive.infolist()) > MAX_ENTRIES:
                raise ValueError("ZIP exceeds the entry limit")

    def _open_office(self, name, ordinal):
        key = (name, ordinal)
        if self.office_key != key:
            data = self._read_file(name, ordinal)
            self.office_parts, self.office_labels = office_sources.extract(
                data, Path(name).suffix.lower(), IMAGE_SUFFIXES, self._charge_office
            )
            self.office_digest = hashlib.sha256(data).hexdigest()
            self.office_key = key

    def _charge_office(self, size):
        if self.indexing:
            self.office_byte_count += size
            if self.office_byte_count > TOTAL_BYTES:
                raise office_sources.CollectionLimit(
                    "Office expansion exceeds the collection limit"
                )

    def figure_hint(self, name):
        container, sep, part = name.partition("!/")
        if sep and self.office_key and self.office_key[0] == container:
            return self.office_labels.get(part, "")
        return ""

    def entries(self):
        self.indexing = True
        try:
            yield from self._index_entries()
        finally:
            self.indexing = False

    def _index_entries(self):
        count = 0
        for name, ordinal, issue in self._entries():
            if self.input_bytes > TOTAL_BYTES:
                raise ValueError("Collection exceeds the 64 MiB decoded-input limit")
            if "!/" in name:
                yield name, ordinal, "reserved document path"
                continue
            if not issue and Path(name).suffix.lower() in office_sources.SUFFIXES:
                try:
                    self._open_office(name, ordinal)
                except office_sources.CollectionLimit:
                    raise
                except (OSError, ValueError) as exc:
                    yield name, ordinal, str(exc)
                    continue
                if self.input_bytes > TOTAL_BYTES:
                    raise ValueError(
                        "Collection exceeds the 64 MiB decoded-input limit"
                    )
                for part, part_data in self.office_parts.items():
                    count += 1
                    if count > MAX_ENTRIES:
                        raise ValueError("Collection exceeds the entry limit")
                    issue = name_issue(part)
                    if len(part_data) > file_limit(part):
                        issue = "Office part exceeds the file size limit"
                    yield f"{name}!/{part}", ordinal, issue
            else:
                count += 1
                if count > MAX_ENTRIES:
                    raise ValueError("Collection exceeds the entry limit")
                yield name, ordinal, issue

        if self.input_bytes > TOTAL_BYTES:
            raise ValueError("Collection exceeds the 64 MiB decoded-input limit")

    def _entries(self):
        if self.archive is not None:
            for ordinal, info in enumerate(self.archive.infolist()):
                if info.is_dir():
                    continue
                issue = name_issue(info.filename)
                kind = stat.S_IFMT(info.external_attr >> 16)
                if kind not in (0, stat.S_IFREG):
                    issue = "link or special file"
                elif info.flag_bits & 1:
                    issue = "encrypted"
                elif info.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
                    issue = "unsupported compression"
                elif info.file_size > file_limit(info.filename):
                    issue = f"member exceeds {file_limit(info.filename) >> 20} MiB"
                yield info.filename, ordinal, issue
        elif self.directory is not None:
            yield from self._walk()
        else:
            yield self.path.name, -1, name_issue(self.path.name)

    @contextmanager
    def _directory(self, parts):
        if os.name == "nt":
            with ExitStack() as stack:
                path = self.directory
                for part in parts:
                    path = path / part
                    stack.enter_context(source_handle(path, directory=True))
                yield path
            return
        fd = os.dup(self.directory)
        try:
            for part in parts:
                child = os.open(part, DIR_FLAGS, dir_fd=fd)
                os.close(fd)
                fd = child
            yield fd
        finally:
            os.close(fd)

    def _walk(self):
        pending = [()]
        count = 0
        while pending:
            parts = pending.pop()
            with self._directory(parts) as fd, os.scandir(fd) as entries:
                for entry in entries:
                    count += 1
                    if count > MAX_ENTRIES:
                        raise ValueError("Directory tree exceeds the entry limit")
                    path = (*parts, entry.name)
                    name = "/".join(path)
                    if entry.name.startswith("."):
                        yield name, -1, "hidden"
                    elif os.name == "nt" and entry.stat(follow_symlinks=False).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                        yield name, -1, "link or special file"
                    elif entry.is_dir(follow_symlinks=False):
                        pending.append(path)
                    elif entry.is_file(follow_symlinks=False):
                        yield name, -1, name_issue(name)
                    else:
                        yield name, -1, "link or special file"

    def read_with_digest(self, name, ordinal):
        if "!/" in name:
            container, part = name.split("!/", 1)
            if Path(
                container
            ).suffix.lower() not in office_sources.SUFFIXES or name_issue(part):
                raise ValueError("Unsupported document part")
            self._open_office(container, ordinal)
            if part not in self.office_parts:
                raise ValueError("Document changed; rebuild the index")
            return self.office_parts[part], self.office_digest
        data = self._read_file(name, ordinal)
        return data, hashlib.sha256(data).hexdigest()

    def read(self, name, ordinal):
        return self.read_with_digest(name, ordinal)[0]

    def _read_file(self, name, ordinal):
        if name_issue(name):
            raise ValueError("Unsupported source name")
        if self.archive is not None:
            members = self.archive.infolist()
            if not 0 <= ordinal < len(members) or members[ordinal].filename != name:
                raise ValueError("Archive member changed; rebuild the index")
            with self.archive.open(members[ordinal]) as stream:
                data = stream.read(file_limit(name) + 1)
        else:
            with ExitStack() as stack:
                parent = self.directory
                if parent is None:
                    if self.path.name != name:
                        raise ValueError("File changed; rebuild the index")
                    filename = self.path
                else:
                    *parents, filename = name.split("/")
                    parent = stack.enter_context(self._directory(parents))
                stream, info = stack.enter_context(
                    regular_file(filename, directory=parent)
                )
                if info.st_size > file_limit(name):
                    raise ValueError(f"member exceeds {file_limit(name) >> 20} MiB")
                data = stream.read(file_limit(name) + 1)
        self.input_bytes += len(data)
        if len(data) > file_limit(name):
            raise ValueError(f"member exceeds {file_limit(name) >> 20} MiB")
        return data
