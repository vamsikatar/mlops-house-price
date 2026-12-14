import json

import joblib
import mlflow
import pytest
from fastapi.testclient import TestClient

from house_price.data import generate
from house_price.train import train


@pytest.fixture(scope="session")
def trained(tmp_path_factory):
    """Train once on a small dataset, in a temp folder, away from your real models."""
    folder = tmp_path_factory.mktemp("models")
    mlflow.set_tracking_uri(f"sqlite:///{folder}/mlflow.db")
    mlflow.set_experiment("tests")
    model, metadata = train(generate(rows=800, seed=7))
    joblib.dump(model, folder / "model.joblib")
    (folder / "metadata.json").write_text(json.dumps(metadata))
    return folder


@pytest.fixture
def client(trained, tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL_DIR", str(trained))
    monkeypatch.setenv("PREDICTION_LOG", str(tmp_path / "predictions.jsonl"))
    from house_price.api import app

    with TestClient(app) as test_client:
        yield test_client
