"""Run a small catena pipeline over standardised COSMOS-UK data.

This is the only test that needs catena. It checks that catena reads the
standardised file as-is, finds the node module through the `catena.modules`
entry point, and passes the whole-DAG contract check.
"""

import textwrap

import numpy as np
import pytest

catena = pytest.importorskip("catena")

from xharvest.cosmos import standardise, to_netcdf  # noqa: E402

CONSUMER = """
from typing import Annotated

import xarray as xr
import xarray_annotated as xra
from xarray_annotated import Freq, Unit
from xarray_annotated.units import use_cf_units

from xharvest import cosmos

use_cf_units()

DailyVWC = Annotated[cosmos.CosmosVWC, Freq("D")]
Fraction = Annotated[xr.DataArray, Unit("m3 m-3"), Freq("D")]


@xra.check_annotations
def vwc_fraction(cosmos_vwc_snow_masked: DailyVWC) -> Fraction:
    return xra.units.convert(cosmos_vwc_snow_masked, "m3 m-3")
"""

CONFIG = """
[inputs.cosmos]
path = "cosmos.nc"
suffix = ""
vars = ["cosmos_vwc", "snow"]

[cosmos]

[consumer]
_import_path = "consumer.py"

[outputs.result]
path = "result.nc"
suffix = ""
vars = ["cosmos_vwc_snow_masked", "vwc_fraction"]
"""


@pytest.fixture
def config(cosmos_raw, tmp_path):
    to_netcdf(cosmos_raw, tmp_path / "cosmos.nc")
    (tmp_path / "consumer.py").write_text(textwrap.dedent(CONSUMER))
    path = tmp_path / "pipeline.toml"
    path.write_text(CONFIG)
    return path


def test_dry_run_finds_the_registered_module(config):
    report = catena.dry_run(config)
    detail = report.stages[0].detail
    assert "[cosmos] provided by xharvest" in detail
    assert "xharvest.cosmos.nodes" in detail


def test_run(config, cosmos_raw):
    report = catena.run(config)
    result = report.outputs["result"]
    expected = standardise(cosmos_raw)
    masked = expected.cosmos_vwc.where(expected.snow != 1)

    np.testing.assert_allclose(
        result.cosmos_vwc_snow_masked,
        masked.transpose(*result.cosmos_vwc_snow_masked.dims),
    )
    np.testing.assert_allclose(
        result.vwc_fraction, masked.transpose(*result.vwc_fraction.dims) / 100
    )
    assert result.vwc_fraction.attrs["units"] == "m3 m-3"
    assert (config.parent / "result.nc").exists()


SUFFIXED = """
[inputs.cosmos]
path = "cosmos.nc"
vars = ["cosmos_vwc", "snow"]

[cosmos]
cosmos_suffix = "_cosmos"

[outputs.result]
path = "result.nc"
suffix = ""
vars = ["cosmos_vwc_snow_masked_cosmos"]
"""


def test_nodes_follow_the_default_input_suffix(cosmos_raw, tmp_path):
    # With no `suffix`, catena loads `snow` as `snow_cosmos`, after the label.
    to_netcdf(cosmos_raw, tmp_path / "cosmos.nc")
    config = tmp_path / "pipeline.toml"
    config.write_text(SUFFIXED)
    result = catena.run(config).outputs["result"]
    expected = standardise(cosmos_raw)
    masked = expected.cosmos_vwc.where(expected.snow != 1)
    np.testing.assert_allclose(
        result.cosmos_vwc_snow_masked_cosmos,
        masked.transpose(*result.cosmos_vwc_snow_masked_cosmos.dims),
    )


def test_a_suffix_mismatch_fails_the_build(cosmos_raw, tmp_path):
    # Without `cosmos_suffix` the node reads bare names, which nothing loads.
    to_netcdf(cosmos_raw, tmp_path / "cosmos.nc")
    config = tmp_path / "pipeline.toml"
    config.write_text(
        SUFFIXED.replace('cosmos_suffix = "_cosmos"', "").replace(
            '"cosmos_vwc_snow_masked_cosmos"', '"cosmos_vwc_snow_masked"'
        )
    )
    with (
        pytest.raises(
            catena.errors.CatenaValueError,
            match="required input 'cosmos_vwc' of cosmos_vwc_snow_masked is neither loaded",
        ),
        pytest.warns(UserWarning, match="consumed by no node"),
    ):
        catena.run(config)
