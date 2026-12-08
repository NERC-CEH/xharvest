# Contributing

Contributions are welcome.
Please open a Pull Request against the `main` branch.

- To add a provider, read [Adding a connector](docs/adding-a-connector.md) first: it starts with opening an issue.
- [`docs/adr/`](docs/adr/) records the design decisions and why they were made; read them before proposing a change to the package's shape.
- xharvest is alpha, with no external users: make breaking changes rather than adding compatibility shims.

## Getting started

This project uses [`uv`](https://docs.astral.sh/uv/).
Install the project and its development dependencies with

```sh
uv sync
```

A [`justfile`](justfile) provides the common tasks. Run everything with

```sh
just
```

or individually:

| Command | What it does |
|---|---|
| `just lint` | `ruff format`, then `ruff check --fix` |
| `just lint-check` | Non-mutating variant, used by CI |
| `just typecheck` | `pyright` |
| `just test` | `pytest`, leaving out tests that call real APIs |
| `just test-live` | Only the tests that call real APIs |
| `just test-cov` | `pytest` with coverage, failing under 90% |
| `just doctest` | Run the doctest examples in `src/` |
| `just docs` | `zensical build` |
| `just docs-serve` | The same, with a live-reloading local server |

If you don't have `just` on your PATH, prefix with `uv run`, e.g. `uv run just test`.

Consider installing [`pre-commit`](https://pre-commit.com/) so that the hooks in [`.pre-commit-config.yaml`](.pre-commit-config.yaml) run before each commit:

```sh
uv tool install pre-commit
pre-commit install
```

## Dependencies and tooling

- Tool versions are pinned in three places that must stay in step: `[dependency-groups] dev` in `pyproject.toml`, the revs in `.pre-commit-config.yaml`, and the `uv_build` bound in `[build-system]`.
- The project was generated from a [copier template](https://github.com/jmarshrossney/python-package-template).
  Never hand-edit `.copier-answers.yml`: to change an answer, run `copier update --vcs-ref <current _commit> --data key=value`, then resolve every conflict to the project's side.

## Documentation

The documentation is built with [Zensical](https://zensical.org/) from the Markdown in `docs/`.
Provider pages generate their Python API reference from docstrings with [mkdocstrings](https://mkdocstrings.github.io/), and their CLI reference from the typer app with [mkdocs-typer2](https://github.com/syn54x/mkdocs-typer2).
`docs/adr/` is excluded from the build; the ADRs are read on GitHub.

Preview the site locally with `just docs-serve`.

## Style

- Ruff enforces formatting and lint; see `[tool.ruff]` in `pyproject.toml`.
- Public functions and classes in `src/` need docstrings, in [Google style](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings).
- Type annotations are expected; `pyright` runs over `src/` and `tests/`.

## Releasing

Every PR merges to `main`; a release is a tag on it, made by the maintainer only.
Nothing is published to PyPI; users install a tag from GitHub.

1. `uv version --bump rc` (`0.2.0.dev1` → `0.2.0rc1`, `0.2.0rc1` → `0.2.0rc2`), or `--bump stable` for a full release, and commit it to `main`.
2. `just release`, which refuses a dev version, a dirty tree, a `main` that differs from `origin/main`, or runtime dependencies or extras the release cannot name (`just check-release-deps`): a path source or a git source following a branch, and for a stable version a pre-release specifier or a git source pinned to a commit or a pre-release tag.
   It creates the GitHub release with notes generated from the PRs merged since the previous release; edit them on GitHub to add anything, such as upgrade steps, that a PR title cannot say.
   For a stable release after pre-releases, check the notes cover everything since the last stable release, and if not, regenerate them on the release's edit page with that tag as the previous one.
3. After a full release, `uv version --bump minor --bump dev` and commit, so a git install of `main` does not report the released version.
   After a pre-release, `main` keeps reporting the rc version until the next bump; that is accepted.

A pre-release lets downstream projects test unreleased work by pinning its tag (`@v0.2.0rc1`), while everyone else keeps the last stable release.

The docs site deploys only on a stable release, so it documents the latest one.
To rebuild a release's docs: `gh workflow run docs.yml -f ref=v0.2.0`.
