# This project's recipes. `copier update` never writes this file; the recipes it
# maintains are in `template.just`, imported below. A recipe here with the name
# of one there replaces it, and then no longer receives template changes.
#
# To add a step without replacing a recipe, redefine its hook:
#   pre-docs: generate     runs `generate` before `docs` builds
#   pre-release: check     runs `check` before `release` tags

import 'template.just'

# Run only the tests that call real provider APIs (network needed).
[group('test')]
test-live:
  pytest -m live

# Draw each connector's standardisation graph for the docs (needs Graphviz).
[group('docs')]
graphs:
  python scripts/render_graphs.py

# Tabulate each connector's standardised variables for the docs, from the fixtures.
[group('docs')]
variables:
  python scripts/render_variables.py

# Write each page's install, fetch and standardise snippets, from the code and fixtures.
[group('docs')]
usage:
  python scripts/render_usage.py

[private]
pre-docs: graphs variables usage

# Replaces the template's: `--strict` fails on any warning, such as a graph node
# whose link to its entry does not resolve.
[doc('Build the docs')]
[group('docs')]
docs: pre-docs
  zensical build --strict --clean

# Replaces the template's, which does not regenerate the graphs and tables.
[doc('Serve the docs')]
[group('docs')]
docs-serve: pre-docs
  zensical serve

# Survey every current ICOS ETC L2 archive and print the figures in docs/datasets/icos-etc/data.md (network needed).
[group('docs')]
survey-icos cache=".cache/icos-survey":
  python scripts/survey_icos.py {{cache}}
