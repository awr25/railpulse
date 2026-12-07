"""HTTP endpoints for historical railway analytics."""

from __future__ import annotations

import logging

from datetime import date
from typing import Any, Callable

from fastapi import APIRouter, HTTPException

from railpulse.api.historical_repository import (
    HistoricalRepository,
    HistoricalDatabaseUnavailable,
    UnknownCorridorError,
)


logger = logging.getLogger(__name__)


def create_historical_router(
    repository: HistoricalRepository | None = None,
) -> APIRouter:

    repo = (
        repository
        if repository is not None
        else HistoricalRepository()
    )

    router = APIRouter(
        prefix="/historical",
        tags=["Historical analytics"],
    )

    def execute(
        operation: Callable[..., Any],
        *args: Any,
    ) -> Any:
        """Translate repository exceptions into HTTP responses."""

        try:
            return operation(*args)

        except UnknownCorridorError as exc:
            raise HTTPException(
                status_code=404,
                detail=f"Unknown corridor: {exc.args[0]}",
            ) from exc

        except HistoricalDatabaseUnavailable as exc:
            logger.warning(
                "Historical database query failed",
                exc_info=True,
            )

            raise HTTPException(
                status_code=503,
                detail="Historical analytics unavailable",
            ) from exc

    def validate_date_range(
        start_date: date | None,
        end_date: date | None,
    ) -> None:

        if (
            start_date is not None
            and end_date is not None
            and start_date > end_date
        ):
            raise HTTPException(
                status_code=422,
                detail="start_date must not be after end_date",
            )

    @router.get("/corridors")
    def corridors():

        return {
            "corridors": execute(repo.corridors)
        }

    @router.get("/performance")
    def performance(corridor_code: str):

        return {
            "corridor_code": corridor_code,
            "performance": execute(
                repo.performance,
                corridor_code,
            ),
        }

    @router.get("/daily")
    def daily(
        corridor_code: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ):

        validate_date_range(start_date, end_date)

        return {
            "corridor_code": corridor_code,
            "start_date": start_date,
            "end_date": end_date,
            "records": execute(
                repo.daily,
                corridor_code,
                start_date,
                end_date,
            ),
        }

    @router.get("/hourly")
    def hourly(corridor_code: str):

        return {
            "corridor_code": corridor_code,
            "records": execute(
                repo.hourly,
                corridor_code,
            ),
        }

    @router.get("/coverage")
    def coverage(
        corridor_code: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ):

        validate_date_range(start_date, end_date)

        return {
            "corridor_code": corridor_code,
            "start_date": start_date,
            "end_date": end_date,
            "records": execute(
                repo.coverage,
                corridor_code,
                start_date,
                end_date,
            ),
        }

    return router