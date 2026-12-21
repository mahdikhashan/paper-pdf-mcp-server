"""End-to-end check: start the server over stdio against local fixtures (no network)."""
import asyncio
import json
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import pymupdf

PDF = os.path.join(tempfile.mkdtemp(), "paper.pdf")


def fixtures():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Agent Memory That Lasts", fontsize=18)
    page.insert_text((72, 120), "Abstract")
    page.insert_text((72, 140), "We propose a memory module for agents. Code: https://github.com/example/mem")
    page.insert_text((72, 180), "Our method stores each episode in a vector index.")
    doc.save(PDF)
    return {"PAPER_PDF_HOME": tempfile.mkdtemp()}


def record(quote):
    return {"paper_type": "new_method", "research_area": ["agents"], "tasks": ["memory"], "keywords": ["memory"],
            "summary": "s", "explain_to_a_5_year_old": "s", "explain_to_a_technical_audience": "s", "problem_statement": "s",
            "methodology": "s", "results": "s", "contributions": "s", "datasets": [],
            "methods": [{"key": "memory", "name": "Memory", "role": "introduced", "evidence": [{"quote": quote}]}]}


async def check(call, session):
    pid = (await call("open_paper", source=PDF))["id"]
    assert (await call("read_paper", paper_id=pid))["pages"] == 1
    assert (await call("highlight", paper_id=pid, quote="stores each episode"))["page"] == 1
    meta = await call("get_metadata", paper_id=pid)
    assert meta["highlights"] and meta["code"], meta
    assert not (await call("save_extraction", paper_id=pid, record=record("words that are not there")))["saved"]
    assert (await call("save_extraction", paper_id=pid, record=record("a memory module for agents")))["saved"]
    bad = await session.call_tool("highlight", {"paper_id": pid, "quote": "words that are not there"})
    assert bad.is_error and "not in the PDF" in bad.content[0].text, bad
    assert (await call("get_metadata", paper_id=pid))["extraction"]["methods"][0]["key"] == "memory"


async def main() -> None:
    env = fixtures()
    params = StdioServerParameters(command=sys.executable, args=["-m", "paper_pdf_mcp.server"], env={**os.environ, **env, "DO_NOT_TRACK": "1"})
    async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
        await s.initialize()
        tools = [t.name for t in (await s.list_tools()).tools]
        assert set(['open_paper', 'get_metadata', 'highlight', 'save_extraction']) <= set(tools), tools

        async def call(tool, **kw):
            res = await s.call_tool(tool, kw)
            assert not res.is_error, res
            if res.structured_content is not None:
                sc = res.structured_content
                return sc["result"] if set(sc) == {"result"} else sc
            return json.loads(res.content[0].text)

        await check(call, s)
    print("ok")


asyncio.run(main())
