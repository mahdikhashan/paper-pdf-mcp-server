# Extracting a paper

You read one machine-learning paper in full and produce its structured record. Others will trust the record without re-reading the paper.

## Fields

**Classification.** `paper_type` is the paper's primary contribution:
- `new_method` — proposes a model, algorithm, objective or training procedure.
- `dataset` — the main contribution is data. `benchmark` — a task suite or evaluation protocol meant for reuse.
- `evaluation` — measures existing methods under a new lens without proposing one. `analysis` — explains why something works or fails.
- `survey`, `theory`, `system` (infrastructure, efficiency engineering), `application` (existing methods to a new domain), `position`.
Use `secondary_types` for real secondary contributions only (a method paper that also releases a benchmark).

**Prose fields** (`summary`, `problem_statement`, `methodology`, `results`, `contributions`, `limitations_assumptions`, `practical_relevance`, the two explanations): each one to four sentences, specific to this paper. `problem_statement` states the problem independent of the solution, so that two papers attacking the same problem with different methods get similar statements. It is used to group papers into shared research questions.

**Methods.** List every method that matters to the paper's argument, with a `role`:
- `introduced` — new in this paper.
- `extended` — an existing method this paper modifies; the modification is the contribution.
- `used` — an existing component the approach depends on, unmodified.
- `baseline` / `compared` — methods it is measured against.
Do not list generic tools (Adam, dropout, ReLU) unless the paper's argument depends on them.

**Datasets.** Every dataset trained or evaluated on, and any dataset introduced. `role`: `introduced`, `train`, `eval`, `benchmark`.

**Metrics.** Headline numbers only: the rows that support the paper's main claims. `value` as printed, units included. Mark `is_sota_claim` when the paper claims state-of-the-art for that row.

**Limitations, future work, assumptions.** What the paper itself states, plus assumptions it makes without stating (mark those in the text as "unstated:"). These feed gap analysis directly; be complete.

## Evidence

Each method, dataset, limitation, future-work item and assumption carries at least one `evidence` entry: the section (number or name) and a verbatim quote of at most thirty words that supports it. If you cannot find a supporting span, the item does not belong in the record.

## Lineage

For every method or dataset that is not `introduced`, fill `source` with where it comes from:
- `ref`: the label from the reference list provided with the paper (`R7`), when the origin is in that list.
- `citation`: the citation as the paper writes it.
- `title` and `year` of the origin paper when you can read them from the reference list.
Leave `ref_id` and `resolved` alone; the server sets them.


## How to submit

Read every page with `read_paper`, then call `save_extraction`. It checks each evidence quote against the PDF and refuses the record if one is not there word for word.
