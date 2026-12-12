"""ICOS ecosystem stations' ETC L2 archives on the ICOS Carbon Portal.

The ETC L2 archive (`etcArchiveProduct`) is the most complete data collection for
an ICOS ecosystem station: its fluxes, meteorology and FLUXNET files, and the
ancillary measurements, such as LAI, biomass and soil properties, that
`xharvest.icos_etc` standardises. There is one current archive per station; an
interim archive, updated monthly, supersedes the station's final one.

Examples:
    >>> from xharvest import icoscp
    >>> paths = icoscp.etc_l2.fetch(["UK-AMo", "GL-ZaH"], "data/raw")  # doctest: +SKIP
"""

from collections.abc import Iterable
from datetime import datetime
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING

from . import _archives
from ._archives import Archive

if TYPE_CHECKING:
    import httpx

PRODUCT = "http://meta.icos-cp.eu/resources/cpmeta/etcArchiveProduct"
"""The ETC L2 archive's object spec, which each sidecar records as its product."""

__all__ = ["PRODUCT", "archives", "fetch"]


def archives(*, client: "httpx.Client | None" = None) -> list[Archive]:
    """List the ICOS ecosystem stations with a current ETC L2 archive.

    A station usually has one current archive, but can have both a final and an
    interim one, which nothing marks as superseding the other. The one whose
    record ends later is listed, as the more complete; on a tie, the final one.
    Not every station's archive holds ancillary measurements: about one in ten
    has none.

    Args:
        client: An `httpx.Client` to use, e.g. one with a mock transport for
            testing. A new one is created if omitted.

    Returns:
        The archives, one per station, ordered by station code.

    Raises:
        ProviderError: If the portal cannot be reached or returns an error.
    """
    latest: dict[str, Archive] = {}
    for archive in _archives.select(PRODUCT, "ETC L2 archive list", client):
        kept = latest.get(archive.id)
        if kept is None or _recency(archive) > _recency(kept):
            latest[archive.id] = archive
    return sorted(latest.values(), key=lambda a: a.id)


def _recency(archive: Archive) -> tuple[datetime, bool]:
    # Later end first; on a tie, the final archive over the interim one.
    return archive.end, "_INTERIM_" not in archive.file_name


def fetch(
    station_ids: str | Iterable[str],
    out: str | PathLike,
    *,
    overwrite: bool = False,
    client: "httpx.Client | None" = None,
) -> list[Path]:
    """Download the current ETC L2 archive of one or more stations.

    Each archive holds the station's whole record, 5-330 MB, so there is no date
    range. Files keep the portal's name, e.g.
    `ICOSETC_UK-AMo_ARCHIVE_INTERIM_L2.zip`, which does not change between
    monthly versions: once the portal has a newer one, fetching raises until
    `overwrite` is passed, rather than replacing the old one unasked.
    Each has a provenance sidecar next to it (see `xharvest.provenance`), which
    also records the archive's citation and licence. Pass the returned paths to
    `xharvest.icos_etc.standardise`.

    Args:
        station_ids: Station codes, e.g. `"UK-AMo"` or `["UK-AMo", "GL-ZaH"]`.
            `archives` lists them.
        out: Directory to write to; created if missing.
        overwrite: Download again even if a file already exists. Without it, a
            file is skipped if its sidecar records the same archive, and
            downloaded again if it has no sidecar (an interrupted download).
        client: An `httpx.Client` to use, e.g. one with a mock transport for
            testing. A new one is created if omitted.

    Returns:
        The paths of the archives, one per station, in the order given.

    Raises:
        ProviderError: If the portal cannot be reached or returns an error, or a
            download does not match the SHA-256 the portal publishes.
        ValueError: If a station has no archive on the portal, or a file exists
            from a different request and `overwrite` is not set.
    """
    return _archives.fetch(
        PRODUCT,
        "ETC L2 archive",
        archives,
        station_ids,
        out,
        overwrite=overwrite,
        client=client,
    )
