# xharvest

- Download environmental data from its providers, and standardise it into netCDF that [catena](https://github.com/NERC-CEH/catena) and xarray read as-is.
- The [documentation](https://nerc-ceh.github.io/xharvest) lists the datasets and how to use each.

## Installation

```sh
pip install "xharvest[cosmos] @ git+https://github.com/NERC-CEH/xharvest"
```

## Usage

```python
from datetime import date
from xharvest import cosmos

raw = cosmos.fetch("ALIC1", date(2025, 1, 1), date(2025, 1, 14), "data/raw")
cosmos.to_netcdf(raw, "data/cosmos.nc")
```

## Development

- See [CONTRIBUTING.md](CONTRIBUTING.md).
