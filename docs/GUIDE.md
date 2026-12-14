# How ML deployment works, using this project

Training the model here takes a few lines. Everything else answers one question:
**how do you get a model to users, and keep it working, without relying on luck?**

Ordinary software breaks when its code changes. ML systems can also break when the *data*
changes, even if nobody touched the code. That is why MLOps adds data checks, quality gates
and drift monitoring on top of normal DevOps.

## The lifecycle

### 1. Data: `data.py`

Produces `data/houses.csv` and validates it: enough rows, no empty values, everything in range.

**Why:** a model trains happily on broken data and gives no error. You find out from users.

**At a bigger company:** data comes from a warehouse (Snowflake, BigQuery), is versioned with DVC
or lakeFS rather than git, and is checked with a tool like Great Expectations.

### 2. Training: `train.py`

Splits the data, compares two models with cross-validation, then scores the winner once on
test data it has never seen. Two things to notice:

- **The simple model won.** Linear regression beat a random forest, because these prices really
  do follow a straight-line formula. Always try the simple model first.
- **Scaling is saved inside the model.** If the API prepared inputs differently from training,
  predictions would be quietly wrong. This is called *training/serving skew*.

Every run is recorded in MLflow. Run `make experiments` to compare them.

**The output** is the `models/` folder: the model, plus `metadata.json` saying when it was
trained, from which commit, how good it is, and what its training data looked like.

### 3. Quality gate: `gate.py`

Fails the pipeline if R² is under 0.90, the average error is over $30,000, or the model is not at
least 50% better than always guessing the average price.

**Why:** it replaces "looks fine to me" with a rule a machine enforces on every release.

### 4. Serving: `api.py`

| Address | Who uses it |
|---|---|
| `/` | End users: the web page |
| `POST /predict` | Other programs |
| `/health` | The hosting platform, to check the app is alive |
| `/model-info` | You, to see which model is live |
| `/metrics` | Prometheus, for dashboards and alerts |

The model loads once at startup. Impossible inputs, such as -5 sq ft, get a clear 422 error
instead of a nonsense price.

This is *online* serving: one answer per request, immediately. The other common style is
*batch*: score a million rows overnight and store the results. Batch is simpler, so use it when
nobody is waiting for the answer.

### 5. Container: `Dockerfile`

Packs Python, the libraries, the code and the model into one image that runs the same anywhere.

- `uv.lock` pins exact library versions, so training and serving use the same scikit-learn.
- MLflow is left out because only training needs it. Smaller images start faster and have fewer
  security holes.
- The model is baked in, so one image tag is one exact code + model pair.

### 6. CI/CD: `.github/workflows/ci-cd.yml`

**CI** (continuous integration) checks every change. **CD** (continuous deployment) ships the
ones that pass.

| Job | What it does | If it fails |
|---|---|---|
| `test` | Code style, data, model and API tests | Nothing is trained |
| `train` | Trains, then runs the gate | Nothing is built |
| `build` | Builds the image, starts it, sends a real request, pushes it | Nothing is deployed |
| `deploy` | Tells Render to run that image, waits until the new version answers | The job goes red and you investigate |

Pull requests run the first three without publishing. Only `main` is deployed.

Images are tagged with the git commit. The page shows the first 7 characters of it, so you can
trace any prediction back to the code and data that produced it.

### 7. Monitoring: `/metrics` and `drift.py`

There are two separate questions:

1. **Is the service healthy?** Request counts, errors and speed, from `/metrics`.
2. **Is the model still right?** Harder, because a wrong price returns a perfectly normal 200.

Real sale prices arrive months later, so you can't measure accuracy live. Instead you check
whether the *inputs* still look like the training data. That is drift detection.

### 8. Retraining

When drift is real, you get newer data, commit it, and push. The same pipeline tests, trains,
gates and deploys it. Retraining isn't a special process, just another trip round the loop.

## Exercises

Do these in order. Breaking things on purpose teaches the most.

**1. See drift.** With `make serve` running in one terminal, run these in another:

```bash
make traffic
```
```bash
make drift
```
```bash
make traffic-shifted
```
```bash
make drift
```

The second check reports drift on `distance_km`, because buyers suddenly want far-out houses.

**2. Make the gate block a release.** Set `MAX_MAE = 10_000` in `config.py`, then run
`make pipeline`. Put it back afterwards.

**3. Break the data.** Change one `bedrooms` value in `data/houses.csv` to 99 and run `make test`.
Restore it with `git checkout data/houses.csv`.

**4. Ship a change.** Once deployed, edit the page heading on a branch, open a pull request, watch
the checks, merge, and see the version on the live page change.

**5. Roll back.** In Render, deploy the previous image tag. No rebuild is needed, because every
version is still in the registry.

## What this leaves out

Good enough to learn from, but a real production system would also need:

- **Login and rate limits.** Anyone with the link can use the API.
- **Durable prediction logs.** They go to a local file here. Render's free tier erases its disk on
  every restart, so `make drift` only works locally. Real systems log to a database.
- **A permanent model registry.** MLflow runs in a local file, and CI's copy is thrown away after
  each run. Teams run a shared MLflow server.
- **Comparison with the live model.** The gate uses fixed limits. A stricter one also requires
  beating the current model.
- **Gradual rollout.** Everyone gets a new version at once. Larger teams send it 5% of traffic first.
- **Alerts.** Metrics are exposed, but nothing watches them yet. Prometheus + Grafana is the usual
  next step.

## What about LLM apps?

The same loop applies, with different parts:

| Here | LLM or AI app |
|---|---|
| Training data | Prompts, and documents for retrieval |
| Trained model file | Often a hosted model's API plus a pinned model version |
| R² and average error | An evaluation set, scored by rules, people or another model |
| Input drift | New kinds of questions, plus cost, speed and safety |
| Retraining | Changing the prompt, retrieval or model version |

Tests, gates, containers, CI/CD, versioning and rollback stay the same.
