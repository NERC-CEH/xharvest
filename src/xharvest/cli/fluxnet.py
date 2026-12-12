"""`xharvest fluxnet`: standardise FLUXNET archives."""

from pathlib import Path
from typing import Annotated

import typer

from .. import fluxnet
from ..errors import ProviderError

app = typer.Typer(
    help="FLUXNET daily flux and meteorology; fetch with `xharvest icoscp fluxnet`.",
    no_args_is_help=True,
)


def _fail(err: Exception) -> typer.Exit:
    typer.echo(f"Error: {err}", err=True)
    return typer.Exit(1)


@app.command()
def standardise(
    paths: Annotated[
        list[Path], typer.Argument(help="Fetched archives; sidecars are skipped.")
    ],
    out: Annotated[Path, typer.Option(help="netCDF file to write.")],
) -> None:
    """Standardise the archives' daily data into one netCDF file."""
    try:
        written = fluxnet.to_netcdf(paths, out)
    except (ProviderError, ValueError, FileNotFoundError) as err:
        raise _fail(err) from None
    typer.echo(written)
