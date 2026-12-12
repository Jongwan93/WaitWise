# tests/test_gtfs_update.py

"""Tests for keeping the GTFS up to date (src/transit/gtfs_update.py)."""

import zipfile
from datetime import date

import pytest

from src.transit.gtfs_update import active_feed, read_feed_info, update
from tests.test_gtfs import FILES


def make_zip(path, version, start, end, files=FILES):
    feed_info = (
        "feed_publisher_name,feed_publisher_url,feed_lang,feed_start_date,feed_end_date,feed_version\n"
        f"TTC,https://www.ttc.ca,en,{start},{end},{version}\n"
    )
    with zipfile.ZipFile(path, "w") as zf:
        for name, text in files.items():
            zf.writestr(name, feed_info if name == "feed_info.txt" else text)


class Portal:
    """Fake open data portal serving one GTFS zip at a time."""

    def __init__(self, tmp_path):
        self.tmp_path = tmp_path
        self.downloads = 0
        self.publish("S1", "20261101", "20261219", "2026-11-04T19:51:45")

    def publish(self, version, start, end, last_modified):
        self.zip = self.tmp_path / f"portal_{version}_{last_modified[:10]}.zip"
        make_zip(self.zip, version, start, end)
        self.last_modified = last_modified

    def fetch_json(self, url):
        assert "merged-gtfs-ttc-routes-and-schedules" in url
        return {"result": {"resources": [
            {"name": "Complete GTFS", "url": "https://example/x.zip",
             "last_modified": self.last_modified},
        ]}}

    def download(self, url, dest):
        self.downloads += 1
        dest.write_bytes(self.zip.read_bytes())


@pytest.fixture
def portal(tmp_path):
    return Portal(tmp_path)


def run(portal, data_dir, today=date(2026, 12, 1)):
    return update(data_dir, fetch_json=portal.fetch_json, download=portal.download, today=today)


def test_first_run_downloads_and_builds(portal, tmp_path):
    data_dir = tmp_path / "gtfs"
    summary = run(portal, data_dir)
    assert summary["status"] == "new"
    assert summary["built"] == ["S1"]
    assert (data_dir / "zips" / "S1.zip").exists()
    assert (data_dir / "feeds" / "S1.sqlite").exists()


def test_nothing_new_means_no_download(portal, tmp_path):
    data_dir = tmp_path / "gtfs"
    run(portal, data_dir)
    summary = run(portal, data_dir)
    assert summary["status"] == "unchanged"
    assert summary["built"] == []
    assert portal.downloads == 1


def test_republished_same_version_is_not_duplicated(portal, tmp_path):
    data_dir = tmp_path / "gtfs"
    run(portal, data_dir)
    portal.publish("S1", "20261101", "20261219", "2026-11-05T08:00:00")
    assert run(portal, data_dir)["status"] == "same_version"
    assert len(list((data_dir / "zips").glob("*.zip"))) == 1


def test_next_version_takes_over_from_its_start_date(portal, tmp_path):
    data_dir = tmp_path / "gtfs"
    run(portal, data_dir)
    # Published on 12-15, starts 12-20
    portal.publish("S2", "20261220", "20270131", "2026-12-15T10:00:00")
    run(portal, data_dir, today=date(2026, 12, 15))

    assert active_feed(data_dir, date(2026, 12, 19))[0]["version"] == "S1"
    assert active_feed(data_dir, date(2026, 12, 20))[0]["version"] == "S2"


def test_late_schedule_is_flagged_stale(portal, tmp_path):
    data_dir = tmp_path / "gtfs"
    run(portal, data_dir)
    feed, stale = active_feed(data_dir, date(2026, 12, 22))  # S1 ended 12-19
    assert feed["version"] == "S1"
    assert stale


def test_ended_database_is_removed_but_zip_kept(portal, tmp_path):
    data_dir = tmp_path / "gtfs"
    run(portal, data_dir)
    portal.publish("S2", "20261220", "20270131", "2026-12-15T10:00:00")
    summary = run(portal, data_dir, today=date(2026, 12, 21))
    assert summary["pruned"] == ["S1"]
    assert not (data_dir / "feeds" / "S1.sqlite").exists()
    assert (data_dir / "zips" / "S1.zip").exists()


def test_broken_zip_is_rejected(portal, tmp_path):
    files = {k: v for k, v in FILES.items() if k != "stop_times.txt"}
    make_zip(portal.zip, "S9", "20261101", "20261219", files=files)
    with pytest.raises(ValueError, match="stop_times.txt"):
        run(portal, tmp_path / "gtfs")
    assert not (tmp_path / "gtfs" / "zips" / "S9.zip").exists()


def test_read_feed_info(tmp_path):
    make_zip(tmp_path / "a.zip", "S5", "20261101", "20261219")
    assert read_feed_info(tmp_path / "a.zip") == {
        "version": "S5", "start_date": "20261101", "end_date": "20261219",
    }
