.PHONY: setup data train gate pipeline test serve traffic traffic-shifted drift experiments

setup:            ## install everything
	uv sync
data:             ## regenerate the dataset
	uv run python -m house_price.data
train:            ## train and save the best model
	uv run python -m house_price.train
gate:             ## is the model good enough to ship?
	uv run python -m house_price.gate
pipeline: train gate
test:             ## code style + tests
	uv run ruff check .
	uv run ruff format --check .
	uv run pytest -q
serve:            ## run the app on http://127.0.0.1:8000
	uv run uvicorn house_price.api:app --port 8000
traffic:          ## send normal requests to the running app
	uv run python scripts/simulate_traffic.py
traffic-shifted:  ## send unusual requests to the running app
	uv run python scripts/simulate_traffic.py --shifted
drift:            ## compare live requests with the training data
	uv run python -m house_price.drift
experiments:      ## browse every training run on http://127.0.0.1:5000
	uv run mlflow ui --backend-store-uri sqlite:///mlflow.db
