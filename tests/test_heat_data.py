import gzip
import io
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import URLError

import pytest

from earthgym.heat import data, items, policy

ROWS = (
    "USW00023183,20230719,TMAX,483,,,W,\n"  # 119 F
    "USW00023183,20230719,TMIN,294,,,W,\n"
    "USW00023183,20230720,TMAX,433,,,W,\n"  # 110 F
    "USW00023183,20230721,TMAX,450,,X,W,\n"  # a quality flag: dropped
)
ELSEWHERE = (  # what a later build may add or change without touching the items
    "USW00023183,20141231,TMAX,200,,,W,\n"
    "USW00023183,20230719,TMIN,295,,,W,\n"
    "USW00023183,20250101,TMAX,210,,,W,\n"
)


class Body(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def serving(payloads, calls):
    """An opener that answers each request with the next payload, or raises it."""
    queue = iter(payloads)

    def opener(url, timeout):
        calls.append(url)
        payload = next(queue)
        if isinstance(payload, Exception):
            raise payload
        return Body(payload)

    return opener


def pack(text):
    return gzip.compress(text.encode(), mtime=0)


def test_the_pin_covers_the_tmax_rows_of_2015_to_2024_and_nothing_else():
    pin = data.content_sha256(pack(ROWS))
    assert pin == data.content_sha256(pack(ROWS + ELSEWHERE))  # a day appended, another element
    assert pin == data.content_sha256(pack("".join(reversed(ROWS.splitlines(True)))))  # any order
    for old, new in (
        ("TMAX,483,,,W", "TMAX,489,,,W"),  # the value
        ("TMAX,483,,,W", "TMAX,483,H,,W"),  # the measurement flag
        ("TMAX,483,,,W", "TMAX,483,,X,W"),  # the quality flag
        ("TMAX,483,,,W", "TMAX,483,,,X"),  # the source flag
        ("20230720,TMAX", "20230722,TMAX"),  # the date
        ("USW00023183,20230719,TMAX,483,,,W,\n", ""),  # a row lost
    ):
        assert data.content_sha256(pack(ROWS.replace(old, new))) != pin, new


def test_the_pinned_window_holds_every_day_the_items_use():
    days = [day for year in items.SEASONS for day in policy.window(year)]
    assert min(days) >= data.FIRST and max(days) <= data.LAST


def test_fetch_reads_noaas_public_bucket_and_keeps_a_file_whose_rows_match(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setitem(data.STATIONS, "X", data.content_sha256(pack(ROWS)))
    newer = pack(ROWS + ELSEWHERE)
    path = data.fetch("X", root=tmp_path, opener=serving([newer], calls))
    assert path.read_bytes() == newer
    assert calls == ["https://noaa-ghcn-pds.s3.amazonaws.com/csv.gz/by_station/X.csv.gz"]
    data.fetch("X", root=tmp_path, opener=serving([], calls))  # a good copy stays
    assert len(calls) == 1


def test_fetch_falls_back_to_ncei_and_refuses_rows_that_differ(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setitem(data.STATIONS, "X", data.content_sha256(pack(ROWS)))
    changed = pack(ROWS.replace("483", "489"))
    for bad in (URLError("down"), b"<html>not a gzip file", pack(ROWS)[:-12], changed):
        with pytest.raises(ValueError, match="no source serves the pinned rows"):
            data.fetch("X", root=tmp_path, opener=serving([bad, bad], calls))
        assert not (tmp_path / "X.csv.gz").exists()
    path = data.fetch("X", root=tmp_path, opener=serving([changed, pack(ROWS)], calls))
    assert path.read_bytes() == pack(ROWS)
    assert calls[-1] == "https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_station/X.csv.gz"


DAMAGED = {
    "cut short": IncompleteRead(b"abc", 100),
    "blank row": pack(ROWS + "\n"),
    "short row": pack(ROWS + "USW00023183,20250101\n"),
    "long row": pack(ROWS + "USW00023183,20250101,TMAX,440,,,W,0700,9\n"),
    "not text": gzip.compress(b"\xff\xfe\x00", mtime=0),
    "bad quoting": pack(ROWS + 'USW00023183,20250101,TMAX,440,,,W,"0700"oops\n'),
    "open quote": pack(ROWS + 'USW00023183,20250101,TMAX,440,,,W,"0700\n'),
    "endless field": pack(ROWS + '"' + "9" * 200_000 + "\n"),
}


@pytest.mark.parametrize("kind", DAMAGED)
def test_a_damaged_answer_is_that_sources_failure_alone(kind, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setitem(data.STATIONS, "X", data.content_sha256(pack(ROWS)))
    path = data.fetch("X", root=tmp_path, opener=serving([DAMAGED[kind], pack(ROWS)], calls))
    assert path.read_bytes() == pack(ROWS) and len(calls) == 2


@pytest.mark.parametrize(
    "copy",
    [b"not a gzip file", pack(ROWS)[:-12], pack(ROWS + "\n"), b""],
    ids=["not gzip", "cut short", "blank row", "empty"],
)
def test_a_damaged_copy_on_disk_is_fetched_again(copy, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setitem(data.STATIONS, "X", data.content_sha256(pack(ROWS)))
    (tmp_path / "X.csv.gz").write_bytes(copy)
    path = data.fetch("X", root=tmp_path, opener=serving([pack(ROWS)], calls))
    assert path.read_bytes() == pack(ROWS) and len(calls) == 1


def test_read_keeps_tmax_by_date_and_drops_quality_flagged_values(tmp_path):
    path = tmp_path / "s.csv.gz"
    path.write_bytes(pack(ROWS))
    assert data.read(path) == {"20230719": 483, "20230720": 433}


def test_read_gives_only_the_days_the_pin_covers(tmp_path):
    path = tmp_path / "s.csv.gz"
    path.write_bytes(pack(ROWS + ELSEWHERE))
    assert data.read(path) == {"20230719": 483, "20230720": 433}


def test_the_weekly_heat_job_has_no_way_to_pass_without_checking():
    job = Path(".github/workflows/reproduce.yml").read_text("utf-8").split("\n  heat:\n")[1]
    for escape in ("if:", "if !", "||", "continue-on-error", "::warning"):
        assert escape not in job, escape
    assert "earthgym.heat.data" in job and "tests/test_heat_items_data.py" in job
