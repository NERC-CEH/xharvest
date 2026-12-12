"""Checks the import rules in CONTRIBUTING.md and the package split in ADR 4."""

import ast
import tomllib
from pathlib import Path

import pytest

from xharvest._kinds import DATASETS, SERVICES

SRC = Path(__file__).parents[1] / "src" / "xharvest"
MODULES = sorted(SRC.rglob("*.py"))

# Imported only through `xharvest._extras.require`, never at module level.
EXTRAS = {"httpx"}


def _is_type_checking_block(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.If)
        and isinstance(node.test, ast.Name)
        and node.test.id == "TYPE_CHECKING"
    )


def _walk(node: ast.AST):
    # Imports under `if TYPE_CHECKING:` never run, so they do not count.
    yield node
    for child in ast.iter_child_nodes(node):
        if not _is_type_checking_block(child):
            yield from _walk(child)


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    names = set()
    for node in _walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


def _id(path: Path) -> str:
    return str(path.relative_to(SRC))


@pytest.mark.parametrize("path", MODULES, ids=_id)
def test_nothing_imports_catena(path):
    assert "catena" not in _imports(path)


@pytest.mark.parametrize(
    "path",
    [p for p in MODULES if p.stem not in {"_variables", "nodes", "__init__"}],
    ids=_id,
)
def test_only_contracts_and_nodes_import_xarray_annotated(path):
    assert "xarray_annotated" not in _imports(path)


@pytest.mark.parametrize("path", MODULES, ids=_id)
def test_extras_are_imported_lazily(path):
    assert not _imports(path) & EXTRAS


# The split between services and datasets, ADR 4.

PACKAGES = sorted(
    p.parent.name for p in SRC.glob("*/__init__.py") if p.parent.name != "cli"
)
SERVICE_ONLY = sorted(set(SERVICES) - set(DATASETS))
DATASET_ONLY = sorted(set(DATASETS) - set(SERVICES))


def _modules(package: str) -> list[Path]:
    return sorted((SRC / package).rglob("*.py"))


def _strings(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    return {
        n.value
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    }


def test_every_package_is_a_service_or_a_dataset():
    assert sorted(set(SERVICES) | set(DATASETS)) == PACKAGES


@pytest.mark.parametrize("package", SERVICES)
def test_fetching_is_not_a_graph(package):
    # Downloading stays imperative (ADR 2).
    fetching = [
        p for p in _modules(package) if p.stem not in {"_standardise", "_pipeline"}
    ]
    for path in fetching:
        if package in DATASETS and path.stem in {"nodes", "_variables"}:
            continue
        assert "hamilton" not in _imports(path), _id(path)


@pytest.mark.parametrize("package", SERVICE_ONLY)
def test_services_standardise_nothing(package):
    stems = {p.stem for p in _modules(package)}
    assert not stems & {"_standardise", "_pipeline", "_variables", "nodes"}
    for path in _modules(package):
        assert not _imports(path) & {"hamilton", "xarray_annotated"}, _id(path)


@pytest.mark.parametrize("package", DATASET_ONLY)
def test_datasets_fetch_nothing(package):
    stems = {p.stem for p in _modules(package)}
    assert "_fetch" not in stems
    for path in _modules(package):
        # `require("httpx", ...)` names its module as a string.
        assert not _strings(path) & EXTRAS, _id(path)
        assert "save" not in _from_provenance(path), _id(path)


def _from_provenance(path: Path) -> set[str]:
    tree = ast.parse(path.read_text())
    return {
        alias.name
        for n in ast.walk(tree)
        if isinstance(n, ast.ImportFrom) and (n.module or "").endswith("provenance")
        for alias in n.names
    }


@pytest.mark.parametrize("package", DATASETS)
def test_datasets_standardise(package):
    stems = {p.stem for p in _modules(package)}
    assert {"_standardise", "_pipeline", "_variables"} <= stems


def test_catena_finds_only_datasets():
    entry_points = tomllib.loads((SRC.parents[1] / "pyproject.toml").read_text())
    modules = entry_points["project"]["entry-points"]["catena.modules"].values()
    assert {m.split(".")[1] for m in modules} <= set(DATASETS)
