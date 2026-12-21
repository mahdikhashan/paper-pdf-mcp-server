"""Opening a paper from a path, an arXiv id or a link, and checking an extraction against its text."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pymupdf

from . import highlights, store
from .schema import Extraction
from .sources import arxiv, semantic_scholar, web
from .sources.pdf import guess_title, pdf_text

MAX_BYTES = web.MAX_BYTES
_ABSTRACT = re.compile(r"(?is)\ba ?bstract\b[\s.:—-]*(.{100,4000}?)\n\s*(?:1\.?\s*\n?\s*)?(?:introduction\b|keywords\b)")


def _keep(data: bytes) -> str:
    if not data.startswith(b"%PDF"):
        raise ValueError("that is not a PDF")
    if len(data) > MAX_BYTES:
        raise ValueError("that PDF is larger than 100 MB")
    sha = store.sha256_bytes(data)
    (store.pdf_dir() / f"{sha}.pdf").write_bytes(data)
    return sha


def open_paper(source: str, allow_files: bool = True) -> dict:
    source = source.strip()
    meta: dict = {}
    aid = None if Path(source).expanduser().is_file() else arxiv.parse_arxiv_id(source)
    if aid:
        data, sha = arxiv.download_pdf(aid)
        try:
            meta = arxiv.fetch_metadata(aid)
        except (httpx.HTTPError, ValueError):
            meta = {}
    elif source.startswith(("http://", "https://")):
        data, final = web.fetch_pdf(source)
        sha = _keep(data)
        meta = {"urls": {"pdf": final}}
    else:
        path = Path(source).expanduser()
        if not allow_files:
            raise ValueError("local files can only be opened over stdio; give an arXiv id or a link")
        if not path.is_file():
            raise ValueError(f"no file at {path}. Give a PDF path, an arXiv id or a link.")
        if path.stat().st_size > MAX_BYTES:
            raise ValueError("that PDF is larger than 100 MB")
        data = path.read_bytes()
        sha = _keep(data)
    paper_id = sha[:12]
    if paper_id in store.all_ids():
        return store.load(paper_id)
    text = pdf_text(data)
    found = _ABSTRACT.search(text["body"])
    record = {
        "id": paper_id, "sha256": sha, "source": source, "arxiv": aid,
        "title": meta.get("title") or text["title"] or guess_title(text["body"]),
        "authors": meta.get("authors") or [], "year": meta.get("year"), "venue": None,
        "abstract": meta.get("abstract") or (" ".join(found[1].split()) if found else None),
        "urls": meta.get("urls") or {}, "pages": text["n_pages"], "references": [],
        "added_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    store.save(paper_id, record)
    return record


def references(paper_id: str) -> dict:
    """Semantic Scholar's reference list for arXiv papers (fetched once), else the printed bibliography."""
    record = store.load(paper_id)
    if not record["references"] and record.get("arxiv"):
        record["references"] = [r.model_dump() for r in semantic_scholar.references(arxiv_id=record["arxiv"])]
        if record["references"]:
            store.save(paper_id, record)
    if record["references"]:
        return {"source": "semantic scholar", "references": record["references"]}
    return {"source": "printed bibliography", "text": pdf_text(store.pdf_path(paper_id).read_bytes())["references_text"]}


def extraction(paper_id: str) -> dict | None:
    f = store.paper_dir(paper_id) / "extraction.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def save_extraction(paper_id: str, record: Extraction, allow_unverified: bool = False) -> dict:
    """Check every evidence quote is in the PDF, resolve sources against the reference list, then keep the record."""
    data = record.model_dump()
    problems: list[str] = []
    checked = 0
    with highlights._lock, pymupdf.open(store.pdf_path(paper_id)) as doc:
        pages = [[t for t, _ in highlights._page_words(pg)] for pg in doc]
    text = " " + " ".join(t for page in pages for t in page) + " "
    for field in ("methods", "datasets", "limitations", "future_work", "assumptions"):
        for i, item in enumerate(data[field]):
            label = f"{field}[{i}] {item.get('key') or item.get('text', '')[:40]}"
            if not item["evidence"]:
                problems.append(f"{label}: no evidence quote")
            for e in item["evidence"]:
                checked += 1
                words = highlights._tokens(e["quote"])
                e["verified"] = len(words) >= 2 and f" {' '.join(words)} " in text
                if not e["verified"]:
                    problems.append(f"{label}: quote is not in the PDF: {e['quote'][:80]!r}")
    if problems and not allow_unverified:
        return {"saved": False, "problems": problems,
                "fix": "copy quotes word for word from read_paper, or remove items the paper does not support"}
    known = {r["ref"]: r for r in store.load(paper_id)["references"]}
    for item in data["methods"] + data["datasets"]:
        src = item.get("source")
        r = known.get((src or {}).get("ref") or "")
        if r and (r.get("arxiv") or r.get("s2")):
            src.update(ref_id=f"arxiv:{r['arxiv']}" if r.get("arxiv") else f"s2:{r['s2']}", resolved=True,
                       title=src.get("title") or r["title"], year=src.get("year") or r.get("year"))
    f = store.paper_dir(paper_id) / "extraction.json"
    f.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"saved": True, "quotes_checked": checked, "problems": problems}
