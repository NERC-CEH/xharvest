"""Survey every current ICOS ETC L2 archive, for `docs/datasets/icos-etc/data.md`.

Run through `just survey-icos`, or by hand from the repository root:

    uv run python scripts/survey_icos.py [CACHE]

It reads, from each station's current archive on the ICOS Carbon Portal, only
the files `xharvest.icos_etc.standardise` reads: the ancillary file, the site
metadata, the variable dictionary and the controlled vocabulary. Archives are
5-330 MB, so the files are read by HTTP range requests rather than downloading
whole archives; a full survey reads about 60 MB, in a few minutes. Files go to
`CACHE` (default `.cache/icos-survey`), one directory per station, and are read
again only when the portal's SHA-256 for the archive changes.

It then prints, as markdown, every figure `data.md` gives, section by section,
running the standardisation's own nodes on each archive where they apply. When
a figure printed here differs from `data.md`, the provider has revised its data,
or `data.md` is out of date.
"""

import collections
import csv
import hashlib
import io
import json
import re
import statistics
import sys
import zipfile
from pathlib import Path

import httpx
import numpy as np

from xharvest.fluxnet import _bif
from xharvest.icos_etc import _pipeline as pl
from xharvest.icoscp import _portal as portal
from xharvest.icoscp.etc_l2 import archives

MEMBERS = {
    "ancillary": r"_ANCILLARY_(INTERIM_)?L2\.csv$",
    "site_info": r"_SITEINFO_(INTERIM_)?L2\.csv$",
    "dictionary": r"^BIF_Ancillary_Variables\.csv$",
    "vocabulary": r"^BIF_ControlledVocabulary\.csv$",
}


class RangeReader(io.RawIOBase):
    """A seekable file over a portal data object, read by HTTP range requests.

    Every request goes through the licence link, which sets no lasting cookie.
    """

    def __init__(self, client: httpx.Client, object_uri: str):
        self.client = client
        self.params = {"ids": json.dumps([portal.object_id(object_uri)])}
        self.pos = 0
        response = self._get(0, 0)
        self.size = int(response.headers["content-range"].rsplit("/", 1)[1])

    def _get(self, start: int, end: int) -> httpx.Response:
        response = self.client.get(
            f"{portal.DATA_URL}/licence_accept",
            params=self.params,
            headers={"Range": f"bytes={start}-{end}"},
            follow_redirects=True,
        )
        if response.status_code != 206:
            raise RuntimeError(f"expected a partial response, got {response}")
        return response

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.pos

    def seek(self, offset: int, whence: int = 0) -> int:
        self.pos = {0: offset, 1: self.pos + offset, 2: self.size + offset}[whence]
        return self.pos

    def readinto(self, buffer) -> int:
        if self.pos >= self.size or not len(buffer):
            return 0
        end = min(self.pos + len(buffer), self.size) - 1
        content = self._get(self.pos, end).content
        buffer[: len(content)] = content
        self.pos += len(content)
        return len(content)


def fetch(cache: Path) -> dict[str, Path]:
    """Read each current archive's files into `cache`; return station dirs."""
    found = {}
    with httpx.Client(timeout=120) as client:
        for station in archives(client=client):
            directory = cache / station.id
            found[station.id] = directory
            stamp = directory / "sha256.txt"
            if stamp.exists() and stamp.read_text() == station.sha256:
                continue
            directory.mkdir(parents=True, exist_ok=True)
            for old in directory.iterdir():
                old.unlink()
            reader = io.BufferedReader(RangeReader(client, station.object_uri), 1 << 20)
            with zipfile.ZipFile(reader) as archive:
                for key, pattern in MEMBERS.items():
                    names = [n for n in archive.namelist() if re.search(pattern, n)]
                    if len(names) == 1:
                        (directory / f"{key}.csv").write_bytes(archive.read(names[0]))
            stamp.write_text(station.sha256)
            print(f"read {station.id}", file=sys.stderr)
    return found


def _rows(text: str) -> list[list[str]]:
    return [row for row in csv.reader(io.StringIO(text)) if len(row) >= 5][1:]


def _md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def report(found: dict[str, Path]) -> None:
    """Print every figure `data.md` gives."""
    have = {s: d for s, d in found.items() if (d / "ancillary.csv").exists()}
    texts = {
        d: pl.ArchiveText(
            *(_bif.decode((d / f"{key}.csv").read_bytes()) for key in MEMBERS)
        )
        for d in have.values()
    }
    station = {d: s for s, d in have.items()}
    raw = pl.entries(texts)
    kept = pl.kept_entries(raw)
    split = pl.split_biomass(kept)
    dictionaries = pl.dictionaries(texts)
    vocabularies = pl.vocabularies(texts)
    normalised = pl.vocabulary_entries(split, dictionaries, vocabularies)
    rows = {d: _rows(t.ancillary) for d, t in texts.items()}

    print("## Coverage\n")
    print(f"- Current ETC L2 archives: {len(found)}")
    print(f"- With an ancillary file: {len(have)}")
    print(f"- Without: {', '.join(sorted(set(found) - set(have)))}")
    periods = pl.periods(kept)
    for group in pl.GROUPS:
        present = sum(bool(raw[d].get(f"GRP_{group}")) for d in texts)
        days = [
            len(set(time[~np.isnat(time)].astype("datetime64[D]")))
            for time in (periods[d][group][0] for d in texts)
            if len(time)
        ]
        print(
            f"- `GRP_{group}`: {present} stations, {len(days)} with values; "
            f"measurement days per station median {statistics.median(days):g}, "
            f"{min(days)}-{max(days)}"
        )
    empty = sorted(
        f"{station[d]} {g}"
        for d in texts
        for g in pl.GROUPS
        if raw[d].get(f"GRP_{g}") and not kept[d][g]
    )
    print(f"- A group present with no values: {', '.join(empty) or 'none'}")
    others = collections.Counter(
        g for d in texts for g in raw[d] if g.removeprefix("GRP_") not in pl.GROUPS
    )
    print(
        "- Other groups, by stations:",
        ", ".join(f"{g} {n}" for g, n in others.most_common()),
    )

    print("\n## Telling records apart\n")
    combos = collections.Counter(
        (
            station[d],
            (e.get("LAI_DATE") or e.get("LAI_DATE_START") or "")[:8],
            e.get("LAI_TYPE"),
            e.get("LAI_CANOPY_TYPE"),
            e.get("LAI_STATISTIC"),
        )
        for d in texts
        for e in kept[d]["LAI"]
        if not e.get("LAI_SPP")
    )
    repeated = sum(n > 1 for n in combos.values())
    print(
        f"- LAI records without a species: {repeated} of {len(combos)} combinations "
        "of station, date, type, canopy and statistic have more than one record"
    )
    sto = [
        (e.get("LAI"), e.get("LAI_APPROACH"))
        for d in texts
        if station[d] == "SE-Sto"
        for e in kept[d]["LAI"]
        if e.get("LAI_DATE", "").startswith("20230615")
        and not e.get("LAI_SPP")
        and (e.get("LAI_TYPE"), e.get("LAI_CANOPY_TYPE"), e.get("LAI_STATISTIC"))
        == ("GAI", "Overstory", "Mean")
    ]
    print("- SE-Sto, 2023-06-15, GAI Overstory Mean, no species:")
    for value, approach in sto:
        print(f"  - {value}: {approach[:60]}...")
    vocabularies_seen = {_md5(d / "vocabulary.csv") for d in found.values()}
    print(
        f"- Distinct controlled vocabularies, of {len(found)}: {len(vocabularies_seen)}"
    )
    before = _off_list(split, dictionaries, vocabularies)
    after = _off_list(normalised, dictionaries, vocabularies)
    print("- List qualifier values outside the vocabulary, as written:")
    for (name, value), n in before.most_common():
        print(f"  - `{name}` `{value}`: {n}")
    print("- After `vocabulary_entries`:")
    for (name, value), n in after.most_common():
        print(f"  - `{name}` `{value}`: {n}")

    print("\n## Dates\n")
    lengths = collections.Counter(
        len(e[k])
        for d in texts
        for es in kept[d].values()
        for e in es
        for k in e
        if k.endswith("_DATE") and e[k].isdigit()
    )
    print(
        "- `*_DATE` values by length:",
        ", ".join(f"{n} digits {c}" for n, c in sorted(lengths.items())),
    )

    print("\n### Time zone\n")
    offsets = collections.Counter()
    changes, comments = [], {}
    for s, d in sorted(found.items()):
        site_info = _bif.decode((d / "site_info.csv").read_bytes())
        groups = _bif.entries(site_info).get("GRP_UTC_OFFSET", [])
        offsets.update({e.get("UTC_OFFSET", "").lstrip("+") for e in groups})
        for e in groups:
            if e.get("UTC_OFFSET_DATE_START"):
                changes.append(f"{s} from {e['UTC_OFFSET_DATE_START']}")
            if e.get("UTC_OFFSET_COMMENT"):
                comments[s] = f"{e.get('UTC_OFFSET')}: {e['UTC_OFFSET_COMMENT']}"
    print(
        f"- `UTC_OFFSET`, by stations giving it, of {len(found)}:",
        ", ".join(f"{o} {n}" for o, n in sorted(offsets.items())),
    )
    print(f"- Comments: {comments}")
    print(f"- With `UTC_OFFSET_DATE_START`: {', '.join(changes)}")
    timed = collections.Counter()
    records = set()
    by_station = collections.defaultdict(collections.Counter)
    for d in texts:
        for group, es in kept[d].items():
            for i, e in enumerate(es):
                for k, v in e.items():
                    if pl._DATE.search(k) and re.fullmatch(r"\d{12}(\d\d)?", v):
                        timed[v[8:12]] += 1
                        records.add((d, group, i))
                        by_station[station[d]][v[8:12]] += 1
    print(
        f"- Dates with a time: {sum(timed.values())}, in {len(records)} records "
        f"from {len(by_station)} stations; {timed['1200']} at 12:00, "
        f"{sum(n for t, n in timed.items() if t.endswith('00'))} on the hour"
    )
    for s, c in sorted(by_station.items(), key=lambda x: -x[1].total())[:3]:
        print(f"  - {s}: {c.total()}, most often {c.most_common(1)[0]}")

    print("\n## Units\n")
    units = collections.Counter()
    unit_stations = collections.defaultdict(collections.Counter)
    for d in texts:
        for e in kept[d]["BIOMASS"]:
            units[e.get("BIOMASS_UNIT", "")] += 1
            unit_stations[e.get("BIOMASS_UNIT", "")][station[d]] += 1
    print(f"- Biomass records by unit: {dict(units)}")
    for unit, c in unit_stations.items():
        if len(c) < 10:
            print(f"  - `{unit}`: {dict(c.most_common())}")
    dictionaries_seen = {_md5(d / "dictionary.csv") for d in found.values()}
    print(
        f"- Distinct variable dictionaries, of {len(found)}: {len(dictionaries_seen)}"
    )
    commas = [
        (station[d], r[3], r[4])
        for d in texts
        for r in rows[d]
        if r[3] in {n for ns in pl.GROUPS.values() for n in ns} and "," in r[4]
    ]
    print(f"- Values with a comma: {commas}")


def _off_list(entries, dictionaries, vocabularies) -> collections.Counter:
    off = collections.Counter()
    for d, groups in entries.items():
        for es in groups.values():
            for e in es:
                for k, v in e.items():
                    unit = dictionaries[d].get(k, pl.Entry("", "")).unit
                    match = pl._LIST.match(unit)
                    if match and v not in vocabularies[d].get(match[1], []):
                        off[k, v] += 1
    return off


def main() -> None:
    cache = Path(sys.argv[1] if len(sys.argv) > 1 else ".cache/icos-survey")
    report(fetch(cache))


if __name__ == "__main__":
    main()
