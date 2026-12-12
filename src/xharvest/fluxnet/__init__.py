"""Standardise FLUXNET archives for catena and xarray.

A dataset package (ADR 4): it reads archives a service has fetched, so far the
FLUXNET release from the ICOS Carbon Portal (`xharvest.icoscp.fluxnet`), and
fetches nothing itself.
"""

from ._pipeline import SOURCES
from ._standardise import standardise, to_netcdf
from ._variables import (
    VARIABLES,
    AirPressure,
    AirTemperature,
    CarbonFlux,
    CO2MoleFraction,
    EnergyFlux,
    PhotonFlux,
    Precip,
    ProfileQualityFraction,
    QualityFraction,
    SoilTemperature,
    SoilWaterContent,
    VapourPressureDeficit,
    WindSpeed,
)

__all__ = [
    "SOURCES",
    "VARIABLES",
    "AirPressure",
    "AirTemperature",
    "CO2MoleFraction",
    "CarbonFlux",
    "EnergyFlux",
    "PhotonFlux",
    "Precip",
    "ProfileQualityFraction",
    "QualityFraction",
    "SoilTemperature",
    "SoilWaterContent",
    "VapourPressureDeficit",
    "WindSpeed",
    "standardise",
    "to_netcdf",
]
