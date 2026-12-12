"""`xharvest icos-etc`: standardise ICOS ecosystem stations' ancillary data."""

from enum import StrEnum
from pathlib import Path
from typing import Annotated

import typer

from .. import icos_etc
from ..errors import ProviderError
from ._sources import fetch_help

app = typer.Typer(
    help="ICOS ecosystem stations' LAI, biomass, canopy height and soil "
    f"measurements. {fetch_help(icos_etc.SOURCES)}",
    no_args_is_help=True,
)


class Group(StrEnum):
    """The groups `xharvest.icos_etc.GROUPS` lists, as choices for `--group`."""

    LAI = "LAI"
    BIOMASS = "BIOMASS"
    HEIGHTC = "HEIGHTC"
    SOIL_TEX = "SOIL_TEX"
    SOIL_STOCK = "SOIL_STOCK"


def _fail(err: Exception) -> typer.Exit:
    typer.echo(f"Error: {err}", err=True)
    return typer.Exit(1)


@app.command()
def standardise(
    paths: Annotated[
        list[Path], typer.Argument(help="Fetched archives; sidecars are skipped.")
    ],
    group: Annotated[Group, typer.Option(help="The group of measurements.")],
    out: Annotated[Path, typer.Option(help="netCDF file to write.")],
) -> None:
    """Standardise one group of the archives' ancillary measurements to netCDF."""
    try:
        written = icos_etc.to_netcdf(paths, out, group.value)
    except (ProviderError, ValueError, FileNotFoundError) as err:
        raise _fail(err) from None
    typer.echo(written)
