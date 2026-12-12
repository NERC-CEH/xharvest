## 4. Fetching is organised by service, standardising by dataset

- **Status:** accepted
- **Date:** 2026-11-25, revised and accepted 2026-12-12

### Context

Each connector so far is one subpackage that both fetches and standardises, named for its provider.
That fits COSMOS-UK, where one API serves one dataset, but services and datasets are many-to-many:

- the ICOS Carbon Portal serves two datasets, the FLUXNET release and the ETC L2 archives, and both packages already share the portal's client code, in a private `xharvest/_icos_portal.py` (#24);
- the FLUXNET release is also served by AmeriFlux and TERN (#2);
- AppEEARS serves 193 products from MODIS, VIIRS, ECOSTRESS, SMAP, elevation models and more, and one AppEEARS request can mix products from several of them.

What a fetch needs (credentials, a request format, polling, checksums, provenance) belongs to the service.
What standardisation needs (file format, units, scale factors, QC, time convention) belongs to the dataset.

A dataset is the unit whose standardised output has one meaning: the same variables, values and units, whichever service served it.
Encodings may differ between services: FLUXNET's site metadata is BIF on the ICOS Carbon Portal but BADM on AmeriFlux, and MODIS is netCDF from AppEEARS but HDF4 from the original granules.
Where values differ (processing version, quality control, gap-filling, resampling), the copies are different datasets, however they are named.
Which of the two a difference is must be checked against the data, as for any other claim about a provider.

A variable such as LAI is not a dataset: MODIS, VIIRS and ICOS stations all provide it, and combining them is a pipeline's decision, made in catena nodes.

### Decision

xharvest has two kinds of package, side by side:

- A **service** package fetches: it lists and searches what the service offers, makes requests, downloads with checksums, and writes provenance sidecars.
  It holds the service's client code and credentials handling, and standardises nothing.
  Where the service offers several products and fetches each its own way, as the ICOS Carbon Portal does, each product is a module of the service package, holding its discovery query and its rule for which object is current.
  It may hold readers for a file format the service itself produces, such as AppEEARS netCDF, as nodes for datasets' graphs to import.
- A **dataset** package standardises: its graph, its contract types, and its catena nodes.
  It reads only files with provenance sidecars, whichever service fetched them.
  Every sidecar records the service and product it came from, and the dataset chooses its reader from them.
  A reader for each service's encoding feeds one shared graph, so the output is the same whichever service served the file.

Where one service serves one dataset, as COSMOS-UK and SoilGrids do, one package is both.

The CLI follows the packages, with every command group at the top level:

- A service's group lists and fetches.
  Where products are fetched separately, each is a subcommand group of the service, as in `xharvest <service> <product> fetch`; where one request can mix products, as in AppEEARS, the service's own commands take the request and fetch is per request.
- A dataset's group standardises, and never submits or fetches on the user's behalf, so a long-running request is always something the user submits, tracks and fetches explicitly.
- A package that is both has one group with both.

`xharvest --help` lists groups in two panels, Services and Datasets; a package that is both is listed in each, not in a third panel.
The docs site is organised the same way, with a Services section and a Datasets section, and COSMOS-UK appears in both.

### Alternatives rejected

**Nesting datasets under services**, as `xharvest.<service>.<dataset>` and `xharvest <service> <dataset> standardise`, with single-dataset services such as COSMOS-UK left flat.
It reads well for fetching, puts a source's whole workflow under one command group, and makes the service explicit where the same name might mean different data.
It was rejected because what depends on the service is the reading end of the graph, and nesting would duplicate everything after it:

- A dataset served by several services, such as FLUXNET, has no single home: its standardiser is copied into each service, or written once in a private package and re-exported, so the nested packages become a namespace over code organised by dataset anyway.
- Contract types and catena nodes, which mean the same whichever service served the data, would have a name per service (`<service>.fluxnet.CarbonFlux`) that must all be one object.
- Standardising files from several services together, such as UK sites from the ICOS Carbon Portal with US sites from AmeriFlux, has no natural command: a service's `standardise` either refuses the other service's files or is not that service's command.
- AppEEARS fetches per request, not per dataset, so its dataset level would hold only `standardise`, the one operation that does not depend on the service.
- Where the same name does mean different data, nesting hides it behind two paths that look alike; the remedy is a dataset of its own, and the sidecar already records which service a file came from.

**A `--product` option on a service's commands**, as `xharvest <service> fetch --product fluxnet`, instead of a subcommand group per product.
Products differ in their identifiers and in what listing returns, which one set of options with a product switch describes badly.

**A third CLI panel and docs section for packages that are both.**
It would make COSMOS-UK hard to find for a reader looking for either a service or a dataset.

### Consequences

- The ICOS Carbon Portal's client code, now the private `xharvest/_icos_portal.py`, becomes a service package of its own, with a module per product: the FLUXNET release and the ETC L2 archives.
  `fluxnet.sites`, `fluxnet.fetch`, `icos.stations` and `icos.fetch` move into it.
- FLUXNET is fetched with each service's commands, and standardised once with `xharvest fluxnet standardise`.
- The portal's service package is `xharvest.icoscp`, after the portal's own `icoscp` libraries, with products `fluxnet` and `etc_l2` (`xharvest icoscp fluxnet`, `xharvest icoscp etc-l2`); `xharvest.icos` becomes `xharvest.icos_etc`.
- A sidecar records `service` and `product` as fields of its own, beside `url` and `params`, so no service can leave them out; `product` is the service's own identifier, such as a COSMOS-UK collection or a portal object spec.
  Sidecars written before this do not record them, and are not read.
- Shared readers still live with the format they read (ADR 3), which is now either a dataset package or the service that produces the format.
- Typer gives each command group one help panel, so the top-level `--help`, which lists a package that is both under each panel, is formatted by xharvest.
- The docs site's Providers section becomes Services and Datasets.
  A service's pages cover access, credentials, listing and fetching; a dataset's pages cover the data, standardisation, catena and citation.
- `docs/adding-a-connector.md` gains a section on service packages, and `tests/test_layout.py` enforces the split: dataset packages import no client library, and service packages register no graph.
