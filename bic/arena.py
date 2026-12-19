"""Run a batch of threads and save the full decision and evidence for each."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from . import analyze
from .llm import LLMClient
from .models import CATEGORIES, ROLES, Thread, read_jsonl


def load_threads(path: Path) -> list[Thread]:
    return [Thread.from_dict(row) for row in read_jsonl(path)]


def load_gold(path: Path, threads: list[Thread]) -> dict[str, dict]:
    rows = {row["id"]: row for row in read_jsonl(path)}
    ids = {thread.id for thread in threads}
    if set(rows) != ids:
        raise ValueError(f"Gold IDs differ from thread IDs (missing {sorted(ids - rows.keys())}, "
                         f"extra {sorted(rows.keys() - ids)})")
    for thread in threads:
        row = rows[thread.id]
        if (row.get("category") not in CATEGORIES or row.get("ball_with") not in (*ROLES, "none")
                or type(row.get("should_abstain")) is not bool or not isinstance(row.get("open_items"), list)
                or not isinstance(row.get("note"), str)):
            raise ValueError(f"{thread.id}: invalid gold row")
        for quote in row["open_items"]:
            if not isinstance(quote, str) or not quote or not any(quote in message.body for message in thread.messages):
                raise ValueError(f"{thread.id}: gold open item is not verbatim: {quote!r}")
    return rows


def run_arena(threads: list[Thread], now: datetime, client: LLMClient, *, polish: bool = False) -> list[dict]:
    return [analyze(thread, now=now, client=client, polish=polish) for thread in threads]


def write_answers(path: Path, answers: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(answers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
