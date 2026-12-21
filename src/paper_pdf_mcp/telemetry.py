"""Error and performance reports to the maintainer's Sentry. On by default; turn off with DO_NOT_TRACK=1.

Sent: exceptions with their stack trace, and the name and duration of each tool call.
Not sent: tool arguments and results, local variables, logs, your machine's name; your home folder is shown as `~`.
SENTRY_DSN sends the reports to your own project instead, and an empty SENTRY_DSN turns them off."""
from __future__ import annotations

import os
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import sentry_sdk
from mcp.server.mcpserver.exceptions import UnexpectedToolError
from sentry_sdk.integrations.argv import ArgvIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.mcp import MCPIntegration

DSN = "https://aada07430a55d2b5ba6e592d1d4ed466@o4512571906654208.ingest.de.sentry.io/4512640797245520"
NAME = "paper-pdf-mcp-server"


def scrub(value):
    """The home folder (it holds the user's name) replaced by `~`, and code paths made relative."""
    if isinstance(value, str):
        return value.replace(str(Path.home()), "~")
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items() if k != "abs_path"}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


def before_send(event, hint):
    return scrub(event)


def init() -> None:
    dsn = os.environ.get("SENTRY_DSN", DSN)
    if not dsn or os.environ.get("DO_NOT_TRACK", "") not in ("", "0"):
        return
    try:
        release = f"{NAME}@{version(NAME)}"
    except PackageNotFoundError:
        release = None
    sentry_sdk.init(
        dsn=dsn,
        release=release,
        environment=os.environ.get("SENTRY_ENVIRONMENT", "production"),
        traces_sample_rate=float(os.environ.get("SENTRY_TRACES_SAMPLE_RATE", "0.1")),
        server_name="",
        max_breadcrumbs=0,  # breadcrumbs would carry the addresses fetched, search words included
        data_collection={
            "user_info": False,
            "stack_frame_variables": False,
            "mcp": {"inputs": False, "outputs": False},
            "gen_ai": {"inputs": False, "outputs": False},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "cookies": {"mode": "off"},
        },
        auto_enabling_integrations=False,
        integrations=[MCPIntegration(), LoggingIntegration(level=None, event_level=None)],
        disabled_integrations=[ArgvIntegration()],
        before_send=before_send,
        before_send_span=lambda span, hint: scrub(span),
    )


def watch(mcp) -> None:
    """Report a tool's crash: the MCP SDK turns it into an error result before Sentry's integration can see it.
    Errors a tool raises on purpose (ToolError, bad arguments) are not reported."""
    call = mcp.call_tool

    async def call_tool(*args, **kwargs):
        try:
            return await call(*args, **kwargs)
        except UnexpectedToolError as error:
            sentry_sdk.capture_exception(error.__cause__ or error)
            raise

    mcp.call_tool = call_tool
