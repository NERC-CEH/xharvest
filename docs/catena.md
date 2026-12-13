# Using with catena

- catena finds a dataset's nodes under its config section once xharvest is installed.
- Only COSMOS-UK has nodes so far, under `[cosmos]`.

## Contract types

- Each dataset exports a contract type for each unit in its standardised files, and `VARIABLES`, mapping each variable to its type.
- Annotate a node's input with one, and catena checks the file against it before compute.
- Import the module rather than the names, and write `cosmos.Precip`: the module keeps one provider's types apart from another's.
- Types with the same unit and coordinates are the same object (`cosmos.Albedo is cosmos.Snow`), so a type does not tell variables apart.
- No type declares a `Freq`; add one where it matters, as `Annotated[cosmos.CosmosVWC, Freq("D")]`.
- Their units need `xarray_annotated.units.use_cf_units()`.
- Each dataset's page lists its types.

## Suffixes

- Nodes name their inputs after the standardised variables, so a file read with `suffix = ""` needs nothing more:

```toml
[inputs.cosmos]
path = "data/cosmos.nc"
suffix = ""
vars = ["cosmos_vwc", "snow"]

[cosmos]
```

- To keep one provider's variables apart from another's, give the input section a suffix, and set the same one as `<section>_suffix`.
- Every node then reads and produces names with that suffix: `cosmos_vwc_snow_masked` becomes `cosmos_vwc_snow_masked_cosmos`, reading `cosmos_vwc_cosmos` and `snow_cosmos`:

```toml
[inputs.cosmos]
path = "data/cosmos.nc"
suffix = "_cosmos"
vars = ["cosmos_vwc", "snow"]

[cosmos]
cosmos_suffix = "_cosmos"
```

- Leaving out `suffix` gives the same result, since catena's default suffix is `_<label>`.
- If the two disagree, the build fails on an unbound input.

## Converting units

- xharvest's nodes keep the provider's units, and a node declaring a different unit for its input raises rather than converts.
- A node that wants another unit takes the contract type and converts in its body:

```python
from typing import Annotated

import xarray as xr
import xarray_annotated as xra
from xarray_annotated import Unit
from xarray_annotated.units import use_cf_units

from xharvest import cosmos

use_cf_units()

Fraction = Annotated[xr.DataArray, Unit("m3 m-3")]


@xra.check_annotations
def vwc_fraction(cosmos_vwc_snow_masked: cosmos.CosmosVWC) -> Fraction:
    return xra.units.convert(cosmos_vwc_snow_masked, "m3 m-3")
```
