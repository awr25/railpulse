"""
Railway passenger station reference data used by RailPulse.

Darwin uses TIPLOC codes while the historical HSP data used to train
the model uses CRS codes.

This mapping is deliberately versioned with the RailPulse source code
rather than queried dynamically. This makes model training and
inference reproducible and prevents changes in external railway
reference data from silently changing model inputs.

The mappings were independently verified on 3 December 2026 against
the Department for Transport's National Public Transport Access Nodes
(NaPTAN) dataset, national railway locations (ATCO area 910).

Contains public sector information licensed under the Open Government
Licence v3.0.

Source:
https://www.data.gov.uk/dataset/ff93ffc1-6656-47d8-9155-85ea0b8f2251/naptan

Licence:
https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/

This is a deliberately limited passenger station mapping, not a
comprehensive railway operational location reference.

See docs/data_sources_and_licensing.md for provenance and verification
details.
"""

REFERENCE_VERSION = "2026-12"

TIPLOC_TO_CRS = {
    "CAMBDGE": "CBG",
    "CAMBSTH": "CMS",
    "FOXTON": "FXN",
    "SHPRTH": "STH",
    "MELDRTH": "MEL",
    "ROYSTON": "RYS",
    "ASHWELC": "AWM",
    "BALDOCK": "BDK",
    "LTCE": "LET",
    "HITCHIN": "HIT",
    "STEVNGE": "SVG",
    "KNEBWTH": "KBW",
    "WLWYNN": "WLW",
    "WLWYNGC": "WGC",
    "HATFILD": "HAT",
    "POTRSBR": "PBR",
    "ALEXNDP": "AAP",
    "FNPK": "FPK",
    "KNGX": "KGX",


    # East Coast Main Line locations used by the ECML models.
    "EDINBUR": "EDB",
    "DUNBAR": "DUN",
    "ALNMOTH": "ALM",
    "NWCSTLE": "NCL",
    "DRHM": "DHM",
    "DLTN": "DAR",
    "YORK": "YRK",
    "DONC": "DON",
    "GTHM": "GRA",
    "PBRO": "PBO",
    "BRWCKUT": "BWK",   # Berwick-upon-Tweed
    "MRPTHRP": "MPT",   # Morpeth
    "RTFD":    "RET",   # Retford
    "NEWANG":  "NNG",   # Newark North Gate
}


def tiploc_to_crs(tiploc: str) -> str:
    """
    Convert a Darwin TIPLOC to the corresponding CRS code.

    Unknown mappings fail explicitly so that an unrecognised Darwin
    location cannot silently become an ML feature.
    """
    try:
        return TIPLOC_TO_CRS[tiploc]
    except KeyError as exc:
        raise ValueError(
            f"No CRS mapping configured for TIPLOC {tiploc!r}"
        ) from exc