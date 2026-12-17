# House price: a small project with a full MLOps lifecycle

A basic regression model that estimates house prices, taken from raw data to a live web page.
The model is simple on purpose, so the engineering around it is easy to see.

**Live app:** https://mlops-house-price-qlyp.onrender.com (the first visit can take a minute, because
the free plan sleeps when nobody is using it)

```mermaid
flowchart LR
  subgraph laptop [Your laptop]
    A[Code + data] --> B[git push]
  end
  subgraph ci [GitHub Actions]
    B --> C[Tests]
    C --> D[Train]
    D --> E{Quality gate}
    E -- pass --> F[Build and try container]
    E -- fail --> X[Stop: live version unchanged]
  end
  F --> G[(Container registry)]
  G --> H[Deploy to Render]
  H --> I[Web page + API]
  I --> U[Users]
  I --> M[Metrics and drift check]
  M -- retrain on new data --> A
```

## Run it

```bash
make setup
```
```bash
make pipeline
```
```bash
make serve
```

Open http://127.0.0.1:8000 for the page, or http://127.0.0.1:8000/docs to try the API.

## Where to go next

- [The handbook (PDF)](docs/House-Price-Handbook.pdf): the whole project explained from zero, as a story
- [docs/GUIDE.md](docs/GUIDE.md): how each stage works and why it exists, with exercises
- [docs/DEPLOY.md](docs/DEPLOY.md): put it on GitHub and make it live

## Files

| File | Job |
|---|---|
| `src/house_price/config.py` | Shared settings: features, input limits, quality bar |
| `src/house_price/data.py` | Create and validate the dataset |
| `src/house_price/train.py` | Compare models, keep the best, record the run |
| `src/house_price/gate.py` | Block models that are not good enough |
| `src/house_price/api.py` | Serve predictions and the web page |
| `src/house_price/drift.py` | Spot live traffic that no longer looks like the training data |
| `tests/` | Data, model and API tests |
| `Dockerfile` | Package code + model into one container |
| `.github/workflows/ci-cd.yml` | Run all of the above on every push |

The dataset is synthetic, so the prices mean nothing in the real world.
