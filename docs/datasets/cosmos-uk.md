# COSMOS-UK

- [COSMOS-UK](https://cosmos.ceh.ac.uk) is the UK Centre for Ecology & Hydrology's network of cosmic-ray soil moisture sites, with co-located meteorological and soil measurements.
- `xharvest.cosmos` downloads site data from the [COSMOS-UK API](https://cosmos-api.ceh.ac.uk) and standardises it.

| | |
|---|---|
| Cite | [EIDC release](https://doi.org/10.5285/dde10e2b-ee1a-4b2b-a247-176db2f7bb31) (see [Citing the data](#citing-the-data)) |
| Resolution | Daily only |
| catena nodes | Section `[cosmos]` (see [Using with catena](#using-with-catena)) |
--8<-- "docs/_generated/usage/cosmos-summary.md"

!!! warning "Daily data only"

    - The API also serves 30-minute data, which xharvest does not fetch or standardise yet ([#8](https://github.com/NERC-CEH/xharvest/issues/8)).

## Fetch

--8<-- "docs/_generated/usage/cosmos-fetch.md"

- `fetch` writes one CoverageJSON file per site, with a [sidecar](../output.md#raw-files-and-sidecars).
- `start` and `end` are both included; dates select whole GMT days.
- Every parameter under [Variables](#variables) is fetched unless `parameters=[...]` (`--parameter`, repeated) names some.
- `sites()` gives each site's identifier, name, location and period of record, an ISO 8601 interval, so plain Python picks sites out; for example, the sites south of 52° N whose records start before 2016:

```python
chosen = [
    s.id for s in cosmos.sites() if s.lat < 52 and s.period.split("/")[0] < "2016"
]
```

## Standardise

--8<-- "docs/_generated/usage/cosmos-standardise.md"

- Files from separate periods can be joined, such as January 2025 and January 2026: `time` holds only what was fetched, so the gap stays a gap.
- A node that depends on regular spacing declares `Freq`, and raises on such a file.
- The result has dims `(time, site)`:

| Name | Kind | Notes |
|---|---|---|
| `time` | dim | Start of the GMT day each value covers (see [Timestamps](#timestamps)) |
| `site` | dim | Site identifier, e.g. `ALIC1` |
| `site_name` | coord on `site` | e.g. `Alice Holt` |
| `lat`, `lon` | coord on `site` | Degrees north and east |
| `altitude` | coord on `site` | The API's `z`, in metres (EPSG:5703) |
| `time_bounds` | coord on `(time, nv)` | The period each value covers |
| one per parameter, [listed below](#variables) | data, on `(time, site)` | `units`, `long_name`, `description` and `cell_methods` from the API |

- Values and units are the API's own, e.g. volumetric water content in `%`; otherwise the file is as [Standardised files](../output.md#what-a-standardised-file-holds) describes.
- The test fixtures, two sites over overlapping fortnights with seven parameters, print as:

--8<-- "docs/_generated/variables/cosmos-dataset.md"

### Variables

- Names, units, aggregation methods and descriptions are the API's own.

--8<-- "docs/_generated/variables/cosmos.md"

## About the data

### Timestamps

- A value stamped `2025-01-01T00:00` covers the GMT day 2025-01-01.
- Checked against the API's 30-minute data, whose values cover the 30 minutes *ending* at their stamps (`12:30` covers `12:00`–`12:30`): under these readings, 30-minute precipitation summed over each day matches the daily totals to within rounding.

### Snow days

- When there is snow on the ground, the neutron counts no longer reflect soil moisture alone.
- On those days (`snow == 1`), COSMOS-UK reports a `cosmos_vwc` estimated from the counts before the snow, which shows up as a constant run of values.
- To drop them, set them to NaN:

```python
import xarray as xr

ds = xr.open_dataset("data/cosmos.nc")
vwc = ds.cosmos_vwc.where(ds.snow != 1)
```

- The [`cosmos_vwc_snow_masked`](#xharvest.cosmos.nodes.cosmos_vwc_snow_masked) catena node does the same, and keeps a day with no `snow` value.
- The API's 30-minute data has neither `snow` nor `cosmos_vwc` (checked for ALIC1 on 2025-01-04), so the node will stay daily-only.

## Citing the data

!!! warning "The API does not say which values were infilled or estimated"

    - The EIDC release of the same data has per-value flags (missing, infilled, estimated, unchecked) and quality-control flags.
    - The API has neither, so a value from the API may be infilled or estimated without saying so.

- The API serves live data with no DOI.
- For published work, cite the most recent quality-controlled release on the EIDC, for example:

> Stanley, S., et al. (2026). Daily and sub-daily hydrometeorological and soil moisture data (2013-2025) [COSMOS-UK]. NERC EDS Environmental Information Data Centre. <https://doi.org/10.5285/dde10e2b-ee1a-4b2b-a247-176db2f7bb31>

## Using with catena

- [Using with catena](../catena.md) covers contract types, suffixes and converting units.
- There is a contract type for each of the seven [variables](#variables) the test fixtures cover, and `VARIABLES` maps each to its type.
- Each declares the API's unit and the coordinates `time`, `site`, `lat` and `lon`, which one site selected with `.sel(site=...)` still carries.

| Type | Unit | Variables |
|---|---|---|
| `AirTemperature` | `degC` | `ta` |
| `Albedo` | `1` | `albedo` |
| `CosmosVWC` | `%` | `cosmos_vwc` |
| `D86Depth` | `cm` | `d86_75m` |
| `Precip` | `mm` | `precip` |
| `Snow` | `1` | `snow` |
| `TdtVWC` | `%` | `tdt3_vwc` |

- The nodes are in the config section `[cosmos]`, and take their suffix from `cosmos_suffix`.

::: xharvest.cosmos.nodes.cosmos_vwc_snow_masked
    options:
      heading_level: 3

## How standardisation works

- `fetch` changes nothing; `standardise` runs the graph below, from the file paths to the dataset ([how to read it](../output.md#how-standardisation-works)).

--8<-- "docs/_generated/graphs/cosmos.html"

!!! note "Judgement calls"

    - [`period`](#xharvest.cosmos._pipeline.period), the one node tagged `interprets`, decides which period each timestamp covers, which the API does not say.
    - [Timestamps](#timestamps) says how that was checked.

::: xharvest.cosmos._pipeline
    options:
      heading_level: 3
      show_root_heading: true
      members_order: source
      filters: ["!^_", "!^INSTITUTION$", "!^TITLE$"]

## Reference

### CLI

::: mkdocs-typer2
    :module: xharvest.cli.app
    :name: xharvest
    :command: cosmos
    :termynal: true
    :width: 80
    :prompt: ❯

- `xharvest cosmos <command> --help` gives a command's options; they mirror the Python API.

### Python API

::: xharvest.cosmos.sites
    options:
      heading_level: 4

::: xharvest.cosmos.Site
    options:
      heading_level: 4

::: xharvest.cosmos.fetch
    options:
      heading_level: 4

::: xharvest.cosmos.standardise
    options:
      heading_level: 4

::: xharvest.cosmos.to_netcdf
    options:
      heading_level: 4
