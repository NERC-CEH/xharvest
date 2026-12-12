"""Harvest environmental data from many providers into xarray-ready netCDF.

Subpackages are of two kinds (ADR 4). A service package, such as `xharvest.icoscp`
for the ICOS Carbon Portal, lists and downloads raw files (`fetch`), each with a
provenance sidecar. A dataset package, such as `xharvest.fluxnet`, converts them
into standardised netCDF that catena reads as-is (`standardise`), and may provide
contract-annotated node functions, which catena finds through its
`catena.modules` entry point. Where one service serves one dataset, as COSMOS-UK
does, one package is both.

Third-party dependencies of each service sit behind an install extra named after
it, e.g. `pip install "xharvest[icoscp] @ git+https://github.com/NERC-CEH/xharvest"`.
"""

from importlib.metadata import version

__version__ = version("xharvest")

__all__ = ["__version__"]
