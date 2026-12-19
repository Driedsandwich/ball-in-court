"""Command line entry point."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .arena import load_gold, load_threads, run_arena, write_answers
from .evaluate import report, write_report
from .llm import LLMClient
from .models import REFERENCE_NOW, asset_path, timestamp


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="python -m bic", description="Receipt-backed deal triage")
    commands = root.add_subparsers(dest="command", required=True)
    for command in ("arena", "eval", "serve", "mcp"):
        cmd = commands.add_parser(command)
        cmd.add_argument("--offline", action="store_true", help="Read cache and use local rules on a miss")
        cmd.add_argument("--now", default=REFERENCE_NOW, help="Reference timestamp in ISO 8601")
        cmd.add_argument("--cache-dir", type=Path, help="LLM disk cache directory")
        cmd.add_argument("--polish", action="store_true", help="Allow the LLM to polish the draft's action sentence")
        if command != "mcp":
            cmd.add_argument("--threads", type=Path, default=asset_path("data/threads.jsonl"))
        if command in ("arena", "eval"):
            cmd.add_argument("--gold", type=Path, default=None if command == "arena" else asset_path("data/gold.jsonl"))
            default = "arena/answers.json" if command == "arena" else "arena/eval_report.md"
            cmd.add_argument("--output", type=Path, default=Path(default))
        if command == "eval":
            cmd.add_argument("--answers", type=Path, help="Score existing arena answers")
        if command == "serve":
            cmd.add_argument("--host", default="127.0.0.1")
            cmd.add_argument("--port", type=int, default=8000)
    return root


def main(argv: list[str] | None = None) -> int:
    cli = parser()
    args = cli.parse_args(argv)
    try:
        now = timestamp(args.now)
        client = LLMClient(offline=args.offline, cache_dir=args.cache_dir)
        if args.command == "mcp":
            from .mcp_server import run
            run(now, client, polish=args.polish)
            return 0
        threads = load_threads(args.threads)
        if args.command == "serve":
            from .server import serve
            serve(args.host, args.port, threads, now, client, polish=args.polish)
            return 0
        gold = load_gold(args.gold, threads) if args.gold else None
        if args.command == "arena":
            answers = run_arena(threads, now, client, polish=args.polish)
            write_answers(args.output, answers)
        else:
            if args.answers:
                answers = json.loads(args.answers.read_text(encoding="utf-8"))
            else:
                answers = run_arena(threads, now, client, polish=args.polish)
            write_report(args.output, report(threads, gold, answers, now.isoformat()))
        print(f"{args.output} ({len(threads)} threads)")
        return 0
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
        cli.exit(2, f"bic: {error}\n")
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
