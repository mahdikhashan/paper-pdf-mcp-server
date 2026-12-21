"""The structured record of a paper."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


PaperType = Literal[
    "new_method",
    "dataset",
    "benchmark",
    "evaluation",
    "analysis",
    "survey",
    "theory",
    "system",
    "application",
    "position",
]


MethodRole = Literal["introduced", "used", "extended", "baseline", "compared"]


DatasetRole = Literal["introduced", "train", "eval", "benchmark"]


class Evidence(BaseModel):
    section: str | None = None
    quote: str = Field(description="A short span copied from the paper (<= 30 words).")


class SourceRef(BaseModel):
    """Where a method or dataset comes from."""

    ref: str | None = Field(None, description="Reference label from the provided list, e.g. 'R12'.")
    citation: str | None = Field(None, description="The citation as written in the paper, e.g. 'Vaswani et al., 2017'.")
    title: str | None = None
    year: int | None = None
    ref_id: str | None = Field(None, description="Resolved id: arxiv:<id> or s2:<paperId>. Set by the pipeline.")
    resolved: bool = False


class Method(BaseModel):
    key: str = Field(description="Lowercase hyphenated canonical name, e.g. 'multi-head-attention'.")
    name: str
    aliases: list[str] = Field(default_factory=list)
    role: MethodRole
    description: str = ""
    formalization: str | None = Field(None, description="Optional LaTeX or pseudo-code of the core idea.")
    source: SourceRef | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    extensions: dict[str, Any] = Field(default_factory=dict)


class Dataset(BaseModel):
    key: str
    name: str
    role: DatasetRole
    description: str = ""
    source: SourceRef | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    extensions: dict[str, Any] = Field(default_factory=dict)


class MetricRow(BaseModel):
    method_key: str
    dataset_key: str
    metric: str
    value: str
    is_sota_claim: bool = False


class Note(BaseModel):
    text: str
    evidence: list[Evidence] = Field(default_factory=list)


class Reference(BaseModel):
    ref: str  # R1..Rn
    title: str
    year: int | None = None
    authors: list[str] = Field(default_factory=list)
    arxiv: str | None = None
    s2: str | None = None

    @property
    def ref_id(self) -> str | None:
        if self.arxiv:
            return f"arxiv:{self.arxiv}"
        if self.s2:
            return f"s2:{self.s2}"
        return None


class Extraction(BaseModel):
    """What an agent returns for one paper."""

    paper_type: PaperType
    secondary_types: list[PaperType] = Field(default_factory=list)
    research_area: list[str] = Field(description="1-3 broad areas, e.g. 'nlp', 'computer-vision', 'time-series'.")
    tasks: list[str] = Field(description="ML tasks addressed, lowercase hyphenated, e.g. 'machine-translation'.")
    keywords: list[str]
    summary: str
    explain_to_a_5_year_old: str
    explain_to_a_technical_audience: str
    problem_statement: str
    methodology: str
    results: str
    contributions: str
    limitations_assumptions: str | None = None
    practical_relevance: str | None = None
    methods: list[Method]
    datasets: list[Dataset]
    metrics: list[MetricRow] = Field(default_factory=list)
    limitations: list[Note] = Field(default_factory=list)
    future_work: list[Note] = Field(default_factory=list)
    assumptions: list[Note] = Field(default_factory=list)
