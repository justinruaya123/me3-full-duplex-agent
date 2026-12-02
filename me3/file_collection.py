"""Local passage index with collection-generation and source-version citations."""

import hashlib
import os
import posixpath
import re
import shutil
import sqlite3
import tempfile
import uuid
from contextlib import ExitStack, closing, contextmanager
from itertools import zip_longest
from pathlib import Path
from urllib.parse import unquote
from zipfile import BadZipFile

from me3 import file_chunks, file_visual
from me3.rag_control import checkpoint, register_sqlite
from me3.file_lock import lock_exclusive
from me3.file_sources import TOTAL_BYTES, Source, selected_path

PASSAGE_CHARS = 1000
MAX_HITS = 4
MAX_PAGES = 10
STOP = {
    "a",
    "an",
    "the",
    "of",
    "for",
    "to",
    "or",
    "and",
    "if",
    "in",
    "at",
    "on",
    "by",
    "as",
    "is",
    "are",
    "was",
    "were",
    "which",
    "what",
    "where",
    "who",
    "how",
    "why",
    "does",
    "do",
    "did",
    "can",
    "could",
    "would",
    "should",
    "i",
    "we",
    "my",
    "me",
    "you",
    "your",
    "it",
    "its",
    "that",
    "this",
    "those",
    "these",
    "be",
    "been",
    "with",
    "from",
    "about",
    "please",
    "tell",
}


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _decode(data):
    if b"\0" in data:
        raise ValueError("binary content")
    return data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def passages(text):
    """Adjacent character spans; line numbers refer to the decoded original."""
    offset = 0
    first = 1
    while offset < len(text):
        end = min(len(text), offset + PASSAGE_CHARS)
        if end < len(text):
            lower = offset + PASSAGE_CHARS // 3
            for delimiter in ("\n\n", "\n", " "):
                boundary = text.rfind(delimiter, lower, end)
                if boundary >= 0:
                    end = boundary + len(delimiter)
                    break
        body = text[offset:end]
        breaks = body.count("\n")
        if body.strip():
            yield (offset, end, first, first + breaks - int(body.endswith("\n")), body)
        first += breaks
        offset = end


def _index_path(source, cache):
    return Path(cache).expanduser().absolute() / (
        _digest(os.fsencode(source)) + ".sqlite3"
    )


def _status(db):
    ready, total = db.execute(
        "SELECT count(CASE WHEN issue='' THEN 1 END), count(*) FROM members"
    ).fetchone()
    generation = db.execute("SELECT * FROM generation").fetchone()
    model = None
    if db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='retrieval_model'"
    ).fetchone():
        model = db.execute("SELECT model FROM retrieval_model").fetchone()[0]
    return {
        "generation": generation[0],
        "embedding_model": model,
        "ocr_pages": generation[1] if len(generation) > 1 else 0,
        "ready": ready,
        "skipped": total - ready,
        "passages": db.execute("SELECT count(*) FROM passages").fetchone()[0],
        "skip_reasons": dict(
            db.execute(
                "SELECT issue, count(*) FROM members WHERE issue!='' GROUP BY issue"
            )
        ),
        "skipped_examples": [
            {"path": name, "member": ordinal, "reason": issue}
            for name, ordinal, issue in db.execute(
                "SELECT path,ordinal,issue FROM members "
                "WHERE issue!='' ORDER BY id LIMIT 20"
            )
        ],
    }


def _ocr_signature():
    binary = shutil.which("tesseract")
    if binary:
        info = os.stat(binary)
        return f"en-sparse-v1/{file_visual.EDGE}/{binary}/{info.st_size}/{info.st_mtime_ns}"
    return "missing-engine"


def _page_ocr(name, data, digest, sections, previous, signature, saved_ocr, enabled, workers):
    if Path(name).suffix.lower() not in file_visual.VISUAL_SUFFIXES:
        return {}
    saved_pages = saved_ocr.get(digest, ()) if saved_ocr else ()
    cached = dict(previous.execute(
        "SELECT page,terms FROM ocr_terms WHERE file=? AND digest=? AND signature=?",
        (name, digest, signature),
    )) if enabled and previous is not None else {}
    resolved = {}
    missing = []
    for page, text in sections:
        saved = saved_pages[page - 1] if page and page <= len(saved_pages) else None
        if saved is not None:
            resolved[page] = ((name, digest, page, "public-lecture-ocr-v1"), saved, True)
        elif enabled and page in cached:
            resolved[page] = ((name, digest, page, signature), cached[page], True)
        elif enabled:
            missing.append((page, text))
    for page, terms in file_visual.recognize_pages(name, data, missing, workers).items():
        resolved[page] = ((name, digest, page, signature), terms, False)
    return resolved


def build(source, cache, *, ocr=True, hybrid=False, saved_ocr=None, embedder=None,
          fingerprint=None, unchanged=None, ocr_workers=1, collection_bytes=None):
    if type(ocr_workers) is not int or not 1 <= ocr_workers <= 4:
        raise ValueError("OCR worker count must be between 1 and 4")
    if collection_bytes is None:
        collection_bytes = TOTAL_BYTES
    source = selected_path(source)
    target = _index_path(source, cache)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "nt":
        from me3.windows_sources import private_directory
        private = not target.parent.is_junction() and private_directory(target.parent)
    else:
        private = not target.parent.stat().st_mode & 0o077
    if target.parent.is_symlink() or not private:
        raise ValueError("Choose a private index directory (mode 0700)")
    with (target.with_suffix(".lock")).open("a") as lock, ExitStack() as stack:
        lock_exclusive(lock, wait=True)
        # Every collection has its own lock and staging namespace. A killed
        # builder may leave its SQLite journal and temporary database behind.
        prefix = target.name + ".build-"
        orphan = re.compile(re.escape(prefix) + r"[a-z0-9_]{8}(?:-journal|-wal|-shm)?$")
        for path in target.parent.glob(prefix + "*"):
            if orphan.fullmatch(path.name) and not path.is_dir():
                path.unlink()
        fd, scratch = tempfile.mkstemp(dir=target.parent, prefix=prefix)
        os.close(fd)
        stack.callback(Path(scratch).unlink, missing_ok=True)
        src = Source(source, stack, collection_bytes=collection_bytes)
        with closing(sqlite3.connect(scratch)) as db:
            register_sqlite(db)
            db.execute("PRAGMA journal_mode=DELETE")
            db.executescript("""
                CREATE TABLE generation(id TEXT NOT NULL, ocr_pages INTEGER NOT NULL);
                CREATE TABLE locations(passage INTEGER PRIMARY KEY, member INTEGER, page INTEGER);
                CREATE TABLE span_origins(passage INTEGER PRIMARY KEY,
                    provenance TEXT NOT NULL, canonical_sha256 TEXT NOT NULL);
                CREATE INDEX page_location ON locations(member,page);
                CREATE TABLE members(id INTEGER PRIMARY KEY, path, ordinal, digest, issue);
                CREATE VIRTUAL TABLE passages USING fts5(
                    body, path, member UNINDEXED, start UNINDEXED, end UNINDEXED,
                    first UNINDEXED, last UNINDEXED, ocr, tokenize='porter unicode61');
            """)
            db.execute(
                "CREATE TABLE ocr_terms (file, digest, page, signature, terms, "
                "PRIMARY KEY(file, digest, page, signature))"
            )
            previous = None
            prior = None
            signature = _ocr_signature() if ocr else ""
            if (ocr or embedder is not None) and target.is_file():
                prior = stack.enter_context(
                    closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True))
                )
                if prior.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='ocr_terms'"
                ).fetchone():
                    previous = prior
            reused = 0
            captions = {}
            byte_count = 0
            extracted_bytes = 0
            ocr_pages = 0
            for name, ordinal, issue in src.entries():
                checkpoint()
                digest, sections = "", []
                if not issue:
                    try:
                        data, digest = src.read_with_digest(name, ordinal)
                        hint = src.figure_hint(name)
                        if hint:
                            captions.setdefault(name, []).append(hint)
                        byte_count += len(data)
                        if Path(name).suffix.lower() in file_visual.VISUAL_SUFFIXES:
                            sections = list(file_visual.pages(name, data))
                        else:
                            sections = [(None, _decode(data))]
                        if Path(name).suffix.lower() in {".md", ".markdown"}:
                            for label, dest in re.findall(
                                r"!\[([^\]\n]{1,240})\]\(<?([^\s)>]+)>?\)",
                                sections[0][1],
                            ):
                                dest = posixpath.normpath(
                                    posixpath.join(
                                        posixpath.dirname(name), unquote(dest)
                                    )
                                )
                                # Only link exact local index members; never follow URLs.
                                captions.setdefault(dest, []).append(label)
                        if not any(text.strip() for _, text in sections):
                            issue = "empty text"
                    except UnicodeDecodeError:
                        issue = "invalid UTF-8"
                    except (ValueError, BadZipFile, OSError) as exc:
                        issue = (
                            str(exc)
                            if isinstance(exc, ValueError)
                            else type(exc).__name__
                        )
                extracted_bytes += sum(len(text.encode()) for _, text in sections)
                if max(byte_count, extracted_bytes) > collection_bytes:
                    raise ValueError("Collection exceeds the decoded-input limit")
                row = db.execute(
                    "INSERT INTO members(path,ordinal,digest,issue) VALUES(?,?,?,?)",
                    (name, ordinal, digest, issue),
                )
                if not issue:
                    terms = _page_ocr(
                        name, data, digest, sections, previous, signature, saved_ocr, ocr, ocr_workers,
                    )
                    for page, text in sections:
                        checkpoint()
                        extra = ""
                        if page in terms:
                            key, extra, reused_page = terms[page]
                            reused += reused_page
                            db.execute(
                                "INSERT OR IGNORE INTO ocr_terms VALUES (?,?,?,?,?)",
                                (*key, extra),
                            )
                            ocr_pages += 1
                            extracted_bytes += len(extra.encode())
                            if extracted_bytes > collection_bytes:
                                raise ValueError("Collection exceeds the decoded-input limit")
                        token_aware = hasattr(embedder, "token_offsets")
                        sources = [("native", text)]
                        if token_aware and extra.strip():
                            sources.append(("ocr", extra))
                        for provenance, canonical in sources:
                            parts = passages(canonical)
                            if token_aware:
                                parts = file_chunks.windows(
                                    canonical, parts, name, embedder
                                )
                            canonical_hash = _digest(canonical.encode())
                            for start, end, first, last, body in parts:
                                passage = db.execute(
                                    "INSERT INTO passages VALUES(?,?,?,?,?,?,?,?)",
                                    (body, name, row.lastrowid, start, end, first,
                                     last, "" if token_aware else extra),
                                )
                                extra = ""
                                db.execute("INSERT INTO span_origins VALUES (?,?,?)",
                                           (passage.lastrowid, provenance, canonical_hash))
                                if page is not None:
                                    db.execute(
                                        "INSERT INTO locations VALUES(?,?,?)",
                                        (passage.lastrowid, row.lastrowid, page),
                                    )
            for image, labels in captions.items():
                if Path(image).suffix.lower() in file_visual.IMAGE_SUFFIXES:
                    db.execute(
                        "UPDATE passages SET ocr=ocr || ' ' || ? WHERE path=?",
                        (" ".join(labels)[: file_visual.MAX_TEXT], image),
                    )
            db.execute(
                "INSERT INTO generation VALUES (?,?)", (uuid.uuid4().hex, ocr_pages)
            )
            if hybrid or embedder is not None:
                from me3.file_parents import index_children

                if embedder is None:
                    index_children(db)
                else:
                    index_children(db, embedder=embedder, prior=prior)
            if fingerprint is not None:
                db.execute("CREATE TABLE intake_snapshot (fingerprint TEXT NOT NULL)")
                db.execute("INSERT INTO intake_snapshot VALUES (?)", (fingerprint,))
            db.commit()
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("New SQLite generation failed its integrity check")
            report = _status(db)
            report["ocr_reused"] = reused
        if prior is not None:
            prior.close()
        if unchanged is not None and not unchanged():
            raise ValueError("Project files changed during indexing")
        checkpoint()
        if target.exists():
            with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as published:
                journal = published.execute("PRAGMA journal_mode").fetchone()[0]
            if journal != "delete" or any(
                Path(str(target) + suffix).exists() for suffix in ("-journal", "-wal", "-shm")
            ):
                raise ValueError("Published collection has an unexpected journal or writer")
        os.replace(scratch, target)
        return report


# Only add alternate spellings for runs of spoken letters; keep the literal
# query untouched and let the index decide whether the acronym exists.
def _spoken_letters(query):
    letters = dict(
        zip(
            [
                "ay",
                "bee",
                "see",
                "dee",
                "ee",
                "ef",
                "gee",
                "aitch",
                "eye",
                "jay",
                "kay",
                "el",
                "em",
                "en",
                "oh",
                "pee",
                "cue",
                "are",
                "ess",
                "tee",
                "you",
                "vee",
                "doubleyou",
                "ex",
                "why",
                "zee",
            ],
            "abcdefghijklmnopqrstuvwxyz",
        )
    )
    letter = "(?:" + "|".join(letters) + ")"
    pattern = rf"\b{letter}(?:[ -]+{letter}){{1,7}}\b"

    def spell(match):
        return "".join(
            letters[word]
            for word in match.group().strip(" -").replace("-", " ").split()
        )

    return re.sub(pattern, spell, query.lower())


def _terms(query):
    words = [w for w in re.findall(r"\w+", query.lower()) if w not in STOP]
    return list(dict.fromkeys(words))


def query_branches(question, literal=False):
    if not question.strip() or len(question.encode()) > 1024:
        raise ValueError("Use a question of 1 to 1024 UTF-8 bytes")
    # Give independent parts of a question a chance to contribute evidence.
    parts = re.split(r"\s+and\s+|[?;]\s*", question, flags=re.IGNORECASE)
    parts = [part for part in parts if len(_terms(part)) >= 2]
    return parts if 1 < len(parts) <= MAX_HITS and not literal else [question]


class Collection:
    def __init__(self, db, source, target):
        self.db, self.source, self.target = db, source, target
        self.page_index = bool(
            db.execute("SELECT 1 FROM sqlite_master WHERE name='locations'").fetchone()
        )
        self.has_ocr = any(row[1] == "ocr" for row in db.execute("PRAGMA table_info(passages)"))
        self.has_origins = bool(db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='span_origins'"
        ).fetchone())
        self.generation = db.execute("SELECT id FROM generation").fetchone()[0]

    def status(self):
        return _status(self.db)

    def current(self):
        with closing(
            sqlite3.connect(self.target.as_uri() + "?mode=ro", uri=True)
        ) as latest:
            if (
                latest.execute("SELECT id FROM generation").fetchone()[0]
                != self.generation
            ):
                raise ValueError("Collection generation changed; repeat the request")

    def _ref(self, rowid):
        return f"{self.generation}.{rowid}"

    def candidates(self, question, *, filename=None, literal=False):
        ranked = self.child_ranks(question, filename=filename, literal=literal)
        ids = dict.fromkeys(
            branch[i] for i in range(MAX_HITS) for branch in ranked if i < len(branch)
        )
        return [self._ref(i) for i in list(ids)[:MAX_HITS]]

    def child_ranks(self, question, *, filename=None, literal=False, limit=MAX_HITS, directory=None):
        return [
            [row[0] for row in self._ranked_rows(part, question, filename, literal, limit, directory=directory)]
            for part in query_branches(question, literal)
        ]

    def _ranked_rows(self, part, question, filename, literal, limit=None, *, pages=False, directory=None):
        words = (re.findall(r"\w+", part) if literal else
                 list(dict.fromkeys(_terms(_spoken_letters(part)) + _terms(part))))
        if not words:
            return ()
        columns = "p.rowid"
        tables = "passages p"
        if pages:
            columns += ", p.member"
            if self.page_index:
                tables += " LEFT JOIN locations l ON l.passage=p.rowid"
                columns += ", l.page"
        sql = f"SELECT {columns} FROM {tables} WHERE passages MATCH ?"
        args = [" OR ".join(f'"{word}"' for word in words)]
        if filename is not None:
            sql += " AND p.path=?"
            args.append(filename)
        if directory is not None:
            prefix = directory + "/"
            sql += " AND substr(p.path, 1, ?) = ?"
            args.extend((len(prefix), prefix))
        if literal:
            sql += " AND instr(p.body, ?)>0"
            args.append(question)
        sql += " ORDER BY rank, p.rowid"
        if limit is not None:
            sql += " LIMIT ?"
            args.append(limit)
        return self.db.execute(sql, args)

    def search_pages(self, question, *, limit=MAX_PAGES, filename=None, literal=False, directory=None):
        """Read the highest-ranked passage on each distinct matching source page."""
        if type(limit) is not int or not 1 <= limit <= MAX_PAGES:
            raise ValueError(f"Page limit must be between 1 and {MAX_PAGES}")
        branches = query_branches(question, literal)
        pages = {}
        with ExitStack() as stack:
            cursors = []
            for part in branches:
                rows = self._ranked_rows(part, question, filename, literal, pages=True, directory=directory)
                if isinstance(rows, sqlite3.Cursor):
                    stack.callback(rows.close)
                cursors.append(rows)
            for group in zip_longest(*cursors):
                for row in group:
                    if row is not None:
                        pages.setdefault(tuple(row[1:]), self._ref(row[0]))
                    if len(pages) == limit:
                        break
                if len(pages) == limit:
                    break
        return self._read_refs(pages.values())

    def parent_hits(self, question, *, filename=None, lexical_only=False, embedder=None, directory=None):
        from me3.file_parents import DENSE_CACHE, parents

        options = {"embedder": embedder} if embedder is not None else {}
        refs = parents(self, question, filename=filename, lexical_only=lexical_only,
                       directory=directory, vector_cache=DENSE_CACHE, **options)
        return self.read_many([ref.replace(".", ".p", 1) for ref in refs])

    def passage_count(self, filename=None):
        if filename is None:
            return self.db.execute("SELECT count(*) FROM passages").fetchone()[0]
        return self.db.execute(
            "SELECT count(*) FROM passages WHERE path=?", (filename,)
        ).fetchone()[0]

    def sample(self, filename=None):
        where = " WHERE path=?" if filename is not None else ""
        args = (filename,) if filename is not None else ()
        n = self.passage_count(filename)
        count = min(MAX_HITS, n)
        offsets = [i * (n - 1) // max(1, count - 1) for i in range(count)]
        ids = [
            self.db.execute(
                "SELECT rowid FROM passages"
                + where
                + " ORDER BY rowid LIMIT 1 OFFSET ?",
                (*args, offset),
            ).fetchone()[0]
            for offset in offsets
        ]
        return [self._ref(i) for i in ids], n

    def page_refs(self, filename, page):
        if not self.page_index or type(page) is not int or page < 1:
            raise ValueError("Page unavailable; rebuild the index or check the page")
        rows = self.db.execute(
            """SELECT min(l.passage) FROM locations l JOIN members m
            ON m.id=l.member WHERE m.path=? AND l.page=? GROUP BY l.member""",
            (filename, page),
        ).fetchall()
        if len(rows) != 1:
            raise ValueError("Page unavailable or ambiguous; select a citation ID")
        return [self._ref(rows[0][0])]

    def pixels(self, hit, box=None, *, mark=False):
        if "page" not in hit:
            raise ValueError("A visual citation is required")
        self.current()
        with ExitStack() as stack:
            data, digest = Source(self.source, stack).read_with_digest(
                hit["path"], hit["member"]
            )
            if digest != hit["sha256"]:
                raise ValueError("Source changed; rebuild the index")
            result = file_visual.render(hit["path"], data, hit["page"], box, mark=mark)
        self.current()
        return result

    def crop(self, ref, box, *, mark=False):
        return self.pixels(self.read(ref), file_visual.checked_box(box), mark=mark)

    def read_many(self, refs):
        if len(refs) > MAX_HITS:
            raise ValueError("Too many evidence references")
        return self._read_refs(refs)

    def span_location(self, ref):
        generation, _, suffix = ref.partition(".")
        match = re.fullmatch(r"a([1-9]\d{0,12})-([1-9]\d{0,12})", suffix)
        if match:
            first, last = map(int, match.groups())
            if not first <= last <= first + 2:
                raise ValueError("Invalid anchored span")
        elif re.fullmatch(r"[1-9]\d{0,12}", suffix):
            first = last = int(suffix)
        else:
            raise ValueError("Unknown anchor reference")
        if generation != self.generation:
            raise ValueError("Collection generation changed; repeat the request")
        page = "l.page" if self.page_index else "NULL"
        join = "LEFT JOIN locations l ON l.passage=p.rowid " if self.page_index else ""
        ocr = "p.ocr" if self.has_ocr else "''"
        rows = list(self.db.execute(
            f"SELECT p.rowid,p.member,p.path,{page},p.start,p.end,p.body,{ocr} "
            f"FROM passages p {join}WHERE p.rowid BETWEEN ? AND ? "
            "ORDER BY p.rowid", (first, last),
        ))
        if len(rows) != last - first + 1 or any(
            tuple(row[1:4]) != tuple(rows[0][1:4]) for row in rows
        ):
            raise ValueError("Anchor crosses a source or page boundary")
        if self.has_origins:
            distinct = self.db.execute(
                "SELECT count(DISTINCT provenance) FROM span_origins "
                "WHERE passage BETWEEN ? AND ?", (first, last),
            ).fetchone()[0]
            if distinct != 1:
                raise ValueError("Anchor crosses an extraction boundary")
        return rows

    def anchor_window(self, ref):
        """Reopen a neighboring window inside the same section and page."""
        row = self.span_location(ref)[0]
        if ".a" in ref:
            return ref
        first = last = row[0]
        # Skip a neighboring heading or a gap; overlap from token cuts is valid.
        for neighbor in (first - 1, last + 1):
            if neighbor < 1:
                continue
            low, high = min(first, neighbor), max(last, neighbor)
            try:
                rows = self.span_location(f"{self.generation}.a{low}-{high}")
            except ValueError:
                continue
            if any(right[4] > left[5] or right[4] < left[4]
                   or re.search(r"(?m)^#{1,6}\s", right[6])
                   for left, right in zip(rows, rows[1:])):
                continue
            first, last = low, high
        return f"{self.generation}.a{first}-{last}"

    def _read_refs(self, refs):
        self.current()
        result, originals = [], {}
        with ExitStack() as stack:
            src = Source(self.source, stack)
            for ref in refs:
                checkpoint()
                prefix, _, rowid = ref.partition(".")
                anchored = rowid.startswith("a")
                if anchored:
                    rows = self.span_location(ref)
                    rowid = str(rows[0][0])
                    anchor_end = rows[-1][5]
                parent = rowid.startswith("p")
                if parent:
                    rowid = rowid[1:]
                if prefix != self.generation or not re.fullmatch(
                    r"[1-9]\d{0,12}", rowid
                ):
                    raise ValueError("Unknown citation or collection generation")
                row = self.db.execute(
                    """
                    SELECT p.start, p.end, p.first, p.last, p.body, m.*
                    FROM passages p JOIN members m ON p.member=m.id WHERE p.rowid=?
                """,
                    (int(rowid),),
                ).fetchone()
                if row is None:
                    raise ValueError("Unknown evidence reference")
                key = row["id"]
                if key not in originals:
                    data, digest = src.read_with_digest(row["path"], row["ordinal"])
                    if digest != row["digest"]:
                        raise ValueError("Source changed; rebuild the index")
                    originals.clear()  # Keep at most one original document in memory.
                    originals[key] = data
                location = (
                    self.db.execute(
                        "SELECT page FROM locations WHERE passage=?", (rowid,)
                    ).fetchone()
                    if self.page_index
                    else None
                )
                origin = self.db.execute(
                    "SELECT provenance,canonical_sha256 FROM span_origins WHERE passage=?",
                    (rowid,),
                ).fetchone() if self.has_origins else None
                provenance = origin[0] if origin else "native"
                if provenance == "ocr":
                    terms = self.db.execute(
                        "SELECT terms FROM ocr_terms WHERE file=? AND digest=? AND page=?",
                        (row["path"], row["digest"], location[0]),
                    ).fetchone()
                    if terms is None:
                        raise ValueError("Indexed OCR no longer available")
                    original = terms[0]
                elif location:
                    ((_, original),) = file_visual.pages(
                        row["path"], originals[key], location[0]
                    )
                else:
                    original = _decode(originals[key])
                canonical_sha256 = _digest(original.encode())
                if origin and canonical_sha256 != origin[1]:
                    raise ValueError("Canonical extraction changed; rebuild the index")
                body = original[row["start"] : row["end"]]
                if body != row["body"]:
                    raise ValueError("Indexed passage differs from source")
                start, end, last = row["start"], row["end"], row["last"]
                if anchored:
                    end = anchor_end
                    body = original[start:end]
                    last = row["first"] + body.count("\n") - int(body.endswith("\n"))
                    for span in rows:
                        if original[span[4]:span[5]] != span[6]:
                            raise ValueError("Indexed anchor differs from source")
                if parent:
                    from me3.file_parents import parent_range

                    _, last_child = parent_range(self.db, int(rowid))
                    end, last = self.db.execute(
                        "SELECT end,last FROM passages WHERE rowid=?", (last_child,)
                    ).fetchone()
                    # A long PDF page is available in full via its original pixels.
                    # Keep its text excerpt inside the answer prompt budget.
                    if location and end - start > 3000:
                        end = start + 3000
                        excerpt = original[start:end]
                        last = row["first"] + excerpt.count("\n") - int(excerpt.endswith("\n"))
                    body = original[start:end]
                result.append(
                    {
                        "id": ref,
                        "path": row["path"],
                        "member": row["ordinal"],
                        "sha256": row["digest"],
                        "line_start": row["first"],
                        "line_end": last,
                        "char_start": row["start"],
                        "char_end": end,
                        "text": body,
                        "provenance": provenance,
                        "omitted_before": start > 0,
                        "omitted_after": end < len(original),
                        "canonical_sha256": canonical_sha256,
                        "start_byte": len(original[:start].encode()),
                        "end_byte": len(original[:end].encode()),
                        **({"page": location[0]} if location else {}),
                    }
                )
        self.current()
        return result

    def read(self, ref):
        return self.read_many([ref])[0]

    def search(self, question, **options):
        return self.read_many(self.candidates(question, **options))


@contextmanager
def open_collection(source, cache):
    source = selected_path(source)
    target = _index_path(source, cache)
    if not target.is_file():
        raise ValueError("Run index for this source first")
    with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as db:
        register_sqlite(db)
        db.row_factory = sqlite3.Row
        yield Collection(db, source, target)
