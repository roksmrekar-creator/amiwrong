import pytest

from relocation_scheduler.event_parser import EventParseError, parse_event, parse_events
from relocation_scheduler.models import RelocationType


def make_event(body_content, content_type="text", event_id="evt-1"):
    return {
        "id": event_id,
        "subject": "Relocation - Test",
        "start": {"dateTime": "2026-08-21T08:00:00.0000000", "timeZone": "UTC"},
        "end": {"dateTime": "2026-08-21T13:00:00.0000000", "timeZone": "UTC"},
        "body": {"contentType": content_type, "content": body_content},
    }


def test_parses_plain_text_body():
    event = make_event(
        "Relocation Type: Residential\n"
        "Volume: 18 m3\n"
        "Packing Difficulty: 2\n"
        "Customer: John Smith\n"
        "Customer Phone: +1 555 0142\n"
        "Notes: No elevator."
    )
    job = parse_event(event)
    assert job.relocation_type == RelocationType.RESIDENTIAL
    assert job.volume_m3 == 18.0
    assert job.packing_difficulty == 2
    assert job.customer.name == "John Smith"
    assert job.customer.phone == "+1 555 0142"
    assert job.extra_notes == "No elevator."


def test_parses_html_body():
    event = make_event(
        "<p>Relocation Type: Office</p><p>Volume: 62 m3</p>"
        "<p>Packing Difficulty: 4</p><p>Customer: Acme Corp</p>",
        content_type="html",
    )
    job = parse_event(event)
    assert job.relocation_type == RelocationType.OFFICE
    assert job.volume_m3 == 62.0
    assert job.customer.name == "Acme Corp"


def test_unknown_relocation_type_falls_back_to_other():
    event = make_event(
        "Relocation Type: Yacht Move\nVolume: 5 m3\nPacking Difficulty: 3\nCustomer: X"
    )
    job = parse_event(event)
    assert job.relocation_type == RelocationType.OTHER


def test_missing_required_fields_raises():
    event = make_event("Just a lunch, no relocation fields here.")
    with pytest.raises(EventParseError):
        parse_event(event)


def test_difficulty_is_clamped_to_1_5():
    event = make_event(
        "Relocation Type: Residential\nVolume: 5 m3\nPacking Difficulty: 9\nCustomer: X"
    )
    job = parse_event(event)
    assert job.packing_difficulty == 5


def test_parse_events_skips_invalid_by_default():
    events = [
        make_event("Relocation Type: Residential\nVolume: 5 m3\nPacking Difficulty: 1\nCustomer: X", event_id="a"),
        make_event("no relevant fields", event_id="b"),
    ]
    jobs, errors = parse_events(events)
    assert len(jobs) == 1
    assert len(errors) == 1
