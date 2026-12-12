"""Checks the package pages against the rules in `docs/adding-a-connector.md`."""

import importlib
import re
import tomllib
from pathlib import Path
from types import ModuleType

import pytest

from xharvest._kinds import DATASETS, SERVICES
from xharvest.cli._sources import fetch_command, python_fetch

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs"

PAGES = {
    "cosmos": "datasets/cosmos-uk",
    "icoscp": "services/icoscp",
    "fluxnet": "datasets/fluxnet",
    "icos_etc": "datasets/icos-etc",
}
"""Each package's directory of pages, relative to `docs/`."""

DATASET_PAGES = ["index.md", "data.md", "standardise.md", "catena.md", "reference.md"]
"""The pages every dataset, and every package that is both, has, in nav order."""

SERVICE_PAGES = ["index.md", "reference.md"]
"""The pages a service that is not also a dataset has, in nav order."""

PACKAGES = list(dict.fromkeys(SERVICES + DATASETS))


def _pages(package: str) -> list[str]:
    return DATASET_PAGES if package in DATASETS else SERVICE_PAGES


def _nav() -> dict[str, list[str]]:
    """Each top-level nav section's title and the pages under it."""

    def pages(entries) -> list[str]:
        found = []
        for entry in entries:
            for value in entry.values() if isinstance(entry, dict) else [entry]:
                found += pages(value) if isinstance(value, list) else [value]
        return found

    nav = tomllib.loads((ROOT / "zensical.toml").read_text())["project"]["nav"]
    return {title: pages([v]) for entry in nav for title, v in entry.items()}


def test_every_package_has_pages():
    assert sorted(PAGES) == sorted(PACKAGES)


@pytest.mark.parametrize("package", PACKAGES)
def test_every_package_has_its_pages(package):
    directory = DOCS / PAGES[package]
    assert sorted(p.name for p in directory.glob("*.md")) == sorted(_pages(package))


@pytest.mark.parametrize(
    ("section", "packages"), [("Services", SERVICES), ("Datasets", DATASETS)]
)
def test_the_nav_lists_each_package_under_its_kinds(section, packages):
    expected = [f"{PAGES[p]}/{page}" for p in packages for page in _pages(p)]
    assert _nav()[section] == expected


def _public(module: ModuleType, prefix: str) -> list[str]:
    """Every public name, with the public modules' names under theirs."""
    names = []
    for name in module.__all__:
        names.append(f"{prefix}.{name}")
        value = getattr(module, name)
        if isinstance(value, ModuleType) and hasattr(value, "__all__"):
            names += _public(value, f"{prefix}.{name}")
    return names


def _documented(path: str, text: str) -> bool:
    # Rendered from its docstring, or named in code by any tail of its path:
    # `fetch`, `fluxnet.fetch`, `icoscp.fluxnet.fetch`.
    parts = path.split(".")
    tails = [".".join(parts[i:]) for i in range(len(parts))]
    directive = rf"^::: xharvest\.{re.escape(path)}$"
    named = "|".join(rf"`{re.escape(tail)}`" for tail in tails)
    return any(re.search(p, text, re.MULTILINE) for p in (directive, named))


@pytest.mark.parametrize("package", PACKAGES)
def test_every_public_name_is_documented(package):
    module = importlib.import_module(f"xharvest.{package}")
    pages = sorted((DOCS / PAGES[package]).glob("*.md"))
    text = "\n".join(page.read_text() for page in pages)
    missing = [path for path in _public(module, package) if not _documented(path, text)]
    assert not missing, f"not on the {package} pages: {missing}"


@pytest.mark.parametrize("package", [p for p in DATASETS if p not in SERVICES], ids=str)
def test_dataset_overview_names_its_fetch_commands(package):
    # A dataset that fetches nothing itself says what does, for every source.
    text = (DOCS / PAGES[package] / "index.md").read_text()
    for source in importlib.import_module(f"xharvest.{package}").SOURCES:
        assert fetch_command(*source) in text
        assert python_fetch(*source) in text
