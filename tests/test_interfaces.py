import io
import json
from pathlib import Path

from bic.__main__ import main
from bic.arena import load_threads
from bic.llm import LLMClient
from bic.mcp_server import run
from bic.models import REFERENCE_NOW, timestamp
from bic.server import dashboard, parse_paste

DATA = Path(__file__).resolve().parents[1] / "data"
PASTE = "manager | 2026-12-01 | Tavlen Desk\nPlease send the contract.\n\nbrand | 2026-12-02\nThe docket is open."


def test_arena_eval_cli(tmp_path):
    answers = tmp_path / "answers.json"
    report = tmp_path / "report.md"
    flags = ["--offline", "--threads", str(DATA / "sample_threads.jsonl"),
             "--gold", str(DATA / "sample_gold.jsonl")]
    assert main(["arena", *flags, "--output", str(answers)]) == 0
    assert main(["eval", *flags, "--answers", str(answers), "--output", str(report)]) == 0
    assert len(json.loads(answers.read_text(encoding="utf-8"))) == 8
    assert "100.0% (8/8)" in report.read_text(encoding="utf-8")


def test_mcp_stdio_handles_notifications_and_returns_tool_outputs(tmp_path):
    thread = parse_paste(PASTE).to_dict()
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    for index, name in enumerate(("build_ledger", "who_has_the_ball", "draft_nudge"), 3):
        requests.append({"jsonrpc": "2.0", "id": index, "method": "tools/call",
                         "params": {"name": name, "arguments": {"thread": thread}}})
    wire = io.StringIO("".join(json.dumps(request) + "\n" for request in requests) + "{\n")
    output = io.StringIO()
    run(timestamp(REFERENCE_NOW), LLMClient(offline=True, cache_dir=tmp_path), stdin=wire, stdout=output)
    messages = [json.loads(line) for line in output.getvalue().splitlines()]
    assert [message["id"] for message in messages] == [1, 2, 3, 4, 5, None]
    assert messages[0]["result"]["protocolVersion"] == "2024-11-05"
    assert len(messages[1]["result"]["tools"]) == 3
    assert messages[2]["result"]["structuredContent"]["ledger"][0]["receipt"]["quote"] == "Please send the contract."
    assert messages[3]["result"]["structuredContent"]["ball_with"] == "brand"
    assert messages[4]["result"]["structuredContent"]["nudge"]["kind"] == "follow_up"
    assert messages[5]["error"]["code"] == -32700


class BrowserConnection:
    """A byte stream for BaseHTTPRequestHandler, without opening a socket."""

    def __init__(self, request):
        self.request = io.BytesIO(request)
        self.output = io.BytesIO()

    def makefile(self, mode, *args):
        assert mode == "rb"
        return self.request

    def sendall(self, value):
        self.output.write(value)


def test_http_routes_and_paste(tmp_path):
    threads = load_threads(DATA / "sample_threads.jsonl")
    handler = dashboard(threads, timestamp(REFERENCE_NOW), LLMClient(offline=True, cache_dir=tmp_path))

    def request(raw):
        socket = BrowserConnection(raw)
        handler(socket, ("127.0.0.1", 1234), None)
        return socket.output.getvalue().split(b"\r\n\r\n", 1)

    headers, html = request(b"GET / HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
    assert b"200 OK" in headers and b"Content-Security-Policy" in headers
    assert b"Paste a thread" in html and b"Ball in Court" in html
    _, body = request(b"GET /api/deals HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n")
    deals = json.loads(body)["deals"]
    order = [(entry["answer"]["days_silent"], entry["thread"]["deal_value_usd"]) for entry in deals]
    assert len(deals) == 8 and order == sorted(order, reverse=True)
    body = json.dumps({"text": PASTE}).encode()
    headers, result = request(b"POST /api/analyze HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n"
                              b"Content-Type: application/json\r\nContent-Length: " +
                              str(len(body)).encode() + b"\r\n\r\n" + body)
    assert b"200 OK" in headers
    result = json.loads(result)
    assert result["thread"]["messages"][0]["from_name"] == "Tavlen Desk"
    assert result["answer"]["ball_with"] == "brand"


def test_paste_crlf_headers_preserve_original_body():
    body = "📩 ご確認を\r\nPlease send the contract."
    thread = parse_paste(f"manager | 2026-12-01 | Rae\r\n{body}\r\n\r\nbrand | 2026-12-02\r\nStill in review.")
    first, second = thread.messages
    assert first.from_name == "Rae" and first.body == body
    assert second.body == "Still in review."
