# About the ICOS ETC ancillary data

What follows was checked on 2026-12-08 against every current ETC L2 archive on the portal, by `scripts/survey_icos.py` (`just survey-icos`).
It reads each archive's ancillary file, site metadata, variable dictionary and controlled vocabulary by HTTP range requests, rather than downloading whole archives, runs the standardisation's nodes on them, and prints every figure below; a figure that no longer matches means ICOS has revised its data.
`tests/test_icos_etc_live.py` repeats the fetch and standardisation for UK-AMo.

In short:

- 84 of 93 stations have ancillary measurements, and fewer have soil measurements than vegetation ones ([Coverage](#coverage)).
- One group holds measurements of different things, told apart partly by free text, so `standardise` keeps every record and every qualifier ([Telling records apart](#telling-records-apart)).
- A date is as precise as it is long, from a year to a second ([Dates](#dates)).
- Biomass has its unit per record; a few records are in carbon rather than dry matter ([Units](#units)).

## Coverage

| | Stations |
|---|---|
| Current ETC L2 archive | 93 |
| With an ancillary file | 84 |
| `GRP_LAI` | 82 (median 17.5 measurement days per station, 1-98) |
| `GRP_BIOMASS` | 80 (median 7 days, 1-70) |
| `GRP_HEIGHTC` | 80 |
| `GRP_SOIL_TEX` | 54 |
| `GRP_SOIL_STOCK` | 31, 28 with stocks |

The nine stations without an ancillary file are CH-BaK, DE-BeR, FI-Kvr, FI-Tvm, GR-HeK, GR-HeM, IT-OXm, IT-Sas and SE-Oes.
A group can be present with no values in it: the soil stock entries of DE-Msr, GL-ZaH and IT-PCm give depths and dates but no stocks, so `standardise` drops them.

Other groups the archives hold, which `standardise` does not read, include soil chemistry (47 stations), species composition, tree counts, diameters and basal area, litter, soil classification, water retention curves and water table depth.

## Telling records apart

A group holds measurements of several kinds, and the archive tells them apart by qualifiers: `LAI_TYPE` (`GAI`, `PAI` or `LAI`), `LAI_CANOPY_TYPE` (`Overstory`, `Understory` or `Total`), `*_STATISTIC` (mean, standard deviation, minimum, ...), `*_SPP` for one species, `BIOMASS_ORGAN`, and soil depths.

!!! warning "The structured qualifiers do not always tell records apart"

    Among LAI records without a species, 434 of 4,299 combinations of station, date, type, canopy and statistic have more than one record.
    At SE-Sto on 2023-06-15 there are two "GAI, Overstory, Mean" records, 0.18 and 0.83.
    Only the free-text `LAI_APPROACH` tells them apart: one is "Total vascular GAI", the other "Total moss cover, estimated visually".
    `standardise` keeps both, with their approaches, rather than guess which is which.

Qualifiers whose dictionary unit is a list, such as `BIOMASS_ORGAN` with `LIST(BIOM_ORGAN)`, are meant to take a term from `BIF_ControlledVocabulary.csv`, which is the same file in all 93 archives.
In practice they are partly free text.
The values in the five groups `standardise` reads that are not terms are:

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

A value that differs from a term only in case is that term; the four synonyms are in `SYNONYMS`.
The rest are kept as written, because no term plainly means them: `Fine Wood` may be `Branches` or part of `Wood AG`, `Understory` is a canopy layer rather than a vegetation type, and `Non-green` may be `Senescent` or `Mixed/Unknown`.
Free-text qualifiers, such as `LAI_APPROACH`, are kept as written.

## Dates

A BIF date has the precision of its length: `2023` (65 records), `202306` (32), `20230615` (31,667), `2023061512` (57), `202306151200` (1,486) or `20230615120000` (6).
Some records give a period instead, with `*_DATE_START` and `*_DATE_END`.
`time_bounds` is the period a record's dates name: the year, month or day for a date, the instant for one with minutes, and from start to end for a period.
`time` is the start of `*_DATE`, or of the period where there is none.

Soil samples can be decades old and dated only to the year (GL-ZaH's texture to 1997), so a soil record's date says when it was sampled.

### Time zone

The dates are not converted to UTC, because nothing says which clock they were written in.
- Each station's site metadata gives a `UTC_OFFSET`, but for its loggers' clock, not for the dates its team writes down.
  DE-Har, in Germany, gives 0 with "All data reported in UTC", while 72 stations give 1, 13 give 2, and UK-AMo gives 0 with "Site data recorded in GMT".
- An offset can change during the record, with `UTC_OFFSET_DATE_START`: FR-Bil's, FR-EM2's and FI-Sod's loggers were on UTC before a given date.
- The time of day is mostly a placeholder.
  Of 1,558 dates with a time, in 1,525 records from 20 stations, 840 are 12:00 and 1,387 are on the hour; FR-Mej gives 08:00 for 209 of its 374.
  The large majority of dates have no time at all.

Converting would move nearly every record by one or two hours, by an offset that may not apply to it, from a time no one recorded.
`time` stays the local date as written, and its `long_name` says so.

## Units

Each value's unit comes from the archive's variable dictionary, `BIF_Ancillary_Variables.csv`, which is the same file in all 93 archives.
Biomass is the exception: its unit is per record, in `BIOMASS_UNIT`.

!!! warning "Biomass is mostly dry matter, sometimes carbon"

    Of 17,273 biomass records, 17,172 are in `kgDM m-2` and 101 in `gC m-2`, from four stations: FR-Mej (87), DE-Hai (11), CD-Ygb (2) and FI-Kmp (1).
    `BIF_ControlledVocabulary.csv` lists these two units for `BIOMASS_UNIT`, and no others.
    The two weigh different things, so they cannot share a variable, and the conversion between them depends on the tissue's carbon fraction.
    `standardise` keeps dry matter as `BIOMASS` and carbon as `BIOMASS_C`, with the unit each is in; a record has one or the other.

The soil texture fractions `SOIL_TEX_SAND`, `_SILT`, `_CLAY` and `_ROCK` are in `%`, which the dictionary does not qualify; the hydraulic properties `SOIL_TEX_FIELD_CAP`, `_WILT`, `_SAT` and `_WATER_HOLD_CAP` are in `%vol`, which `standardise` writes as `%` with `provider_units = "%vol"`.
Soil stocks are in `g m-2` of carbon, nitrogen, phosphorus or potassium over the layer between `*_PROFILE_MIN` and `*_PROFILE_MAX`, in cm from the reference surface `*_PROFILE_ZERO_REF` names.
At IT-Cp2, organic horizons above the mineral soil have negative depths.

!!! warning "One value has a decimal comma"

    One biomass value of about 17,000 is written `7,9`.
    `standardise` reads a value with one comma and no point as a decimal comma, and raises on any other value that is not a number.
