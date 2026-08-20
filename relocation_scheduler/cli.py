"""Command-line entry point: fetch Outlook relocation events and assign crews."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone

from .assignment import assign_all
from .config import OutlookConfig
from .employees import load_employees
from .event_parser import parse_events
from .outlook_client import MockOutlookClient, OutlookClient


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch Outlook relocation events and assign crews to them."
    )
    parser.add_argument(
        "--employees",
        default="data/employees.json",
        help="Path to the employee roster JSON file (default: data/employees.json)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=14,
        help="How many days ahead to fetch events for (default: 14)",
    )
    parser.add_argument(
        "--demo",
        metavar="EVENTS_JSON",
        nargs="?",
        const="data/sample_events.json",
        help=(
            "Run against a local mock events file instead of live Outlook "
            "(default: data/sample_events.json)"
        ),
    )
    parser.add_argument(
        "--output",
        choices=["table", "json"],
        default="table",
        help="Output format (default: table)",
    )
    return parser


def _fetch_raw_events(args) -> list:
    if args.demo:
        client = MockOutlookClient(args.demo)
        return client.fetch_events()

    config = OutlookConfig.from_env()
    if not config.is_configured:
        print(
            "Outlook is not configured (missing OUTLOOK_CLIENT_ID/OUTLOOK_TENANT_ID). "
            "Set those environment variables, or pass --demo to run against sample data.",
            file=sys.stderr,
        )
        sys.exit(2)

    client = OutlookClient(
        client_id=config.client_id,
        tenant_id=config.tenant_id,
        client_secret=config.client_secret,
        mailbox=config.mailbox,
        token_cache_path=config.token_cache_path,
    )
    now = datetime.now(timezone.utc)
    start = now.isoformat()
    end = (now + timedelta(days=args.days)).isoformat()
    return client.fetch_events(start=start, end=end)


def _print_table(assignments) -> None:
    for result in assignments:
        job = result.job
        print(f"\n=== {job.customer.name} — {job.relocation_type.value} ({job.event_id}) ===")
        print(f"    When:        {job.start} -> {job.end}")
        print(f"    Volume:      {job.volume_m3} m3   Difficulty: {job.packing_difficulty}/5")
        print(f"    Driver:      {result.driver.name if result.driver else 'UNASSIGNED'}")
        print(f"    Team lead:   {result.leader.name if result.leader else 'UNASSIGNED'}")
        print(f"    Crew ({len(result.crew)}):")
        for member in result.crew:
            tags = []
            if result.driver and member.id == result.driver.id:
                tags.append("driver")
            if result.leader and member.id == result.leader.id:
                tags.append("leader")
            if member.is_student:
                tags.append("student")
            if member.is_outsourced:
                tags.append("outsourced")
            tag_str = f" [{', '.join(tags)}]" if tags else ""
            print(f"      - {member.name}{tag_str}")
        for warning in result.warnings:
            print(f"    WARNING: {warning}")


def main(argv=None) -> int:
    args = build_arg_parser().parse_args(argv)

    employees = load_employees(args.employees)
    raw_events = _fetch_raw_events(args)
    jobs, parse_errors = parse_events(raw_events, skip_invalid=True)

    for error in parse_errors:
        print(f"SKIPPED: {error}", file=sys.stderr)

    assignments = assign_all(jobs, employees)

    if args.output == "json":
        print(json.dumps([a.to_summary() for a in assignments], indent=2))
    else:
        _print_table(assignments)

    return 0


if __name__ == "__main__":
    sys.exit(main())
