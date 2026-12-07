"""Standalone HTTP API for railway delay predictions."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any
import os

from fastapi import FastAPI, Request
from pydantic import BaseModel

from railpulse.models.predict import (
    load_model_artifact,
    predict_late_probability,
)


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DEFAULT_MODEL_FILE = (
    PROJECT_ROOT
    / "models"
    / "railpulse_v1_2026-09.joblib"
)


class PredictionRequest(BaseModel):
    departure_delay_min: float
    scheduled_minutes_remaining: float
    stops_remaining: int
    scheduled_hour: float
    location: str


class PredictionResponse(BaseModel):
    late_probability: float


def create_app(
    model_file: Path | None = None,
    model_artifact: dict[str, Any] | None = None,
) -> FastAPI:
    """Create the standalone prediction API."""

    @asynccontextmanager
    async def lifespan(app: FastAPI):

        if model_artifact is not None:
            artifact = model_artifact

        else:
            path = (
                model_file
                if model_file is not None
                else Path(
                    os.environ.get(
                        "RAILPULSE_MODEL_FILE",
                        DEFAULT_MODEL_FILE,
                    )
                )
            )

            artifact = load_model_artifact(path)

        app.state.model = artifact["model"]
        app.state.model_metadata = artifact["metadata"]

        yield

    app = FastAPI(
        title="RailPulse API",
        version="0.1.0",
        lifespan=lifespan,
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/model-info")
    def model_info(request: Request) -> dict:
        return request.app.state.model_metadata

    @app.post(
        "/predict",
        response_model=PredictionResponse,
    )
    def predict(
        observation: PredictionRequest,
        request: Request,
    ) -> PredictionResponse:

        probability = predict_late_probability(
            request.app.state.model,
            observation.model_dump(),
        )

        return PredictionResponse(
            late_probability=probability,
        )

    return app


app = create_app()