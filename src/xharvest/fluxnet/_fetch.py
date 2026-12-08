"""Download FLUXNET archives from the ICOS Carbon Portal.

The portal (https://www.icos-cp.eu) hosts the ONEFlux v1.3 FLUXNET release for
several hundred sites, from ICOS and other networks. Discovery and downloading
need no credentials (see `xharvest._icos_portal`). `fetch` writes one ZIP archive
per site, each with a provenance sidecar, checks it against the SHA-256 the portal
publishes, and skips archives already present.

Examples:
    >>> from xharvest.fluxnet import fetch
    >>> paths = fetch(["UK-Cvn", "UK-AMo"], "data/raw")  # doctest: +SKIP
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING

from .. import _icos_portal as portal
from ..errors import ProviderError
from ..provenance import is_fetched, save

if TYPE_CHECKING:
    import httpx

PRODUCT = "http://meta.icos-cp.eu/resources/cpmeta/miscFluxnetArchiveProduct"

# Superseded versions stay in the portal, so keep only objects nothing replaces.
SITES_QUERY = f"""\
prefix cpmeta: <http://meta.icos-cp.eu/ontologies/cpmeta/>
prefix prov: <http://www.w3.org/ns/prov#>
select ?dobj ?fileName ?sha256 ?siteId ?siteName ?lat ?lon ?timeStart ?timeEnd
    ?citation
where {{
    ?dobj cpmeta:hasObjectSpec <{PRODUCT}> .
    FILTER NOT EXISTS {{ [] cpmeta:isNextVersionOf ?dobj }}
    ?dobj cpmeta:hasName ?fileName ;
        cpmeta:hasSha256sum ?sha256 ;
        cpmeta:wasAcquiredBy/prov:wasAssociatedWith ?station .
    ?dobj cpmeta:hasStartTime | (cpmeta:wasAcquiredBy/prov:startedAtTime) ?timeStart .
    ?dobj cpmeta:hasEndTime | (cpmeta:wasAcquiredBy/prov:endedAtTime) ?timeEnd .
    ?station cpmeta:hasStationId ?siteId .
    OPTIONAL {{ ?station cpmeta:hasName ?siteName }}
    OPTIONAL {{ ?station cpmeta:hasLatitude ?lat ; cpmeta:hasLongitude ?lon }}
    OPTIONAL {{ ?dobj cpmeta:hasCitationString ?citation }}
}}
order by ?siteId
"""


@dataclass(frozen=True)
class Site:
    """A site with a FLUXNET archive on the ICOS Carbon Portal.

    Attributes:
        id: The FLUXNET site code, e.g. `"UK-Cvn"`.
        name: The site name, e.g. `"Coveney"`.
        lat: Latitude, in degrees north, if the portal gives one.
        lon: Longitude, in degrees east, if the portal gives one.
        start: Start of the archive's record, in UTC.
        end: End of the archive's record, in UTC.
        file_name: The archive's file name, e.g.
            `"EUF_UK-Cvn_FLUXNET_2023-2024_v1.3_r1.zip"`; the first part names
            the network that prepared the data.
        object_uri: The portal's landing page for the archive.
        sha256: The archive's SHA-256, as unpadded standard base64.
        citation: How to cite the archive, as the portal gives it.
    """

    id: str
    name: str
    lat: float | None
    lon: float | None
    start: datetime
    end: datetime
    file_name: str
    object_uri: str
    sha256: str
    citation: str

    @property
    def object_id(self) -> str:
        """The portal's identifier for the archive, the last part of `object_uri`."""
        return portal.object_id(self.object_uri)


def _site(binding: dict[str, dict[str, str]]) -> Site:
    def value(key: str) -> str | None:
        return binding[key]["value"] if key in binding else None

    lat, lon = value("lat"), value("lon")
    return Site(
        id=binding["siteId"]["value"],
        name=value("siteName") or "",
        lat=None if lat is None else float(lat),
        lon=None if lon is None else float(lon),
        start=portal.time(binding["timeStart"]["value"]),
        end=portal.time(binding["timeEnd"]["value"]),
        file_name=binding["fileName"]["value"],
        object_uri=binding["dobj"]["value"],
        sha256=binding["sha256"]["value"],
        citation=value("citation") or "",
    )


def sites(*, client: "httpx.Client | None" = None) -> list[Site]:
    """List the sites with a current FLUXNET archive on the portal.

    Args:
        client: An `httpx.Client` to use, e.g. one with a mock transport for
            testing. A new one is created if omitted.

    Returns:
        The sites, ordered by site code.

    Raises:
        ProviderError: If the portal cannot be reached or returns an error.
    """
    with portal.client(client, "fluxnet") as http:
        bindings = portal.select(http, SITES_QUERY, "site list")
    try:
        return [_site(b) for b in bindings]
    except (ValueError, KeyError, TypeError) as err:
        raise ProviderError(
            f"cannot read the ICOS Carbon Portal's site list: {err!r}"
        ) from None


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
            `sites` lists them.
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
    site_ids = [site_ids] if isinstance(site_ids, str) else list(site_ids)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with portal.client(client, "fluxnet") as http:
        available = {s.id: s for s in sites(client=http)}
        missing = [s for s in site_ids if s not in available]
        if missing:
            raise ValueError(
                f"no FLUXNET archive on the ICOS Carbon Portal for "
                f"{', '.join(missing)}; `sites()` lists those with one"
            )
        paths = []
        for site_id in site_ids:
            site = available[site_id]
            path = out / site.file_name
            url = f"{portal.DATA_URL}/objects/{site.object_id}"
            paths.append(path)
            if not overwrite and is_fetched(path, url, {}):
                continue
            content = portal.download(http, site.object_uri, site.sha256, site_id)
            metadata = {
                "site_id": site.id,
                "site_name": site.name,
                "object": site.object_uri,
                "pid": f"{portal.HANDLE_URL}/{site.object_id}",
                "sha256": site.sha256,
                "citation": site.citation,
            }
            save(path, content, url, {}, metadata)
    return paths
