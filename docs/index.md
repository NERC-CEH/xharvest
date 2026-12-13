# xharvest

- xharvest downloads environmental data from its providers, and standardises it into netCDF that xarray and [catena](https://github.com/NERC-CEH/catena) read as-is.
- None of it needs catena.

| Dataset | Package | Fetched by | Extra |
|---|---|---|---|
| [COSMOS-UK](datasets/cosmos-uk.md) soil moisture and meteorology | `cosmos` | `cosmos` | `cosmos` |
| [FLUXNET](datasets/fluxnet.md) daily fluxes and meteorology | `fluxnet` | [`icoscp`](services/icoscp.md) | `icoscp` |
| [ICOS ETC](datasets/icos-etc.md): ecosystem stations' LAI, biomass, canopy height and soil measurements | `icos_etc` | [`icoscp`](services/icoscp.md) | `icoscp` |

- [Getting started](getting-started.md) installs xharvest and makes a first download.
