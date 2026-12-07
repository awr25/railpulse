from pathlib import Path

from railpulse.data.collector import HSPCollector


class FakeHSPClient:
    def __init__(self):
        self.calls = []

    def service_metrics(
        self,
        from_loc,
        to_loc,
        from_date,
        to_date,
        from_time,
        to_time,
        days,
    ):
        self.calls.append(
            {
                "from_loc": from_loc,
                "to_loc": to_loc,
                "from_date": from_date,
                "to_date": to_date,
                "from_time": from_time,
                "to_time": to_time,
                "days": days,
            }
        )

        return {
            "Services": [
                {
                    "serviceAttributesMetrics": {
                        "rids": [
                            f"RID_{from_time}_{to_time}"
                        ]
                    }
                }
            ]
        }


def test_get_rids_daily_with_time_windows(tmp_path: Path):
    client = FakeHSPClient()

    collector = HSPCollector(
        client=client,
        request_interval=0,
    )

    rids = collector.get_rids_daily(
        from_loc="EDB",
        to_loc="YRK",
        from_date="2026-10-10",
        to_date="2026-10-10",
        query_cache_dir=tmp_path,
        from_time="0600",
        to_time="2359",
        days="SATURDAY",
        query_window_minutes=180,
    )

    assert len(client.calls) == 6

    assert [
        (call["from_time"], call["to_time"])
        for call in client.calls
    ] == [
        ("0600", "0859"),
        ("0900", "1159"),
        ("1200", "1459"),
        ("1500", "1759"),
        ("1800", "2059"),
        ("2100", "2359"),
    ]

    assert len(rids) == 6


def test_get_rids_daily_time_window_cache_is_restartable(
    tmp_path: Path,
):
    client = FakeHSPClient()

    collector = HSPCollector(
        client=client,
        request_interval=0,
    )

    kwargs = {
        "from_loc": "EDB",
        "to_loc": "YRK",
        "from_date": "2026-10-10",
        "to_date": "2026-10-10",
        "query_cache_dir": tmp_path,
        "from_time": "0900",
        "to_time": "1459",
        "days": "SATURDAY",
        "query_window_minutes": 180,
    }

    first_rids = collector.get_rids_daily(**kwargs)

    assert len(client.calls) == 2

    # A second identical collection should use the two cached
    # serviceMetrics responses and make no additional API calls.
    second_rids = collector.get_rids_daily(**kwargs)

    assert len(client.calls) == 2
    assert second_rids == first_rids

def test_get_rids_daily_only_queries_matching_saturday(
    tmp_path: Path,
):
    client = FakeHSPClient()

    collector = HSPCollector(
        client=client,
        request_interval=0,
    )

    collector.get_rids_daily(
        from_loc="EDB",
        to_loc="YRK",
        from_date="2026-10-05",
        to_date="2026-10-11",
        query_cache_dir=tmp_path,
        from_time="0600",
        to_time="2359",
        days="SATURDAY",
        query_window_minutes=180,
    )

    # The requested range is Monday 5 October through
    # Sunday 11 October. Only Saturday 10 October should
    # therefore be queried.
    assert len(client.calls) == 6

    assert {
        call["from_date"]
        for call in client.calls
    } == {"2026-10-10"}

    assert {
        call["to_date"]
        for call in client.calls
    } == {"2026-10-10"}

    assert {
        call["days"]
        for call in client.calls
    } == {"SATURDAY"}