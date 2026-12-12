"""The FLUXNET release on the ICOS Carbon Portal.

The portal hosts the ONEFlux v1.3 FLUXNET release for several hundred sites, from
ICOS and other networks, as one ZIP archive per site. Standardise the archives
with `xharvest.fluxnet`.

Examples:
    >>> from xharvest import icoscp
    >>> paths = icoscp.fluxnet.fetch(["UK-Cvn", "UK-AMo"], "data/raw")  # doctest: +SKIP
"""

from collections.abc import Iterable
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING

from . import _archives
from ._archives import Archive

if TYPE_CHECKING:
    import httpx

PRODUCT = "http://meta.icos-cp.eu/resources/cpmeta/miscFluxnetArchiveProduct"
"""The release's object spec, which each sidecar records as its product."""

__all__ = ["PRODUCT", "archives", "fetch"]


def archives(*, client: "httpx.Client | None" = None) -> list[Archive]:
    """List the sites with a current FLUXNET archive on the portal.

    The first part of each archive's file name names the network that prepared
    it, e.g. `EUF` for the European Fluxes Database.

    Args:
        client: An `httpx.Client` to use, e.g. one with a mock transport for
            testing. A new one is created if omitted.

    Returns:
        The archives, one per site, ordered by site code.

    Raises:
        ProviderError: If the portal cannot be reached or returns an error.
    """
    return _archives.select(PRODUCT, "FLUXNET archive list", client)


def fetch(
    site_ids: str | Iterable[str],
    out: str | PathLike,
    *,
    overwrite: bool = False,
    client: "httpx.Client | None" = None,
) -> list[Path]:
    """Download the current FLUXNET archive of one or more sites.

    Each archive holds the site's whole record, at every resolution, so there is
    no date range: select one after standardising. Archives are 20-250 MB.
    Files keep the portal's name, which carries the network, years and release,
    e.g. `EUF_UK-Cvn_FLUXNET_2023-2024_v1.3_r1.zip`, so a new release is a new
    file. Each has a provenance sidecar next to it (see `xharvest.provenance`),
    which also records the archive's citation. Pass the returned paths to
    `xharvest.fluxnet.standardise`.

    Args:
        site_ids: FLUXNET site codes, e.g. `"UK-Cvn"` or `["UK-Cvn", "UK-AMo"]`.
            `archives` lists them.
        out: Directory to write to; created if missing.
        overwrite: Download again even if a file already exists. Without it, a
            file is skipped if its sidecar records the same archive, and
            downloaded again if it has no sidecar (an interrupted download).
        client: An `httpx.Client` to use, e.g. one with a mock transport for
            testing. A new one is created if omitted.

    Returns:
        The paths of the archives, one per site, in the order given.

    Raises:
        ProviderError: If the portal cannot be reached or returns an error, or a
            download does not match the SHA-256 the portal publishes.
        ValueError: If a site has no archive on the portal, or a file exists
            from a different request and `overwrite` is not set.
    """
    return _archives.fetch(
        PRODUCT,
        "FLUXNET archive",
        archives,
        site_ids,
        out,
        overwrite=overwrite,
        client=client,
    )
