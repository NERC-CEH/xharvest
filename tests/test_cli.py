import importlib
import re
from contextlib import nullcontext
from datetime import date, datetime

import pytest
import xarray as xr
from typer.testing import CliRunner

from xharvest._kinds import DATASETS, SERVICES
from xharvest.cli import main
from xharvest.cli._sources import fetch_command
from xharvest.cli.app import app
from xharvest.cli.cosmos import _date_or_datetime
from xharvest.cosmos import _fetch

runner = CliRunner()


@pytest.fixture
def mock_api(monkeypatch, cosmos_api):
    client = cosmos_api.client()
    monkeypatch.setattr(_fetch, "_client", lambda _: nullcontext(client))
    return cosmos_api


def test_sites(mock_api):
    result = runner.invoke(app, ["cosmos", "sites"])
    assert result.exit_code == 0, result.output
    assert "ALIC1\tAlice Holt\t51.15355\t-0.85823" in result.output


def test_fetch_then_standardise(mock_api, tmp_path):
    raw = tmp_path / "raw"
    result = runner.invoke(
        app,
        [
            "cosmos",
            "fetch",
            "MOORH",
            "ALIC1",
            "--start",
            "2025-01-01",
            "--end",
            "2025-01-14",
            "--out",
            str(raw),
            "--parameter",
            "snow",
            "--parameter",
            "ta",
        ],
    )
    assert result.exit_code == 0, result.output
    assert len(result.output.splitlines()) == 2
    assert mock_api.data_requests[0].url.params["parameter-name"] == "snow,ta"

    out = tmp_path / "cosmos.nc"
    files = [str(p) for p in raw.iterdir()]
    result = runner.invoke(app, ["cosmos", "standardise", *files, "--out", str(out)])
    assert result.exit_code == 0, result.output
    with xr.open_dataset(out) as ds:
        assert set(ds.site.values) == {"MOORH", "ALIC1"}


@pytest.mark.parametrize(
    "args",
    [
        ["fetch", "NOPE", "--start", "2025-01-01", "--end", "2025-01-02", "--out", "x"],
        ["standardise", "missing.json", "--out", "x.nc"],
    ],
)
def test_errors_exit_cleanly(mock_api, tmp_path, monkeypatch, args):
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, ["cosmos", *args])
    assert result.exit_code == 1
    assert result.output.startswith("Error: ")
    assert result.exception is None or isinstance(result.exception, SystemExit)


def test_main_runs_the_app(monkeypatch):
    monkeypatch.setattr("sys.argv", ["xharvest", "--help"])
    with pytest.raises(SystemExit) as exit_info:
        main()
    assert exit_info.value.code == 0


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2025-01-01", date(2025, 1, 1)),
        ("2025-01-01T06:00", datetime(2025, 1, 1, 6)),
        ("2025-01-01 06:00", datetime(2025, 1, 1, 6)),
    ],
)
def test_dates_stay_dates(value, expected):
    parsed = _date_or_datetime(value)
    assert parsed == expected
    assert type(parsed) is type(expected)


def test_bad_dates_are_rejected(mock_api, tmp_path):
    args = ["cosmos", "fetch", "MOORH", "--start", "1 Jan", "--end", "2025-01-02"]
    result = runner.invoke(app, [*args, "--out", str(tmp_path)])
    assert result.exit_code == 2


@pytest.fixture
def mock_portal(monkeypatch, icos_portal):
    from xharvest.icoscp import _portal

    client = icos_portal.client()
    monkeypatch.setattr(_portal, "client", lambda *_: nullcontext(client))
    return icos_portal


def test_icoscp_fluxnet_list(mock_portal):
    result = runner.invoke(app, ["icoscp", "fluxnet", "list"])
    assert result.exit_code == 0, result.output
    assert (
        "UK-Cvn\tCoveney\t52.43339\t0.16218\tEUF_UK-Cvn_FLUXNET_2023-2024_v1.3_r1.zip"
        in result.output
    )


def test_fluxnet_fetch_then_standardise(mock_portal, tmp_path):
    raw = tmp_path / "raw"
    result = runner.invoke(
        app, ["icoscp", "fluxnet", "fetch", "UK-Cvn", "UK-Ags", "--out", str(raw)]
    )
    assert result.exit_code == 0, result.output
    assert len(result.output.splitlines()) == 2

    out = tmp_path / "fluxnet.nc"
    files = [str(p) for p in raw.iterdir()]
    result = runner.invoke(app, ["fluxnet", "standardise", *files, "--out", str(out)])
    assert result.exit_code == 0, result.output
    with xr.open_dataset(out) as ds:
        assert set(ds.site.values) == {"UK-Cvn", "UK-Ags"}


def test_icoscp_etc_l2_list(mock_portal):
    result = runner.invoke(app, ["icoscp", "etc-l2", "list"])
    assert result.exit_code == 0, result.output
    assert (
        "UK-AMo\tAuchencorth Moss\t55.79254\t-3.24369\t"
        "ICOSETC_UK-AMo_ARCHIVE_INTERIM_L2.zip" in result.output
    )


def test_icos_etc_fetch_then_standardise(mock_portal, tmp_path):
    raw = tmp_path / "raw"
    result = runner.invoke(
        app, ["icoscp", "etc-l2", "fetch", "UK-AMo", "DE-Har", "--out", str(raw)]
    )
    assert result.exit_code == 0, result.output
    assert len(result.output.splitlines()) == 2

    out = tmp_path / "lai.nc"
    files = [str(p) for p in raw.iterdir()]
    result = runner.invoke(
        app, ["icos-etc", "standardise", *files, "--group", "LAI", "--out", str(out)]
    )
    assert result.exit_code == 0, result.output
    with xr.open_dataset(out) as ds:
        assert set(ds.site.values) == {"UK-AMo", "DE-Har"}
        assert "LAI" in ds


@pytest.mark.parametrize(
    "args",
    [
        ["icoscp", "fluxnet", "fetch", "UK-Xyz", "--out", "x"],
        ["icoscp", "etc-l2", "fetch", "UK-Xyz", "--out", "x"],
        ["fluxnet", "standardise", "missing.zip", "--out", "x.nc"],
        ["icos-etc", "standardise", "missing.zip", "--group", "LAI", "--out", "x.nc"],
    ],
)
def test_portal_errors_exit_cleanly(mock_portal, tmp_path, monkeypatch, args):
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(app, args)
    assert result.exit_code == 1
    assert result.output.startswith("Error: ")


def test_icos_etc_standardise_rejects_an_unknown_group(tmp_path):
    result = runner.invoke(
        app, ["icos-etc", "standardise", "a.zip", "--group", "GRP_LAI", "--out", "x.nc"]
    )
    assert result.exit_code == 2


def test_icos_etc_group_choices_are_the_groups():
    from xharvest import icos_etc
    from xharvest.cli.icos_etc import Group

    assert [g.value for g in Group] == list(icos_etc.GROUPS)


def _plain(output: str) -> str:
    """Help output without colour, which Rich forces on GitHub Actions."""
    return re.sub(r"\x1b\[[0-9;]*m", "", output)


def _panels(output: str) -> dict[str, list[str]]:
    """Each help panel's title and the commands listed under it."""
    panels: dict[str, list[str]] = {}
    title = None
    for line in _plain(output).splitlines():
        if line.startswith("╭─"):
            title = line.strip("╭─╮ ").split(" ─")[0]
            panels[title] = []
        elif line.startswith("│ ") and title and line[2] != " ":
            panels[title].append(line[2:].split()[0])
    return panels


def test_help_lists_services_and_datasets():
    result = runner.invoke(app, ["--help"], terminal_width=100)
    assert result.exit_code == 0, result.output
    panels = _panels(result.output)
    assert panels["Services"] == [p.replace("_", "-") for p in SERVICES]
    assert panels["Datasets"] == [p.replace("_", "-") for p in DATASETS]


def test_a_package_that_is_both_is_one_command():
    result = runner.invoke(app, ["cosmos#dataset", "--help"])
    assert result.exit_code == 2
    assert "cosmos" in runner.invoke(app, ["cosmos", "--help"]).output


DATASET_ONLY = [p for p in DATASETS if p not in SERVICES]
SOURCES = [
    (package, source)
    for package in DATASET_ONLY
    for source in importlib.import_module(f"xharvest.{package}").SOURCES
]


@pytest.mark.parametrize(("package", "source"), SOURCES, ids=str)
def test_every_source_has_a_fetch_command(package, source):
    command = fetch_command(*source).split()
    result = runner.invoke(app, [*command[1:], "--help"])
    assert result.exit_code == 0, result.output


@pytest.mark.parametrize(("package", "source"), SOURCES, ids=str)
def test_dataset_help_names_its_fetch_commands(package, source):
    result = runner.invoke(app, [package.replace("_", "-"), "--help"])
    # Rich wraps help to the terminal, so compare words, not lines.
    assert f"`{fetch_command(*source)}`" in " ".join(_plain(result.output).split())


def test_fetch_command_rejects_an_unknown_product():
    with pytest.raises(KeyError):
        fetch_command("icoscp", "http://example.org/not-a-product")
