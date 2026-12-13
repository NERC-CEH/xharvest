# Adding a connector

- A connector is a **service** package, which lists and downloads files with provenance and standardises nothing; a **dataset** package, which standardises one dataset whichever service fetched it; or a package that is both, as COSMOS-UK is ([ADR 4](https://github.com/NERC-CEH/xharvest/blob/main/docs/adr/0004-services-and-datasets.md)).
- [CONTRIBUTING.md](https://github.com/NERC-CEH/xharvest/blob/main/CONTRIBUTING.md) covers setting up, running the checks, and keeping pinned tools in step.

## Propose it

- Open an issue on [NERC-CEH/xharvest](https://github.com/NERC-CEH/xharvest/issues) before writing code, covering:
    - **provider and data**: the service, datasets or variables, and who will use them;
    - **services and datasets**: which existing packages it extends, and which it adds;
    - **licence**: does it allow committing a few days of raw output as a test fixture?
    - **access**: account, API key or licence acceptance;
    - **dependencies**: the client library and what it pulls in (GDAL, say, affects everyone, since all extras share one lockfile);
    - **raw format**, and how far it is from netCDF with CF units;
    - **source-specific preparation**: fill values, scale factors, QC flags, de-accumulation.
- A provider whose licence forbids committing fixtures, or whose client library will not resolve alongside the others, is better served by a separate package.

## Write it

- Each service and dataset is a subpackage of `xharvest`, listed in `SERVICES`, `DATASETS` or both in `xharvest/_kinds.py`.
- Copy from `xharvest.cosmos` for a package that is both, `xharvest.icoscp` for a service, and `xharvest.fluxnet` for a dataset.
- The [ADRs](https://github.com/NERC-CEH/xharvest/tree/main/docs/adr) explain why the package is shaped this way.

| Module | Kind | What it does | May import |
|---|---|---|---|
| `_fetch.py`, or a module per product | Service | `fetch(...) -> list[Path]`: downloads raw files to a directory, skipping any already present; and a function listing what can be fetched. | The service's client library, through `require` |
| `_pipeline.py` | Dataset | The nodes of the standardisation graph (see below). | xarray, `hamilton` |
| `_standardise.py` | Dataset | `standardise(paths) -> xr.Dataset`, which runs the graph, and `to_netcdf(paths, out)`. | xarray |
| `_variables.py` | Dataset | One contract type per standardised variable, and `VARIABLES`, mapping each variable's name to its type. | `xarray-annotated` |
| `nodes.py` (optional) | Dataset | Contract-annotated node functions for source-specific preparation, registered in the `catena.modules` entry-point group. | `xarray-annotated`, `hamilton` |

- `tests/test_layout.py` enforces the import rules in the table, and the split: a service has no graph, contracts or nodes, and a dataset never fetches.
- A service whose products are listed and fetched separately has a public module and a command group per product, as `xharvest.icoscp.fluxnet` and `xharvest.icoscp.etc_l2` do.
- `__init__.py` lists the public API in `__all__`, and the package's page names each name in it, and in each public module it lists; `tests/test_docs.py` checks this.
- The CLI command group in `cli/` calls these functions and adds nothing the Python API cannot do.
- A reader for a file format other datasets also read is a module of nodes apart from `_pipeline`, in the dataset named for the format, as `xharvest.fluxnet._archive` is ([ADR 3](https://github.com/NERC-CEH/xharvest/blob/main/docs/adr/0003-fluxnet-and-icos-connectors.md)).
- A reader for a format a service itself produces lives in the service.

### Standardisation graph

- `standardise` runs a Hamilton graph built from `_pipeline.py` and any shared format module, from one input, `paths`, to one output, `dataset`, so a reader can see each thing done to the provider's data ([ADR 2](https://github.com/NERC-CEH/xharvest/blob/main/docs/adr/0002-standardise-as-hamilton-graph.md)).
- Where the files hold datasets that share no dimensions, as ICOS ETC archives hold LAI and soil texture, the graph ends in one node returning a Dataset for each, named in `OUTPUT` in `_standardise.py`, and `standardise(paths, group)` returns one; see `xharvest.icos_etc`.
- One node does one thing, to every site and variable at once: never a node per site or per variable, and no dynamic fan-out.
- Every node has a docstring saying what it does and why, and an `action` tag from `xharvest._graph.ACTIONS`.
- Tag a decision the provider does not state `interprets`, so it stands out in the graph.
- A `checks` node returns what it checked, and the nodes after it take that, since Hamilton runs only the nodes the output needs.
- Helpers are private (`_name`), and only for mechanics within one node; any decision about the data is a node.
- Run the graph with `xharvest._graph.run`, which keeps Hamilton's error logging quiet and raises the node's exception unchanged.
- Add the graph to `GRAPHS` in `tests/test_graph.py`, which checks the rules above, and in `scripts/render_graphs.py`, which draws it for the docs.
- Never register a pipeline module in `catena.modules`.

### Dependencies

- A service's third-party dependencies go in an extra named after it, and in `all`.
- A dataset should need none beyond xharvest's own.
- Import them inside the function that needs them, with `xharvest._extras.require`, so the subpackage imports without them.

### Provenance

- Standardisation cannot recover where or when a raw file came from, so capture it at fetch time.
- A service writes every raw file with `xharvest.provenance.save`, which records the service's package name and its own identifier for the product, and skips a download only if `provenance.is_fetched` says so.
- It puts anything else `standardise` needs that the raw file omits, such as COSMOS-UK site names, in the sidecar's `metadata`.
- Where the provider publishes BibTeX for what it serves, as the ICOS Carbon Portal does for each archive, the service records it in the sidecar's `metadata` as `bibtex`.
- A citation no provider publishes as BibTeX goes in `docs/references.bib`, with where it came from.
- A dataset accepts, in a `checks` node, only the services and products it can read, and chooses its reader from them where services encode the dataset differently.
- It lists those services and products in a public `SOURCES`, from which its CLI help names the commands that fetch them; `tests/test_cli.py` checks that each names a real command, and `tests/test_docs.py` that the dataset's page names it too.
- The standardised dataset carries the global attributes in `provenance.PROVENANCE_ATTRS`, with `source` naming the service the files came from.

### Standardised output

- The output meets [Standardised files](output.md), and also has:
    - named dimensions, and at most one time dimension;
    - where the data cannot tell you which clock the provider's times are in, times kept as written, with `time`'s `long_name` saying so ([as ICOS ETC does](datasets/icos-etc.md#time-zone));
    - `time_bounds`, with `bounds = "time_bounds"` on `time`, whenever values aggregate over a period, because providers differ on whether a stamp marks its period's start or end;
    - a CF `units` attribute on every data variable, valid under `xarray_annotated.units.use_cf_units()`.
- A provider unit string with no known CF equivalent raises `ProviderError` rather than passing through.

### Contract types

- `_variables.py` is the single source of truth for what the standardised variables look like, to catena and to anyone writing a node.
- Each type is `Annotated[xr.DataArray, ...]` with the provider's `Unit` and the `Coords` every variable carries.
- `typing.Annotated` treats equal metadata as equal types, so a type's name documents intent but does not tell variables apart; `VARIABLES` pairs each variable with its contract.
- Name a type after its quantity without a dataset prefix (`Precip`, not `CosmosPrecip`), since users write `cosmos.Precip`.
- Declare `Dims` only if no reasonable selection removes one, and leave `Freq` to consumers unless the provider fixes it.
- `tests/test_contracts.py` checks that `VARIABLES` covers every standardised variable, that the fixtures meet it, and that no node input contradicts it.

### Nodes

- Name a node's data parameters after the standardised variables they read, and the node itself with the provider in it, as `cosmos_vwc_snow_masked` is.
- Decorate every node with `xharvest._suffix.follows_suffix("<provider>_suffix")`, outermost, so a config can give the node and its inputs the input section's suffix; `tests/test_contracts.py` fails for any node that does not.
- Make settings keyword-only; they keep their names.

### Errors

- Raise `xharvest.errors.ProviderError` when a provider cannot be reached, rejects a request, or returns something unreadable, with the provider's own message where it gives one.
- Re-raise the client library's transport errors (e.g. `httpx.TransportError`) as `ProviderError`, so callers handle one exception.
- Where the provider publishes a checksum, verify each download against it and raise `ProviderError` on a mismatch, as `icoscp.fluxnet.fetch` does.

### Tests

- Tests must not touch the network or need credentials.
- Commit a few days of real raw output under `tests/fixtures/<dataset>/`, trimmed to what the tests need, with a `make_fixtures.py` that regenerates it with the service's `fetch`.
- Never hand-edit fixtures.
- Regenerated data files should be byte-identical; if they are not, the provider has revised its data.
- Where the service serves only large files, as the ICOS Carbon Portal does, `make_fixtures.py` fetches one and writes a trimmed copy under the same name, keeping the real sidecar.
- Let `fetch` accept a client (as `cosmos.fetch` takes an `httpx.Client`), and test it against a mock transport serving the fixtures.
- Test anything that must match the provider's own encoding, such as a checksum, against a value the provider published, as `test_sha256_is_in_the_portals_form` does: a mock that computes checksums with the function under test agrees with it whatever it does.
- Add a dataset to `CONNECTORS` in `tests/test_contracts.py`, which checks the standardised output against `VARIABLES` and the node contracts against both; a test fails until you do.
- A dataset whose files hold several datasets has an entry for each, named `<package>-<group>`, and its `OUTPUT` goes in `OUTPUTS` in `tests/test_graph.py`.
- Put tests that call the real API in `test_<package>_live.py`, marked `live`; `just test-live` runs them.
- Where practical, include the checks behind the claims under the dataset's About the data, so a new release re-checks them.

### Docs

- Each package has one page: `docs/datasets/<name>.md` for a dataset or a package that is both, `docs/services/<name>.md` for a service that is not also a dataset.
- A dataset's page has these sections, in this order: Fetch, Standardise (with Variables), About the data, Citing the data, Using with catena, How standardisation works, Reference.
- A service's page has: List and fetch, a section per product, Reference.
- Copy the [COSMOS-UK](datasets/cosmos-uk.md) or [ICOS Carbon Portal](services/icoscp.md) page, and add it to the `zensical.toml` nav (a package that is both goes under Datasets only), to the table in `docs/index.md`, and to `PAGES` in `tests/test_docs.py`; the tests fail until all three are done.
- Say only what differs from [Standardised files](output.md) and [Using with catena](catena.md); add to those pages anything every dataset shares.
- A page is generated from the code and the fixtures wherever it can be, so it cannot drift from them.
- `just docs` writes the generated parts to `docs/_generated/`, which is not committed, and the page includes them with `--8<--`:

| Part | How |
|---|---|
| Install, credentials and licence rows of the page's opening table | Generated by `just usage` (`<package>-summary.md`), from the service's extra, `CREDENTIALS` in `xharvest/_kinds.py`, and the standardised fixtures' `license`; include it as the table's last line |
| Fetch and standardise examples, in Python and the CLI | Generated by `just usage` (`<package>-fetch.md`, `<package>-standardise.md`, and `<service>-<product>.md` for a service's page), from the CLI and the fixtures' sidecars, so they request what the fixtures hold |
| Citations | Every citation is a key in `docs/_generated/references.bib`, which `just usage` writes from `docs/references.bib` and the BibTeX the fixture sidecars record; `<package>-citation.md` cites each fixture archive, keyed `<package>-<station>`. Cite with `[@key]`, and place the bibliography with `<!-- bibliography -->`; a missing key fails the build |
| The table of variables, and the standardised fixtures as printed | Generated by `just variables` (`<package>.md`, `<package>-dataset.md`); add a function for the dataset to `scripts/render_variables.py` |
| The standardisation graph | Drawn by `just graphs` (`<package>.html`), in place of a hand-written list of what `standardise` does; its nodes link to the node reference on the same page |
| The CLI and Python API reference | The CLI from the typer app with mkdocs-typer2, and the API from docstrings with `:::` |
| Any other example | Hand-written, and run: `tests/test_docs_examples.py` runs every Python and shell block on every page, and the README, in order, against the fixtures and the mock services; it uses [Sybil](https://sybil.readthedocs.io), so mark a fragment that cannot run with `<!-- skip: next -->` on the line before it |
| What the data mean, judgement calls, limitations | Hand-written, under About the data |

- A new service needs its listing and fetch calls added to `_list` and `_fetch` in `scripts/render_usage.py`, and its mock to `conftest.py`.
- `tests/test_docs.py` checks that every generated snippet is included, and that each page includes its own.
- About the data must say what a timestamp means, checked against the data rather than only the provider's docs, with what was checked and how; COSMOS-UK's timestamp convention, for example, was settled by summing the API's 30-minute values into daily ones.

## Before opening the pull request

- [ ] `uv run just` passes, and `uv run just test-live` passes against the real API.
- [ ] Anything this connector settled that the next one should follow is added to this page.
