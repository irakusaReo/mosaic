"""Explicit county alias map: normalised geoBoundaries ADM1 name -> normalised seed name.

Only names actually observed in the pinned geoBoundaries ADM1 file (commit 9469f09) are listed
(03 §1.2). Observed on 9 Dec 2026: the ADM1 file calls county 13 "Tharaka"; the census seed
calls it "Tharaka-Nithi". Every other ADM1 name matches its seed name after normalisation.
"""

COUNTY_ALIASES: dict[str, str] = {
    "tharaka": "tharaka nithi",
}
