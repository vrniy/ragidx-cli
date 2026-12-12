"""Keyword index over local notes backed by SQLite."""

from __future__ import annotations

import hashlib
import math
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = frozenset(
    "the a an and or of to in on for is are was were be it this that with as at by from".split()
)
MIN_TERM_LEN = 2
MAX_TERM_LEN = 40
NOTE_SUFFIXES = {".md", ".txt"}
SNIPPET_WIDTH = 96

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    doc_id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    digest TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS postings (
    term TEXT NOT NULL,
    doc_id INTEGER NOT NULL,
    tf INTEGER NOT NULL,
    PRIMARY KEY (term, doc_id)
);
CREATE INDEX IF NOT EXISTS postings_term_idx ON postings (term);
"""


@dataclass(frozen=True)
class Document:
    path: str
    title: str
    body: str

    @property
    def digest(self) -> str:
        payload = (self.path + "\n" + self.body).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class Hit:
    path: str
    title: str
    score: float
    snippet: str


def tokenize(text: str) -> list[str]:
    tokens = []
    for raw in TOKEN_RE.findall(text.lower()):
        if len(raw) < MIN_TERM_LEN or len(raw) > MAX_TERM_LEN:
            continue
        if raw in STOPWORDS:
            continue
        tokens.append(raw)
    return tokens


def first_heading(text: str, path: Path) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            return heading or path.stem
    return path.stem


def load_documents(notes_dir: Path) -> list[Document]:
    documents = []
    for path in sorted(Path(notes_dir).rglob("*")):
        if not path.is_file() or path.suffix.lower() not in NOTE_SUFFIXES:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        documents.append(
            Document(path=path.as_posix(), title=first_heading(text, path), body=text)
        )
    return documents


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def build_index(notes_dir: Path, db_path: Path) -> int:
    notes_dir = Path(notes_dir)
    if not notes_dir.is_dir():
        raise FileNotFoundError(f"notes directory not found: {notes_dir}")
    documents = load_documents(notes_dir)
    conn = connect(db_path)
    try:
        with conn:
            conn.execute("DELETE FROM postings")
            conn.execute("DELETE FROM documents")
            for document in documents:
                cursor = conn.execute(
                    "INSERT INTO documents (path, title, body, digest) VALUES (?, ?, ?, ?)",
                    (document.path, document.title, document.body, document.digest),
                )
                doc_id = cursor.lastrowid
                counts = Counter(tokenize(document.body))
                conn.executemany(
                    "INSERT INTO postings (term, doc_id, tf) VALUES (?, ?, ?)",
                    [(term, doc_id, tf) for term, tf in counts.items()],
                )
    finally:
        conn.close()
    return len(documents)


def make_snippet(body: str, terms: list[str]) -> str:
    lowered = body.lower()
    for term in terms:
        position = lowered.find(term)
        if position == -1:
            continue
        start = max(0, position - SNIPPET_WIDTH // 3)
        end = min(len(body), start + SNIPPET_WIDTH)
        fragment = body[start:end].replace("\n", " ").strip()
        prefix = "..." if start else ""
        suffix = "..." if end < len(body) else ""
        return prefix + fragment + suffix
    lines = body.strip().splitlines()
    return lines[0][:SNIPPET_WIDTH] if lines else ""


def search(db_path: Path, query: str, limit: int = 5) -> list[Hit]:
    terms = tokenize(query)
    if not terms or limit < 1:
        return []
    conn = connect(db_path)
    try:
        total = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
        if not total:
            return []
        scores: dict[int, float] = {}
        for term in set(terms):
            rows = conn.execute(
                "SELECT doc_id, tf FROM postings WHERE term = ?", (term,)
            ).fetchall()
            if not rows:
                continue
            idf = math.log((total + 1) / (len(rows) + 1)) + 1.0
            for row in rows:
                scores[row["doc_id"]] = scores.get(row["doc_id"], 0.0) + row["tf"] * idf
        if not scores:
            return []
        ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:limit]
        hits = []
        for doc_id, score in ranked:
            row = conn.execute(
                "SELECT path, title, body FROM documents WHERE doc_id = ?", (doc_id,)
            ).fetchone()
            hits.append(
                Hit(
                    path=row["path"],
                    title=row["title"],
                    score=round(score, 4),
                    snippet=make_snippet(row["body"], terms),
                )
            )
        return hits
    finally:
        conn.close()
