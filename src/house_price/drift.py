"""Stage 7: has the live traffic moved away from the data we trained on?

Uses the Population Stability Index (PSI). Each feature is cut into buckets on the
training data, then we compare how full each bucket is in live traffic.
Common rule of thumb: below 0.1 is stable, 0.1 to 0.2 is worth watching, above 0.2 is drift.
"""

import json
import sys

import numpy as np
import pandas as pd

from house_price.config import FEATURES, model_dir, prediction_log

DRIFT_THRESHOLD = 0.2
MIN_ROWS = 200  # PSI is mostly noise on small samples
WINDOW = 1000  # only look at the most recent requests


def bucket_shares(values: pd.Series, edges: list[float]) -> np.ndarray:
    buckets = np.searchsorted(edges, values, side="right")
    return np.bincount(buckets, minlength=len(edges) + 1) / len(values)


def build_reference(train: pd.DataFrame) -> dict:
    """Summary of the training data, saved next to the model."""
    reference = {}
    for feature in FEATURES:
        edges = np.unique(train[feature].quantile(np.linspace(0.1, 0.9, 9))).tolist()
        shares = bucket_shares(train[feature], edges).tolist()
        reference[feature] = {"edges": edges, "shares": shares}
    return reference


def psi(expected: np.ndarray, actual: np.ndarray) -> float:
    expected = np.clip(expected, 1e-4, None)
    actual = np.clip(actual, 1e-4, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def check(live: pd.DataFrame, reference: dict) -> dict[str, float]:
    return {
        feature: psi(np.array(ref["shares"]), bucket_shares(live[feature], ref["edges"]))
        for feature, ref in reference.items()
    }


def main() -> None:
    log = prediction_log()
    if not log.exists():
        sys.exit(f"No prediction log at {log}. Start the API and send it some requests first.")
    live = pd.DataFrame([json.loads(line) for line in log.read_text().splitlines()][-WINDOW:])
    if len(live) < MIN_ROWS:
        sys.exit(f"Only {len(live)} predictions logged, need {MIN_ROWS} for a reliable check.")

    metadata = json.loads((model_dir() / "metadata.json").read_text())
    scores = check(live, metadata["reference"])
    print(f"Drift check on the last {len(live)} predictions")
    for feature, score in scores.items():
        status = "DRIFT" if score > DRIFT_THRESHOLD else "watch" if score > 0.1 else "ok"
        print(f"  {feature:<12} PSI {score:6.3f}  {status}")
    if max(scores.values()) > DRIFT_THRESHOLD:
        # A failing exit code lets a scheduler or CI job turn this into an alert.
        sys.exit("Drift detected: investigate, then retrain on newer data if it is real.")
    print("No drift.")


if __name__ == "__main__":
    main()
