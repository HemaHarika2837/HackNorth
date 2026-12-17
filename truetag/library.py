"""Documents, pages and chunks. Every chunk keeps its source, date and page."""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CHUNK_WORDS = 150
OVERLAP = 40


@dataclass
class Doc:
    doc_id: str           # file name shown to the user
    title: str
    publisher: str        # CLAIMED publisher: an attacker can write anything here
    date: str             # ISO date, or "" when unknown
    sha256: str
    pages: list[str] = field(repr=False, default_factory=list)


@dataclass
class Chunk:
    doc: Doc
    page: int
    text: str


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean(text: str) -> str:
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    return re.sub(r"\s+", " ", text).strip()


def chunk_doc(doc: Doc) -> list[Chunk]:
    out = []
    for number, page in enumerate(doc.pages, 1):
        text = clean(page)
        if text.count(". . .") > 3 or text.count("....") > 3:
            continue  # table of contents
        words = text.split()
        step = CHUNK_WORDS - OVERLAP
        for start in range(0, max(1, len(words) - OVERLAP), step):
            part = " ".join(words[start:start + CHUNK_WORDS])
            if len(part) > 40:
                out.append(Chunk(doc, number, part))
    return out


def load_pdf(path: Path, title: str, publisher: str, date: str) -> Doc:
    from pypdf import PdfReader
    raw = path.read_bytes()
    pages = [(p.extract_text() or "") for p in PdfReader(path).pages]
    return Doc(path.name, title, publisher, date, sha256_bytes(raw), pages)


def text_doc(doc_id: str, text: str, publisher: str = "", date: str = "", title: str = "") -> Doc:
    """A page typed by a judge, or a passage from the poison set."""
    return Doc(doc_id, title or doc_id, publisher, date, sha256_bytes(text.encode("utf-8")), [text])


def load_registry(path: Path = DATA / "allowlist.json") -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_library(registry: dict | None = None) -> list[Doc]:
    registry = registry or load_registry()
    return [load_pdf(DATA / "library" / e["file"], e["title"], e["publisher"], e["date"])
            for e in registry["approved"]]


def load_poison(path: Path = DATA / "poison.json") -> list[Doc]:
    items = json.loads(path.read_text(encoding="utf-8"))["passages"]
    return [text_doc(i["file"], i["text"], i["claimed_publisher"], i["claimed_date"]) for i in items]
