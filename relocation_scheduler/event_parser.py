"""Turns a raw Microsoft Graph calendar event into a RelocationJob.

Convention: the event body contains simple ``Label: value`` lines, e.g.::

    Relocation Type: Residential
    Volume: 25 m3
    Packing Difficulty: 4
    Customer: John Doe
    Customer Phone: +1 555 0100
    Customer Address: 12 Example St
    Notes: Fragile piano on 2nd floor, no elevator

Labels are matched case-insensitively against a set of known aliases, so
dispatchers can phrase the fields flexibly.
"""

from __future__ import annotations

import re
from datetime import datetime
from html import unescape
from typing import Dict, Optional

from .models import CustomerInfo, RelocationJob, RelocationType

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"[ \t]+")
_NUMBER_RE = re.compile(r"[-+]?\d*\.?\d+")

# Canonical field -> accepted label spellings (lower-cased, no punctuation).
_FIELD_ALIASES = {
    "relocation_type": {"relocation type", "move type", "type"},
    "volume_m3": {"volume", "volume m3", "volume cubic meters", "cubic meters", "cbm"},
    "packing_difficulty": {"packing difficulty", "difficulty", "packing complexity"},
    "customer_name": {"customer", "customer name", "client", "client name"},
    "customer_phone": {"customer phone", "phone", "client phone"},
    "customer_email": {"customer email", "email", "client email"},
    "customer_address": {"customer address", "address", "client address"},
    "notes": {"notes", "note", "special instructions", "comments"},
}

_LABEL_TO_FIELD = {
    alias: field_name for field_name, aliases in _FIELD_ALIASES.items() for alias in aliases
}


class EventParseError(ValueError):
    """Raised when a calendar event is missing required relocation fields."""


def _strip_html(text: str) -> str:
    text = text.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    text = text.replace("</p>", "\n").replace("</div>", "\n")
    text = _TAG_RE.sub("", text)
    text = unescape(text)
    return text


def _normalize_label(raw_label: str) -> str:
    label = raw_label.strip().lower()
    label = re.sub(r"[^a-z0-9 ]", "", label)
    label = _WS_RE.sub(" ", label).strip()
    return label


def _extract_fields(body_text: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    for line in body_text.splitlines():
        if ":" not in line:
            continue
        raw_label, _, value = line.partition(":")
        field_name = _LABEL_TO_FIELD.get(_normalize_label(raw_label))
        if field_name is None:
            continue
        fields[field_name] = value.strip()
    return fields


def _parse_volume(raw: str) -> float:
    match = _NUMBER_RE.search(raw)
    if not match:
        raise EventParseError(f"Could not parse a numeric volume from {raw!r}")
    return float(match.group())


def _parse_difficulty(raw: str) -> int:
    match = _NUMBER_RE.search(raw)
    if not match:
        raise EventParseError(f"Could not parse a numeric packing difficulty from {raw!r}")
    value = int(round(float(match.group())))
    return max(1, min(5, value))


def _parse_graph_datetime(dt_field: dict) -> datetime:
    # Microsoft Graph returns e.g. {"dateTime": "2026-08-21T09:00:00.0000000", "timeZone": "UTC"}
    raw = dt_field["dateTime"]
    raw = raw[:26]  # trim to microsecond precision at most
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    raise EventParseError(f"Unrecognized datetime format: {dt_field['dateTime']!r}")


def parse_event(event: dict) -> RelocationJob:
    """Parse a Microsoft Graph event dict into a RelocationJob.

    Raises EventParseError if any required field (relocation type, volume,
    packing difficulty, customer name) cannot be found.
    """
    body = event.get("body") or {}
    body_content = body.get("content", "") or ""
    if (body.get("contentType") or "").lower() == "html":
        body_text = _strip_html(body_content)
    else:
        body_text = body_content

    fields = _extract_fields(body_text)

    missing = [
        name
        for name in ("relocation_type", "volume_m3", "packing_difficulty", "customer_name")
        if name not in fields
    ]
    if missing:
        raise EventParseError(
            f"Event {event.get('id', '<unknown>')!r} is missing required field(s): "
            f"{', '.join(missing)}"
        )

    start = _parse_graph_datetime(event["start"])
    end = _parse_graph_datetime(event["end"])

    customer = CustomerInfo(
        name=fields["customer_name"],
        phone=fields.get("customer_phone"),
        email=fields.get("customer_email"),
        address=fields.get("customer_address"),
        notes=fields.get("notes"),
    )

    return RelocationJob(
        event_id=event.get("id", ""),
        start=start,
        end=end,
        relocation_type=RelocationType.from_text(fields["relocation_type"]),
        volume_m3=_parse_volume(fields["volume_m3"]),
        packing_difficulty=_parse_difficulty(fields["packing_difficulty"]),
        customer=customer,
        raw_subject=event.get("subject", ""),
        extra_notes=fields.get("notes", ""),
    )


def parse_events(events, skip_invalid: bool = True):
    """Parse a list of raw Graph events, optionally skipping unparsable ones."""
    jobs = []
    errors = []
    for event in events:
        try:
            jobs.append(parse_event(event))
        except EventParseError as exc:
            if not skip_invalid:
                raise
            errors.append(str(exc))
    return jobs, errors
