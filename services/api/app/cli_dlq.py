"""Operational CLI for inspecting and safely replaying dead-letter queue (DLQ) jobs.

Usage:
    python -m app.cli_dlq count
    python -m app.cli_dlq inspect --limit 20
    python -m app.cli_dlq replay-one --job-id <uuid>
    python -m app.cli_dlq replay --limit 10
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from app.adapters.queue import MAX_DLQ_REPLAY_BATCH, RedisTaskQueue, TaskQueueBackend
from app.core.config import get_settings


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="geobal-dlq",
        description="Inspect and safely replay GEOBAL dead-letter queue entries.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("count", help="Print queue, processing, and DLQ counts.")

    inspect_p = sub.add_parser("inspect", help="Inspect sanitized DLQ entry metadata.")
    inspect_p.add_argument(
        "--limit",
        type=int,
        default=20,
        help=f"Maximum entries to display (1..{MAX_DLQ_REPLAY_BATCH}).",
    )

    one_p = sub.add_parser("replay-one", help="Replay a single DLQ job by job_id.")
    one_p.add_argument("--job-id", required=True, help="Exact job UUID to replay.")

    replay_p = sub.add_parser(
        "replay",
        help=f"Replay a strictly bounded batch of DLQ entries (1..{MAX_DLQ_REPLAY_BATCH}).",
    )
    replay_p.add_argument(
        "--limit",
        type=int,
        required=True,
        help=f"Explicit maximum jobs to replay (1..{MAX_DLQ_REPLAY_BATCH}).",
    )
    return parser


def run_dlq_cli(argv: Sequence[str], *, queue: TaskQueueBackend) -> tuple[int, dict[str, object]]:
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = int(exc.code) if isinstance(exc.code, int) else 2
        return code, {"error": "invalid_arguments"}

    if args.command == "count":
        return 0, {
            "queue_depth": queue.queue_depth(),
            "processing_depth": queue.processing_depth(),
            "dlq_count": queue.dlq_count(),
        }

    if args.command == "inspect":
        if args.limit < 1 or args.limit > MAX_DLQ_REPLAY_BATCH:
            return 2, {"error": f"limit must be between 1 and {MAX_DLQ_REPLAY_BATCH}"}
        return 0, {
            "dlq_count": queue.dlq_count(),
            "entries": queue.dlq_inspect(limit=args.limit),
        }

    if args.command == "replay-one":
        replayed = queue.dlq_replay_one(args.job_id)
        if replayed is None:
            return 1, {"replayed": False, "job_id": args.job_id}
        return 0, {
            "replayed": True,
            "job_id": replayed.id,
            "task_name": replayed.task_name,
            "remaining_dlq": queue.dlq_count(),
        }

    if args.command == "replay":
        if args.limit < 1 or args.limit > MAX_DLQ_REPLAY_BATCH:
            return 2, {"error": f"limit must be between 1 and {MAX_DLQ_REPLAY_BATCH}"}
        summary = queue.dlq_replay_bounded(limit=args.limit)
        return 0, summary

    return 2, {"error": f"unknown command: {args.command}"}


def main() -> int:
    settings = get_settings()
    queue = RedisTaskQueue(settings.redis_url)
    try:
        exit_code, result = run_dlq_cli(sys.argv[1:], queue=queue)
        print(json.dumps(result, sort_keys=True))
        return exit_code
    finally:
        queue.close()


if __name__ == "__main__":
    raise SystemExit(main())
