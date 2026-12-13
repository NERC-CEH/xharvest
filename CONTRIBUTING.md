# Contributing

- Open a pull request against `main`.
- To add a provider, read [Adding a connector](docs/adding-a-connector.md) first: it starts with opening an issue.
- [`docs/adr/`](docs/adr/) records the design decisions and why they were made; read them before proposing a change to the package's shape.
- xharvest is alpha, with no external users: make breaking changes rather than adding compatibility shims.

## Getting started

- Install the project and its development dependencies with [`uv`](https://docs.astral.sh/uv/):

```sh
uv sync
```

- `just` runs lint, typecheck, the tests and the docs build; `just --list` lists every recipe.
- Without `just` on your PATH, prefix with `uv run`, e.g. `uv run just test`.
- [`pre-commit`](https://pre-commit.com/) runs the hooks in [`.pre-commit-config.yaml`](.pre-commit-config.yaml) before each commit:

```sh
uv tool install pre-commit
pre-commit install
```

## Dependencies and tooling

- Tool versions are pinned in three places that must stay in step: `[dependency-groups] dev` in `pyproject.toml`, the revs in `.pre-commit-config.yaml`, and the `uv_build` bound in `[build-system]`.
- The project was generated from a [copier template](https://github.com/jmarshrossney/python-package-template).
- Never hand-edit `.copier-answers.yml`: to change an answer, run `copier update --vcs-ref <current _commit> --data key=value`, then resolve every conflict to the project's side.

## Documentation

- The docs are built with [Zensical](https://zensical.org/) from `docs/`; preview them with `just docs-serve`.
- The API reference comes from docstrings, through [mkdocstrings](https://mkdocstrings.github.io/), and the CLI reference from the typer app, through [mkdocs-typer2](https://github.com/syn54x/mkdocs-typer2).
- `docs/adr/` is left out of the build; the ADRs are read on GitHub.

## Style

- Ruff enforces formatting and lint; see `[tool.ruff]` in `pyproject.toml`.
- Public functions and classes in `src/` need docstrings, in [Google style](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings).
- Type annotations are expected; `pyright` runs over `src/` and `tests/`.

## Releasing

- Every PR merges to `main`; a release is a tag on it, made by the maintainer only.
- Nothing is published to PyPI; users install a tag from GitHub.

1. `uv version --bump rc` (`0.2.0.dev1` → `0.2.0rc1`, `0.2.0rc1` → `0.2.0rc2`), or `--bump stable` for a full release, and commit it to `main`.
2. `just release`.
    - It refuses a dev version, a dirty tree, a `main` that differs from `origin/main`, or runtime dependencies the release cannot name (`just check-release-deps`): a path source or a git source following a branch, and for a stable version a pre-release specifier or a git source pinned to a commit or a pre-release tag.
    - It creates the GitHub release with notes generated from the PRs merged since the previous release; edit them on GitHub to add anything a PR title cannot say, such as upgrade steps.
    - For a stable release after pre-releases, check the notes cover everything since the last stable release; if not, regenerate them on the release's edit page with that tag as the previous one.
3. After a full release, `uv version --bump minor --bump dev` and commit, so a git install of `main` does not report the released version.
    - After a pre-release, `main` keeps reporting the rc version until the next bump; that is accepted.

- A pre-release lets downstream projects test unreleased work by pinning its tag (`@v0.2.0rc1`).
- The docs site deploys only on a stable release; to rebuild a release's docs, run `gh workflow run docs.yml -f ref=v0.2.0`.
