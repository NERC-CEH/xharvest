"""The commands that fetch what a dataset reads, for its help text and docs.

A dataset's `SOURCES` lists the services and products it reads, as its sidecars
record them. A service whose products are fetched separately maps each product to
its command group in its CLI module's `COMMANDS`.
"""

import importlib
from collections.abc import Iterable


def fetch_command(service: str, product: str) -> str:
    """The command that fetches `product` from `service`.

    E.g. `"xharvest icoscp fluxnet fetch"`, or `"xharvest cosmos fetch"` for a
    service with one product.

    Raises:
        KeyError: If the service's CLI has no command group for `product`.
    """
    cli = importlib.import_module(f"{__package__}.{service}")
    parts = ["xharvest", service.replace("_", "-")]
    commands = getattr(cli, "COMMANDS", None)
    if commands is not None:
        parts.append(commands[product])
    return " ".join([*parts, "fetch"])


def python_fetch(service: str, product: str) -> str:
    """The Python function that fetches `product`, e.g. `icoscp.fluxnet.fetch`."""
    command = fetch_command(service, product).split()[1:-1]
    return ".".join([*(part.replace("-", "_") for part in command), "fetch"])


def fetch_help(sources: Iterable[tuple[str, str]]) -> str:
    """A sentence naming the commands that fetch what a dataset reads."""
    commands = sorted({fetch_command(*source) for source in sources})
    return "Fetch with " + " or ".join(f"`{c}`" for c in commands) + "."
