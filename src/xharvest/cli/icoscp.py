"""`xharvest icoscp`: archives on the ICOS Carbon Portal."""

from pathlib import Path
from types import ModuleType
from typing import Annotated

import typer

from .. import icoscp
from ..errors import ProviderError

app = typer.Typer(
    help="List and download archives from the ICOS Carbon Portal "
    "(no credentials needed).",
    no_args_is_help=True,
)


def _fail(err: Exception) -> typer.Exit:
    typer.echo(f"Error: {err}", err=True)
    return typer.Exit(1)


def _product(module: ModuleType, what: str, ids_help: str) -> typer.Typer:
    """A command group that lists and fetches one product's archives."""
    product = typer.Typer(
        help=f"{what} on the ICOS Carbon Portal.", no_args_is_help=True
    )

    @product.command("list")
    def list_() -> None:
        """List the current archives: code, name, latitude, longitude, file name."""
        try:
            found = module.archives()
        except ProviderError as err:
            raise _fail(err) from None
        for archive in found:
            lat = "" if archive.lat is None else f"{archive.lat:.5f}"
            lon = "" if archive.lon is None else f"{archive.lon:.5f}"
            typer.echo(
                f"{archive.id}\t{archive.name}\t{lat}\t{lon}\t{archive.file_name}"
            )

    @product.command()
    def fetch(
        ids: Annotated[list[str], typer.Argument(help=ids_help)],
        out: Annotated[Path, typer.Option(help="Directory to write archives to.")],
        overwrite: Annotated[
            bool, typer.Option(help="Download again even if a file exists.")
        ] = False,
    ) -> None:
        """Download each one's whole current archive, and print the paths."""
        try:
            paths = module.fetch(ids, out, overwrite=overwrite)
        except (ProviderError, ValueError) as err:
            raise _fail(err) from None
        for path in paths:
            typer.echo(path)

    return product


_PRODUCTS = [
    ("fluxnet", icoscp.fluxnet, "The FLUXNET release", "FLUXNET site codes."),
    (
        "etc-l2",
        icoscp.etc_l2,
        "ICOS ecosystem stations' ETC L2 archives",
        "Station codes.",
    ),
]

COMMANDS = {module.PRODUCT: name for name, module, *_ in _PRODUCTS}
"""Each product's command group, by the product its sidecars record."""

for _name, _module, _what, _ids_help in _PRODUCTS:
    app.add_typer(_product(_module, _what, _ids_help), name=_name)
