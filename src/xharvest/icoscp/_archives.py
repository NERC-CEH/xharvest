"""Listing and fetching the ICOS Carbon Portal's per-station archives.

Both products xharvest fetches from the portal, the FLUXNET release and the ETC L2
archives, hold one ZIP archive per station, and are listed and downloaded the
same way; only the object spec, and which archive is current, differ. Each
product's module, `fluxnet` and `etc_l2`, supplies those.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import datetime
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING

from ..errors import ProviderError
from ..provenance import is_fetched, save
from . import _portal as portal

if TYPE_CHECKING:
    import httpx

SERVICE = "icoscp"
"""The service name every sidecar written here records."""


def query(product: str) -> str:
    """The SPARQL query listing the current archives of `product`.

    Superseded versions stay in the portal, so it keeps only objects nothing
    replaces.

    Args:
        product: The object spec's URI, e.g.
            `"http://meta.icos-cp.eu/resources/cpmeta/etcArchiveProduct"`.
    """
    return f"""\
prefix cpmeta: <http://meta.icos-cp.eu/ontologies/cpmeta/>
prefix prov: <http://www.w3.org/ns/prov#>
prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#>
prefix skos: <http://www.w3.org/2004/02/skos/core#>
prefix dcterms: <http://purl.org/dc/terms/>
select ?dobj ?fileName ?sha256 ?stationId ?stationName ?lat ?lon ?timeStart
    ?timeEnd ?citation ?licenceName ?licence
where {{
    ?dobj cpmeta:hasObjectSpec <{product}> .
    FILTER NOT EXISTS {{ [] cpmeta:isNextVersionOf ?dobj }}
    ?dobj cpmeta:hasName ?fileName ;
        cpmeta:hasSha256sum ?sha256 ;
        cpmeta:wasAcquiredBy/prov:wasAssociatedWith ?station .
    ?dobj cpmeta:hasStartTime | (cpmeta:wasAcquiredBy/prov:startedAtTime) ?timeStart .
    ?dobj cpmeta:hasEndTime | (cpmeta:wasAcquiredBy/prov:endedAtTime) ?timeEnd .
    ?station cpmeta:hasStationId ?stationId .
    OPTIONAL {{ ?station cpmeta:hasName ?stationName }}
    OPTIONAL {{ ?station cpmeta:hasLatitude ?lat ; cpmeta:hasLongitude ?lon }}
    OPTIONAL {{ ?dobj cpmeta:hasCitationString ?citation }}
    OPTIONAL {{
        ?dobj dcterms:license ?lic .
        OPTIONAL {{ ?lic rdfs:label ?licenceName }}
        OPTIONAL {{ ?lic skos:exactMatch ?licence }}
    }}
}}
order by ?stationId
"""


@dataclass(frozen=True)
class Archive:
    """One station's archive of a product on the ICOS Carbon Portal.

    Attributes:
        id: The station's code, e.g. `"UK-Cvn"`; for FLUXNET, the site code.
        name: The station's name, e.g. `"Coveney"`.
        lat: Latitude, in degrees north, if the portal gives one.
        lon: Longitude, in degrees east, if the portal gives one.
        start: Start of the archive's record, in UTC.
        end: End of the archive's record, in UTC.
        file_name: The archive's file name, e.g.
            `"EUF_UK-Cvn_FLUXNET_2023-2024_v1.3_r1.zip"`.
        object_uri: The portal's landing page for the archive.
        sha256: The archive's SHA-256, as unpadded standard base64.
        citation: How to cite the archive, as the portal gives it.
        licence: The archive's licence, as its name and the licence it
            matches, e.g. `"ICOS CCBY4 Data Licence
            (https://creativecommons.org/licenses/by/4.0)"`; empty if the
            portal gives none.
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
    licence: str

    @property
    def object_id(self) -> str:
        """The portal's identifier for the archive, the last part of `object_uri`."""
        return portal.object_id(self.object_uri)


def _archive(binding: dict[str, dict[str, str]]) -> Archive:
    def value(key: str) -> str | None:
        return binding[key]["value"] if key in binding else None

    lat, lon = value("lat"), value("lon")
    name, match = value("licenceName"), value("licence")
    licence = " ".join(filter(None, [name, match and f"({match})"]))
    return Archive(
        id=binding["stationId"]["value"],
        name=value("stationName") or "",
        lat=None if lat is None else float(lat),
        lon=None if lon is None else float(lon),
        start=portal.time(binding["timeStart"]["value"]),
        end=portal.time(binding["timeEnd"]["value"]),
        file_name=binding["fileName"]["value"],
        object_uri=binding["dobj"]["value"],
        sha256=binding["sha256"]["value"],
        citation=value("citation") or "",
        licence=licence,
    )


def select(product: str, what: str, client: "httpx.Client | None") -> list[Archive]:
    """List the current archives of `product`, ordered by station code.

    `what` names the list, e.g. `"FLUXNET archive list"`, for error messages.

    Raises:
        ProviderError: If the portal cannot be reached or returns an error.
    """
    with portal.client(client) as http:
        bindings = portal.select(http, query(product), what)
    try:
        return [_archive(b) for b in bindings]
    except (ValueError, KeyError, TypeError) as err:
        raise ProviderError(
            f"cannot read the ICOS Carbon Portal's {what}: {err!r}"
        ) from None


def fetch(
    product: str,
    label: str,
    archives: Callable[..., list[Archive]],
    ids: str | Iterable[str],
    out: str | PathLike,
    *,
    overwrite: bool,
    client: "httpx.Client | None",
) -> list[Path]:
    """Download the current archive of `product` for each station in `ids`.

    Args:
        product: The object spec's URI, recorded in each sidecar.
        label: What the archives are, e.g. `"FLUXNET archive"`, for errors.
        archives: The product's `archives` function, which says which archive
            of each station is current.
        ids: Station codes.
        out: Directory to write to; created if missing.
        overwrite: Download again even if a file already exists.
        client: An `httpx.Client` to use; a new one is created if omitted.

    Raises:
        ProviderError: If the portal cannot be reached or returns an error, or a
            download does not match the SHA-256 the portal publishes.
        ValueError: If a station has no archive on the portal, or a file exists
            from a different request and `overwrite` is not set.
    """
    ids = [ids] if isinstance(ids, str) else list(ids)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with portal.client(client) as http:
        available = {a.id: a for a in archives(client=http)}
        missing = [i for i in ids if i not in available]
        if missing:
            raise ValueError(
                f"no {label} on the ICOS Carbon Portal for {', '.join(missing)}; "
                "`archives()` lists those with one"
            )
        paths = []
        for station_id in ids:
            archive = available[station_id]
            path = out / archive.file_name
            url = f"{portal.DATA_URL}/objects/{archive.object_id}"
            paths.append(path)
            if not overwrite and is_fetched(path, url, {}):
                continue
            content = portal.download(
                http, archive.object_uri, archive.sha256, station_id
            )
            metadata = {
                "station_id": archive.id,
                "station_name": archive.name,
                "object": archive.object_uri,
                "pid": f"{portal.HANDLE_URL}/{archive.object_id}",
                "sha256": archive.sha256,
                "citation": archive.citation,
                "bibtex": portal.bibtex(http, archive.object_uri),
                "licence": archive.licence,
            }
            save(path, content, SERVICE, product, url, {}, metadata)
    return paths
