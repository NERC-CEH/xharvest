"""The `xharvest` command-line interface.

Each service and each dataset is a command group, e.g. `xharvest icoscp fluxnet
fetch` and `xharvest fluxnet standardise`. Every command calls the package's
Python API and adds nothing to it.
"""

from .app import app


def main() -> None:
    """Run the `xharvest` command."""
    app()
