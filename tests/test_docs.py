"""Checks the package pages against the rules in `docs/adding-a-connector.md`."""

import importlib
import re
import runpy
import tomllib
from pathlib import Path
from types import ModuleType

import pytest

from xharvest._kinds import CREDENTIALS, DATASETS, SERVICES

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs"

PAGES = {
    "cosmos": "datasets/cosmos-uk.md",
    "icoscp": "services/icoscp.md",
    "fluxnet": "datasets/fluxnet.md",
    "icos_etc": "datasets/icos-etc.md",
}
"""Each package's page, relative to `docs/`."""

PACKAGES = list(dict.fromkeys(SERVICES + DATASETS))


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


def test_the_home_page_links_every_package():
    links = set(re.findall(r"\]\(([^)#]+)", (DOCS / "index.md").read_text()))
    assert sorted(set(PAGES.values()) - links) == []


def test_every_package_page_is_a_package():
    found = [*(DOCS / "datasets").rglob("*"), *(DOCS / "services").rglob("*")]
    assert sorted(str(p.relative_to(DOCS)) for p in found) == sorted(PAGES.values())


@pytest.mark.parametrize(
    ("section", "packages"),
    [("Datasets", DATASETS), ("Services", [p for p in SERVICES if p not in DATASETS])],
)
def test_the_nav_lists_each_package_once(section, packages):
    # A package that is both is listed under Datasets only.
    assert _nav()[section] == [PAGES[p] for p in packages]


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
    text = (DOCS / PAGES[package]).read_text()
    missing = [path for path in _public(module, package) if not _documented(path, text)]
    assert not missing, f"not on the {package} page: {missing}"


@pytest.fixture(scope="session")
def usage() -> dict[str, str]:
    """The generated usage snippets, by file name."""
    return runpy.run_path(str(ROOT / "scripts" / "render_usage.py"))["snippets"]()


def _includes(page: Path) -> set[str]:
    pattern = r'^--8<-- "docs/_generated/usage/([^"]+)"$'
    return set(re.findall(pattern, page.read_text(), re.MULTILINE))


def test_every_generated_snippet_is_included(usage):
    included = set().union(*(_includes(p) for p in DOCS.rglob("*.md")))
    assert sorted(set(usage) - included) == []


@pytest.mark.parametrize("package", DATASETS)
def test_dataset_page_includes_its_usage(package):
    included = _includes(DOCS / PAGES[package])
    for kind in ["summary", "fetch", "standardise"]:
        assert f"{package}-{kind}.md" in included


@pytest.mark.parametrize("package", [p for p in SERVICES if p not in DATASETS])
def test_service_page_includes_each_product(package):
    commands = importlib.import_module(f"xharvest.cli.{package}").COMMANDS
    included = _includes(DOCS / PAGES[package])
    assert f"{package}-summary.md" in included
    assert {f"{package}-{c}.md" for c in commands.values()} <= included


def test_every_service_says_what_credentials_it_needs():
    assert sorted(CREDENTIALS) == sorted(SERVICES)


def test_install_commands_name_real_extras():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    extras = set(pyproject["project"]["optional-dependencies"])
    pages = [*DOCS.rglob("*.md"), ROOT / "README.md"]
    named = {
        extra
        for page in pages
        for found in re.findall(r"xharvest\[([\w,]+)\]", page.read_text())
        for extra in found.split(",")
    }
    assert named <= extras
