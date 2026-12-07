"""Read-only access to the RailPulse analytical warehouse."""

from __future__ import annotations

import os

from datetime import date
from pathlib import Path
from typing import Any

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_ANALYTICS_DB = (
    PROJECT_ROOT
    / "data"
    / "analytics"
    / "railpulse.duckdb"
)


class HistoricalDatabaseUnavailable(RuntimeError):
    """The historical analytical warehouse is unavailable."""


class UnknownCorridorError(LookupError):
    """The requested corridor does not exist."""


class HistoricalRepository:
    """Query the materialised dbt analytical models."""

    def __init__(
        self,
        db_path: str | Path | None = None,
    ) -> None:

        if db_path is None:
            db_path = os.environ.get(
                "RAILPULSE_ANALYTICS_DB",
                str(DEFAULT_ANALYTICS_DB),
            )

        self.db_path = Path(db_path)

    def _query(
        self,
        sql: str,
        parameters: list[Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Execute a parameterised read-only query."""

        if not self.db_path.is_file():
            raise HistoricalDatabaseUnavailable(
                "Historical analytical database not found"
            )

        try:
            with duckdb.connect(
                str(self.db_path),
                read_only=True,
            ) as con:

                result = con.sql(
                    sql,
                    params=parameters or [],
                )

                columns = result.columns
                rows = result.fetchall()

                return [
                    dict(zip(columns, row))
                    for row in rows
                ]

        except duckdb.Error as exc:
            raise HistoricalDatabaseUnavailable(
                "Unable to query historical analytical database"
            ) from exc

    def _validate_corridor(
        self,
        corridor_code: str,
    ) -> None:
        """Check that the requested corridor is defined."""

        records = self._query(
            """
            SELECT corridor_code
            FROM dim_corridors
            WHERE corridor_code = ?
            """,
            [corridor_code],
        )

        if not records:
            raise UnknownCorridorError(corridor_code)

    def corridors(self) -> list[dict[str, Any]]:
        """Return corridors and historical sampling metadata."""

        return self._query(
            """
            SELECT
                c.corridor_code,
                c.corridor_name,
                c.origin_crs,
                c.destination_crs,

                p.first_service_date,
                p.last_service_date,

                coalesce(p.sampled_day_count, 0)
                    AS sampled_day_count,

                coalesce(p.journey_count, 0)
                    AS journey_count,

                p.valid_arrival_coverage_pct,

                (
                    SELECT list(
                        DISTINCT d.day_of_week
                        ORDER BY d.day_of_week
                    )

                    FROM mart_corridor_daily d

                    WHERE d.corridor_code = c.corridor_code

                ) AS sampled_days_of_week

            FROM dim_corridors c

            LEFT JOIN mart_corridor_performance p
                ON c.corridor_code = p.corridor_code

            ORDER BY c.corridor_code
            """
        )

    def performance(
        self,
        corridor_code: str,
    ) -> dict[str, Any] | None:
        """Return overall historical corridor performance."""

        self._validate_corridor(corridor_code)

        records = self._query(
            """
            SELECT *
            FROM mart_corridor_performance
            WHERE corridor_code = ?
            """,
            [corridor_code],
        )

        return records[0] if records else None

    def daily(
        self,
        corridor_code: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[dict[str, Any]]:
        """Return daily corridor performance."""

        self._validate_corridor(corridor_code)

        sql = """
            SELECT *
            FROM mart_corridor_daily
            WHERE corridor_code = ?
        """

        parameters: list[Any] = [corridor_code]

        if start_date is not None:
            sql += " AND service_date >= ?"
            parameters.append(start_date)

        if end_date is not None:
            sql += " AND service_date <= ?"
            parameters.append(end_date)

        sql += " ORDER BY service_date"

        return self._query(sql, parameters)

    def hourly(
        self,
        corridor_code: str,
    ) -> list[dict[str, Any]]:
        """Return performance by scheduled departure hour."""

        self._validate_corridor(corridor_code)

        return self._query(
            """
            SELECT *
            FROM mart_corridor_hourly
            WHERE corridor_code = ?
            ORDER BY departure_hour
            """,
            [corridor_code],
        )

    def coverage(
        self,
        corridor_code: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[dict[str, Any]]:
        """Return historical sampling and observation coverage."""

        self._validate_corridor(corridor_code)

        sql = """
            SELECT *
            FROM mart_corridor_coverage
            WHERE corridor_code = ?
        """

        parameters: list[Any] = [corridor_code]

        if start_date is not None:
            sql += " AND service_date >= ?"
            parameters.append(start_date)

        if end_date is not None:
            sql += " AND service_date <= ?"
            parameters.append(end_date)

        sql += " ORDER BY service_date"

        return self._query(sql, parameters)