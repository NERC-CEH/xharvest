# Standardised files

What every dataset's output has in common; each dataset's page says only where it differs.

## Raw files and sidecars

- `fetch` saves each file as the provider serves it, unchanged.
- Beside each file it writes a `.meta.json` sidecar recording the service, the product, the request, when it was made, and anything `standardise` needs that the file omits, such as a citation.
- `standardise` reads the sidecars, so keep each beside its file.
- `standardise` skips sidecars among the paths it is given, so a glob over the download directory works.
- `fetch` skips a file whose sidecar records the same request; pass `overwrite=True` (`--overwrite`) to download it again.

## What a standardised file holds

- `time` is the start of the period each value covers, in UTC, as naive `datetime64`; `time_bounds` gives the whole period.
- ICOS ETC is the exception: its dates stay local, because nothing says which clock they were written in.
- Units are the provider's: nothing converts units.
- A provider's unit string that is not valid CF is renamed to the same unit in CF (`deg C` as `degC`), with the original in `provider_units`.
- Fill values become NaN, and scale factors are applied.
- A variable or sensor a site lacks is NaN, so every site has the same variables.
- Nothing fills gaps or removes values.
- `cell_methods` says how values were aggregated, where the provider says.
- Global attributes record provenance: `institution`, `source`, `license` and `history`, and `references` where the licence asks for a citation per site.

## How standardisation works

- Each dataset's page draws its `standardise` as a graph, from the file paths to the Dataset.
- Each node does one thing, and its colour says what kind of thing:

--8<-- "docs/_generated/graphs/actions.md"

- Hover over a node for a summary, or click its name for its entry, which says what it does and why.
- An `interprets` node makes a judgement the provider does not state; each dataset's page lists its own.

## Errors

- Every connector raises `xharvest.errors.ProviderError` when a provider cannot be reached, rejects a request, or returns something unreadable, with the provider's own message where it gives one.
