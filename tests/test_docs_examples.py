"""Runs every Python and shell example in the docs and the README.

Each page's examples run in order, in one namespace and one empty directory,
against the committed fixtures: fetching goes to the mock COSMOS-UK API and ICOS
Carbon Portal in `conftest.py`. Generated usage snippets are included as the docs
build includes them. A block that is a fragment, such as one line that assumes
a Dataset, is marked `<!-- not run -->` on the line before it.
"""

import glob
import re
import runpy
import shlex
from contextlib import nullcontext
from pathlib import Path

import pytest
import xarray as xr
from typer.testing import CliRunner

from xharvest.cli.app import app

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs"
SKIP = "<!-- not run -->"
INCLUDE = re.compile(r'^--8<-- "docs/_generated/([^"]+)"\n', re.MULTILINE)
BLOCK = re.compile(r"^(<!-- not run -->\n)?```(python|sh)\n(.*?)^```$", re.M | re.S)

PAGES = sorted(
    p
    for p in [*DOCS.rglob("*.md"), ROOT / "README.md"]
    if not {"adr", "_generated"} & set(p.relative_to(ROOT).parts)
)


@pytest.fixture(scope="session")
def usage() -> dict[str, str]:
    """The generated usage snippets, by their path under `docs/_generated`."""
    script = runpy.run_path(str(ROOT / "scripts" / "render_usage.py"))
    return {f"usage/{name}": text for name, text in script["snippets"]().items()}


def _expanded(page: Path, usage: dict[str, str]) -> str:
    # Graphs and variable tables hold no examples, so they are left out.
    return INCLUDE.sub(lambda m: usage.get(m.group(1), ""), page.read_text())


def _blocks(text: str) -> list[tuple[str, str]]:
    return [(m[2], m[3]) for m in BLOCK.finditer(text) if not m[1]]


@pytest.fixture
def services(monkeypatch, cosmos_api, icos_portal):
    from xharvest.cosmos import _fetch
    from xharvest.icoscp import _portal

    cosmos, portal = cosmos_api.client(), icos_portal.client()
    monkeypatch.setattr(_fetch, "_client", lambda _: nullcontext(cosmos))
    monkeypatch.setattr(_portal, "client", lambda *_: nullcontext(portal))


def _run_shell(code: str) -> None:
    runner = CliRunner()
    for line in code.splitlines():
        if not line.startswith("xharvest "):
            continue  # e.g. `pip install`
        args = []
        for arg in shlex.split(line)[1:]:
            matches = sorted(glob.glob(arg)) if glob.has_magic(arg) else [arg]
            assert matches, f"{arg} matches nothing"
            args += matches
        result = runner.invoke(app, args)
        assert result.exit_code == 0, f"{line}\n{result.output}"


@pytest.mark.parametrize("page", PAGES, ids=lambda p: str(p.relative_to(ROOT)))
def test_examples_run(page, usage, services, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    namespace: dict = {}
    for language, code in _blocks(_expanded(page, usage)):
        if language == "python":
            exec(compile(code, str(page), "exec"), namespace)
        else:
            # A shell is another process, where no Dataset holds a file open.
            for value in namespace.values():
                if isinstance(value, xr.Dataset):
                    value.close()
            _run_shell(code)


def test_skipped_blocks_are_few():
    # A skip is for a fragment; most examples should run.
    skipped = sum(page.read_text().count(SKIP) for page in PAGES)
    assert skipped <= 2
