# ICOS ETC (ecosystem stations' ancillary data)

- [ICOS](https://www.icos-cp.eu) ecosystem stations' teams also sample leaf area, biomass, canopy height and soil properties, and the Ecosystem Thematic Centre (ETC) publishes these ancillary measurements in each station's ETC L2 archive on the ICOS Carbon Portal.
- `xharvest.icos_etc` standardises them; the [ICOS Carbon Portal service](../services/icoscp.md) downloads the archives.
- For the stations' fluxes and meteorology, use [FLUXNET](fluxnet.md).

| | |
|---|---|
| Cite | One citation per station (see [Citing the data](#citing-the-data)) |
| Groups | LAI, biomass, canopy height, soil texture, soil stocks |
| catena nodes | None yet (see [Using with catena](#using-with-catena)) |
--8<-- "docs/_generated/usage/icos_etc-summary.md"

- Of the 93 stations with a current ETC L2 archive, 84 have ancillary measurements, but not all of every kind (see [Coverage](#coverage)).
- In the UK only UK-AMo is an ICOS ecosystem station, and it has no soil measurements.
- The package is a first implementation for research use, and takes shortcuts listed under [Limitations](#limitations).

## Fetch

- Download the archives with the ICOS Carbon Portal service, which records each archive's citation and licence in its sidecar:

--8<-- "docs/_generated/usage/icos_etc-fetch.md"

- Each archive (5-330 MB) also holds the station's fluxes and meteorology, which this package does not read.

## Standardise

- `standardise` reads one group of measurements at a time, from any number of archives:

--8<-- "docs/_generated/usage/icos_etc-standardise.md"

- `GROUPS` lists the groups and their value variables: `LAI`, `BIOMASS`, `HEIGHTC`, `SOIL_TEX` and `SOIL_STOCK`, the archive's BIF group names without `GRP_`.
- An archive with no ancillary file raises.
- Each measurement is one record, as the archive gives it.
- Nothing is averaged, pivoted into time series, or classified, because the archive tells measurements of different things apart only by qualifiers that are partly free text (see [Telling records apart](#telling-records-apart)).
- Select records on the qualifiers instead:

```python
mean_gai = lai.where(
    (lai.LAI_TYPE == "GAI") & (lai.LAI_STATISTIC == "Mean") & (lai.LAI_SPP == ""),
    drop=True,
)
```

- The result has one dim, `record`, over every station's records:

| Name | Kind | Notes |
|---|---|---|
| `record` | dim | One per measurement, with no coordinate |
| `site`, `site_name`, `lat`, `lon` | coord on `record` | The station, from the archive's site metadata |
| `time` | coord on `record` | The measurement's local date, as the archive gives it, not converted to UTC (see [Time zone](#time-zone)) |
| `time_bounds` | coord on `(record, nv)` | The period the measurement's dates name (see [Dates](#dates)) |
| Qualifiers, e.g. `LAI_TYPE`, `LAI_STATISTIC`, `SOIL_TEX_PROFILE_MIN` | coord on `record` | Every other variable the archive gives for the measurement: strings, empty where unset, or numbers for depths, counts and uncertainties, NaN where unset |
| [The group's value variables](#variables) | data on `record` | NaN where a record does not give one |

- Names and values are the archive's.
- A qualifier one station gives and another does not is empty, or NaN, at the other's records, so every station has the same coordinates.
- A qualifier meant to take a term from the archive's controlled vocabulary has its value written as that term where it matches but for case or is a plain synonym of one; any other value is kept as written (see [Telling records apart](#telling-records-apart)).
- `references` holds every station's citation.
- Nothing interpolates between measurement dates; otherwise the file is as [Standardised files](../output.md#what-a-standardised-file-holds) describes.
- The test fixtures' LAI, from UK-AMo in 2023, DE-Har and FI-Kmp, prints as:

--8<-- "docs/_generated/variables/icos_etc-dataset.md"

### Variables

- Descriptions are the archive's own, from its variable dictionary; units are discussed under [Units](#units).

--8<-- "docs/_generated/variables/icos_etc.md"

## Limitations

- Records are not combined into `(time, site)` series, and their approaches are not classified: moss cover, for example, is reported as GAI ([#18](https://github.com/NERC-CEH/xharvest/issues/18)).
- Only five groups are read; soil chemistry, litter, roots, tree counts and the rest are not ([#21](https://github.com/NERC-CEH/xharvest/issues/21)).
- The archive's fluxes, meteorology and FLUXNET files are not read; use [FLUXNET](fluxnet.md) ([#23](https://github.com/NERC-CEH/xharvest/issues/23)).

## About the data

- Checked on 2026-12-08 against every current ETC L2 archive on the portal, by `scripts/survey_icos.py` (`just survey-icos`).
- The survey reads each archive's ancillary file, site metadata, variable dictionary and controlled vocabulary by HTTP range requests, runs the standardisation's nodes on them, and prints every figure below; a figure that no longer matches means ICOS has revised its data.
- `tests/test_icos_etc_live.py` repeats the fetch and standardisation for UK-AMo.

### Coverage

| | Stations |
|---|---|
| Current ETC L2 archive | 93 |
| With an ancillary file | 84 |
| `GRP_LAI` | 82 (median 17.5 measurement days per station, 1-98) |
| `GRP_BIOMASS` | 80 (median 7 days, 1-70) |
| `GRP_HEIGHTC` | 80 |
| `GRP_SOIL_TEX` | 54 |
| `GRP_SOIL_STOCK` | 31, 28 with stocks |

- The nine stations without an ancillary file are CH-BaK, DE-BeR, FI-Kvr, FI-Tvm, GR-HeK, GR-HeM, IT-OXm, IT-Sas and SE-Oes.
- A group can be present with no values in it: the soil stock entries of DE-Msr, GL-ZaH and IT-PCm give depths and dates but no stocks, so `standardise` drops them.
- Other groups the archives hold, which `standardise` does not read, include soil chemistry (47 stations), species composition, tree counts, diameters and basal area, litter, soil classification, water retention curves and water table depth.

### Telling records apart

- A group holds measurements of several kinds, told apart by qualifiers: `LAI_TYPE` (`GAI`, `PAI` or `LAI`), `LAI_CANOPY_TYPE` (`Overstory`, `Understory` or `Total`), `*_STATISTIC` (mean, standard deviation, minimum, ...), `*_SPP` for one species, `BIOMASS_ORGAN`, and soil depths.

!!! warning "The structured qualifiers do not always tell records apart"

    - Among LAI records without a species, 434 of 4,299 combinations of station, date, type, canopy and statistic have more than one record.
    - At SE-Sto on 2023-06-15 there are two "GAI, Overstory, Mean" records, 0.18 and 0.83.
    - Only the free-text `LAI_APPROACH` tells them apart: one is "Total vascular GAI", the other "Total moss cover, estimated visually".
    - `standardise` keeps both, with their approaches, rather than guess which is which.

- Qualifiers whose dictionary unit is a list, such as `BIOMASS_ORGAN` with `LIST(BIOM_ORGAN)`, are meant to take a term from `BIF_ControlledVocabulary.csv`, which is the same file in all 93 archives.
- In practice they are partly free text; the values in the five groups `standardise` reads that are not terms are:

| Qualifier | Written | Records | `standardise` writes |
|---|---|---|---|
| `BIOMASS_ORGAN` | `total AG` | 1,550 | `Total AG` (case) |
| `BIOMASS_ORGAN` | `Total aboveground` | 1,321 | `Total AG` |
| `BIOMASS_ORGAN` | `Fine Wood` | 2 | as written |
| `SOIL_STOCK_PROFILE_ZERO_REF` | `Top of Surface` | 44 | `Top of surface` (case) |
| `BIOMASS_VEGTYPE` | `Annual Herb` | 595 | `Annual Herb / Forb` |
| `BIOMASS_VEGTYPE` | `Herb` | 364 | `Herb / Forb` |
| `BIOMASS_STATISTIC`, `HEIGHTC_STATISTIC` | `50th Percentile` | 34 each | `Median - 50th Percentile` |
| `BIOMASS_VEGTYPE`, `LAI_VEGTYPE`, `HEIGHTC_U_VEGTYPE` | `Understory` | 671, 26, 21 | as written |
| `BIOMASS_PHEN` | `Non-green` | 4 | as written |

- A value that differs from a term only in case is that term; the four synonyms are in `SYNONYMS`.
- The rest are kept as written, because no term plainly means them: `Fine Wood` may be `Branches` or part of `Wood AG`, `Understory` is a canopy layer rather than a vegetation type, and `Non-green` may be `Senescent` or `Mixed/Unknown`.
- Free-text qualifiers, such as `LAI_APPROACH`, are kept as written.

### Dates

- A BIF date has the precision of its length: `2023` (65 records), `202306` (32), `20230615` (31,667), `2023061512` (57), `202306151200` (1,486) or `20230615120000` (6).
- Some records give a period instead, with `*_DATE_START` and `*_DATE_END`.
- `time_bounds` is the period a record's dates name: the year, month or day for a date, the instant for one with minutes, and from start to end for a period.
- `time` is the start of `*_DATE`, or of the period where there is none.
- Soil samples can be decades old and dated only to the year (GL-ZaH's texture to 1997), so a soil record's date says when it was sampled.

#### Time zone

- The dates are not converted to UTC, because nothing says which clock they were written in.
- Each station's site metadata gives a `UTC_OFFSET`, but for its loggers' clock, not for the dates its team writes down: DE-Har, in Germany, gives 0 with "All data reported in UTC", while 72 stations give 1, 13 give 2, and UK-AMo gives 0 with "Site data recorded in GMT".
- An offset can change during the record, with `UTC_OFFSET_DATE_START`: FR-Bil's, FR-EM2's and FI-Sod's loggers were on UTC before a given date.
- The time of day is mostly a placeholder: of 1,558 dates with a time, in 1,525 records from 20 stations, 840 are 12:00 and 1,387 are on the hour, and FR-Mej gives 08:00 for 209 of its 374; the large majority of dates have no time at all.
- Converting would move nearly every record by one or two hours, by an offset that may not apply to it, from a time no one recorded.
- `time` stays the local date as written, and its `long_name` says so.

### Units

- Each value's unit comes from the archive's variable dictionary, `BIF_Ancillary_Variables.csv`, which is the same file in all 93 archives, renamed to CF with the original in `provider_units`: `%vol` as `%`, `g C m-2` as `g m-2`, `kgDM m-2` as `kg m-2`.
- What is weighed, and what a percentage is of, are in the `description`, not the unit.
- Biomass is the exception: its unit is per record, in `BIOMASS_UNIT`.

!!! warning "Biomass is mostly dry matter, sometimes carbon"

    - Of 17,273 biomass records, 17,172 are in `kgDM m-2` and 101 in `gC m-2`, from four stations: FR-Mej (87), DE-Hai (11), CD-Ygb (2) and FI-Kmp (1).
    - `BIF_ControlledVocabulary.csv` lists these two units for `BIOMASS_UNIT`, and no others.
    - The two weigh different things, so they cannot share a variable, and the conversion between them depends on the tissue's carbon fraction.
    - `standardise` keeps dry matter as `BIOMASS` and carbon as `BIOMASS_C`, with the unit each is in; a record has one or the other.

- The soil texture fractions `SOIL_TEX_SAND`, `_SILT`, `_CLAY` and `_ROCK` are in `%`, which the dictionary does not qualify; the hydraulic properties `SOIL_TEX_FIELD_CAP`, `_WILT`, `_SAT` and `_WATER_HOLD_CAP` are in `%vol`.
- Soil stocks are in `g m-2` of carbon, nitrogen, phosphorus or potassium over the layer between `*_PROFILE_MIN` and `*_PROFILE_MAX`, in cm from the reference surface `*_PROFILE_ZERO_REF` names.
- At IT-Cp2, organic horizons above the mineral soil have negative depths.

!!! warning "One value has a decimal comma"

    - One biomass value of about 17,000 is written `7,9`.
    - `standardise` reads a value with one comma and no point as a decimal comma, and raises on any other value that is not a number.

## Citing the data

- The licence requires a citation for every station used.
- `standardise` lists each archive's citation, as the portal gives it, in the `references` attribute.
- Each archive's sidecar holds the portal's BibTeX for it, under `bibtex` in its `metadata`.
--8<-- "docs/_generated/usage/icos_etc-citation.md"

<!-- bibliography -->

## Using with catena

- [Using with catena](../catena.md) covers contract types, suffixes and converting units.
- There is a contract type for each unit, and `VARIABLES` maps each group to its variables and their types.
- Each declares the CF unit and the coordinates every record carries: `site`, `time`, `lat` and `lon`.
- None declares `Dims` or a `Freq`, since the records are irregular measurements rather than series.

| Type | Unit | Group | Variables |
|---|---|---|---|
| `AreaIndex` | `m2 m-2` | `LAI` | `LAI` |
| `Biomass` | `kg m-2` | `BIOMASS` | `BIOMASS` |
| `BiomassCarbon` | `g m-2` | `BIOMASS` | `BIOMASS_C` |
| `CanopyHeight` | `m` | `HEIGHTC` | `HEIGHTC`, `HEIGHTC_U` |
| `SoilContent` | `%` | `SOIL_TEX` | `SOIL_TEX_SAND`, `SOIL_TEX_SILT`, `SOIL_TEX_CLAY`, `SOIL_TEX_ROCK`, `SOIL_TEX_FIELD_CAP`, `SOIL_TEX_WILT`, `SOIL_TEX_SAT`, `SOIL_TEX_WATER_HOLD_CAP` |
| `SoilStock` | `g m-2` | `SOIL_STOCK` | `SOIL_STOCK_C_ORG`, `SOIL_STOCK_N_TOT`, `SOIL_STOCK_P`, `SOIL_STOCK_K` |

- There are no catena nodes yet.
- A model's drivers want a value per site, or per site and day, so a pipeline must first select the records it needs, by their qualifiers, and combine them; that choice is the pipeline's to make.

## How standardisation works

- `icoscp.etc_l2.fetch` changes nothing; `standardise` runs the graph below, from the archive paths to one Dataset per group, and returns the group asked for ([how to read it](../output.md#how-standardisation-works)).

--8<-- "docs/_generated/graphs/icos_etc.html"

- The BIF files are parsed with the same reader as FLUXNET's site metadata, `xharvest.fluxnet._bif`.

!!! note "Judgement calls"

    - The nodes tagged `interprets` make choices that are xharvest's, not the provider's, and could reasonably go the other way: [`values`](#xharvest.icos_etc._pipeline.values) and [`periods`](#xharvest.icos_etc._pipeline.periods).

::: xharvest.icos_etc._pipeline
    options:
      heading_level: 3
      show_root_heading: true
      members_order: source
      filters: ["!^_", "!^TITLE$", "!^ArchiveText$", "!^Site$", "!^Entry$"]

## Reference

### CLI

::: mkdocs-typer2
    :module: xharvest.cli.app
    :name: xharvest
    :command: icos-etc
    :termynal: true
    :width: 80
    :prompt: ❯

- `xharvest icos-etc standardise --help` gives its options; they mirror the Python API.
- Fetch the archives with the [ICOS Carbon Portal](../services/icoscp.md#reference) commands.

### Python API

::: xharvest.icos_etc.standardise
    options:
      heading_level: 4

::: xharvest.icos_etc.to_netcdf
    options:
      heading_level: 4

::: xharvest.icos_etc.GROUPS
    options:
      heading_level: 4

::: xharvest.icos_etc.SOURCES
    options:
      heading_level: 4
