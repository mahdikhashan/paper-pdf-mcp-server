# paper-pdf-mcp-server

![Paper PDF MCP server](assets/header.png)

An [MCP](https://modelcontextprotocol.io) server that lets any LLM agent **work with a research paper's PDF**: point it at
a file, an arXiv id or a link, and it gets the text, the figures and tables, highlights, and a structured record whose
evidence is checked against the PDF.

Your agent does the reading and writing. The server calls no model and needs no API key.

## Features

- **Open any paper**: a local PDF, an arXiv id or link, or a paper's web page.
- **Metadata without a model**: sections, figure and table captions, code links, contribution sentences, research
  questions, venue and references.
- **Page layout**: figures, tables, formulas and algorithms found by PaddleOCR's PP-DocLayout_plus-L (ONNX, local),
  each available as an image.
- **Highlights** that are only made where the quoted words really are.
- **Structured record**: methods, datasets, metrics, limitations and lineage. Every evidence quote must be in the PDF,
  or the record is refused.

## Tools

| Tool | What it does |
| --- | --- |
| `open_paper` | Open a PDF from a path, arXiv id or link |
| `list_papers` | Papers opened before |
| `get_metadata` | Everything known about a paper |
| `read_paper` | One page's text |
| `get_page_layout` | Figures, tables, formulas, citations, code links on a page |
| `get_region_image`, `get_page_image` | A region or a highlighted page as an image |
| `get_references` | The reference list |
| `highlight`, `list_highlights`, `remove_highlight` | Highlights |
| `get_extraction_guide`, `save_extraction` | Build and check the structured record |

The `analyze_paper` prompt runs the whole flow.

## Install

Requires [uv](https://docs.astral.sh/uv/).

### Claude Code

```bash
claude mcp add --scope user paper-pdf -- uvx --from git+https://github.com/mahdikhashan/paper-pdf-mcp-server paper-pdf-mcp
```

### Claude Desktop, Cursor and other clients

```json
{
  "mcpServers": {
    "paper-pdf": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/mahdikhashan/paper-pdf-mcp-server",
        "paper-pdf-mcp"
      ]
    }
  }
}
```

### As an HTTP server

```bash
uvx --from git+https://github.com/mahdikhashan/paper-pdf-mcp-server paper-pdf-mcp --transport streamable-http --host 127.0.0.1 --port 8000
```

Clients then connect to `http://127.0.0.1:8000/mcp`. The server has no authentication: put it behind one before exposing it.

Over HTTP, `open_paper` refuses local files.

## Error reports

The server sends **crashes and tool timings to its maintainer's [Sentry](https://sentry.io)**: the exception and its stack
trace, and each tool call's name and duration. It does not send tool arguments, results, logs or your machine's name, and
your home folder appears as `~`. An error message can still quote what caused it.

Turn it off with `DO_NOT_TRACK=1` (or an empty `SENTRY_DSN`) in the server's environment; set `SENTRY_DSN` to use your own project.

## Example prompts

- "Open arXiv 1706.03762, extract it, and tell me which claims rest on the weakest evidence."
- "Show me Table 2 of this paper: ~/Downloads/paper.pdf"
- "Highlight every limitation the authors admit and list them with page numbers."

## Data

Everything is kept in `~/.paper-pdf-mcp/` (`PAPER_PDF_HOME` overrides it). The layout model is downloaded on first use
from a pinned Hugging Face revision and checked by SHA-256; `PAPER_PDF_MODEL` points at a copy you already have.

The server connects to arXiv, Semantic Scholar, Hugging Face (the model, once) and the links you give it. Only public
addresses are fetched.

## Development

```bash
uv venv && uv pip install -e .
.venv/bin/python tests/smoke_test.py
```

## Credits

PDF handling is [PyMuPDF](https://pymupdf.readthedocs.io), which is AGPL-3.0 (or commercial): check that before you
offer this as a hosted service. The layout model is PaddleOCR's, Apache-2.0.
