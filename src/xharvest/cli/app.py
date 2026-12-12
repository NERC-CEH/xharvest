"""The top-level `xharvest` command, its service groups and its dataset groups."""

import copy

import typer

# Typer vendors Click; its group methods take the vendored types.
from typer._click import Command, Context, HelpFormatter
from typer.core import TyperGroup

from .._kinds import DATASETS, SERVICES
from .cosmos import app as cosmos_app
from .fluxnet import app as fluxnet_app
from .icos_etc import app as icos_etc_app
from .icoscp import app as icoscp_app

SERVICES_PANEL = "Services"
DATASETS_PANEL = "Datasets"

_APPS = {
    "cosmos": cosmos_app,
    "icoscp": icoscp_app,
    "fluxnet": fluxnet_app,
    "icos_etc": icos_etc_app,
}


def _command_name(package: str) -> str:
    return package.replace("_", "-")


class _PanelGroup(TyperGroup):
    """Lists a package that is both a service and a dataset under each panel.

    Typer gives a command one help panel. While help is formatted, this group
    lists each such package a second time, as a copy in the Datasets panel;
    the copy is never dispatched to, since `get_command` serves it only then.
    """

    _formatting = False

    def format_help(self, ctx: Context, formatter: HelpFormatter) -> None:
        self._formatting = True
        try:
            super().format_help(ctx, formatter)
        finally:
            self._formatting = False

    def list_commands(self, ctx: Context) -> list[str]:
        if not self._formatting:
            return super().list_commands(ctx)
        services = [_command_name(p) for p in SERVICES]
        datasets = [
            _command_name(p) + ("#dataset" if p in SERVICES else "") for p in DATASETS
        ]
        return services + datasets

    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        name, _, panel = cmd_name.partition("#")
        command = super().get_command(ctx, name)
        if command is None or not panel or not self._formatting:
            return None if panel else command
        listed = copy.copy(command)
        listed.rich_help_panel = DATASETS_PANEL  # type: ignore[attr-defined]
        return listed


app = typer.Typer(
    cls=_PanelGroup,
    help="Download and standardise environmental data for catena and xarray.",
    no_args_is_help=True,
)
for _package in dict.fromkeys(SERVICES + DATASETS):
    app.add_typer(
        _APPS[_package],
        name=_command_name(_package),
        rich_help_panel=SERVICES_PANEL if _package in SERVICES else DATASETS_PANEL,
    )
