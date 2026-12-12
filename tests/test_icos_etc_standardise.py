import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pytest
import xarray as xr

from xharvest.errors import ProviderError
from xharvest.icos_etc import GROUPS, VARIABLES, standardise, to_netcdf
from xharvest.icos_etc import _pipeline as pl
from xharvest.provenance import sidecar_path


def _by_site(paths):
    return {p.name.split("_")[1]: p for p in paths}


def _raw_entries(path):
    """The archive's ancillary entries, read independently of the pipeline."""
    with zipfile.ZipFile(path) as archive:
        (name,) = [n for n in archive.namelist() if "_ANCILLARY_" in n]
        text = archive.read(name).decode("utf-8")
    entries = defaultdict(dict)
    for row in csv.DictReader(io.StringIO(text)):
        entries[row["VARIABLE_GROUP"], row["GROUP_ID"]][row["VARIABLE"]] = row[
            "DATAVALUE"
        ]
    return entries


def _without_ancillary_rows(text, keep):
    rows = list(csv.reader(io.StringIO(text)))
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(
        [rows[0], *(r for r in rows[1:] if keep(r))]
    )
    return out.getvalue()


@pytest.mark.parametrize("group", GROUPS)
def test_each_group_is_records_holding_its_values(icos_etc_raw, group):
    ds = standardise(icos_etc_raw, group)
    assert set(ds.dims) == {"record", "nv"}
    assert set(ds.data_vars) == set(VARIABLES[group]) == set(GROUPS[group])
    for name in ["site", "site_name", "lat", "lon", "time", "time_bounds"]:
        assert name in ds.coords


def test_every_entry_with_a_value_is_one_record(icos_etc_raw):
    for path in icos_etc_raw:
        site = path.name.split("_")[1]
        raw = _raw_entries(path)
        for group, names in GROUPS.items():
            expected = [
                e
                for (g, _), e in raw.items()
                if g == f"GRP_{group}"
                and any(e.get(n, "") for n in names if n != "BIOMASS_C")
            ]
            ds = standardise(icos_etc_raw, group)
            assert int((ds.site == site).sum()) == len(expected), (site, group)


def test_values_are_the_archives_own(icos_etc_raw):
    har = _by_site(icos_etc_raw)["DE-Har"]
    clay = sorted(
        float(e["SOIL_TEX_CLAY"])
        for (g, _), e in _raw_entries(har).items()
        if g == "GRP_SOIL_TEX" and e.get("SOIL_TEX_CLAY")
    )
    ds = standardise(icos_etc_raw, "SOIL_TEX")
    found = ds.SOIL_TEX_CLAY.where(ds.site == "DE-Har", drop=True).values
    assert sorted(found[~np.isnan(found)]) == clay


def test_qualifiers_are_coordinates_padded_across_stations(icos_etc_raw):
    ds = standardise(icos_etc_raw, "LAI")
    assert set(np.unique(ds.LAI_TYPE)) >= {"GAI"}
    assert ds.LAI_STATISTIC_NUMBER.dtype.kind == "f"
    assert ds.LAI_TYPE.dtype.kind == "U"
    # A qualifier only one station gives is empty at the other's records.
    vegtype = ds.LAI_VEGTYPE.where(ds.site == "UK-AMo", drop=True)
    assert set(np.unique(vegtype)) == {""}


def test_soil_depths_are_numbers_in_cm(icos_etc_raw):
    ds = standardise(icos_etc_raw, "SOIL_TEX")
    assert ds.SOIL_TEX_PROFILE_MIN.dtype.kind == "f"
    assert ds.SOIL_TEX_PROFILE_MIN.attrs["units"] == "cm"


def test_variable_attributes(icos_etc_raw):
    ds = standardise(icos_etc_raw, "SOIL_TEX")
    assert ds.SOIL_TEX_CLAY.attrs == {
        "units": "%",
        "provider_units": "%",
        "description": "Clay content",
    }
    assert ds.SOIL_TEX_FIELD_CAP.attrs["provider_units"] == "%vol"
    assert ds.SOIL_TEX_FIELD_CAP.attrs["units"] == "%"
    biomass = standardise(icos_etc_raw, "BIOMASS").BIOMASS
    assert biomass.attrs["units"] == "kg m-2"
    assert biomass.attrs["provider_units"] == "kgDM m-2"
    carbon = standardise(icos_etc_raw, "BIOMASS").BIOMASS_C
    assert carbon.attrs["units"] == "g m-2"
    assert carbon.attrs["provider_units"] == "gC m-2"
    assert carbon.attrs["description"].endswith(", as carbon")
    stock = standardise(icos_etc_raw, "SOIL_STOCK").SOIL_STOCK_C_ORG
    assert stock.attrs["units"] == "g m-2"
    assert stock.attrs["provider_units"] == "g C m-2"


def test_global_attributes(icos_etc_raw):
    ds = standardise(icos_etc_raw, "LAI")
    assert ds.attrs["title"] == "ICOS ecosystem station ancillary data: LAI"
    assert "creativecommons.org/licenses/by/4.0" in ds.attrs["license"]
    assert ds.attrs["references"].count("ETC L2 ARCHIVE") == 3
    assert ds.attrs["history"].count("retrieved https://data.icos-cp.eu/") == 3
    assert ds.time.attrs["bounds"] == "time_bounds"


@pytest.mark.parametrize(
    ("value", "start", "end"),
    [
        ("2023", "2023-01-01", "2024-01-01"),
        ("202306", "2023-06-01", "2023-07-01"),
        ("20230615", "2023-06-15", "2023-06-16"),
        ("2023061512", "2023-06-15T12", "2023-06-15T13"),
        ("202306151230", "2023-06-15T12:30", "2023-06-15T12:30"),
        ("20230615123015", "2023-06-15T12:30:15", "2023-06-15T12:30:15"),
    ],
)
def test_a_date_names_the_period_its_precision_gives(value, start, end):
    assert pl._period(value) == (
        np.datetime64(start, "ns"),
        np.datetime64(end, "ns"),
    )


@pytest.mark.parametrize("value", ["", "-", "20231"])
def test_an_unreadable_date_is_nat(value):
    assert all(np.isnat(t) for t in pl._period(value))


def test_a_start_and_end_give_the_period(icos_etc_raw):
    entry = {"LAI": "1", "LAI_DATE_START": "202306", "LAI_DATE_END": "20230710"}
    path = Path("x.zip")
    ((time, start, end),) = pl.periods({path: {"LAI": [entry]}})[path].values()
    assert time[0] == np.datetime64("2023-06-01", "ns")
    assert start[0] == np.datetime64("2023-06-01", "ns")
    assert end[0] == np.datetime64("2023-07-11", "ns")


def _set_first_lai(rewrite_archive, path, dest, value):
    dest.parent.mkdir(exist_ok=True)
    done = []

    def change(text):
        rows = list(csv.reader(io.StringIO(text)))
        for row in rows[1:]:
            if row[3] == "LAI" and not done:
                row[4] = value
                done.append(row)
        out = io.StringIO()
        csv.writer(out, lineterminator="\n").writerows(rows)
        return out.getvalue()

    rewrite_archive(path, dest, "_ANCILLARY_", change)
    sidecar_path(dest).write_bytes(sidecar_path(path).read_bytes())
    return dest


def test_a_decimal_comma_is_read_as_a_point(icos_etc_raw, rewrite_archive, tmp_path):
    amo = _by_site(icos_etc_raw)["UK-AMo"]
    changed = _set_first_lai(rewrite_archive, amo, tmp_path / "x" / amo.name, "0,5")
    ds = standardise([changed], "LAI")
    assert 0.5 in ds.LAI.values


def test_a_value_that_is_not_a_number_raises(icos_etc_raw, rewrite_archive, tmp_path):
    amo = _by_site(icos_etc_raw)["UK-AMo"]
    changed = _set_first_lai(rewrite_archive, amo, tmp_path / "x" / amo.name, "n/a")
    with pytest.raises(ProviderError, match="'n/a'"):
        standardise([changed], "LAI")


def test_biomass_in_carbon_is_biomass_c(icos_etc_raw):
    ds = standardise(icos_etc_raw, "BIOMASS")
    carbon = ds.where(~np.isnan(ds.BIOMASS_C), drop=True)
    assert set(carbon.site.values) == {"FI-Kmp"}
    assert np.isnan(carbon.BIOMASS).all()
    assert (~np.isnan(ds.BIOMASS) ^ ~np.isnan(ds.BIOMASS_C)).all()


def test_carbon_biomass_is_its_own_variable(icos_etc_raw, rewrite_archive, tmp_path):
    amo = _by_site(icos_etc_raw)["UK-AMo"]
    before = standardise([amo], "BIOMASS")
    dest = tmp_path / "carbon" / amo.name
    dest.parent.mkdir()
    rewrite_archive(
        amo, dest, "_ANCILLARY_", lambda text: text.replace("kgDM m-2", "gC m-2", 1)
    )
    sidecar_path(dest).write_bytes(sidecar_path(amo).read_bytes())
    after = standardise([dest], "BIOMASS")
    assert after.sizes["record"] == before.sizes["record"]
    moved = np.flatnonzero(~np.isnan(after.BIOMASS_C.values))
    assert len(moved) == 1
    assert np.isnan(after.BIOMASS.values[moved[0]])
    assert after.BIOMASS_C.values[moved[0]] == before.BIOMASS.values[moved[0]]
    assert "BIOMASS_UNIT" not in after.coords


def test_an_unknown_biomass_unit_raises(icos_etc_raw, rewrite_archive, tmp_path):
    amo = _by_site(icos_etc_raw)["UK-AMo"]
    dest = tmp_path / "x" / amo.name
    dest.parent.mkdir()
    rewrite_archive(
        amo, dest, "_ANCILLARY_", lambda text: text.replace("kgDM m-2", "t ha-1", 1)
    )
    sidecar_path(dest).write_bytes(sidecar_path(amo).read_bytes())
    with pytest.raises(ProviderError, match="t ha-1"):
        standardise([dest], "BIOMASS")


def test_an_archive_without_ancillary_data_raises(
    icos_etc_raw, rewrite_archive, tmp_path
):
    amo = _by_site(icos_etc_raw)["UK-AMo"]
    (tmp_path / "x").mkdir()
    dest = rewrite_archive(
        amo, tmp_path / "x" / amo.name, "_ANCILLARY_", lambda _: None
    )
    sidecar_path(dest).write_bytes(sidecar_path(amo).read_bytes())
    with pytest.raises(ProviderError, match="_ANCILLARY_"):
        standardise([dest], "LAI")


def test_a_group_a_station_lacks_is_empty(icos_etc_raw):
    amo = _by_site(icos_etc_raw)["UK-AMo"]
    ds = standardise([amo], "SOIL_TEX")
    assert ds.sizes["record"] == 0
    assert set(ds.data_vars) == set(GROUPS["SOIL_TEX"])


def test_an_unknown_group_raises(icos_etc_raw):
    with pytest.raises(ValueError, match="unknown group 'GRP_LAI'"):
        standardise(icos_etc_raw, "GRP_LAI")


def test_archives_from_another_product_are_refused(icos_etc_raw):
    sidecar = sidecar_path(icos_etc_raw[0])
    body = json.loads(sidecar.read_text())
    body["service"] = "cosmos"
    sidecar.write_text(json.dumps(body))
    with pytest.raises(ValueError, match="only ETC L2 archives from icoscp"):
        standardise(icos_etc_raw, "LAI")


def test_sidecars_among_the_paths_are_skipped(icos_etc_raw):
    paths = [*icos_etc_raw, *(sidecar_path(p) for p in icos_etc_raw)]
    assert standardise(paths, "LAI").sizes == standardise(icos_etc_raw, "LAI").sizes
    with pytest.raises(ValueError, match="no ETC L2"):
        standardise([sidecar_path(icos_etc_raw[0])], "LAI")


def test_missing_sidecar_raises(icos_etc_raw):
    sidecar_path(icos_etc_raw[0]).unlink()
    with pytest.raises(FileNotFoundError):
        standardise(icos_etc_raw, "LAI")


@pytest.mark.parametrize("group", GROUPS)
def test_to_netcdf_round_trips(icos_etc_raw, tmp_path, group, monkeypatch):
    monkeypatch.setattr(
        "xharvest.icos_etc._pipeline.utc_now", lambda: "2026-01-01T00:00:00Z"
    )
    out = to_netcdf(icos_etc_raw, tmp_path / "out" / f"{group}.nc", group)
    expected = standardise(icos_etc_raw, group)
    with xr.open_dataset(out) as ds:
        xr.testing.assert_identical(ds.reset_coords(), expected.reset_coords())


def _rewrite_values(rewrite_archive, path, dest, changes):
    # Rewrite the first occurrence of each `(variable, old)` value to `new`.
    dest.parent.mkdir(exist_ok=True)
    pending = dict(changes)

    def change(text):
        rows = list(csv.reader(io.StringIO(text)))
        for row in rows[1:]:
            if (row[3], row[4]) in pending:
                row[4] = pending.pop((row[3], row[4]))
        assert not pending, pending
        out = io.StringIO()
        csv.writer(out, lineterminator="\n").writerows(rows)
        return out.getvalue()

    rewrite_archive(path, dest, "_ANCILLARY_", change)
    sidecar_path(dest).write_bytes(sidecar_path(path).read_bytes())
    return dest


@pytest.mark.parametrize(
    ("group", "name", "term", "written", "expected"),
    [
        ("BIOMASS", "BIOMASS_ORGAN", "Total AG", "total AG", "Total AG"),
        ("BIOMASS", "BIOMASS_ORGAN", "Total AG", "Total aboveground", "Total AG"),
        ("BIOMASS", "BIOMASS_ORGAN", "Total AG", "Fine Wood", "Fine Wood"),
        ("BIOMASS", "BIOMASS_VEGTYPE", "Evergreen Tree", "Herb", "Herb / Forb"),
        (
            "SOIL_TEX",
            "SOIL_TEX_PROFILE_ZERO_REF",
            "Top of surface",
            "Top of Surface",
            "Top of surface",
        ),
    ],
)
def test_list_qualifiers_take_the_vocabularys_terms(
    icos_etc_raw, rewrite_archive, tmp_path, group, name, term, written, expected
):
    har = _by_site(icos_etc_raw)["DE-Har"]
    dest = _rewrite_values(
        rewrite_archive, har, tmp_path / "x" / har.name, {(name, term): written}
    )
    before = Counter(standardise([har], group)[name].values)
    after = Counter(standardise([dest], group)[name].values)
    before[term] -= 1
    before[expected] += 1
    assert +after == +before


def test_free_text_qualifiers_are_kept_as_written(
    icos_etc_raw, rewrite_archive, tmp_path
):
    amo = _by_site(icos_etc_raw)["UK-AMo"]
    raw = _raw_entries(amo)
    approach = next(
        e["LAI_APPROACH"] for (g, _), e in raw.items() if e.get("LAI_APPROACH")
    )
    dest = _rewrite_values(
        rewrite_archive,
        amo,
        tmp_path / "x" / amo.name,
        {("LAI_APPROACH", approach): "total AG"},
    )
    assert "total AG" in standardise([dest], "LAI").LAI_APPROACH.values
