"""Minimal MCP tools over newline-delimited JSON-RPC 2.0 on stdio."""
from __future__ import annotations

import json
import sys

from . import __version__, analyze
from .models import ROLES, Thread, timestamp

VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
THREAD = {
    "type": "object",
    "required": ["messages"],
    "properties": {
        "id": {"type": "string"}, "creator": {"type": "string"}, "brand": {"type": "string"},
        "deal_value_usd": {"type": "integer"},
        "messages": {"type": "array", "minItems": 1, "items": {
            "type": "object", "required": ["from_role", "sent_at", "body"],
            "properties": {
                "from_role": {"type": "string", "enum": list(ROLES)}, "from_name": {"type": "string"},
                "sent_at": {"type": "string"}, "body": {"type": "string"},
                "to_role": {"type": "string", "enum": list(ROLES)},
            },
        }},
    },
}
INPUT = {"type": "object", "required": ["thread"],
         "properties": {"thread": THREAD, "now": {"type": "string", "description": "ISO 8601 time, e.g. 2026-12-06T09:00:00Z"}},
         "additionalProperties": False}
TOOLS = {
    "build_ledger": "Extract verified commitments and requests with exact receipts and fulfillment spans.",
    "who_has_the_ball": "Find the responsible party or return an abstention with open blockers.",
    "draft_nudge": "Draft one follow-up or an internal review note without sending it.",
}
RESULT_FIELDS = {
    "build_ledger": ("id", "ledger", "verification"),
    "who_has_the_ball": ("id", "category", "ball_with", "should_abstain", "days_silent", "reason", "open_items"),
    "draft_nudge": ("id", "nudge", "should_abstain"),
}


def handle(request, now, client, polish):
    identifier = request.get("id") if isinstance(request, dict) else None
    base = {"jsonrpc": "2.0", "id": identifier}

    def error(code, message):
        return {**base, "error": {"code": code, "message": message}}

    if (not isinstance(request, dict) or request.get("jsonrpc") != "2.0"
            or not isinstance(request.get("method"), str)
            or (identifier is not None and type(identifier) not in (str, int, float))):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
    if "id" not in request:
        return None
    params = request.get("params", {})
    if not isinstance(params, dict):
        return error(-32602, "Expected object params")
    method = request["method"]
    if method == "initialize":
        requested = params.get("protocolVersion")
        result = {"protocolVersion": requested if requested in VERSIONS else VERSIONS[0],
                  "capabilities": {"tools": {}}, "serverInfo": {"name": "ball-in-court", "version": __version__}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [{"name": name, "description": description, "inputSchema": INPUT}
                            for name, description in TOOLS.items()]}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments")
        if not isinstance(name, str) or name not in TOOLS or not isinstance(args, dict):
            return error(-32602, "Unknown tool or invalid arguments")
        try:
            unknown = sorted(set(args) - set(INPUT["properties"]))
            if unknown:
                raise ValueError(f"Unknown argument: {', '.join(unknown)}. {name} accepts: {', '.join(INPUT['properties'])}.")
            thread = Thread.from_dict(args.get("thread"))
            reference = timestamp(args["now"]) if "now" in args else now
            answer = analyze(thread, now=reference, client=client, polish=polish and name == "draft_nudge")
            output = {key: answer[key] for key in RESULT_FIELDS[name]}
            result = {"content": [{"type": "text", "text": json.dumps(output, ensure_ascii=False)}],
                      "structuredContent": output, "isError": False}
        except (ValueError, TypeError, OverflowError) as problem:
            result = {"content": [{"type": "text", "text": str(problem)}], "isError": True}
    else:
        return error(-32601, "Method not found")
    return {**base, "result": result}


def run(now, client, *, polish=False, stdin=None, stdout=None):
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    for line in stdin:
        try:
            request = json.loads(line)
        except ValueError:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            response = handle(request, now, client, polish)
        if response is not None:
            print(json.dumps(response, ensure_ascii=False), file=stdout, flush=True)
