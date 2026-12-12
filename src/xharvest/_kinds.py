"""Which packages are services and which are datasets (ADR 4).

A service package fetches and a dataset package standardises; a package that
does both is in both. The CLI lists its command groups, and `tests/test_layout.py`
checks the packages, from these.
"""

SERVICES = ("cosmos", "icoscp")
"""Packages that list and fetch what a service offers."""

DATASETS = ("cosmos", "fluxnet", "icos_etc")
"""Packages that standardise a dataset, whichever service fetched it."""
