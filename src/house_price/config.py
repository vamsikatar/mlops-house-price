"""One place for the settings that the rest of the project shares."""

import os
from pathlib import Path

FEATURES = ["area_sqft", "bedrooms", "bathrooms", "age_years", "distance_km"]
TARGET = "price"

# Allowed range of each input. Training data and live requests obey the same
# limits, so the model is never asked about a house unlike any it has seen.
LIMITS = {
    "area_sqft": (400, 4000),
    "bedrooms": (1, 6),
    "bathrooms": (1, 4),
    "age_years": (0, 80),
    "distance_km": (0, 40),
}

# Quality gate: a model that misses any of these is not allowed to ship.
MIN_R2 = 0.90
MAX_MAE = 30_000
MIN_IMPROVEMENT_OVER_BASELINE = 0.50  # error at least 50% lower than guessing the average

DATA_PATH = Path("data/houses.csv")


def model_dir() -> Path:
    return Path(os.getenv("MODEL_DIR", "models"))


def prediction_log() -> Path:
    return Path(os.getenv("PREDICTION_LOG", "logs/predictions.jsonl"))
