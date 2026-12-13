"""Write the usage snippets the service and dataset pages include.

Run through `just usage`, which `just docs` runs before each build. Writes
`docs/_generated/usage/`, which is not committed:

- `<dataset>-summary.md`: the install, credentials and licence rows of the
  dataset page's opening table, and `<service>-summary.md` the first two for a
  service's;
- `<dataset>-fetch.md`: how to list and fetch what the dataset reads, in Python
  and on the command line;
- `<dataset>-standardise.md`: how to standardise it;
- `<dataset>-citation.md`: a bullet citing the fixture archives, if their
  sidecars record BibTeX;
- `<service>-<product>.md`: how to list and fetch one product of a service.

It also writes `docs/_generated/references.bib`, the bibliography the docs cite
from: `docs/references.bib`, then the BibTeX each fixture sidecar records, keyed
`<dataset>-<station>`.

Everything comes from the code and the committed fixtures: the commands from the
CLI and each dataset's `SOURCES`, the identifiers and dates from the fixtures'
sidecars, the licence from the standardised fixtures. So the
examples are real requests, and `tests/test_docs_examples.py` runs them.
"""

import functools
import importlib
import re
import tomllib
from collections import defaultdict
from datetime import date
from pathlib import Path

import xarray as xr

from xharvest._kinds import CREDENTIALS, DATASETS, SERVICES
from xharvest.cli._sources import fetch_command, python_fetch
from xharvest.provenance import Retrieval, is_sidecar, read_sidecar, sidecar_path

ROOT = Path(__file__).parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
OUT = ROOT / "docs" / "_generated" / "usage"
BIBLIOGRAPHY = ROOT / "docs" / "_generated" / "references.bib"
SOURCE = "git+https://github.com/NERC-CEH/xharvest"
RAW = "data/raw"

Source = tuple[str, str]


def raw_fixtures(dataset: str) -> list[Path]:
    """The dataset's fixture files that were fetched, i.e. have a sidecar."""
    paths = sorted((FIXTURES / dataset).iterdir())
    return [p for p in paths if not is_sidecar(p) and sidecar_path(p).exists()]


def _retrievals(dataset: str) -> dict[Source, list[Retrieval]]:
    found: dict[Source, list[Retrieval]] = defaultdict(list)
    for path in raw_fixtures(dataset):
        retrieval = read_sidecar(path)
        found[retrieval.service, retrieval.product].append(retrieval)
    return dict(found)


@functools.cache
def standardised(dataset: str) -> xr.Dataset:
    """The dataset's fixtures, standardised; the first group, if it has groups."""
    module = importlib.import_module(f"xharvest.{dataset}")
    args = [next(iter(module.GROUPS))] if hasattr(module, "GROUPS") else []
    return module.standardise(raw_fixtures(dataset), *args)


def _list(source: Source) -> tuple[str, str]:
    """The Python call and the command that list what `source` serves."""
    command = fetch_command(*source).removesuffix(" fetch")
    function = python_fetch(*source).removesuffix(".fetch")
    if function == "cosmos":
        return "cosmos.sites()", f"{command} sites"
    return f"{function}.archives()", f"{command} list"


def _fetch(source: Source, retrievals: list[Retrieval]) -> tuple[str, str]:
    """The Python call and the command that fetch the fixtures of `source`."""
    command, function = fetch_command(*source), python_fetch(*source)
    if source[0] == "cosmos":
        ids = sorted({s for r in retrievals for s in r.metadata["site_names"]})
        periods = [r.params["datetime"].split("/") for r in retrievals]
        start = min(date.fromisoformat(p[0][:10]) for p in periods)
        end = max(date.fromisoformat(p[1][:10]) for p in periods)
        quoted = ", ".join(f'"{i}"' for i in ids)
        dates = f"date({start.year}, {start.month}, {start.day}), " + (
            f"date({end.year}, {end.month}, {end.day})"
        )
        return (
            f'raw = {function}([{quoted}], {dates}, "{RAW}")',
            f"{command} {' '.join(ids)} --start {start} --end {end} --out {RAW}",
        )
    ids = sorted({r.metadata["station_id"] for r in retrievals})
    quoted = ", ".join(f'"{i}"' for i in ids)
    return (
        f'raw = {function}([{quoted}], "{RAW}")',
        f"{command} {' '.join(ids)} --out {RAW}",
    )


def _block(language: str, lines: list[str]) -> str:
    return f"```{language}\n" + "\n".join(lines) + "\n```\n"


def _imports(sources: list[Source], also: list[str]) -> list[str]:
    lines = []
    if any(s[0] == "cosmos" for s in sources):
        lines.append("from datetime import date")
    names = sorted({s[0] for s in sources} | set(also))
    return [*lines, f"from xharvest import {', '.join(names)}", ""]


def fetch_snippet(dataset: str) -> str:
    """List and fetch every source of the dataset's fixtures."""
    retrievals = _retrievals(dataset)
    python, shell = _imports(list(retrievals), [dataset]), []
    for source, found in retrievals.items():
        listed, list_command = _list(source)
        fetched, fetch_line = _fetch(source, found)
        python += [listed, fetched]
        shell += [list_command, fetch_line]
    if len(retrievals) > 1:
        raise NotImplementedError("one fetch example per source is not written yet")
    return _block("python", python) + "\n" + _block("sh", shell)


def standardise_snippet(dataset: str) -> str:
    """Standardise the fetched files, in Python and on the command line."""
    module = importlib.import_module(f"xharvest.{dataset}")
    suffix = raw_fixtures(dataset)[0].suffix
    command = f"xharvest {dataset.replace('_', '-')} standardise {RAW}/*{suffix}"
    if hasattr(module, "GROUPS"):
        group = next(iter(module.GROUPS))
        name = group.lower()
        python = [
            f'{name} = {dataset}.standardise(raw, "{group}")',
            f'{dataset}.to_netcdf(raw, "data/{name}.nc", "{group}")',
        ]
        shell = f"{command} --group {group} --out data/{name}.nc"
    else:
        python = [f'{dataset}.to_netcdf(raw, "data/{dataset}.nc")']
        shell = f"{command} --out data/{dataset}.nc"
    return _block("python", python) + "\n" + _block("sh", [shell])


def _extras() -> set[str]:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    return set(pyproject["project"]["optional-dependencies"])


def _links(text: str) -> str:
    """Autolink bare URLs, so markdown renders them as links."""
    return re.sub(r"(?<!\]\()(?<!<)(https?://[^\s)>]+)", r"<\1>", text)


def service_summary_snippet(service: str) -> str:
    """The install and credentials rows of a service page's opening table."""
    return (
        f'| Install | `pip install "xharvest[{service}] @ {SOURCE}"` |\n'
        f"| Credentials | {CREDENTIALS[service] or 'None'} |\n"
    )


def summary_snippet(dataset: str) -> str:
    """The install, credentials and licence rows of a dataset page's opening table."""
    services = sorted({s for s, _ in _retrievals(dataset)})
    extras = [s for s in services if s in _extras()]
    install = " or ".join(f'`pip install "xharvest[{e}] @ {SOURCE}"`' for e in extras)
    if dataset not in SERVICES:
        install += ", for fetching"
    credentials = "; ".join(CREDENTIALS[s] or "None" for s in services)
    licence = _links(standardised(dataset).attrs["license"])
    return (
        f"| Install | {install} |\n"
        f"| Credentials | {credentials} |\n"
        f"| Licence | {licence}, as the standardised file's `license` attribute "
        "gives it |\n"
    )


def _bibtex(dataset: str) -> dict[str, str]:
    """The portal's BibTeX for each fixture archive, keyed `<dataset>-<station>`."""
    entries = {}
    for path in raw_fixtures(dataset):
        metadata = read_sidecar(path).metadata
        if not metadata.get("bibtex"):
            continue
        key = f"{dataset}-{metadata['station_id']}"
        entry = metadata["bibtex"].replace("\r\n", "\n")
        entries[key] = re.sub(r"^@(\w+)\{[^,]*,", rf"@\1{{{key},", entry)
    return dict(sorted(entries.items()))


def bibliography() -> str:
    """`docs/references.bib`, then the portal's entries for every fixture archive."""
    entries = [(ROOT / "docs" / "references.bib").read_text().rstrip()]
    for dataset in DATASETS:
        entries += _bibtex(dataset).values()
    return "\n\n".join(entries) + "\n"


def citation_snippet(dataset: str) -> str | None:
    """A bullet citing every fixture archive, from the bibliography."""
    keys = _bibtex(dataset)
    if not keys:
        return None
    cited = "; ".join(f"@{key}" for key in keys)
    return f"- The test fixtures' archives, for example, are cited as [{cited}].\n"


def product_snippet(source: Source, dataset: str) -> str:
    """List and fetch one product of a service, with the dataset's fixtures."""
    retrievals = _retrievals(dataset)[source]
    listed, list_command = _list(source)
    fetched, fetch_line = _fetch(source, retrievals)
    python = [*_imports([source], []), listed, fetched]
    return _block("python", python) + "\n" + _block("sh", [list_command, fetch_line])


def snippets() -> dict[str, str]:
    """Every snippet, by its file name under `OUT`."""
    found = {}
    for service in SERVICES:
        if service not in DATASETS:
            found[f"{service}-summary.md"] = service_summary_snippet(service)
    for dataset in DATASETS:
        found[f"{dataset}-summary.md"] = summary_snippet(dataset)
        found[f"{dataset}-fetch.md"] = fetch_snippet(dataset)
        found[f"{dataset}-standardise.md"] = standardise_snippet(dataset)
        citation = citation_snippet(dataset)
        if citation is not None:
            found[f"{dataset}-citation.md"] = citation
        for source in _retrievals(dataset):
            if source[0] not in DATASETS:
                product = fetch_command(*source).split()[2]
                found[f"{source[0]}-{product}.md"] = product_snippet(source, dataset)
    return found


def main() -> None:
    """Write every snippet, and the bibliography."""
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in snippets().items():
        (OUT / name).write_text(text)
    BIBLIOGRAPHY.write_text(bibliography())


if __name__ == "__main__":
    main()
