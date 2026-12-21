"""Reading a PDF and highlighting passages in it. The PDF is never modified: highlights are kept beside it, and one is
only made where the quoted words are really in the text."""
from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import pymupdf

from .store import paper_dir, pdf_path

_lock = threading.Lock()  # PyMuPDF is not thread-safe, and the API serves from a thread pool
MAX_TEXT = 12000


def pages(paper_id: str) -> list[dict]:
    path = pdf_path(paper_id)
    with _lock, pymupdf.open(path) as doc:
        return [{"width": pg.rect.width, "height": pg.rect.height} for pg in doc]


@lru_cache(maxsize=64)
def _render(path: str, number: int, scale: float) -> bytes:
    with _lock, pymupdf.open(path) as doc:
        if not 1 <= number <= doc.page_count:
            raise KeyError(f"page {number} of {doc.page_count}")
        return doc[number - 1].get_pixmap(matrix=pymupdf.Matrix(scale, scale)).tobytes("png")


def page_png(paper_id: str, number: int, scale: float = 2.0) -> bytes:
    return _render(str(pdf_path(paper_id)), number, max(0.5, min(4.0, scale)))


def page_text(paper_id: str, number: int = 1) -> dict:
    path = pdf_path(paper_id)
    with _lock, pymupdf.open(path) as doc:
        if not 1 <= number <= doc.page_count:
            raise ValueError(f"page {number} of {doc.page_count}")
        text = doc[number - 1].get_text("text")
        return {"paper_id": paper_id, "page": number, "pages": doc.page_count, "text": text[:MAX_TEXT]}


def _tokens(s: str) -> list[str]:
    return re.findall(r"[^\W_]+", s.lower())


def _page_words(page) -> list[tuple[str, list[tuple]]]:
    """(token, boxes) in reading order; a word hyphenated across lines becomes one token with two boxes."""
    out: list[tuple[str, list[tuple]]] = []
    words = page.get_text("words")  # x0, y0, x1, y1, word, block, line, word_no
    carry: tuple[str, tuple] | None = None
    for i, w in enumerate(words):
        box, text = (w[0], w[1], w[2], w[3], (w[5], w[6])), w[4]
        nxt = words[i + 1] if i + 1 < len(words) else None
        if carry is None and text.endswith("-") and len(text) > 1 and nxt is not None and (nxt[5], nxt[6]) != (w[5], w[6]):
            carry = (text[:-1], box)
            continue
        boxes = [box]
        if carry:
            text, boxes = carry[0] + text, [carry[1], box]
            carry = None
        out += [(t, boxes) for t in _tokens(text)]
    return out


def line_rects(page, words: list) -> list[list[float]]:
    """One rectangle per line of text over these (token, boxes) words, as fractions of the page."""
    lines: dict[tuple, list[float]] = {}
    for _, boxes in words:
        for x0, y0, x1, y1, line in boxes:
            r = lines.setdefault(line, [x0, y0, x1, y1])
            r[:] = [min(r[0], x0), min(r[1], y0), max(r[2], x1), max(r[3], y1)]
    w, h = page.rect.width, page.rect.height
    return [[round(a / w, 5), round(b / h, 5), round(c / w, 5), round(d / h, 5)] for a, b, c, d in lines.values()]


def find_quote(paper_id: str, quote: str, page: int | None = None) -> tuple[int, list[list[float]]]:
    """(page number, rectangles as fractions of the page) of the first place the quote's words appear in order."""
    want = _tokens(quote)
    if len(want) < 2:
        raise ValueError("quote at least two words, copied exactly from the paper (read_paper gives the page text)")
    path = pdf_path(paper_id)
    with _lock, pymupdf.open(path) as doc:
        numbers = [page] if page and 1 <= page <= doc.page_count else range(1, doc.page_count + 1)
        for n in numbers:
            pg = doc[n - 1]
            words = _page_words(pg)
            have = [t for t, _ in words]
            for start in range(len(have) - len(want) + 1):
                if have[start : start + len(want)] == want:
                    return n, line_rects(pg, words[start : start + len(want)])
    raise ValueError("that text is not in the PDF word for word; read the page with read_paper and quote it exactly")


def load(paper_id: str) -> list[dict]:
    f = paper_dir(paper_id) / "highlights.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else []


def _save(paper_id: str, rows: list[dict]) -> None:
    f = paper_dir(paper_id) / "highlights.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(f)


def add(paper_id: str, quote: str, note: str | None = None, page: int | None = None) -> dict:
    number, rects = find_quote(paper_id, quote, page)
    with _lock:
        rows = load(paper_id)
        for r in rows:  # the same passage twice is one highlight
            if r["page"] == number and r["rects"] == rects:
                return r
        row = {"id": f"h_{uuid.uuid4().hex[:8]}", "page": number, "quote": quote.strip()[:2000], "rects": rects,
               "note": (note or "").strip() or None, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        rows.append(row)
        _save(paper_id, rows)
    return row


def remove(paper_id: str, highlight_id: str) -> dict:
    with _lock:
        rows = load(paper_id)
        hit = next((r for r in rows if r["id"] == highlight_id), None)
        if hit is None:
            raise ValueError(f"no highlight {highlight_id!r}")
        rows.remove(hit)
        _save(paper_id, rows)
    return hit


def page_with_highlights(paper_id: str, number: int, scale: float = 2.0) -> bytes:
    with _lock, pymupdf.open(pdf_path(paper_id)) as doc:
        if not 1 <= number <= doc.page_count:
            raise ValueError(f"page {number} of {doc.page_count}")
        page = doc[number - 1]
        w, h = page.rect.width, page.rect.height
        for row in load(paper_id):
            if row["page"] == number:
                for x0, y0, x1, y1 in row["rects"]:
                    page.add_highlight_annot(pymupdf.Rect(x0 * w, y0 * h, x1 * w, y1 * h))
        return page.get_pixmap(matrix=pymupdf.Matrix(scale, scale)).tobytes("png")
