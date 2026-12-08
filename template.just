# Maintained by jmarshrossney/python-package-template: `copier update` merges
# template changes into this file, and local edits here will conflict.
# The project's recipes go in `justfile`, which imports this file: one with
# the name of a recipe here replaces it.

set allow-duplicate-recipes
set positional-arguments
set script-interpreter := ["bash", "-euo", "pipefail"]

# The quick check suite. `[default]`, or the justfile's first recipe would be.
[default]
_: lint typecheck test docs

[doc('Format and lint, fixing what can be fixed')]
[group('check')]
lint:
  ruff format
  ruff check --fix

# Lint without changing files (for CI)
[group('check')]
lint-check:
  ruff format --check
  ruff check

# Type-check with pyright
[group('check')]
typecheck:
  pyright

# Run the tests
[group('test')]
test:
  pytest

# Run the tests with coverage
[group('test')]
test-cov:
  pytest --cov=xharvest --cov-report=term-missing --cov-fail-under=90

# Run the examples in docstrings
[group('test')]
doctest:
  pytest --doctest-modules src/xharvest

# `--clean`: zensical's cache does not see a change to a file included with
# `pymdownx.snippets`, so a regenerated snippet would be ignored.
[doc('Build the docs')]
[group('docs')]
docs: pre-docs
  zensical build --clean

# Runs before `docs`: redefine it in the justfile to generate what the docs
# include.
[private]
pre-docs:

# `zensical serve` has no `--clean`, so it can miss a regenerated snippet.
[doc('Serve the docs')]
[group('docs')]
docs-serve:
  zensical serve

# Update pinned tool versions and relock
[group('maintain')]
[script]
bump:
  v=$(uv self version --short)
  IFS=. read -r major minor _ <<< "$v"
  floor="$major.$minor.0"
  cap="$major.$((minor + 1)).0"
  pre-commit autoupdate \
    --repo https://github.com/astral-sh/ruff-pre-commit \
    --repo https://github.com/RobertCraigie/pyright-python \
    --repo https://github.com/jmarshrossney/desphinx
  sed -i.bak -E "/astral-sh\/uv-pre-commit/,/rev:/ s/(rev:[[:space:]]*)v?[0-9.]+/\1$v/" \
    .pre-commit-config.yaml
  sed -i.bak -E "s/uv_build>=[0-9.]+,<[0-9.]+/uv_build>=$floor,<$cap/" pyproject.toml
  rm .pre-commit-config.yaml.bak pyproject.toml.bak
  grep -q "rev: $v$" .pre-commit-config.yaml \
    || { echo "uv-pre-commit rev not rewritten in .pre-commit-config.yaml" >&2; exit 1; }
  grep -q "uv_build>=$floor,<$cap" pyproject.toml \
    || { echo "uv_build requirement not rewritten in pyproject.toml" >&2; exit 1; }
  uv lock
  # A uv inside the range builds with its own backend and skips resolving
  # uv_build; forcing PEP 517 checks what other frontends and uv versions see.
  out=$(mktemp -d)
  trap 'rm -rf "$out"' EXIT
  uv build --force-pep517 --wheel --out-dir "$out" >/dev/null \
    || { echo "uv_build>=$floor is not installable; it may be newer than the exclude-newer cutoff" >&2; exit 1; }
  git --no-pager diff --stat

# Tag and publish a release
[group('release')]
[script]
release: _on-pushed-main pre-release
  v=$(uv version --short)
  [[ $v != *dev* ]] || { echo "refusing to release dev version $v" >&2; exit 1; }
  just check-release-deps
  pre=
  [[ ! $v =~ (a|b|rc)[0-9]+$ ]] || pre=--prerelease
  git tag -a "v$v" -m "v$v"
  git push origin "v$v"
  gh release create "v$v" --verify-tag --generate-notes $pre

# Runs before `release` tags: redefine it in the justfile to add a check.
[private]
pre-release:

# Releases publish origin/main, so the local tree must match it.
[private]
[script]
_on-pushed-main:
  [[ $(git branch --show-current) == main ]] || { echo "not on main" >&2; exit 1; }
  git diff --quiet HEAD || { echo "uncommitted changes" >&2; exit 1; }
  git fetch --quiet origin main
  [[ $(git rev-parse HEAD) == $(git rev-parse origin/main) ]] \
    || { echo "main differs from origin/main" >&2; exit 1; }
  gh auth status >/dev/null || { echo "gh is not logged in" >&2; exit 1; }

# Checks the runtime dependencies and extras of the version in pyproject.toml;
# dependency groups are not checked, since users never install them.
# A stable version cannot allow a pre-release.
# Users install the tag, so its pyproject.toml must name the code it was tested
# with: a git source must be pinned to a tag, or for a pre-release to a commit,
# never a branch, and a stable release cannot pin a pre-release tag. Path
# sources are refused, url (archive) sources allowed.
[doc('Refuse runtime dependencies this release cannot name')]
[group('release')]
check-release-deps:
  #!/usr/bin/env -S uv run --quiet --no-project --with packaging python
  import re
  import subprocess
  import sys
  import tomllib
  from functools import cache

  from packaging.requirements import Requirement
  from packaging.utils import canonicalize_name
  from packaging.version import InvalidVersion, Version

  pyproject = tomllib.load(open("pyproject.toml", "rb"))
  project = pyproject["project"]
  stable = not Version(project["version"]).is_prerelease
  deps = project.get("dependencies", [])
  for extra in project.get("optional-dependencies", {}).values():
      deps += extra

  errors = []
  if stable:
      errors += [
          f"  {d}: allows a pre-release"
          for d in deps
          if Requirement(d).specifier.prereleases
      ]

  @cache
  def remote_refs(url):
      """Return the tags and branches of a git remote, or None if unreachable."""
      out = subprocess.run(
          ["git", "ls-remote", "--tags", "--heads", url.removeprefix("git+")],
          capture_output=True,
          text=True,
      )
      if out.returncode:
          return None
      refs = [line.split("\t")[1].removesuffix("^{}") for line in out.stdout.splitlines()]
      tags = {r.removeprefix("refs/tags/") for r in refs if r.startswith("refs/tags/")}
      heads = {r.removeprefix("refs/heads/") for r in refs if r.startswith("refs/heads/")}
      return tags, heads

  def is_prerelease(tag):
      try:
          return Version(tag).is_prerelease
      except InvalidVersion:
          return False

  def git_error(source):
      """Return why a git source cannot be released, or None."""
      ref = source.get("rev") or source.get("tag")
      if ref is None:
          return f"git source follows {source.get('branch', 'the default branch')}"
      refs = remote_refs(source["git"])
      if refs is None:
          return f"cannot list the refs of {source['git']}"
      tags, heads = refs
      if ref in tags:
          if stable and is_prerelease(ref):
              return f"git source pinned to pre-release tag {ref}"
          return None
      if ref in heads:
          return f"git source follows branch {ref}"
      if not re.fullmatch(r"[0-9a-f]{7,40}", ref):
          return f"{ref} is not a tag, branch or commit of {source['git']}"
      if stable:
          return f"git source pinned to commit {ref}, not a tag"
      return None

  names = {canonicalize_name(Requirement(d).name) for d in deps}
  sources = pyproject.get("tool", {}).get("uv", {}).get("sources", {})
  for name, entries in sources.items():
      if canonicalize_name(name) not in names:
          continue
      for source in entries if isinstance(entries, list) else [entries]:
          if "path" in source:
              errors.append(f"  {name}: path source, which users of the tag lack")
          elif "git" in source and (error := git_error(source)):
              errors.append(f"  {name}: {error}")

  if errors:
      errors = dict.fromkeys(errors)
      sys.exit(f"v{project['version']} cannot depend on these:\n" + "\n".join(errors))
