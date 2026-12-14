"""Stage 4: serve the model over HTTP, plus a web page for people who don't write code."""

import json
import os
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from house_price.config import FEATURES, LIMITS, model_dir, prediction_log

PAGE = Path(__file__).parent / "static" / "index.html"

REQUESTS = Counter("http_requests_total", "HTTP requests", ["path", "status"])
LATENCY = Histogram("http_request_seconds", "Time taken per request", ["path"])
PRICES = Histogram(
    "predicted_price_dollars", "Prices predicted", buckets=range(100_000, 1_000_001, 100_000)
)


def limited(name: str):
    low, high = LIMITS[name]
    return Field(ge=low, le=high)


class House(BaseModel):
    """One request. FastAPI rejects anything outside these limits with a clear 422 error."""

    area_sqft: float = limited("area_sqft")
    bedrooms: int = limited("bedrooms")
    bathrooms: int = limited("bathrooms")
    age_years: int = limited("age_years")
    distance_km: float = limited("distance_km")


class Prediction(BaseModel):
    price: int
    typical_error: int
    model_version: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load once at startup, not per request. If the model is missing the app refuses
    # to start, so a broken release never receives traffic.
    app.state.model = joblib.load(model_dir() / "model.joblib")
    app.state.metadata = json.loads((model_dir() / "metadata.json").read_text())
    prediction_log().parent.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="House price API", lifespan=lifespan)


@app.middleware("http")
async def record_metrics(request: Request, call_next):
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        # Use the route's path, not the raw URL, so random URLs can't create endless metrics.
        path = getattr(request.scope.get("route"), "path", "unknown")
        REQUESTS.labels(path, status).inc()
        LATENCY.labels(path).observe(time.perf_counter() - start)


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    """The hosting platform and the deploy job both poll this."""
    return {"status": "ok", "version": os.getenv("GIT_SHA", "local")}


@app.get("/model-info")
def model_info(request: Request):
    metadata = request.app.state.metadata
    keys = ("model", "trained_at", "git_sha", "training_rows", "metrics")
    return {key: metadata[key] for key in keys}


@app.post("/predict")
def predict(house: House, request: Request) -> Prediction:
    metadata = request.app.state.metadata
    row = house.model_dump()
    price = round(float(request.app.state.model.predict(pd.DataFrame([row])[FEATURES])[0]))
    price = max(price, 0)  # a straight-line model can go negative for tiny remote houses
    PRICES.observe(price)

    # Keep the inputs, so the drift check can compare them with the training data.
    record = {"at": datetime.now(UTC).isoformat(), **row, "price": price}
    with prediction_log().open("a") as log:
        log.write(json.dumps(record) + "\n")

    return Prediction(
        price=price,
        typical_error=round(metadata["metrics"]["mae"]),
        model_version=metadata["git_sha"],
    )


@app.get("/metrics", include_in_schema=False)
def metrics():
    """Read by Prometheus, which can then draw dashboards and raise alerts."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
