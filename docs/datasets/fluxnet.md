# FLUXNET

- The [ICOS Carbon Portal](https://www.icos-cp.eu) hosts the FLUXNET data product, eddy-covariance fluxes and meteorology processed with [ONEFlux](https://github.com/fluxnet/ONEFlux) v1.3, for several hundred sites.
- `xharvest.fluxnet` standardises its daily files; the [ICOS Carbon Portal service](../services/icoscp.md) downloads them.

| | |
|---|---|
| Cite | One citation per site (see [Citing the data](#citing-the-data)) |
| Resolution | Daily only |
| catena nodes | None yet (see [Using with catena](#using-with-catena)) |
--8<-- "docs/_generated/usage/fluxnet-summary.md"

- The package is partial ([#11](https://github.com/NERC-CEH/xharvest/issues/11)): daily files only, a fixed set of variables for soil moisture and ecosystem carbon modelling, tested on UK sites.
- The archives come from several networks, not only ICOS; the first part of the file name says which (`ICOS`, `EUF` for the European Fluxes Database, `JPF`, `CNF`, `KOF`, `FLX`, `SAEON`).
- In the UK only UK-AMo is an ICOS station; the other UK sites are `EUF`.

## Fetch

- Download the archives with the ICOS Carbon Portal service, which records each archive's citation in its sidecar:

--8<-- "docs/_generated/usage/fluxnet-fetch.md"

- Each archive holds the site's whole record, so there is no date range: select a period after standardising.

## Standardise

--8<-- "docs/_generated/usage/fluxnet-standardise.md"

- Sites whose data keep different local standard times (see [Timestamps](#timestamps)) cannot share a file, and raise; the UK sites are all UTC+0.
- The result has dims `(time, site, depth)`:

| Name | Kind | Notes |
|---|---|---|
| `time` | dim | UTC start of the site's local standard day |
| `site` | dim | FLUXNET site code, e.g. `UK-Cvn` |
| `depth` | dim | Soil sensor depth, metres below ground, positive down |
| `site_name`, `lat`, `lon`, `altitude` | coord on `site` | From the archive's site metadata |
| `utc_offset`, `igbp`, `network` | coord on `site` | Hours from UTC to the data's clock; IGBP land cover; network code |
| `time_bounds` | coord on `(time, nv)` | The day each value covers |
| [the variables below](#variables) | data, on `(time, site)`, or `(time, site, depth)` for the soil profiles | |

- Names, values and units are FLUXNET's; each variable's definition from the archive is its `description`.
- Renamed to CF: `deg C` as `degC`, `gC m-2 d-1` as `g m-2 d-1`, `µmolCO2 m-2 s-1` as `umol m-2 s-1`; the species (carbon, CO2, photons) is in the description.
- `-9999` becomes NaN.
- `references` holds every site's citation.
- Nothing filters on quality flags; otherwise the file is as [Standardised files](../output.md#what-a-standardised-file-holds) describes.
- The test fixtures, two UK sites over overlapping fortnights, print as:

--8<-- "docs/_generated/variables/fluxnet-dataset.md"

### Variables

- `standardise` keeps these variables, and the `_QC` of those marked ([Quality flags](#quality-flags)), whatever else an archive holds.
- Descriptions are the archives' own, from the test fixtures (UK-Ags and UK-Cvn).

--8<-- "docs/_generated/variables/fluxnet.md"

## About the data

- Checked on 2026-11-19 against UK-Cvn (UTC+0, longitude 0.16° E) and ES-Dnn (UTC+1, longitude 6.51° W), by comparing each archive's daily file with its half-hourly one.
- `tests/test_fluxnet_live.py` repeats the timestamp check, and the aggregation check for `TA_F`, `SW_IN_F` and `P_F`, on UK-Cvn.
- Each callout below names a place where the archives contradict themselves, what the data show, and what `standardise` does about it.

### Timestamps

- Each archive's data keep **local standard time**: UTC plus the `UTC_OFFSET` in its site metadata, with no daylight saving.

!!! warning "The archive README says local solar time; the data say local standard time"

    - `SW_IN_POT`, which ONEFlux computes, peaks at 12:00-12:30 at UK-Cvn, where solar noon is 11:59 UTC, and at 13:00-13:30 at ES-Dnn, where solar noon is 12:26 UTC, 13:26 at UTC+1.
    - In local solar time both would peak at about 12:00.
    - `standardise` converts with `UTC_OFFSET` and ignores the README.

- A daily value covers the local day, 00:00 to 24:00 on the file's clock; shifting the day by an hour either way breaks the match under [Daily aggregation](#daily-aggregation).
- `time` is the start of that day in UTC: at UTC+0 the GMT day, as for COSMOS-UK, and at UTC+1 23:00 UTC the day before.

### Daily aggregation

- Every variable kept, apart from the uncertainties, `LE_CORR` and `H_CORR`, is the mean of the day's half-hours, to within 0.001 (0.006 mm d-1 for `P_F`), at both sites, and carries `cell_methods = "time: mean"`.
- Carbon fluxes and precipitation are means as rates, so a daily value in `g m-2 d-1` or `mm d-1` equals the sum of the half-hourly amounts.
- The `_REF` carbon fluxes match on most days but not all; see the second callout.

!!! warning "Daily `LE_CORR` and `H_CORR` are not the average of half-hourly values, as their definitions say"

    - The archive defines both as "corrected [...] by energy balance closure correction factor, average from half-hourly data".
    - At UK-Cvn, daily `LE_CORR` differs from the mean of half-hourly `LE_CORR` by a median of 9.4 W m-2 and up to 51 W m-2, and `H_CORR` by up to 29 W m-2.
    - Nor is each the daily `LE_F_MDS` or `H_F_MDS` times one daily factor: the two ratios differ by up to 0.42 on the same day.
    - ONEFlux appears to correct the daily values at the daily scale, but the archive does not say how.
    - `standardise` keeps both, with the archive's definitions, but gives them no `cell_methods`.

!!! warning "Daily `_REF` variables are not the aggregate of the half-hourly ones"

    - ONEFlux chooses the reference realisation of `NEE_VUT_REF`, `GPP_*_VUT_REF` and `RECO_*_VUT_REF` separately at each resolution, so on some days the daily value comes from a different realisation from the half-hourly one.
    - At UK-Cvn, daily `NEE_VUT_REF` differs from the daily sum of half-hourly `NEE_VUT_REF` by up to 0.46 gC m-2 d-1 (median 0.017), and `GPP_DT_VUT_REF` by up to 1.25.
    - Do not aggregate half-hourly `_REF` values and expect the daily file, or compare the two.

### Units

!!! warning "Daily precipitation is a rate (`mm d-1`), not COSMOS-UK's daily total (`mm`)"

    - `P_F` is the day's mean rate, which equals the day's total in millimetres; COSMOS-UK's daily `precip` is a total, in `mm`.
    - No unit conversion turns one into the other.
    - `standardise` leaves both as their providers give them, so a pipeline that uses both must reconcile them explicitly, knowing each value covers one day.

### Quality flags

- A daily `_QC` is the fraction, from 0 to 1, of the day's half-hours that were measured or gap-filled with good quality.
- Gap-filled values are part of the `_F_MDS` variables (filled by ONEFlux from similar conditions nearby in time) and the `_F` meteorology (filled from ERA5 where that fails), so `_QC` is how to tell how much of a day was filled.

!!! warning "Some `_QC` columns are described as their parent variable"

    - The archive's variable list gives `SWC_F_MDS_<n>_QC` the unit `%` and the definition "Soil water content, ...", and `TS_F_MDS_<n>_QC` the unit `deg C` and the soil temperature definition; the percentile `_QC` columns are mislabelled the same way.
    - Their values are 0-1 fractions like every other daily `_QC`.
    - `standardise` gives every `_QC` the unit `1`, raises if any value lies outside 0-1, and writes its description itself.

### Soil profiles

- FLUXNET numbers soil sensors `SWC_F_MDS_1`, `SWC_F_MDS_2`, ..., but the numbers are not depths: they skip values, and the same number means different depths at different sites and in different variables (at UK-Cvn, `SWC_F_MDS_1` and `TS_F_MDS_2` are both at 5 cm).
- `standardise` stacks them on `depth`, from each sensor's height in the archive's variable list, and raises if two sensors of one variable share a depth or a sensor's depth changes within the record.
- At the UK sites the sensors are between 2 and 50 cm deep.

### Other resolutions

- The archives also hold half-hourly, weekly, monthly and yearly files, which xharvest does not read yet.
- They differ in units (half-hourly `P_F` is `mm` per half-hour; carbon fluxes are `µmolCO2 m-2 s-1`), in what `_QC` means (half-hourly flags are categories 0-3), and in which variables they hold.

## Citing the data

- The licence requires a citation for every site used.
- `standardise` lists each archive's citation, as the portal gives it, in the `references` attribute.
- Each archive's sidecar holds the portal's BibTeX for it, under `bibtex` in its `metadata`.
--8<-- "docs/_generated/usage/fluxnet-citation.md"

<!-- bibliography -->

- Each archive's `DATA_POLICY_LICENSE_AND_INSTRUCTIONS.txt` gives the acknowledgements each network also requires.

## Using with catena

- [Using with catena](../catena.md) covers contract types, suffixes and converting units.
- There is a contract type for each unit, and `VARIABLES` maps each variable to its type.
- Each declares the CF unit and the coordinates `time`, `site`, `lat` and `lon`, plus `depth` for the soil profiles.
- There are no catena nodes yet.

| Type | Unit | Variables |
|---|---|---|
| `AirTemperature` | `degC` | `TA_F` |
| `VapourPressureDeficit` | `hPa` | `VPD_F` |
| `Precip` | `mm d-1` | `P_F` |
| `EnergyFlux` | `W m-2` | `SW_IN_F`, `LW_IN_F`, `NETRAD`, `G_F_MDS`, `LE_F_MDS`, `LE_CORR`, `LE_CORR_JOINTUNC`, `H_F_MDS`, `H_CORR` |
| `AirPressure` | `kPa` | `PA_F` |
| `WindSpeed` | `m s-1` | `WS_F` |
| `PhotonFlux` | `umol m-2 s-1` | `PPFD_IN` |
| `CO2MoleFraction` | `umol mol-1` | `CO2_F_MDS` |
| `CarbonFlux` | `g m-2 d-1` | `NEE_VUT_REF`, `NEE_VUT_REF_JOINTUNC`, `GPP_NT_VUT_REF`, `GPP_DT_VUT_REF`, `RECO_NT_VUT_REF`, `RECO_DT_VUT_REF` |
| `QualityFraction` | `1` | The `_QC` of each variable on `(time, site)` |
| `SoilWaterContent` | `%` | `SWC_F_MDS` |
| `SoilTemperature` | `degC` | `TS_F_MDS` |
| `ProfileQualityFraction` | `1` | `SWC_F_MDS_QC`, `TS_F_MDS_QC` |

## How standardisation works

- `icoscp.fluxnet.fetch` changes nothing; `standardise` runs the graph below, from the archive paths to the dataset ([how to read it](../output.md#how-standardisation-works)).

--8<-- "docs/_generated/graphs/fluxnet.html"

!!! note "Judgement calls"

    - The nodes tagged `interprets` make choices that are xharvest's, not the provider's, and could reasonably go the other way: [`variables`](#xharvest.fluxnet._archive.variables), [`descriptions`](#xharvest.fluxnet._pipeline.descriptions), [`flag_attributes`](#xharvest.fluxnet._pipeline.flag_attributes) and [`cell_methods`](#xharvest.fluxnet._pipeline.cell_methods).

- The FLUXNET reader, `_archive`, reads any FLUXNET archive, whichever hub serves it; `_pipeline` is specific to this package.

::: xharvest.fluxnet._archive
    options:
      heading_level: 3
      show_root_heading: true
      members_order: source
      filters: ["!^_", "!^FILL_VALUE$"]

::: xharvest.fluxnet._pipeline
    options:
      heading_level: 3
      show_root_heading: true
      members_order: source
      filters: ["!^_", "!^QC_DESCRIPTION$", "!^TITLE$", "!^Kept$", "!^KEPT$"]

## Reference

### CLI

::: mkdocs-typer2
    :module: xharvest.cli.app
    :name: xharvest
    :command: fluxnet
    :termynal: true
    :width: 80
    :prompt: ❯

- `xharvest fluxnet standardise --help` gives its options; they mirror the Python API.
- Fetch the archives with the [ICOS Carbon Portal](../services/icoscp.md#reference) commands.

### Python API

::: xharvest.fluxnet.standardise
    options:
      heading_level: 4

::: xharvest.fluxnet.to_netcdf
    options:
      heading_level: 4

::: xharvest.fluxnet.SOURCES
    options:
      heading_level: 4
