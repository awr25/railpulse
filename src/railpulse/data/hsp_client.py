from __future__ import annotations

from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


class HSPError(RuntimeError):
    """Raised when an HSP API request fails."""


class HSPClient:
    """
    Client for the National Rail Historical Service Performance (HSP) API
    via the Rail Data Marketplace (RDM).
    """

    BASE_URL = (
        "https://api1.raildata.org.uk/"
        "1010-historical-service-performance-_hsp_1_1"
    )

    def __init__(
        self,
        consumer_key: str,
        timeout: float = 300.0,
    ):
        """
        Parameters
        ----------
        consumer_key:
            Consumer key supplied by Rail Data Marketplace.
            This is sent in the x-apikey HTTP header.

            The consumer secret is NOT required for HSP API calls.

        timeout:
            HTTP request timeout in seconds.
        """

        self.timeout = timeout
        self.session = requests.Session()

        # RDM currently rejects the default python-requests User-Agent,
        # so explicitly identify this application.
        self.session.headers.update(
            {
                "x-apikey": consumer_key,
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "RailPulse/0.1",
            }
        )

        # Retry temporary gateway/server errors.
        retry = Retry(
            total=4,
            connect=4,
            read=4,
            backoff_factor=2,
            status_forcelist=(502, 503, 504),
            allowed_methods=frozenset(["POST"]),
            raise_on_status=False,
        )

        self.session.mount(
            "https://",
            HTTPAdapter(max_retries=retry),
        )

    def _post(
        self,
        endpoint: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Make a POST request to an HSP endpoint."""

        url = f"{self.BASE_URL}/{endpoint}"

        try:
            response = self.session.post(
                url,
                json=payload,
                timeout=self.timeout,
            )

        except requests.Timeout as exc:
            raise HSPError(
                f"HSP request timed out after {self.timeout} seconds."
            ) from exc

        except requests.RequestException as exc:
            raise HSPError(
                f"Unable to connect to HSP: {exc}"
            ) from exc

        if not response.ok:
            raise HSPError(
                f"HSP returned HTTP {response.status_code}\n"
                f"URL: {url}\n"
                f"Response:\n{response.text[:2000]}"
            )

        try:
            return response.json()

        except requests.JSONDecodeError as exc:
            raise HSPError(
                "HSP returned HTTP 200 but the response was not valid JSON.\n"
                f"Response:\n{response.text[:2000]}"
            ) from exc

    def service_metrics(
        self,
        from_loc: str,
        to_loc: str,
        from_date: str,
        to_date: str,
        from_time: str = "0000",
        to_time: str = "2359",
        days: str = "WEEKDAY",
    ) -> dict[str, Any]:
        """
        Find historical rail services between two locations.

        Parameters
        ----------
        from_loc:
            Origin CRS code, e.g. "CBG".

        to_loc:
            Destination CRS code, e.g. "KGX".

        from_date:
            Start date in YYYY-MM-DD format.

        to_date:
            End date in YYYY-MM-DD format.

        from_time:
            Start of departure-time window in HHMM format.

        to_time:
            End of departure-time window in HHMM format.

        days:
            WEEKDAY, SATURDAY or SUNDAY.
        """

        days = days.upper()

        valid_days = {"WEEKDAY", "SATURDAY", "SUNDAY"}

        if days not in valid_days:
            raise ValueError(
                "days must be WEEKDAY, SATURDAY or SUNDAY"
            )

        payload = {
            "from_loc": from_loc.upper(),
            "to_loc": to_loc.upper(),
            "from_time": from_time,
            "to_time": to_time,
            "from_date": from_date,
            "to_date": to_date,
            "days": days,
        }

        return self._post(
            "serviceMetrics",
            payload,
        )

    def service_details(
        self,
        rid: str,
    ) -> dict[str, Any]:
        """
        Retrieve detailed calling-point information for a service.

        Parameters
        ----------
        rid:
            HSP RID returned by serviceMetrics.
        """

        return self._post(
            "serviceDetails",
            {"rid": rid},
        )

    def close(self) -> None:
        """Close the underlying HTTP session."""
        self.session.close()

    def __enter__(self) -> "HSPClient":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()