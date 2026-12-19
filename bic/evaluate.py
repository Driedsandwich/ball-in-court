"""Score a batch against independently annotated labels and render each miss."""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from .models import CATEGORIES, Thread


def percentage(numerator: int, denominator: int) -> str:
    return f"{numerator / denominator:.1%} ({numerator}/{denominator})" if denominator else f"n/a ({numerator}/0)"


def cell(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "&#124;").replace("\n", " ")


def report(threads: list[Thread], gold: dict[str, dict], answers: list[dict], now: str) -> str:
    by_id = {answer["id"]: answer for answer in answers}
    if set(by_id) != set(gold) or len(by_id) != len(answers):
        raise ValueError("Answers must contain exactly one row per gold ID")
    counts = Counter()
    matrix = Counter()
    sources = Counter()
    misses = []

    for thread in threads:
        reference = gold[thread.id]
        answer = by_id[thread.id]
        sources[answer["source"]] += 1
        matrix[reference["category"], answer["category"]] += 1
        differences = []
        for key, label in (("category", "Category"), ("ball_with", "Ball"), ("should_abstain", "Abstain")):
            if reference[key] == answer[key]:
                counts[key] += 1
            else:
                differences.append(f"{label}: expected {reference[key]}, got {answer[key]}")
        counts["abstained"] += answer["should_abstain"]
        counts["gold_abstained"] += reference["should_abstain"]
        counts["correct_abstentions"] += answer["should_abstain"] and reference["should_abstain"]
        predicted = [item["receipt"]["quote"] for item in answer["open_items"]]
        for quote in reference["open_items"]:
            counts["gold_items"] += 1
            if any(quote in receipt for receipt in predicted):
                counts["recalled"] += 1
            else:
                differences.append(f"Missing open item “{quote}”")
        for receipt in predicted:
            if not any(quote in receipt for quote in reference["open_items"]):
                counts["extra_items"] += 1
                differences.append(f"Unmatched predicted open item “{receipt}”")
        audit = answer["verification"]
        counts.update({key: audit[key] for key in ("accepted", "checked", "repaired")})
        for drop in audit["dropped"]:
            differences.append(f"Dropped evidence “{drop['quote']}”: {drop['reason']}")
        if differences:
            misses.append([thread.id, "; ".join(differences), answer["reason"], reference["note"]])

    total = len(threads)
    rows = [
        ("Category accuracy", counts["category"], total),
        ("Ball-in-court accuracy", counts["ball_with"], total),
        ("Abstain rate", counts["abstained"], total),
        ("Abstain precision", counts["correct_abstentions"], counts["abstained"]),
        ("Abstain recall", counts["correct_abstentions"], counts["gold_abstained"]),
        ("Open ledger item recall", counts["recalled"], counts["gold_items"]),
        ("Receipt verification rate", counts["accepted"], counts["checked"]),
    ]
    lines = [
        "# Ball in Court evaluation", "",
        f"Scored {total} fictional threads at the reference time `{now}`.", "",
        "Analysis sources are " + (", ".join(f"{name} ({count})" for name, count in sorted(sources.items())) or "empty") + ".", "",
        "| Metric | Result |", "| --- | ---: |",
    ]
    lines += [f"| {label} | {percentage(numerator, denominator)} |" for label, numerator, denominator in rows]
    lines += ["", f"Repaired receipt offsets: {counts['repaired']}. "
              f"Unmatched predicted open receipts: {counts['extra_items']}.",
              "", "Open item recall counts a match when a verified open receipt contains the gold excerpt verbatim. "
              "The receipt rate includes proposed commitments, requests, and fulfillment evidence. "
              "An exact receipt establishes what was written and where it appears.", "",
              "## Category confusion matrix", "", "Rows are gold. Columns are predictions.", ""]
    names = [name.removeprefix("waiting_on_") for name in CATEGORIES]
    lines += ["| Gold / predicted | " + " | ".join(names) + " |",
              "| --- | " + " | ".join("---:" for _ in names) + " |"]
    for category, name in zip(CATEGORIES, names):
        lines.append(f"| {name} | " + " | ".join(str(matrix[category, predicted]) for predicted in CATEGORIES) + " |")
    lines += ["", f"## Every miss ({len(misses)} threads)", "",
              "| Thread | Differences | Decision reason | Gold note |", "| --- | --- | --- | --- |"]
    lines += ["| " + " | ".join(cell(value) for value in row) + " |" for row in misses]
    if not misses:
        lines.append("| — | No differences | — | — |")
    return "\n".join(lines) + "\n"


def write_report(path: Path, markdown: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(markdown, encoding="utf-8")
