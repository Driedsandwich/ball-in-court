"""Keep receipts that resolve to exact spans of authored text."""
from __future__ import annotations

import re
from dataclasses import replace
from datetime import date
from email.utils import parsedate_to_datetime

from .models import Message, Receipt, Thread, Verification

FORWARD_HEADER = re.compile(
    r"(?im)^\s*(?:[-–_]{2,}\s*(?:forwarded|original) message\b[^\n]*"
    r"|begin forwarded message:\s*$|forwarded message:\s*$"
    r"|on [^\n]+ wrote:\s*$|--[ \t]*$|_{4,}[ \t]*$)"
)
QUOTED_LINE = re.compile(r"(?m)^[ \t]*>[^\n]*(?:\n|$)")
MAIL_HEADERS = re.compile(r"(?im)^[ \t]*from:[^\n]*\n[ \t]*(?:sent|date|to|subject):[^\n]*")
RELAY = re.compile(
    r"\b(?:forwarding|relaying|passing along|sharing)\s+(?:our\s+)?"
    r"(?P<team>legal|finance|accounting|billing|creative|production)(?: team)?['’]s\s+"
    r"(?:note|message|reply|update)\b", re.I,
)
RELAY_HEADERS = re.compile(
    r"(?im)\A\s*from:[ \t]*(?P<sender>[^\n]+)\n"
    r"(?:[ \t]*(?:to|cc|subject):[^\n]*\n)*[ \t]*(?:date|sent):[ \t]*(?P<date>[^\n]+)\n"
    r"(?:[ \t]*(?:to|cc|subject):[^\n]*\n)*[ \t]*\r?\n",
)
RELAY_TOPICS = {"legal": "legal", "finance": "payment", "accounting": "payment",
                "billing": "payment", "creative": "brief", "production": "brief"}


def authored_spans(body: str) -> list[tuple[int, int]]:
    boundaries = [match.start() for pattern in (FORWARD_HEADER, MAIL_HEADERS)
                  if (match := pattern.search(body))]
    authored_end = min(boundaries, default=len(body))
    spans = []
    cursor = 0
    for match in QUOTED_LINE.finditer(body, 0, authored_end):
        if cursor < match.start():
            spans.append((cursor, match.start()))
        cursor = match.end()
    if cursor < authored_end:
        spans.append((cursor, authored_end))
    return spans


def department_relay(message: Message) -> tuple[int, int, date, str] | None:
    """Recognize a dated department note adopted by the author of a forward."""
    if message.from_role != "brand":
        return None
    header = FORWARD_HEADER.search(message.body)
    if header is None or "forwarded" not in header.group().lower():
        return None
    team = next((match["team"].lower() for left, right in authored_spans(message.body)
                 if (match := RELAY.search(message.body, left, right))), None)
    headers = RELAY_HEADERS.match(message.body[header.end():])
    if not team or not headers or not re.search(rf"\b{team}\b", headers["sender"], re.I):
        return None
    written = headers["date"].strip()
    day = message.sent_at.date()
    try:
        sent = date.fromisoformat(written)
    except ValueError:
        try:
            if re.search(r"\b[A-Za-z]{3}\s+\d{1,2}$", written):
                sent = parsedate_to_datetime(f"{written} {day.year} 00:00 +0000").date()
                if sent > day:
                    sent = sent.replace(year=day.year - 1)
            else:
                sent = parsedate_to_datetime(written).date()
        except (ValueError, OverflowError):
            return None
    if sent > day:
        return None
    start = header.end() + headers.end()
    spans = authored_spans(message.body[start:])
    if not spans or spans[0][0] != 0:
        return None
    return start, start + spans[0][1], sent, RELAY_TOPICS[team]


def verify_receipt(thread: Thread, receipt: Receipt, audit: Verification, *,
                   relayed_span: tuple[int, int] | None = None) -> Receipt | None:
    audit.checked += 1
    if type(receipt.message_index) is int and 0 <= receipt.message_index < len(thread.messages):
        if isinstance(receipt.quote, str) and receipt.quote.strip():
            body = thread.messages[receipt.message_index].body
            if relayed_span is not None and receipt.source == "rules":
                left, right = relayed_span
                if left <= receipt.start < receipt.end <= right and body[receipt.start:receipt.end] == receipt.quote:
                    audit.accepted += 1
                    return receipt
            spans = authored_spans(body)
            if (type(receipt.start) is int and type(receipt.end) is int
                    and any(left <= receipt.start < receipt.end <= right for left, right in spans)
                    and body[receipt.start:receipt.end] == receipt.quote):
                audit.accepted += 1
                return receipt
            matches = []
            for left, right in spans:
                position = body.find(receipt.quote, left, right)
                while position != -1:
                    matches.append(position)
                    position = body.find(receipt.quote, position + 1, right)
            if len(matches) == 1:
                start = matches[0]
                audit.accepted += 1
                audit.repaired += 1
                return replace(receipt, start=start, end=start + len(receipt.quote))
            reason = ("Quote repeats in authored text and offsets do not identify it"
                      if matches else "Quote absent from authored text")
        else:
            reason = "Quote missing or empty"
    else:
        reason = "Message index out of range"
    audit.dropped.append({"source": receipt.source, "message_index": receipt.message_index,
                          "quote": receipt.quote, "reason": reason})
    return None
