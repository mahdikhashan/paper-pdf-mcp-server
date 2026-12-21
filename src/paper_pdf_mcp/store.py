"""Where papers are kept: `~/.paper-pdf-mcp/` (PAPER_PDF_HOME overrides it). One folder per paper, the PDFs beside them."""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

from .schema import Reference


class NoPdf(KeyError):
    pass


def data_dir() -> Path:
    d = Path(os.environ.get("PAPER_PDF_HOME") or Path.home() / ".paper-pdf-mcp").expanduser()
    d.mkdir(parents=True, exist_ok=True)
    return d


def pdf_dir() -> Path:
    d = data_dir() / "pdf"
    d.mkdir(exist_ok=True)
    return d


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def paper_dir(paper_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{12}", paper_id):
        raise ValueError(f"'{paper_id}' is not a paper id: open_paper gives one")
    d = data_dir() / "papers" / paper_id
    if not d.exists():
        raise ValueError(f"no paper {paper_id}: open it with open_paper")
    return d


class Record:
    """The metadata kept for one paper, with the attributes the analysis reads."""

    def __init__(self, data: dict) -> None:
        self.data = data
        self.title = data.get("title") or "Untitled paper"
        self.authors = data.get("authors") or []
        self.year = data.get("year")
        self.venue = data.get("venue")
        self.abstract = data.get("abstract")
        self.summary = None
        self.methods: list = []
        self.datasets: list = []
        self.references = [Reference.model_validate(r) for r in data.get("references") or []]


def load(paper_id: str) -> dict:
    return json.loads((paper_dir(paper_id) / "meta.json").read_text(encoding="utf-8"))


def get_paper(paper_id: str) -> Record:
    return Record(load(paper_id))


def pdf_path(paper_id: str) -> Path:
    path = pdf_dir() / f"{load(paper_id)['sha256']}.pdf"
    if not path.exists():
        raise NoPdf(f"the PDF of {paper_id} is gone: open it again")
    return path


def save(paper_id: str, data: dict) -> None:
    d = data_dir() / "papers" / paper_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "meta.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def all_ids() -> list[str]:
    d = data_dir() / "papers"
    return sorted(p.name for p in d.iterdir() if (p / "meta.json").exists()) if d.exists() else []
