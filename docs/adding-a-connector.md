# Adding a connector

A connector is a service package, a dataset package, or a package that is both ([ADR 4](https://github.com/NERC-CEH/xharvest/blob/main/docs/adr/0004-services-and-datasets.md)).
A **service** lists and downloads what a service offers, with provenance, and standardises nothing.
A **dataset** standardises one dataset, whichever service fetched it, declares what the standardised variables look like, and optionally provides catena nodes for preparing it.
Where one service serves one dataset, as COSMOS-UK does, one package is both.
Adding one is a proposal, then a pull request.
[CONTRIBUTING.md](https://github.com/NERC-CEH/xharvest/blob/main/CONTRIBUTING.md) covers what applies to every contribution: setting up, running the checks, and keeping pinned tools in step.

## Propose it

Open an issue on [NERC-CEH/xharvest](https://github.com/NERC-CEH/xharvest/issues) before writing code, covering:

- **provider and data**: the service, datasets or variables, and who will use them;
- **services and datasets**: which existing packages it extends, and which it adds, a service, a dataset or both;
- **licence**: does it allow committing a few days of raw output as a test fixture?
- **access**: account, API key or licence acceptance;
- **dependencies**: the client library and what it pulls in (GDAL, say, affects everyone, since all extras share one lockfile);
- **raw format**, and how far it is from netCDF with CF units;
- **source-specific preparation**: fill values, scale factors, QC flags, de-accumulation.

A provider whose licence forbids committing fixtures, or whose client library will not resolve alongside the others, is better served by a separate package.

## Write it

Each service and each dataset is a subpackage of `xharvest`, listed in `SERVICES` or `DATASETS` in `xharvest/_kinds.py`, or both.
`xharvest.cosmos` is the reference for a package that is both, `xharvest.icoscp` for a service, and `xharvest.fluxnet` for a dataset.
The [design decisions](https://github.com/NERC-CEH/xharvest/tree/main/docs/adr) explain why the package is shaped this way.

| Module | Kind | What it does | May import |
|---|---|---|---|
| `_fetch.py`, or a module per product | Service | `fetch(...) -> list[Path]`: downloads raw files to a directory, skipping any already present; and a function listing what can be fetched. | The service's client library, through `require` |
| `_pipeline.py` | Dataset | The nodes of the standardisation graph (see below). | xarray, `hamilton` |
| `_standardise.py` | Dataset | `standardise(paths) -> xr.Dataset`, which runs the graph, and `to_netcdf(paths, out)`. | xarray |
| `_variables.py` | Dataset | One contract type per standardised variable, and `VARIABLES`, mapping each variable's name to its type. | `xarray-annotated` |
| `nodes.py` (optional) | Dataset | Contract-annotated node functions for source-specific preparation, registered in the `catena.modules` entry-point group. | `xarray-annotated`, `hamilton` |

- A service whose products are listed and fetched separately has a public module per product, as `xharvest.icoscp.fluxnet` and `xharvest.icoscp.etc_l2` do, and a command group per product under the service's.
- `__init__.py` lists the public API in `__all__`; the package's pages document each name in it, and in each public module it lists, as a `:::` reference or by name in backticks.
  `tests/test_docs.py` checks this.
- The CLI command group in `cli/` calls these functions and adds nothing the Python API cannot do.
  `xharvest --help` lists it under Services or Datasets, from `xharvest/_kinds.py`; a package that is both is listed under each.
- `tests/test_layout.py` enforces the import rules in the table, and the split: a service has no graph, contracts or nodes, and a dataset never fetches.
- A reader for a file format other datasets also read goes in its own module of nodes, apart from `_pipeline`, as `xharvest.fluxnet._archive` does for FLUXNET archives.
  It lives in the dataset named for the format, and other datasets import it from there ([ADR 3](https://github.com/NERC-CEH/xharvest/blob/main/docs/adr/0003-fluxnet-and-icos-connectors.md)); a reader for a format a service itself produces lives in the service.

### Standardisation graph

`standardise` runs a Hamilton graph built from `_pipeline.py` and any shared format module, from one input, `paths`, to one output, `dataset`, so a reader can see each thing done to the provider's data.
A dataset package whose files hold datasets that share no dimensions, as ICOS ETC archives hold LAI and soil texture, ends instead in one node returning a Dataset for each, names it in `OUTPUT` in `_standardise.py`, and takes the dataset to return as a second argument, `standardise(paths, group)`; `xharvest.icos_etc` does this.
[ADR 2](https://github.com/NERC-CEH/xharvest/blob/main/docs/adr/0002-standardise-as-hamilton-graph.md) gives the reasons; `xharvest.cosmos` is the simplest example, and `xharvest.fluxnet` shows a graph built with a shared format module.

- One node does one thing, to every site and variable at once: never a node per site or per variable, and no dynamic fan-out.
- Every node has a docstring saying what it does and why, and an `action` tag from `xharvest._graph.ACTIONS`.
  Tag a decision the provider does not state `interprets`, so it stands out in the graph.
- A `checks` node returns what it checked, and the nodes after it take that, since Hamilton runs only the nodes the output needs.
- Helpers are private (`_name`), and only for mechanics within one node; any decision about the data is a node.
- Run the graph with `xharvest._graph.run`, which keeps Hamilton's error logging quiet and raises the node's exception unchanged.
- Add the graph to `GRAPHS` in `tests/test_graph.py`, which checks the rules above, and in `scripts/render_graphs.py`, which draws it for the docs with [dotdoc](https://github.com/jmarshrossney/dotdoc), so each node links to its entry and previews it on hover.
- Never register a pipeline module in `catena.modules`.

### Dependencies

A service's third-party dependencies go in an extra named after it, and in `all`.
A dataset should need none beyond xharvest's own.
Import them inside the function that needs them, with `xharvest._extras.require`, so the subpackage imports without them.

### Provenance

Standardisation cannot recover where or when a raw file came from, so capture it at fetch time:

- a service writes every raw file with `xharvest.provenance.save`, which records the service's package name and the service's own identifier for the product, and skips a download only if `provenance.is_fetched` says so;
- it puts anything else `standardise` needs that the raw file omits, such as COSMOS-UK site names, in the sidecar's `metadata`;
- a dataset reads the sidecars and, in a `checks` node, accepts only the services and products it can read, choosing its reader from them where services encode the dataset differently;
- a dataset lists those services and products in a public `SOURCES`, from which its CLI help names the commands that fetch them; `tests/test_cli.py` checks that each names a real command, and `tests/test_docs.py` that the dataset's overview page names it too;
- the standardised dataset carries the global attributes in `provenance.PROVENANCE_ATTRS`, with `source` naming the service the files came from.

### Standardised output

netCDF with:

- named dimensions, and at most one time dimension, whose coordinate is `datetime64`, in UTC;
  where the data cannot tell you which clock the provider's times are in, keep them as written and say so in `time`'s `long_name`, as `icos_etc` does for its stations' local dates ([why](datasets/icos-etc/data.md#time-zone));
- a `time_bounds` coordinate (`time` carries `bounds = "time_bounds"`) whenever values aggregate over a period, because providers differ on whether a stamp marks its period's start or end;
- fill values decoded to NaN, and scale factors applied, but units left as the provider gives them: unit conversion is the consuming node's job;
- a CF `units` attribute on every data variable, valid under `xarray_annotated.units.use_cf_units()`, and `cell_methods` where the provider says how values were aggregated;
- a provider's unit string that is not valid CF rewritten as the same unit in CF (`deg C` as `degC`), with the original kept in a `provider_units` attribute: this is renaming, not conversion, and a string with no known CF equivalent raises `ProviderError` rather than passing through;
- the provenance attributes above.

### Contract types

`_variables.py` is the single source of truth for what the standardised variables look like, to catena and to anyone writing a node.
Each type is `Annotated[xr.DataArray, ...]` with the provider's `Unit` and the `Coords` every variable carries.
Types with the same unit and coordinates are the same object, since `typing.Annotated` treats equal metadata as equal types, so a name documents intent but does not tell variables apart; `VARIABLES` is what pairs each variable with its contract.
Name a type after its quantity without a dataset prefix (`Precip`, not `CosmosPrecip`); users write `cosmos.Precip`, so the module keeps datasets apart.
Declare `Dims` only if no reasonable selection removes one, and leave `Freq` to consumers unless the provider fixes it.
Nodes annotate their inputs with these types, and so can users, adding facets with `Annotated[Type, Freq("D")]`.
`tests/test_contracts.py` checks that `VARIABLES` covers every standardised variable, that the fixtures meet it, and that no node input contradicts it.

### Nodes

Name a node's data parameters after the standardised variables they read, and give the node a name that carries the provider, as `cosmos_vwc_snow_masked` does.
Decorate every node with `xharvest._suffix.follows_suffix("<provider>_suffix")`, outermost, so a config can give the node and its inputs the suffix the input section uses; this is how two providers' files with a variable in common stay apart.
Make settings keyword-only; they keep their names.
`tests/test_contracts.py` fails for any node that does not take the suffix.

### Errors

- Raise `xharvest.errors.ProviderError` when a provider cannot be reached, rejects a request, or returns something unreadable, with the provider's own message where it gives one.
- Re-raise the client library's transport errors (e.g. `httpx.TransportError`) as `ProviderError`, so callers handle one exception.
- Where the provider publishes a checksum, verify each download against it and raise `ProviderError` on a mismatch, as `icoscp.fluxnet.fetch` does.

### Tests

Tests must not touch the network or need credentials.

- Commit a few days of real raw output under `tests/fixtures/<dataset>/`, trimmed to what the tests need, with a `make_fixtures.py` that regenerates it with the service's `fetch`.
  Never hand-edit fixtures.
  Regenerated data files should be byte-identical; if they are not, the provider has revised its data.
  Where the service serves only large files, as the ICOS Carbon Portal serves whole-site archives, `make_fixtures.py` fetches one and writes a trimmed copy under the same name, keeping the real sidecar.
- Let `fetch` accept a client (as `cosmos.fetch` takes an `httpx.Client`), and test it against a mock transport serving the fixtures.
- Test anything that must match the provider's own encoding, such as a checksum, against a value the provider published, not only through the mock.
  A mock that computes its checksums with the function under test agrees with it whatever it does: FLUXNET's `fetch` once rejected 259 of 355 archives because its `sha256` wrote URL-safe base64 where the portal writes standard base64, and every test passed.
  `test_sha256_is_in_the_portals_form` checks a known vector instead.
- Add a dataset to `CONNECTORS` in `tests/test_contracts.py`, which checks the standardised output against `VARIABLES` and the node contracts against both; a test fails until you do.
  A dataset whose files hold several datasets has an entry for each, named `<package>-<group>`, and its `OUTPUT` goes in `OUTPUTS` in `tests/test_graph.py`.
- Put tests that call the real API in `test_<package>_live.py`, marked `live`; `just test-live` runs them.
  Where practical, include the checks behind the claims on the dataset's `data.md`, so a new release re-checks them.

### Docs

`tests/test_docs.py` checks that every package has its pages, in the nav.
A dataset, or a package that is both, has a directory under `docs/datasets/` holding five pages:

| Page | Holds |
|---|---|
| `index.md` | What a new user needs: install, fetch (or a link to the service that does), standardise, the variables, and how to cite the data |
| `data.md` | What the data mean, checked against the data |
| `standardise.md` | The standardisation graph and its node reference |
| `catena.md` | Contract types, and the catena nodes if there are any |
| `reference.md` | The CLI and the Python API |

A service that is not also a dataset has a directory under `docs/services/` holding two: `index.md`, on access, credentials, listing and fetching each product, and `reference.md`.

Copy the [COSMOS-UK](datasets/cosmos-uk/index.md) or [ICOS Carbon Portal](services/icoscp/index.md) pages, and add them to the `zensical.toml` nav, under Services, Datasets, or both, to the tables in `README.md` and `docs/index.md`, and to `PAGES` in `tests/test_docs.py`.

A page is generated from the code and the fixtures wherever it can be, so it cannot drift from them; `just docs` writes the generated parts to `docs/_generated/`, which is not committed, and the pages include them with `--8<--`.

| Part | How |
|---|---|
| Install, credentials and licence rows of an overview's table | Generated by `just usage` (`<package>-summary.md`), from the service's extra, `CREDENTIALS` in `xharvest/_kinds.py`, and the standardised fixtures' `license`; include it as the table's last line |
| Fetch and standardise examples, in Python and the CLI | Generated by `just usage` (`<package>-fetch.md`, `<package>-standardise.md`, and `<service>-<product>.md` for a service's page), from the CLI and the fixtures' sidecars, so they request what the fixtures hold |
| A citation example | Generated by `just usage` (`<package>-citation.md`), from the standardised fixtures' `references` |
| The table of variables, and the standardised fixtures as printed | Generated by `just variables` (`<package>.md`, `<package>-dataset.md`); add a function for the dataset to `scripts/render_variables.py` |
| The standardisation graph | Drawn by `just graphs` (`<package>.html`), in place of a hand-written list of what `standardise` does; its nodes link to the node reference on the same page |
| What `fetch` does, on a service's page | The docstrings, included with `:::` and their argument sections turned off, rather than repeated |
| Any other example | Hand-written, and run: `tests/test_docs_examples.py` runs every Python and shell block on every page, and the README, in order, against the fixtures and the mock services; it uses [Sybil](https://sybil.readthedocs.io), so mark a fragment that cannot run with `<!-- skip: next -->` on the line before it |
| What the data mean, judgement calls, limitations | Hand-written |

A new service needs its listing and fetch calls added to `_list` and `_fetch` in `scripts/render_usage.py`, and its mock to `conftest.py`.
`tests/test_docs.py` checks that every generated snippet is included, and that each overview includes its own.

- `data.md` must say what a timestamp means.
  Check claims like this against the data, not only the provider's docs, and record what was checked and how.
COSMOS-UK's timestamp convention, for example, was settled by summing the API's 30-minute values into daily ones.

## Before opening the pull request

- [ ] `uv run just` passes, and `uv run just test-live` passes against the real API.
- [ ] The package's pages are in the nav, the tables in `README.md` and `docs/index.md`, and `PAGES` in `tests/test_docs.py`.
- [ ] Anything this connector settled that the next one should follow is added to this page.
