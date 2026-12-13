# ICOS Carbon Portal

The [ICOS Carbon Portal](https://www.icos-cp.eu) serves the data of ICOS, the Integrated Carbon Observation System, and of other networks.
`xharvest.icoscp` lists and downloads two of its products, each one ZIP archive per station, and standardises nothing: the dataset packages do.

| Product | Python | CLI | Standardise with |
|---|---|---|---|
| The FLUXNET release (ONEFlux v1.3), for several hundred sites from ICOS and other networks | `icoscp.fluxnet` | `xharvest icoscp fluxnet` | [FLUXNET](../../datasets/fluxnet/index.md) |
| ICOS ecosystem stations' ETC L2 archives | `icoscp.etc_l2` | `xharvest icoscp etc-l2` | [ICOS ETC](../../datasets/icos-etc/index.md) |

| | |
|---|---|
| Licence | CC BY 4.0, as the portal states for each archive |
--8<-- "docs/_generated/usage/icoscp-summary.md"

Downloading accepts each archive's licence anonymously, so no account is needed.

## List and fetch

Each product has the same two functions, `archives` and `fetch`, and the same two commands, `list` and `fetch`.
`archives` lists the current archive of each station, as an `Archive`, with its citation and licence.
`fetch` downloads each station's whole archive, checks it against the SHA-256 the portal publishes, and writes a `.meta.json` provenance sidecar beside it.
The sidecar records the service (`icoscp`), the product's object spec, and the archive's citation, licence and persistent identifier, which the dataset packages read.

`archives()` gives each archive's station code, name, location and record, so plain Python picks stations out.
For example, the UK FLUXNET sites with at least five years of data:

```python
from xharvest import icoscp

chosen = [
    a.id
    for a in icoscp.fluxnet.archives()
    if a.id.startswith("UK-") and a.end.year - a.start.year >= 5
]
```

## FLUXNET release

--8<-- "docs/_generated/usage/icoscp-fluxnet.md"

::: xharvest.icoscp.fluxnet.archives
    options:
      show_root_heading: false
      show_root_toc_entry: false
      show_signature: false
      show_docstring_parameters: false
      show_docstring_returns: false
      show_docstring_raises: false
      show_docstring_examples: false

::: xharvest.icoscp.fluxnet.fetch
    options:
      show_root_heading: false
      show_root_toc_entry: false
      show_signature: false
      show_docstring_parameters: false
      show_docstring_returns: false
      show_docstring_raises: false
      show_docstring_examples: false

In the UK only UK-AMo is an ICOS station; the other UK sites are `EUF`.

## ETC L2 archives

--8<-- "docs/_generated/usage/icoscp-etc-l2.md"

::: xharvest.icoscp.etc_l2.archives
    options:
      show_root_heading: false
      show_root_toc_entry: false
      show_signature: false
      show_docstring_parameters: false
      show_docstring_returns: false
      show_docstring_raises: false
      show_docstring_examples: false

::: xharvest.icoscp.etc_l2.fetch
    options:
      show_root_heading: false
      show_root_toc_entry: false
      show_signature: false
      show_docstring_parameters: false
      show_docstring_returns: false
      show_docstring_raises: false
      show_docstring_examples: false

## More

- [Reference](reference.md): the CLI and the Python API.
