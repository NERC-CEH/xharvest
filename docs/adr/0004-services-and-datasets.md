## 4. Fetching is organised by service, standardising by dataset

- **Status:** proposed
- **Date:** 2026-11-25

### Context

Each connector so far is one subpackage that both fetches and standardises, named for its provider.
That fits COSMOS-UK, where one API serves one dataset, but services and datasets are many-to-many:

- the ICOS Carbon Portal serves two datasets, the FLUXNET release and the ETC L2 archives, and both packages already share the portal's client code, in a private `xharvest/_icos_portal.py` (#24);
- the FLUXNET release is also served by AmeriFlux and TERN (#2);
- AppEEARS serves 193 products from MODIS, VIIRS, ECOSTRESS, SMAP, elevation models and more, and one AppEEARS request can mix products from several of them.

What a fetch needs (credentials, a request format, polling, checksums, provenance) belongs to the service.
What standardisation needs (file format, units, scale factors, QC, time convention) belongs to the dataset.
Nesting one under the other, as `xharvest.<service>.<dataset>`, would leave a dataset served by several services, such as FLUXNET, with no single place to live.

A dataset is the unit with one encoding: a product suite such as MODIS, or a release such as FLUXNET.
A variable such as LAI is not a dataset: MODIS, VIIRS and ICOS stations all provide it, and combining them is a pipeline's decision, made in catena nodes.

### Decision

xharvest has two kinds of package, side by side:

- A **service** package fetches: it lists and searches what the service offers, makes requests, downloads with checksums, and writes provenance sidecars.
  It holds the service's client code and credentials handling, and standardises nothing.
  It may hold readers for a file format the service itself produces, such as AppEEARS netCDF, as nodes for datasets' graphs to import.
- A **dataset** package standardises: its graph, its contract types, and its catena nodes.
  It reads only files with provenance sidecars, whichever service fetched them, and chooses its graph from what the sidecar records.

Where one service serves one dataset, as COSMOS-UK and SoilGrids do, one package is both.

The CLI follows the packages: a service's command group lists and fetches, a dataset's command group standardises, and a package that is both has one group with both.
A dataset command never submits or fetches on the user's behalf, so a long-running request is always something the user submits, tracks and fetches explicitly.

### Consequences

- The ICOS Carbon Portal's client code, now the private `xharvest/_icos_portal.py`, becomes a service package of its own.
- FLUXNET is fetched with each hub's service commands, and standardised once with `xharvest fluxnet standardise`.
- `xharvest.icos` is a dataset package for the ETC L2 archives; its name no longer says which, and may need to.
- Shared readers still live with the format they read (ADR 3), which is now either a dataset package or the service that produces the format.
- `docs/adding-a-connector.md` gains a section on service packages, and `tests/test_layout.py` enforces the split: dataset packages import no client library, and service packages register no graph.
