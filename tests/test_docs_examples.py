"""Runs every Python and shell example in the docs and the README, with Sybil.

Each page's examples run in order, in one namespace and one empty directory,
against the committed fixtures: fetching goes to the mock COSMOS-UK API and ICOS
Carbon Portal in `conftest.py`. Generated usage snippets are included as the docs
build includes them. A block that is a fragment, such as one line that assumes
a Dataset, is marked `<!-- skip: next -->` on the line before it.

Sybil parses and evaluates each page here, rather than collecting the pages
itself, because its collection hook would need a conftest at the repository
root, out of reach of the mock services in `tests/conftest.py`.
"""

import functools
import glob
import re
import runpy
import shlex
from contextlib import nullcontext
from pathlib import Path

import pytest
import xarray as xr
from sybil import Document, Example, Sybil
from sybil.parsers.markdown import CodeBlockParser, PythonCodeBlockParser, SkipParser
from typer.testing import CliRunner

from xharvest.cli.app import app

ROOT = Path(__file__).parents[1]
DOCS = ROOT / "docs"
INCLUDE = re.compile(r'^--8<-- "docs/_generated/([^"]+)"\n', re.MULTILINE)

PAGES = sorted(
    p
    for p in [*DOCS.rglob("*.md"), ROOT / "README.md"]
    if not {"adr", "_generated"} & set(p.relative_to(ROOT).parts)
)


@functools.cache
def _usage() -> dict[str, str]:
    """The generated usage snippets, by their path under `docs/_generated`."""
    script = runpy.run_path(str(ROOT / "scripts" / "render_usage.py"))
    return {f"usage/{name}": text for name, text in script["snippets"]().items()}


class _Page(Document):
    """A page with its generated usage snippets included.

    Graphs and variable tables hold no examples, so they are left out. Line
    numbers in a failure count lines of the page with its snippets included.
    """

    @classmethod
    def parse(cls, path, *parsers, encoding="utf-8"):
        text = Path(path).read_text(encoding=encoding)
        text = INCLUDE.sub(lambda m: _usage().get(m.group(1), ""), text)
        document = cls(text, path)
        for parser in parsers:
            for region in parser(document):
                document.add(region)
        return document


def _run_shell(example: Example) -> None:
    """Run each `xharvest` line through the CLI, in this process and its mocks."""
    # A shell is another process, where no Dataset holds a file open.
    for value in example.namespace.values():
        if isinstance(value, xr.Dataset):
            value.close()
    runner = CliRunner()
    for line in example.parsed.splitlines():
        if not line.startswith("xharvest "):
            continue  # e.g. `pip install`
        args = []
        for arg in shlex.split(line)[1:]:
            matches = sorted(glob.glob(arg)) if glob.has_magic(arg) else [arg]
            assert matches, f"{arg} matches nothing"
            args += matches
        result = runner.invoke(app, args)
        assert result.exit_code == 0, f"{line}\n{result.output}"


SYBIL = Sybil(
    parsers=[
        PythonCodeBlockParser(),
        CodeBlockParser(language="sh", evaluator=_run_shell),
        SkipParser(),
    ],
    document_types={".md": _Page},
)


@pytest.fixture
def services(monkeypatch, cosmos_api, icos_portal):
    from xharvest.cosmos import _fetch
    from xharvest.icoscp import _portal

    cosmos, portal = cosmos_api.client(), icos_portal.client()
    monkeypatch.setattr(_fetch, "_client", lambda _: nullcontext(cosmos))
    monkeypatch.setattr(_portal, "client", lambda *_: nullcontext(portal))


@pytest.mark.parametrize("page", PAGES, ids=lambda p: str(p.relative_to(ROOT)))
def test_examples_run(page, services, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for example in SYBIL.parse(page):
        example.evaluate()


def test_skipped_blocks_are_few():
    # A skip is for a fragment; most examples should run.
    skipped = sum(page.read_text().count("<!-- skip:") for page in PAGES)
    assert skipped <= 2
