"""Data, model and monitoring tests."""

import json

import pandas as pd
import pytest

from house_price.config import DATA_PATH
from house_price.data import generate, validate
from house_price.drift import DRIFT_THRESHOLD, check
from house_price.gate import failures


def test_committed_dataset_is_valid():
    validate(pd.read_csv(DATA_PATH))


def test_validation_rejects_broken_data():
    empty_value = generate(600)
    empty_value.loc[0, "area_sqft"] = None
    with pytest.raises(ValueError, match="empty values"):
        validate(empty_value)

    impossible = generate(600)
    impossible.loc[0, "bedrooms"] = 99
    with pytest.raises(ValueError, match="bedrooms outside"):
        validate(impossible)

    with pytest.raises(ValueError, match="missing columns"):
        validate(generate(600).drop(columns="price"))


def test_trained_model_passes_the_gate(trained):
    metadata = json.loads((trained / "metadata.json").read_text())
    assert failures(metadata["metrics"]) == []


def test_gate_blocks_a_bad_model():
    assert len(failures({"r2": 0.2, "mae": 90_000, "baseline_mae": 100_000})) == 3


def test_drift_check_tells_normal_from_shifted_traffic(trained):
    reference = json.loads((trained / "metadata.json").read_text())["reference"]
    normal = generate(1000, seed=99)
    assert max(check(normal, reference).values()) < DRIFT_THRESHOLD

    shifted = normal.assign(distance_km=(normal["distance_km"] + 12).clip(upper=40))
    scores = check(shifted, reference)
    assert scores["distance_km"] > DRIFT_THRESHOLD
    assert scores["area_sqft"] < DRIFT_THRESHOLD
