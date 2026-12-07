import pytest

from railpulse.data.location_reference import tiploc_to_crs


def test_known_tiploc_to_crs():
    assert tiploc_to_crs("CAMBDGE") == "CBG"
    assert tiploc_to_crs("CAMBSTH") == "CMS"
    assert tiploc_to_crs("ROYSTON") == "RYS"
    assert tiploc_to_crs("LTCE") == "LET"
    assert tiploc_to_crs("WLWYNN") == "WLW"
    assert tiploc_to_crs("WLWYNGC") == "WGC"
    assert tiploc_to_crs("ALEXNDP") == "AAP"
    assert tiploc_to_crs("KNGX") == "KGX"

def test_unknown_tiploc_raises_error():
    with pytest.raises(
        ValueError,
        match="No CRS mapping configured",
    ):
        tiploc_to_crs("NOTREAL")

def test_ecml_tiploc_to_crs():
    expected = {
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
        "BRWCKUT": "BWK",
        "MRPTHRP": "MPT",
        "RTFD": "RET",
        "NEWANG": "NNG",
    }

    for tiploc, crs in expected.items():
        assert tiploc_to_crs(tiploc) == crs

def test_operational_junction_not_mapped_to_passenger_station():
    """
    An operational passing point must not inherit the CRS identifier
    of a nearby passenger station.
    """
    with pytest.raises(
        ValueError,
        match="No CRS mapping configured",
    ):
        tiploc_to_crs("WLMRGRN")
