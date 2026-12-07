"""HTTP API for live predictions and historical analytics."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query

from railpulse.api.live_service import LiveService

from railpulse.api.historical_repository import (
    HistoricalRepository,
)

from railpulse.api.historical_router import (
    create_historical_router,
)


def create_app(
    service: LiveService | None = None,
    start_consumer: bool = True,
    historical_repository: HistoricalRepository | None = None,
) -> FastAPI:

    live = (
        service
        if service is not None
        else LiveService()
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):

        if start_consumer:
            live.start()

        try:
            yield

        finally:
            if start_consumer:
                live.stop()

    app = FastAPI(
        title="RailPulse API",
        version="0.2.0",
        lifespan=lifespan,
    )

    @app.get("/health")
    def health():
        return live.health()

    @app.get("/services")
    def services(
        limit: int = Query(100, ge=1, le=1000),
        status: str | None = Query(
            None,
            pattern="^(active|completed|unknown)$",
        ),
    ):

        return {
            "services": (
                live.services(limit=limit)
                if status is None
                else live.services(
                    limit=limit,
                    status=status,
                )
            )
        }

    @app.get("/services/{rid}")
    def service_by_rid(rid: str):

        result = live.service(rid)

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="No prediction for this RID",
            )

        return result

    app.include_router(
        create_historical_router(
            historical_repository
        )
    )

    return app


app = create_app(
    start_consumer=(
        os.getenv(
            "RAILPULSE_ENABLE_LIVE",
            "true",
        ).strip().lower()
        in {"1", "true", "yes", "on"}
    ),
)