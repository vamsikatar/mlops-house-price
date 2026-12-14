"""Stage 2: train candidate models, pick one, record everything about it."""

import json
import os
from datetime import UTC, datetime

import joblib
import mlflow
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from house_price.config import DATA_PATH, FEATURES, TARGET, model_dir
from house_price.data import validate
from house_price.drift import build_reference

SEED = 42


def candidates() -> dict:
    # Scaling lives inside the pipeline, so the API applies exactly the same
    # preparation as training did. Mismatches there are a classic ML bug.
    return {
        "linear_regression": make_pipeline(StandardScaler(), LinearRegression()),
        "random_forest": RandomForestRegressor(n_estimators=100, random_state=SEED),
    }


def train(df: pd.DataFrame) -> tuple[object, dict]:
    validate(df)
    train_df, test_df = train_test_split(df, test_size=0.2, random_state=SEED)
    x_train, y_train = train_df[FEATURES], train_df[TARGET]

    # Choose using cross-validation on the training part only. The test part stays
    # unseen until the end, so its score is an honest estimate.
    cv_mae = {}
    for name, model in candidates().items():
        with mlflow.start_run(run_name=f"candidate-{name}"):
            scores = cross_val_score(
                model, x_train, y_train, cv=5, scoring="neg_mean_absolute_error"
            )
            cv_mae[name] = float(-scores.mean())
            mlflow.log_param("model", name)
            mlflow.log_metric("cv_mae", cv_mae[name])
    winner = min(cv_mae, key=cv_mae.get)

    model = candidates()[winner].fit(x_train, y_train)
    predictions = model.predict(test_df[FEATURES])
    baseline = DummyRegressor().fit(x_train, y_train)  # always guesses the average price
    metrics = {
        "r2": float(r2_score(test_df[TARGET], predictions)),
        "mae": float(mean_absolute_error(test_df[TARGET], predictions)),
        "baseline_mae": float(
            mean_absolute_error(test_df[TARGET], baseline.predict(test_df[FEATURES]))
        ),
    }
    metadata = {
        "model": winner,
        "trained_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_sha": os.getenv("GIT_SHA", "local"),
        "training_rows": len(train_df),
        "cv_mae": cv_mae,
        "metrics": metrics,
        "reference": build_reference(train_df),
    }
    return model, metadata


def main() -> None:
    mlflow.set_tracking_uri(os.getenv("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))
    mlflow.set_experiment("house-price")
    model, metadata = train(pd.read_csv(DATA_PATH))

    out = model_dir()
    out.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, out / "model.joblib")
    (out / "metadata.json").write_text(json.dumps(metadata, indent=2))

    with mlflow.start_run(run_name="selected-model"):
        mlflow.log_params({k: metadata[k] for k in ("model", "git_sha", "training_rows")})
        mlflow.log_metrics(metadata["metrics"])
        mlflow.log_artifacts(str(out), artifact_path="model")

    for name, mae in metadata["cv_mae"].items():
        print(f"  {name:<18} cross-validation error ${mae:,.0f}")
    m = metadata["metrics"]
    print(f"Selected {metadata['model']}: test R2 {m['r2']:.3f}, average error ${m['mae']:,.0f}")
    print(f"Saved to {out}/")


if __name__ == "__main__":
    main()
