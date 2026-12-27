"""GHCN-Daily station files, pinned by the rows the items use (Phase 5, decisions 0012 and 0028).

uv run python -m earthgym.heat.data   # about 1.5 MB a station over anonymous HTTPS, to data/heat/

NOAA rewrites the station files as days are added, so a file's own sha256 changes within a day.
Each pin is the sha256 of the station's TMAX rows from 2015 to 2024, the seasons of the items, and
a newer file passes as long as those rows are the same. The files come from NOAA's public bucket
on AWS, where NOAA's Open Data Dissemination program publishes GHCN-Daily under CC0-1.0
(https://registry.opendata.aws/noaa-ghcn/), or, failing that, from NCEI, whose pages name no
licence. Cite GHCN-Daily, doi:10.7289/V5D21VHZ (docs/radar.md).
"""

import argparse
import contextlib
import csv
import gzip
import hashlib
import io
import urllib.request
import zlib
from http.client import HTTPException
from pathlib import Path

SOURCES = (  # the same file format at both
    "https://noaa-ghcn-pds.s3.amazonaws.com/csv.gz/by_station/{station}.csv.gz",
    "https://www.ncei.noaa.gov/pub/data/ghcn/daily/by_station/{station}.csv.gz",
)
ROOT = Path("data/heat")
FIRST, LAST = "20150101", "20241231"  # the days a pin covers, and the only ones read
STATIONS = {  # station: content_sha256 of the file fetched on 2026-11-01
    # Phoenix Sky Harbor
    "USW00023183": "dd68c4647653f09cd7b7bb9cba923401b6593d3677268d748c4f867e6824699f",
    # Tempe ASU
    "USC00028499": "3fb39d942aa5e16b26ae94a5fecd5f415cc1bd58fd642ce24c108678353c98b9",
    # Scottsdale Municipal Airport
    "USW00003192": "9220b4b24222aee194038e155f8ca92c0a02bd2c02411471032fe5ec659ec876",
    # Phoenix Deer Valley Municipal Airport
    "USW00003184": "21cf5f30cfedc74453d8bb7a559c240b93be1dadea09366bf549ddba36c844c2",
}
COLUMNS = 8  # ID, date, element, value, measurement, quality and source flag, observation time
UNREADABLE = (  # no answer, a body cut short, no whole gzip file, or no table of COLUMNS
    OSError,
    HTTPException,
    EOFError,
    zlib.error,
    csv.Error,
    ValueError,
)


def _tmax(raw: bytes) -> list[list[str]]:
    """A station file's TMAX rows from FIRST to LAST, by date."""
    rows = list(csv.reader(io.StringIO(gzip.decompress(raw).decode("utf-8")), strict=True))
    if any(len(row) != COLUMNS for row in rows):
        raise ValueError(f"a row without {COLUMNS} columns")
    return sorted(row for row in rows if row[2] == "TMAX" and FIRST <= row[1] <= LAST)


def content_sha256(raw: bytes) -> str:
    """The sha256 of those rows, one line each: every column but the observation time, which is
    neither the value nor a flag."""
    return hashlib.sha256("".join(",".join(r[:7]) + "\n" for r in _tmax(raw)).encode()).hexdigest()


def fetch(station: str = "USW00023183", root: Path = ROOT, opener=urllib.request.urlopen) -> Path:
    """A station file whose pinned rows match: the copy on disk, or else the first source that
    serves one. A damaged copy or answer only sends it on to the next. Raises if none matches."""
    pinned = STATIONS[station]
    path = root / f"{station}.csv.gz"
    with contextlib.suppress(*UNREADABLE):
        if path.exists() and content_sha256(path.read_bytes()) == pinned:
            return path
    failures = []
    for source in SOURCES:
        url = source.format(station=station)
        try:
            with opener(url, timeout=300) as response:
                raw = response.read()
            got = content_sha256(raw)
        except UNREADABLE as error:
            failures.append(f"{url}: {error!r}")
            continue
        if got == pinned:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            return path
        failures.append(f"{url}: other rows, sha256 {got}")
    raise ValueError(f"no source serves the pinned rows of {station}: " + "; ".join(failures))


def read(path: Path) -> dict[str, int]:
    """TMAX by date (YYYYMMDD) in tenths of a degree C over the pinned days, without
    quality-flagged values."""
    return {row[1]: int(row[3]) for row in _tmax(path.read_bytes()) if not row[5].strip()}


def main() -> None:
    argparse.ArgumentParser(description="Fetch the pinned GHCN-Daily station files.").parse_args()
    for station in STATIONS:
        print(f"kept {fetch(station)}")


if __name__ == "__main__":
    main()
