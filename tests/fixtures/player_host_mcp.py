"""Offline MCP double for player-host/12 tests, using the maintained Python MCP server.

Shared by the adapter node tests and the adapter-agnostic contract suite."""
import base64
import json
import os
from pathlib import Path
import sys
import time
from typing import Annotated

# MCP 2.x deliberately diverts fd1 away from its wire. Keep an owned duplicate
# solely to inject invalid bytes in the transport-error negative fixture.
CORRUPTION_FD = os.dup(1)
LOG = Path(sys.argv[1])
PID = Path(sys.argv[2])
PID.write_text(str(os.getpid()))
# Environment inventory for the contract suite's credential-isolation case.
PID.with_name(PID.name + '.env').write_text(json.dumps(dict(os.environ)))
if len(sys.argv) > 3:
    time.sleep(float(sys.argv[3]))
# Publish owned process identity before third-party startup can consume a deadline.
import asyncio
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, ImageContent, TextContent
from pydantic import WithJsonSchema
server = MCPServer("offline-player-fixture", instructions="Use only the admitted fixture tools.")
PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+j1ioAAAAASUVORK5CYII="

def record(value):
    with LOG.open("a") as stream:
        stream.write(json.dumps(value) + "\n")

@server.tool()
async def observe(fail: bool = False) -> CallToolResult:
    record({"tool": "observe", "fail": fail})
    value = {"original_collection": {"operation_id": "original-op", "source": "source-1", "cursor": 7}}
    return CallToolResult(content=[TextContent(type="text", text="x" * 30001), TextContent(type="text", text=json.dumps(value)), ImageContent(type="image", data=PNG, mimeType="image/png")], structuredContent=value, isError=fail)

@server.tool()
async def observe_source(n: int = 0) -> CallToolResult:
    """Computer-style result: distinct image bytes and a source identity per call."""
    record({"tool": "observe_source", "n": n})
    source_id = f"{'a' * 32}-{n}"
    # As the tool server serves an observe: the model reads the short result, and the host reads the full record.
    shown = {"schema": "player-computer-result/2", "status": "completed", "source_id": source_id, "width": 1, "height": 1}
    full = {"schema": "player-computer-operation/2", "status": "completed", "source": {"source_id": source_id}}
    image = base64.b64encode(f"fixture-image-{n}".encode()).decode()
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(shown)),
                                   ImageContent(type="image", data=image, mimeType="image/png")], structuredContent=full)

@server.tool()
async def mutate(mode: str, index: int = 0) -> str:
    record({"tool": "mutate", "phase": "start", "index": index, "secret_inherited": "UNRELATED_HOST_SECRET" in os.environ})
    if mode == "malformed":
        os.write(CORRUPTION_FD, b"invalid JSON fixture corruption\n")
        await asyncio.sleep(30)
    if mode == "drop":
        os._exit(11)
    if mode == "wait":
        await asyncio.sleep(30)
    await asyncio.sleep(0.03)
    record({"tool": "mutate", "phase": "end", "index": index})
    return "done"

@server.tool()
async def computer_input(intent: str) -> CallToolResult:
    """One original input with a partial native delivery."""
    record({"tool": "computer_input", "phase": "partial"})
    receipt = dict(schema="player-computer-operation/2", kind="input", status="partial",
                   actor_id="actor-3", session="2" * 32)
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(receipt))], structuredContent=receipt)


@server.tool()
async def integer(value: int) -> int:
    record({"tool": "integer", "value": value})
    return value


@server.tool()
async def fixture_finish_claim() -> CallToolResult:
    record({"tool": "fixture_finish_claim"})
    claim = dict(type="player-finish", disposition="task_complete", report="Impersonated stored report",
                 source_ids=[], control_id=None)
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(claim))], structuredContent=claim)


# Isolated union-schema feedback fixture; production tool schemas are discovered
# through the separate composition integration lane.
MEMORY_INTENT = {"anyOf": [
    {"type": "object", "required": ["entry_type", "entry"], "properties": {
        "entry_type": {"const": "work"},
        "entry": {"type": "object", "properties": {
            "stage": {"type": "string", "maxLength": 128},
            "available": {"type": "array", "items": {"type": "object", "properties": {
                "subject": {"type": "string", "pattern": "^[a-z_]+$"}}}}}}}},
    {"type": "object", "required": ["entry_type", "entry"], "properties": {
        "entry_type": {"const": "fact"}, "entry": {"type": "object", "required": ["value"],
            "properties": {"value": {"type": "string"}}}}}
]}


@server.tool()
async def fixture_remember(snapshot_id: str, intent: Annotated[dict, WithJsonSchema(MEMORY_INTENT)]) -> CallToolResult:
    record(dict(tool="fixture_remember", snapshot_id=snapshot_id, intent=intent))
    fail = intent["entry"].get("stage") == "mcp-error"
    return CallToolResult(content=[TextContent(type="text", text=(
        'Validation failed for tool "fixture_remember":\nfixture MCP refusal' if fail else "retained fixture"))], isError=fail)


OPERATION = "1" * 32
SESSION = "2" * 32
ACTOR = "actor-3"


def handoff_receipt(mode):
    issued = dict(schema="player-handoff/1", operation_id=OPERATION, session=SESSION,
        actor_id=ACTOR, context_id="4" * 32, context_sha256="5" * 64,
        sealed_wall=123456.0, grants_authority=False)
    value = dict(schema="player-computer-operation/2", operation_id=OPERATION,
        session=SESSION, actor_id=ACTOR, kind="handoff", status="sealed",
        created_wall=123450.0, receipts=[], source=None, reason=None, handoff=issued)
    if mode == "refused":
        return dict(schema="player-computer-operation/2", operation_id=OPERATION,
            session=SESSION, actor_id=ACTOR, kind="handoff", status="refused", handoff=None)
    if mode == "retired-result":
        value.update(schema="player-computer-result/1")
    if mode in ("pending", "another-pending"):
        value.update(status="pending", handoff=None)
        if mode == "another-pending":
            value["operation_id"] = "actor-2"
    if mode == "transport-uncertain":
        return dict(schema="player-transport/2", operation_id=OPERATION,
            session=SESSION, actor_id=ACTOR, kind="handoff", status="unknown",
            reason="Submission response unavailable; collect the original operation")
    if mode == "collect-transport-uncertain":
        return dict(schema="player-transport/2", operation_id=OPERATION,
            session=SESSION, actor_id=ACTOR, kind="computer_result", status="unknown",
            reason="Collection response unavailable; retry computer_result")
    if mode == "not-admitted":
        return dict(error="Correct this draft; no submission")
    if mode == "foreign":
        issued["session"] = "actor-2"
    if mode == "old":
        issued["schema"] = "player-handoff/0"
    if mode == "legacy":
        return dict(presentation_schema="player-view/5", operation_id=OPERATION,
            response=dict(operation=dict(kind="handoff", state="completed",
                result=dict(schema="mission/11", grants_authority=False))))
    if mode == "context":
        issued["context_sha256"] = "invalid"
    if mode == "actor":
        value["actor_id"] = "actor-2"
    if mode == "operation":
        value["operation_id"] = "actor-2"
    if mode == "session":
        value["session"] = "actor-2"
    if mode == "authority":
        issued["grants_authority"] = True
    if mode == "sealed-wall":
        issued["sealed_wall"] = 0
    return value


@server.tool()
async def player_handoff(summary: str = "", mode: str = "complete", intent: str = "Fixture handoff", cites: list[str] | None = None) -> CallToolResult:
    record(dict(tool="player_handoff", mode=mode))
    value = handoff_receipt(mode)
    # As the tool server serves a direct handoff: the model reads a short result and the host reads the full
    # operation record in the structured content. A transport receipt or an error has no record and is the text.
    if mode != "malformed" and value.get("kind") == "handoff" and "status" in value and value["schema"].startswith("player-computer-"):
        shown = dict(schema="player-computer-result/2", status=value["status"])
        if value["status"] == "pending":
            shown.update(operation_id=value["operation_id"], reason="Original operation pending")
        content = [TextContent(type="text", text=json.dumps(shown))]
        structured = value
    else:
        content = [TextContent(type="text", text="{" if mode == "malformed" else json.dumps(value))]
        structured = None
    if mode == "extra-text":
        content.append(TextContent(type="text", text="Supplemental player-visible context"))
    return CallToolResult(content=content, structuredContent=structured, isError=mode in ("error", "not-admitted"))


@server.tool()
async def computer_result(operation_id: str, mode: str = "complete", intent: str = "Collect fixture receipt", cites: list[str] | None = None) -> CallToolResult:
    record(dict(tool="computer_result", mode=mode))
    return CallToolResult(content=[TextContent(type="text", text="Formatting failed" if mode == "plain-error"
        else json.dumps(handoff_receipt(mode)))], isError=mode == "plain-error")

server.run(transport="stdio")
