# tests/test_collector.py

"""Tests for the realtime feed collector (src/realtime/collector.py)."""

import csv
import gzip
from datetime import datetime, timezone

from src.realtime.collector import FEEDS, collect_once, content_hash, snapshot_path

T1 = datetime(2026, 12, 1, 13, 0, 0, tzinfo=timezone.utc)
T2 = datetime(2026, 12, 1, 13, 1, 0, tzinfo=timezone.utc)


def fake_fetch(bodies):
    """Return a fetch function that serves bytes (or raises) per feed path."""

    def fetch(url):
        for feed, path in FEEDS.items():
            if path + "?" in url:
                body = bodies[feed]
                if isinstance(body, Exception):
                    raise body
                return body
        raise AssertionError(f"unexpected url {url}")

    return fetch


def same_for_all(body):
    return {feed: body for feed in FEEDS}


def statuses(rows):
    return {row["feed"]: row["status"] for row in rows}


def test_new_content_is_saved_as_gzip(tmp_path):
    rows = collect_once(tmp_path, fetch=fake_fetch(same_for_all(b"abc")), now=T1)
    assert set(statuses(rows).values()) == {"saved"}
    path = snapshot_path(tmp_path, "trip_updates", T1)
    assert path.name == "130000.pb.gz"
    assert path.parent.name == "2026-12-01"
    assert gzip.decompress(path.read_bytes()) == b"abc"  # stored exactly as received


def test_unchanged_content_is_not_saved_again(tmp_path):
    collect_once(tmp_path, fetch=fake_fetch(same_for_all(b"abc")), now=T1)
    bodies = same_for_all(b"abc") | {"alerts": b"new alert"}
    rows = collect_once(tmp_path, fetch=fake_fetch(bodies), now=T2)
    assert statuses(rows)["trip_updates"] == "unchanged"
    assert statuses(rows)["alerts"] == "saved"
    assert not snapshot_path(tmp_path, "trip_updates", T2).exists()


def test_one_failing_feed_does_not_stop_the_others(tmp_path):
    bodies = same_for_all(b"abc") | {"vehicle_positions": TimeoutError("timed out")}
    rows = collect_once(tmp_path, fetch=fake_fetch(bodies), now=T1)
    assert statuses(rows)["vehicle_positions"] == "error"
    assert statuses(rows)["trip_updates"] == "saved"
    error_row = next(r for r in rows if r["feed"] == "vehicle_positions")
    assert "TimeoutError" in error_row["error"]


def test_feed_is_saved_again_after_an_error(tmp_path):
    # An error must not change the remembered hash
    collect_once(tmp_path, fetch=fake_fetch(same_for_all(b"abc")), now=T1)
    collect_once(tmp_path, fetch=fake_fetch(same_for_all(OSError("down"))), now=T2)
    T3 = datetime(2026, 12, 1, 13, 2, 0, tzinfo=timezone.utc)
    rows = collect_once(tmp_path, fetch=fake_fetch(same_for_all(b"abc")), now=T3)
    assert set(statuses(rows).values()) == {"unchanged"}


def test_low_disk_stops_writing(tmp_path):
    rows = collect_once(
        tmp_path, fetch=fake_fetch(same_for_all(b"abc")), now=T1, min_free_bytes=10**18
    )
    assert set(statuses(rows).values()) == {"disk_full"}
    assert not (tmp_path / "raw").exists()


def test_every_fetch_is_logged(tmp_path):
    collect_once(tmp_path, fetch=fake_fetch(same_for_all(b"abc")), now=T1)
    collect_once(tmp_path, fetch=fake_fetch(same_for_all(b"abc")), now=T2)
    with (tmp_path / "log" / "2026-12-01.csv").open() as f:
        log = list(csv.DictReader(f))
    assert len(log) == 2 * len(FEEDS)
    assert log[0]["fetched_at"] == "2026-12-01T13:00:00+00:00"
    assert log[0]["bytes"] == "3"


def feed_message(header, entities):
    """Minimal FeedMessage bytes: field 1 = header, then the entity bytes."""
    return b"\x0a" + bytes([len(header)]) + header + entities


def test_header_change_alone_is_unchanged():
    a = feed_message(b"timestamp=1", b"entity-bytes")
    b = feed_message(b"timestamp=2", b"entity-bytes")
    c = feed_message(b"timestamp=2", b"other-entity")
    assert content_hash(a) == content_hash(b)
    assert content_hash(a) != content_hash(c)


def test_body_without_header_is_hashed_whole():
    assert content_hash(b"abc") != content_hash(b"abd")
    assert content_hash(b"\x0a\xff") == content_hash(b"\x0a\xff")  # broken length: no crash
