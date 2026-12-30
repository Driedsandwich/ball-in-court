"""Local HTTP dashboard and paste analysis."""
from __future__ import annotations

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from urllib.parse import urlsplit

from . import analyze
from .models import Thread, asset_path

MAX_BODY = 250_000
PASTE_HEADER = re.compile(r"(?im)^(brand|creator|manager)\s*\|\s*([^|\r\n]+?)\s*\|\s*([^|\r\n]+?)[ \t]*\r?$")
PASTE_SHORT = re.compile(r"(?im)^(brand|creator|manager)\s*\|\s*([^|\r\n]+?)[ \t]*\r?$")


def parse_paste(text: str) -> Thread:
    text = text.strip()
    if text.startswith("{"):
        return Thread.from_dict(json.loads(text))
    headers = list(PASTE_SHORT.finditer(text)) + list(PASTE_HEADER.finditer(text))
    headers.sort(key=lambda match: match.start())
    if not headers or headers[0].start() != 0:
        raise ValueError("Use a thread JSON object or put ROLE | DATE | NAME above each message.")
    messages = []
    for index, header in enumerate(headers):
        end = headers[index + 1].start() if index + 1 < len(headers) else len(text)
        role, sent_at, *name = header.groups()
        messages.append({"from_role": role.lower(), "sent_at": sent_at, "from_name": name[0] if name else role.title(),
                         "body": text[header.end():end].strip()})
    return Thread.from_dict({"id": "PASTE", "messages": messages})


def dashboard(threads, now, client, polish=False):
    ui = asset_path("ui/index.html").read_bytes()
    entries = []
    for thread in threads:
        entries.append({"thread": thread.to_dict(), "answer": analyze(thread, now=now, client=client, polish=polish)})
    entries.sort(key=lambda value: (-value["answer"]["days_silent"], -value["thread"]["deal_value_usd"], value["thread"]["id"]))
    analysis_lock = Lock()

    class Handler(BaseHTTPRequestHandler):
        def send_data(self, status: int, content_type: str, body: bytes):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(body)

        def json(self, status: int, value):
            self.send_data(status, "application/json; charset=utf-8", json.dumps(value, ensure_ascii=False).encode("utf-8"))

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/":
                self.send_data(200, "text/html; charset=utf-8", ui)
            elif path == "/api/deals":
                self.json(200, {"now": now.isoformat(), "deals": entries})
            else:
                self.json(404, {"error": "Route not found"})

        def do_POST(self):
            if urlsplit(self.path).path != "/api/analyze":
                self.json(404, {"error": "Route not found"})
                return
            origin = self.headers.get("Origin")
            if origin and urlsplit(origin).netloc != self.headers.get("Host"):
                self.json(403, {"error": "Open the dashboard from the same origin."})
                return
            if self.headers.get_content_type() != "application/json":
                self.json(415, {"error": "Send a JSON object."})
                return
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= MAX_BODY:
                    self.json(413, {"error": "Supply a body of up to 250 KB."})
                    return
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("Supply a thread object or a text field.")
                if "text" in payload:
                    if not isinstance(payload["text"], str):
                        raise ValueError("Pasted text must be a string.")
                    thread = parse_paste(payload["text"])
                else:
                    thread = Thread.from_dict(payload)
            except (ValueError, TypeError, OverflowError) as error:
                self.json(400, {"error": str(error)})
                return
            with analysis_lock:
                answer = analyze(thread, now=now, client=client, polish=polish)
            self.json(200, {"thread": thread.to_dict(), "answer": answer})

    return Handler


def serve(host, port, threads, now, client, *, polish=False):
    with ThreadingHTTPServer((host, port), dashboard(threads, now, client, polish)) as http:
        print(f"Ball in Court on http://{host}:{http.server_port}", flush=True)
        http.serve_forever()
