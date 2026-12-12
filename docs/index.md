# xharvest

Download environmental data from its providers, and standardise it into netCDF that [catena](https://github.com/NERC-CEH/catena) and xarray read as-is.

Its subpackages are of two kinds:

- a **service** lists and downloads raw files (`fetch`), and records where and when they came from;
- a **dataset** converts them to netCDF with named dims, CF units and provenance attributes (`standardise`), whichever service fetched them, and may provide contract-annotated **nodes** for preparation specific to the source, which catena finds by section name.

Where one service serves one dataset, as COSMOS-UK does, one subpackage is both.
None of them needs catena, so the package is just as useful for getting data into xarray.

## Services

| Service | Extra | Credentials | Datasets | |
|---|---|---|---|---|
| COSMOS-UK API | `cosmos` | None | COSMOS-UK | [COSMOS-UK](datasets/cosmos-uk/index.md) |
| ICOS Carbon Portal | `icoscp` | None | FLUXNET, ICOS ETC | [ICOS Carbon Portal](services/icoscp/index.md) |

## Datasets

| Dataset | Package | Fetched by | |
|---|---|---|---|
| COSMOS-UK soil moisture and meteorology | `cosmos` | `cosmos` | [COSMOS-UK](datasets/cosmos-uk/index.md) |
| FLUXNET daily fluxes and meteorology | `fluxnet` | `icoscp` | [FLUXNET](datasets/fluxnet/index.md) |
| ICOS ecosystem stations' LAI, biomass, canopy height and soil measurements | `icos_etc` | `icoscp` | [ICOS ETC](datasets/icos-etc/index.md) |

## Installation

```sh
pip install "xharvest[cosmos] @ git+https://github.com/NERC-CEH/xharvest"
```

See [Getting started](getting-started.md) for a first download.
Each service's overview covers listing and downloading; each dataset's covers standardising, with further pages on what the data mean, how standardisation works, catena and the API.
[Adding a connector](adding-a-connector.md) covers adding a service or a dataset.
