# ICOS Carbon Portal

- The [ICOS Carbon Portal](https://www.icos-cp.eu) serves the data of ICOS, the Integrated Carbon Observation System, and of other networks.
- `xharvest.icoscp` lists and downloads two of its products, each one ZIP archive per station; the dataset packages standardise them.

| Product | Python | CLI | Standardise with |
|---|---|---|---|
| The FLUXNET release (ONEFlux v1.3), for several hundred sites from ICOS and other networks | `icoscp.fluxnet` | `xharvest icoscp fluxnet` | [FLUXNET](../datasets/fluxnet.md) |
| ICOS ecosystem stations' ETC L2 archives | `icoscp.etc_l2` | `xharvest icoscp etc-l2` | [ICOS ETC](../datasets/icos-etc.md) |

| | |
|---|---|
| Licence | CC BY 4.0, as the portal states for each archive |
--8<-- "docs/_generated/usage/icoscp-summary.md"

- Downloading accepts each archive's licence anonymously, so no account is needed.

## List and fetch

- Each product has two functions, `archives` and `fetch`, and two commands, `list` and `fetch`.
- `archives` lists each station's current archive as an `Archive`, with its code, name, location, record, citation and licence, so plain Python picks stations out; for example, the UK FLUXNET sites with at least five years of data:

```python
from xharvest import icoscp

chosen = [
    a.id
    for a in icoscp.fluxnet.archives()
    if a.id.startswith("UK-") and a.end.year - a.start.year >= 5
]
```

- `fetch` downloads each station's whole archive, checks it against the SHA-256 the portal publishes, and writes a [sidecar](../output.md#raw-files-and-sidecars) recording its citation, licence and persistent identifier.
- [`fluxnet.fetch`](#xharvest.icoscp.fluxnet.fetch) and [`etc_l2.fetch`](#xharvest.icoscp.etc_l2.fetch) say how each product's archives are named, and when a new version is fetched.

## FLUXNET release

--8<-- "docs/_generated/usage/icoscp-fluxnet.md"

## ETC L2 archives

--8<-- "docs/_generated/usage/icoscp-etc-l2.md"

## Reference

### CLI

::: mkdocs-typer2
    :module: xharvest.cli.app
    :name: xharvest
    :command: icoscp
    :termynal: true
    :width: 80
    :prompt: ❯

- `xharvest icoscp <product> <command> --help` gives a command's options; they mirror the Python API.

### Python API

::: xharvest.icoscp.Archive
    options:
      heading_level: 4

#### FLUXNET release

::: xharvest.icoscp.fluxnet.archives
    options:
      heading_level: 5

::: xharvest.icoscp.fluxnet.fetch
    options:
      heading_level: 5

::: xharvest.icoscp.fluxnet.PRODUCT
    options:
      heading_level: 5

#### ETC L2 archives

::: xharvest.icoscp.etc_l2.archives
    options:
      heading_level: 5

::: xharvest.icoscp.etc_l2.fetch
    options:
      heading_level: 5

::: xharvest.icoscp.etc_l2.PRODUCT
    options:
      heading_level: 5
