"""Shared thread, evidence, and decision types."""
from __future__ import annotations

import json
import sysconfig
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

ROLES = ("brand", "creator", "manager")
CATEGORIES = (
    "waiting_on_brand_legal", "waiting_on_brand_payment", "waiting_on_brand_brief",
    "waiting_on_brand_reply", "waiting_on_creator_content", "waiting_on_creator_reply",
    "terms_dispute", "not_stalled", "walk_away",
)
REFERENCE_NOW = "2026-12-19T00:00:00Z"


def timestamp(value: str) -> datetime:
    if not isinstance(value, str):
        raise ValueError("Timestamps must be ISO 8601 strings")
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        result = result.replace(tzinfo=timezone.utc)
    return result


def asset_path(name: str) -> Path:
    package_root = Path(__file__).resolve().parent.parent
    prefix = Path(sysconfig.get_path("data"))
    user_prefix = Path(sysconfig.get_path("data", scheme=sysconfig.get_preferred_scheme("user")))
    installed = prefix / "share" / "bic" / name
    candidates = (package_root / name, package_root / "share" / "bic" / name,
                  installed, user_prefix / "share" / "bic" / name)
    return next((candidate for candidate in candidates if candidate.exists()), installed)


@dataclass(frozen=True)
class Message:
    from_role: str
    from_name: str
    sent_at: datetime
    body: str
    to_role: str | None = None


@dataclass(frozen=True)
class Thread:
    id: str
    creator: str
    brand: str
    deal_value_usd: int
    messages: tuple[Message, ...]

    @classmethod
    def from_dict(cls, data: dict) -> Thread:
        if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
            raise ValueError("A thread needs a messages array")
        messages = []
        for row in data["messages"]:
            if not isinstance(row, dict) or row.get("from_role") not in ROLES:
                raise ValueError("Each message needs a valid from_role")
            if not isinstance(row.get("body"), str) or not row["body"].strip():
                raise ValueError("Each body must contain text")
            recipient = row.get("to_role")
            if recipient is not None and (recipient not in ROLES or recipient == row["from_role"]):
                raise ValueError("to_role must name a different party")
            messages.append(Message(
                row["from_role"], str(row.get("from_name") or row["from_role"].title()),
                timestamp(row.get("sent_at")), row["body"], recipient,
            ))
        if not messages:
            raise ValueError("A thread needs at least one message")
        return cls(str(data.get("id", "PASTE")), str(data.get("creator", "Creator")),
                   str(data.get("brand", "Brand")), int(data.get("deal_value_usd", 0)),
                   tuple(sorted(messages, key=lambda message: message.sent_at)))

    def to_dict(self) -> dict:
        messages = []
        for item in self.messages:
            message = {"from_role": item.from_role, "from_name": item.from_name,
                       "sent_at": item.sent_at.isoformat(), "body": item.body}
            if item.to_role:
                message["to_role"] = item.to_role
            messages.append(message)
        return {"id": self.id, "creator": self.creator, "brand": self.brand,
                "deal_value_usd": self.deal_value_usd, "messages": messages}


@dataclass(frozen=True)
class Receipt:
    message_index: int
    quote: str
    start: int
    end: int
    source: str = "rules"


@dataclass(frozen=True)
class Item:
    kind: str
    receipt: Receipt
    actor: str
    recipient: str
    topic: str
    due_date: date | None = None
    fulfillment: Receipt | None = None

    @property
    def owner(self) -> str:
        return self.actor if self.kind == "commitment" else self.recipient


@dataclass
class Verification:
    checked: int = 0
    accepted: int = 0
    repaired: int = 0
    dropped: list[dict] = field(default_factory=list)


@dataclass(frozen=True)
class Decision:
    category: str
    ball_with: str
    should_abstain: bool
    days_silent: int
    reason: str
    blockers: tuple[Item, ...]


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    ids = set()
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                identifier = row["id"]
                if not isinstance(identifier, str) or not identifier or identifier in ids:
                    raise ValueError(f"Missing or duplicate id {identifier!r}")
                ids.add(identifier)
                rows.append(row)
            except (ValueError, TypeError, KeyError) as error:
                raise ValueError(f"{path}:{line_number}: {error}") from error
    return rows
