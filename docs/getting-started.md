# Getting started

## Installation

- Each service's dependencies sit behind an install extra named after it, and `all` installs every extra:

```sh
pip install "xharvest[cosmos] @ git+https://github.com/NERC-CEH/xharvest"
```

- With [uv](https://docs.astral.sh/uv/):

```sh
uv add "xharvest[all] @ git+https://github.com/NERC-CEH/xharvest"
```

## Services and datasets

- A **service** lists and downloads raw files (`fetch`), with a [sidecar](output.md#raw-files-and-sidecars) beside each.
- A **dataset** standardises those files into netCDF (`standardise`), whichever service fetched them.
- COSMOS-UK is both, so one package does both steps; FLUXNET is a dataset whose files the ICOS Carbon Portal service fetches.

## COSMOS-UK

- Fetch two weeks of daily data for one site, and standardise it:

```python
from datetime import date
from xharvest import cosmos

raw = cosmos.fetch("ALIC1", date(2025, 1, 1), date(2025, 1, 14), "data/raw")
cosmos.to_netcdf(raw, "data/cosmos.nc")
```

- `cosmos.standardise(raw)` returns the same dataset without writing it.
- Open the file with xarray:

```python
import xarray as xr

ds = xr.open_dataset("data/cosmos.nc")
```

- The same from the command line:

```sh
xharvest cosmos fetch ALIC1 --start 2025-01-01 --end 2025-01-14 --out data/raw
xharvest cosmos standardise data/raw/*.json --out data/cosmos.nc
```

## FLUXNET

- Fetch two sites' archives with the ICOS Carbon Portal service, then standardise them with the FLUXNET dataset:

```python
from xharvest import fluxnet, icoscp

raw = icoscp.fluxnet.fetch(["UK-Ags", "UK-Cvn"], "data/raw")
fluxnet.to_netcdf(raw, "data/fluxnet.nc")
```

- The same from the command line:

```sh
xharvest icoscp fluxnet fetch UK-Ags UK-Cvn --out data/raw
xharvest fluxnet standardise data/raw/*.zip --out data/fluxnet.nc
```

## Next

- [Standardised files](output.md) says what every standardised file holds.
- Each dataset's page says what its own holds, and what was checked against the data.
- [Using with catena](catena.md) covers reading the files in a catena pipeline.
