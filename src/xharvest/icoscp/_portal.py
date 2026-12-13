"""Client code for the ICOS Carbon Portal.

Discovery is a SPARQL query, and downloading goes through the portal's
licence-acceptance link; neither needs credentials. This module knows the portal,
not any product on it: `_archives` writes the queries.
"""

import base64
import hashlib
import json
from contextlib import AbstractContextManager, nullcontext
from datetime import datetime
from typing import TYPE_CHECKING, Any

from .._extras import require
from ..errors import ProviderError

if TYPE_CHECKING:
    import httpx

SPARQL_URL = "https://meta.icos-cp.eu/sparql"
DATA_URL = "https://data.icos-cp.eu"
HANDLE_URL = "https://hdl.handle.net/11676"

_TIMEOUT = 120.0


def client(client: "httpx.Client | None") -> "AbstractContextManager[httpx.Client]":
    """`client` if given, left open; else a new client, closed after use."""
    if client is not None:
        return nullcontext(client)
    httpx = require("httpx", "icoscp")
    return httpx.Client(timeout=_TIMEOUT)


def request(client: "httpx.Client", method: str, url: str, **kwargs: Any) -> bytes:
    """Send a request to the portal and return the response body.

    Raises:
        ProviderError: If the portal cannot be reached or returns an error.
    """
    httpx = require("httpx", "icoscp")  # cannot fail: `client` is an `httpx.Client`
    try:
        response = client.request(method, url, follow_redirects=True, **kwargs)
    except httpx.TransportError as err:
        raise ProviderError(f"could not reach the ICOS Carbon Portal: {err!r}") from err
    if response.is_success:
        return response.content
    raise ProviderError(
        f"ICOS Carbon Portal returned {response.status_code} for {url}: "
        f"{response.text[:500]}"
    )


def select(
    client: "httpx.Client", query: str, what: str
) -> list[dict[str, dict[str, str]]]:
    """Run a SPARQL `select` query and return its bindings, one per result row.

    `what` names the results, e.g. `"site list"`, for the error message.

    Raises:
        ProviderError: If the portal cannot be reached, returns an error, or
            answers with something other than SPARQL results.
    """
    body = request(
        client,
        "POST",
        SPARQL_URL,
        data={"query": query},
        headers={"Accept": "application/sparql-results+json"},
    )
    try:
        bindings = json.loads(body)["results"]["bindings"]
    except (ValueError, KeyError, TypeError) as err:
        raise ProviderError(
            f"cannot read the ICOS Carbon Portal's {what}: {err!r}"
        ) from None
    if not isinstance(bindings, list):
        raise ProviderError(f"cannot read the ICOS Carbon Portal's {what}")
    return bindings


def time(value: str) -> datetime:
    """A portal timestamp, e.g. `"2024-12-31T23:30:00Z"`, as an aware datetime."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def object_id(object_uri: str) -> str:
    """The portal's identifier for a data object, the last part of its URI."""
    return object_uri.rsplit("/", 1)[-1]


def sha256(content: bytes) -> str:
    """The SHA-256 of `content` in the portal's form: unpadded standard base64.

    Standard, with `+` and `/`, not URL-safe: the portal's object id is the
    URL-safe form of the hash's first 18 bytes, but `cpmeta:hasSha256sum` is not.
    """
    digest = hashlib.sha256(content).digest()
    return base64.b64encode(digest).decode().rstrip("=")


def bibtex(client: "httpx.Client", object_uri: str) -> str:
    """The BibTeX the portal publishes for a data object, or "" if it gives none.

    Args:
        client: The client to ask with.
        object_uri: The object's landing page, e.g.
            `"https://meta.icos-cp.eu/objects/<id>"`, which answers with the
            object's metadata when asked for JSON.

    Raises:
        ProviderError: If the portal cannot be reached, returns an error, or
            answers with something other than the object's metadata.
    """
    body = request(client, "GET", object_uri, headers={"Accept": "application/json"})
    try:
        return json.loads(body).get("references", {}).get("citationBibTex") or ""
    except (ValueError, AttributeError) as err:
        raise ProviderError(
            f"cannot read the ICOS Carbon Portal's metadata for {object_uri}: {err!r}"
        ) from None


def download(
    client: "httpx.Client", object_uri: str, expected_sha256: str, label: str
) -> bytes:
    """Download a data object, accepting its licence, and check its SHA-256.

    The licence link records acceptance in a cookie, then redirects to the
    object itself, so no account is needed.

    Args:
        client: The client to download with.
        object_uri: The object's landing page, e.g.
            `"https://meta.icos-cp.eu/objects/<id>"`.
        expected_sha256: The SHA-256 the portal publishes, in its form.
        label: What the object is for, e.g. a site code, for the error message.

    Raises:
        ProviderError: If the download fails or does not match the SHA-256.
    """
    content = request(
        client,
        "GET",
        f"{DATA_URL}/licence_accept",
        params={"ids": json.dumps([object_id(object_uri)])},
    )
    if sha256(content) != expected_sha256:
        raise ProviderError(
            f"the archive downloaded for {label} does not match the "
            f"SHA-256 the ICOS Carbon Portal publishes ({object_uri})"
        )
    return content
