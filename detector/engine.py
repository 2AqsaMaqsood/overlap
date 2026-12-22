"""Core detection logic: clean text -> word shingles -> Jaccard similarity.

Pure Python, no third-party packages.
"""
from __future__ import annotations

import re
import unicodedata
from itertools import combinations

DEFAULT_K = 3
DEFAULT_THRESHOLD = 30.0  # percent

_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
# Invisible characters are sometimes pasted inside words to dodge matching.
_INVISIBLE = re.compile("[­​‌‍⁠﻿]")


def clean_text(text: str) -> str:
    """Remove invisible characters and unify accents and line endings."""
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n").replace("\r", "\n")
    return _INVISIBLE.sub("", text)


def tokenize(text: str) -> list[tuple[str, int, int]]:
    """Return (normalised_word, start, end) so matches can be highlighted later."""
    return [
        (m.group().casefold().replace("’", "'"), m.start(), m.end())
        for m in _WORD.finditer(text)
    ]


def shingle_list(words: list[str], k: int) -> list[tuple[str, ...]]:
    """Every run of k consecutive words, in document order."""
    return [tuple(words[i : i + k]) for i in range(len(words) - k + 1)]


def jaccard(a: set, b: set) -> float:
    """|A and B| / |A or B|, from 0 to 1."""
    union = len(a | b)
    return len(a & b) / union if union else 0.0


def containment(a: set, b: set) -> float:
    """Share of the smaller set found in the other. Catches partial copying."""
    smaller = min(len(a), len(b))
    return len(a & b) / smaller if smaller else 0.0


class Document:
    def __init__(self, name: str, text: str, k: int, ignored: set | None = None):
        self.name = name
        self.text = clean_text(text)
        self.tokens = tokenize(self.text)
        self.words = [t[0] for t in self.tokens]
        self.sequence = shingle_list(self.words, k)
        self.shingles = set(self.sequence) - (ignored or set())


def template_shingles(template: str, k: int) -> set:
    """Shingles from the assignment sheet, which everyone is allowed to repeat."""
    words = [t[0] for t in tokenize(clean_text(template or ""))]
    return set(shingle_list(words, k))


def build_documents(items: list[tuple[str, str]], k: int = DEFAULT_K, template: str = ""):
    ignored = template_shingles(template, k)
    return [Document(name, text, k, ignored) for name, text in items]


def analyze(items: list[tuple[str, str]], k: int = DEFAULT_K, template: str = "") -> dict:
    """Compare every pair of documents and rank them by Jaccard similarity."""
    docs = build_documents(items, k, template)
    pairs = []
    for (i, a), (j, b) in combinations(enumerate(docs), 2):
        shared = len(a.shingles & b.shingles)
        pairs.append(
            {
                "a": i,
                "b": j,
                "similarity": round(100 * jaccard(a.shingles, b.shingles), 1),
                "containment": round(100 * containment(a.shingles, b.shingles), 1),
                "shared": shared,
                "union": len(a.shingles | b.shingles),
            }
        )
    pairs.sort(key=lambda p: (-p["similarity"], -p["containment"], p["a"], p["b"]))
    return {
        "k": k,
        "documents": [
            {"name": d.name, "words": len(d.words), "shingles": len(d.shingles)}
            for d in docs
        ],
        "pairs": pairs,
    }


def _passages(doc: Document, shared: set, k: int) -> list[dict]:
    """Merge overlapping or touching shared shingles into readable passages."""
    spans: list[list[int]] = []  # [first_word, last_word_exclusive]
    for i, shingle in enumerate(doc.sequence):
        if shingle not in shared:
            continue
        if spans and i <= spans[-1][1]:
            spans[-1][1] = i + k
        else:
            spans.append([i, i + k])
    return [
        {
            "start": doc.tokens[first][1],
            "end": doc.tokens[last - 1][2],
            "first": first,
            "last": last,
            "words": last - first,
        }
        for first, last in spans
    ]


def _link(source: list, source_doc: Document, target: list, target_doc: Document, shared: set):
    """Point each passage at the passage in the other document that holds the same words."""
    where: dict = {}
    for i, shingle in enumerate(target_doc.sequence):
        where.setdefault(shingle, i)
    for passage in source:
        passage["link"] = None
        for i in range(passage["first"], passage["last"]):
            if i < len(source_doc.sequence) and source_doc.sequence[i] in shared:
                pos = where[source_doc.sequence[i]]
                passage["link"] = next(
                    n for n, t in enumerate(target) if t["first"] <= pos < t["last"]
                )
                break


def compare(a: tuple[str, str], b: tuple[str, str], k: int = DEFAULT_K, template: str = "") -> dict:
    """Detailed view of one pair, with the character ranges of every shared passage."""
    doc_a, doc_b = build_documents([a, b], k, template)
    shared = doc_a.shingles & doc_b.shingles
    spans_a = _passages(doc_a, shared, k)
    spans_b = _passages(doc_b, shared, k)
    _link(spans_a, doc_a, spans_b, doc_b, shared)
    _link(spans_b, doc_b, spans_a, doc_a, shared)

    def side(doc: Document, spans: list) -> dict:
        # Character offsets are converted to UTF-16 units, which is what browsers use.
        def js(offset: int) -> int:
            return len(doc.text[:offset].encode("utf-16-le")) // 2

        return {
            "name": doc.name,
            "text": doc.text,
            "passages": [
                {"start": js(s["start"]), "end": js(s["end"]), "words": s["words"], "link": s["link"]}
                for s in spans
            ],
        }

    return {
        "similarity": round(100 * jaccard(doc_a.shingles, doc_b.shingles), 1),
        "containment": round(100 * containment(doc_a.shingles, doc_b.shingles), 1),
        "shared": len(shared),
        "union": len(doc_a.shingles | doc_b.shingles),
        "a": side(doc_a, spans_a),
        "b": side(doc_b, spans_b),
    }
