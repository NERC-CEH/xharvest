# ICOS Carbon Portal

The [ICOS Carbon Portal](https://www.icos-cp.eu) serves the data of ICOS, the Integrated Carbon Observation System, and of other networks.
`xharvest.icoscp` lists and downloads two of its products, each one ZIP archive per station, and standardises nothing: the dataset packages do.

| Product | Python | CLI | Standardise with |
|---|---|---|---|
| The FLUXNET release (ONEFlux v1.3), for several hundred sites from ICOS and other networks | `icoscp.fluxnet` | `xharvest icoscp fluxnet` | [FLUXNET](../../datasets/fluxnet/index.md) |
| ICOS ecosystem stations' ETC L2 archives | `icoscp.etc_l2` | `xharvest icoscp etc-l2` | [ICOS ETC](../../datasets/icos-etc/index.md) |

| | |
|---|---|
| Install | `pip install "xharvest[icoscp] @ git+https://github.com/NERC-CEH/xharvest"` |
| Credentials | None: downloading accepts each archive's licence anonymously |
| Licence | CC BY 4.0, as the portal states for each archive |

## List and fetch

Each product has the same two functions, and the same two commands:

```python
from xharvest import icoscp

icoscp.fluxnet.archives()  # one Archive per site: code, name, location, record, file name
raw = icoscp.fluxnet.fetch(["UK-Cvn", "UK-AMo"], "data/raw")
```

```sh
xharvest icoscp fluxnet list
xharvest icoscp fluxnet fetch UK-Cvn UK-AMo --out data/raw
```

- `archives` lists the current archive of each station, as an `Archive`, with its citation and licence.
- `fetch` downloads each station's whole archive, so there is no date range: select a period after standardising.
- Each download is checked against the SHA-256 the portal publishes.
- Files keep the portal's name.
- Each file has a `.meta.json` provenance sidecar, which records the service (`icoscp`), the product's object spec, and the archive's citation, licence and persistent identifier; the dataset packages read it.
- An archive that already holds the same object is skipped; pass `overwrite=True` (`--overwrite`) to download again.

`archives()` gives each archive's station code, name, location and record, so plain Python picks stations out.
For example, the UK FLUXNET sites with at least five years of data:

```python
chosen = [
    a.id
    for a in icoscp.fluxnet.archives()
    if a.id.startswith("UK-") and a.end.year - a.start.year >= 5
]
```

## FLUXNET release

- Archives are 20-250 MB, and hold the site's whole record at every resolution.
- The first part of the file name names the network that prepared the data: `ICOS`, `EUF` for the European Fluxes Database, `JPF`, `CNF`, `KOF`, `FLX` or `SAEON`.
  In the UK only UK-AMo is an ICOS station; the other UK sites are `EUF`.
- A file name carries the network, years and release, e.g. `EUF_UK-Cvn_FLUXNET_2023-2024_v1.3_r1.zip`, so a new release arrives as a new file.

## ETC L2 archives

- Archives are 5-330 MB, and hold the station's fluxes, meteorology and FLUXNET files as well as its ancillary measurements.
- A station has one current archive: its final L2 archive, or the interim one, updated monthly, that supersedes it.
  Where the portal lists both as current, `archives` takes the one whose record ends later.
- An interim archive keeps its name, e.g. `ICOSETC_UK-AMo_ARCHIVE_INTERIM_L2.zip`, from one monthly version to the next.
  Once the portal has a newer version, fetching into the same directory raises until you pass `overwrite=True` (`--overwrite`).

## More

- [Reference](reference.md): the CLI and the Python API.
