"""Standardise ICOS ecosystem stations' ancillary measurements.

The ETC L2 archives on the ICOS Carbon Portal hold, besides each station's
fluxes, its ancillary measurements: LAI, biomass, canopy height and soil
properties. `standardise` reads one group of them at a time, as records.

A dataset package (ADR 4): fetch the archives with `xharvest.icoscp.etc_l2`.
"""

from ._pipeline import GROUPS, SOURCES
from ._standardise import standardise, to_netcdf
from ._variables import (
    VARIABLES,
    AreaIndex,
    Biomass,
    BiomassCarbon,
    CanopyHeight,
    SoilContent,
    SoilStock,
)

__all__ = [
    "GROUPS",
    "SOURCES",
    "VARIABLES",
    "AreaIndex",
    "Biomass",
    "BiomassCarbon",
    "CanopyHeight",
    "SoilContent",
    "SoilStock",
    "standardise",
    "to_netcdf",
]
