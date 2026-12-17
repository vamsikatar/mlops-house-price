# 13. tests: the rehearsal

Before opening night, a restaurant runs a rehearsal with pretend customers. Our tests are that
rehearsal. They run on your laptop with `make test`, and again on GitHub after every push.

@@code tests/conftest.py

`conftest.py` prepares the stage. A **fixture** is something set up before a test and handed to it. Any
test with `client` in its brackets automatically receives a working copy of the app, with a small
freshly trained model in a temporary folder. `monkeypatch.setenv` changes the environment variables
from Chapter 6 for the length of one test, so your real files are never touched.

| File | What it protects |
|---|---|
| `test_pipeline.py` | The committed data is valid. Broken data is refused. The gate passes a good model and blocks a bad one. The drift check can tell normal visitors from unusual ones. |
| `test_api.py` | The page loads. A bigger house costs more. Prices are never negative. Bad input gets a 422. Visits are counted. |

Here is one to read closely:

```python
def test_prediction_is_sensible(client):
    small = client.post("/predict", json=HOUSE).json()["price"]
    large = client.post("/predict", json={**HOUSE, "area_sqft": 2800}).json()["price"]
    assert 300_000 < small < 600_000
    assert large > small
```

It doesn't demand an exact price, because that changes a little whenever we retrain. It checks
**common sense**: the price is in a believable range, and a larger house costs more. `assert` means
"this must be true, otherwise fail".

!!! idea "Big idea"
    Test the *failures* too. A gate that has never been seen to block anything might be broken.

# 14. Dockerfile: the sealed lunchbox

Your laptop has a particular version of Python and certain libraries. Render's computer has its own.
If they differ, the app may fail there in ways you can't reproduce.

A **container** solves this. It is a sealed box holding the app, the model, Python and every library.
The box runs the same way wherever it is opened.

Three words that are easy to mix up:

| Word | Meaning | In the kitchen |
|---|---|---|
| **Dockerfile** | The written instructions | How to pack the lunchbox |
| **Image** | The finished, sealed package | The packed lunchbox |
| **Container** | An image that is running | Somebody eating from it |

@@code Dockerfile

Step by step:

1. `FROM python:3.13-slim` starts from a small ready-made box that already has Python.
2. `COPY pyproject.toml uv.lock` and then `uv sync` installs the libraries.
3. `COPY src` adds our code, and `COPY models` adds the trained model.
4. `USER app` gives up administrator powers.
5. `CMD` says what to run when the box is opened.

**Why copy the library list before the code?** Docker remembers each step as a **layer**, and reuses it
if nothing it depends on has changed. Libraries are slow to install and rarely change, while code
changes constantly. In this order, a small code edit doesn't reinstall everything.

**Why is the model inside the box?** So that code and model can't get separated. One box is one exact
pair, and the box is labelled with the version of the code that made it.

**Why leave MLflow out?** Only the kitchen needs it. `--no-default-groups` skips everything used for
training and testing, which makes the box smaller and gives an attacker less to aim at.

`.dockerignore` is the list of what may enter the box. Ours begins with `*` (nothing), then allows four
things back in with `!`. New secrets or junk files stay out unless somebody deliberately lets them in.

## Two files that travel with it

**`pyproject.toml`** lists the libraries we want, in three groups: those the live app needs, those for
training, and those for development.

**`uv.lock`** records the *exact* version of each one. This matters more in ML than elsewhere, because a
model saved by one version of scikit-learn may not load properly in another.

# 15. ci-cd.yml: the conveyor belt

So far, *you* have been running each step by hand. People forget steps, especially when tired. So we
write the steps down, and a robot follows them after every push.

- **CI, continuous integration**: automatically *check* every change.
- **CD, continuous deployment**: automatically *release* the changes that pass.

@@code .github/workflows/ci-cd.yml

It looks intimidating, but it is only a to-do list. The shape is simple: `jobs` contain `steps`, and a
step either runs a command (`run`) or uses a ready-made one (`uses`).

**When does it start?** The `on` section lists three triggers: a pull request, a push to `main`, or
somebody pressing **Run workflow**.

**`needs`** joins the jobs into a belt. `train` needs `test`, `build` needs `train`, `deploy` needs
`build`. A failure anywhere means the rest never start.

| Job | What it does | What it protects you from |
|---|---|---|
| `test` | Code style and all the tests | Broken code |
| `train` | Trains, then runs the gate | A poor model |
| `build` | Packs the box, opens it, sends it a real request, stores it in GHCR | A box that doesn't work |
| `deploy` | Tells Render to use the new box, and waits until it answers | A release that looks finished but isn't |

## Four details worth understanding

**Every job runs on a brand-new computer.** Nothing carries over. That is why `train` uploads the model
as an **artifact** and `build` downloads it.

**The version label.** Git gives each saved version a unique ID, such as `14f8b55...`. The belt uses it
as the label of the box. That is the "Model version" at the bottom of the live page, so you can trace
any price back to the exact code that produced it.

**Secrets.** `${{ secrets.RENDER_DEPLOY_HOOK }}` is replaced with the real value while running, and
hidden in the logs. The project is public, so a password written in a file would be visible to the
whole world. The app's address isn't secret, so it is an ordinary *variable*.

**Pull requests don't deploy.** The `if:` lines allow storing and deploying only from `main`. Proposals
are checked, but not shipped.

## The final question: `smoke_test.sh`

The name comes from electronics: switch it on and see whether smoke comes out.

@@code scripts/smoke_test.sh

The script asks the app for its version, waits until it is the one we just shipped, and then requests a real price. "The
deployment command succeeded" and "customers can use it" are two different claims. This checks the
second.

# 16. The life of one visit

Let's follow a single customer all the way through. Meera opens the link on her phone on a train.

1. Render receives the visit. On the free plan the app falls asleep after about 15 quiet minutes, so
   Meera may wait up to a minute while it wakes. This is a **cold start**.
2. The container starts, `lifespan` loads the model, and `/health` answers "ok".
3. `home()` sends her `index.html`. Her phone draws the sliders.
4. The page immediately asks `/predict` about the starting values, so she sees a price at once.
5. She drags *Floor area* to 2,400. The page waits for her to pause, then sends five numbers.
6. Pydantic checks them. The model multiplies and adds. The doorman clicks the counter.
7. Her inputs are written to the log, the price travels back, and the page shows it.

The whole calculation is one line of arithmetic. Everything around it exists so that the line can be
*trusted* and *reached*.

# 17. Make it yours: change recipes

This is the chapter to keep open while you work. Recipes 2 to 6 were tried on a copy of this
project before being written down.

## First: how to make any change safely

**Once only**, connect Git to your GitHub login. Without this, `git push` fails on your Mac:

```bash
gh auth status        # the active account must be vamsikatar
gh auth setup-git
```

**Every time**, follow the same loop:

```bash
git switch main && git pull           # start from the latest version
git switch -c my-change               # make a private copy, called a branch
# ...edit files...
make test                             # did I break anything?
make serve                            # look at it yourself
git add -A && git commit -m "Describe the change"
git push -u origin my-change
gh pr create --fill                   # propose it
gh pr checks --watch                  # watch the robots check it
gh pr merge --squash --delete-branch  # accept it: this makes it go live
```

Nothing reaches users until that last line.

If `make test` complains about formatting, run `uv run ruff format .` and try again.

## Which file do I open?

| I want to change... | Open |
|---|---|
| Words, colours or layout of the page | `src/house_price/static/index.html` |
| The allowed range of an input | `config.py`, and the slider in `index.html` |
| How strict the quality gate is | `config.py` |
| What the model learns from | `data.py`, or `data/houses.csv` |
| Which models compete | `candidates()` in `train.py` |
| What the API returns | `api.py` |
| When the pipeline runs, or its steps | `.github/workflows/ci-cd.yml` |
| Which libraries are installed | Run `uv add <name>`; don't edit `uv.lock` by hand |

## Recipe 1: change how the page looks (easiest)

Open `index.html`.

- **The heading:** find `<h1>` and change the words.
- **The colours:** find `:root` near the top. `--accent` is the slider colour and `--ground` is the
  background. There are two sets, the second for dark mode, so change both.

Run `make serve` and refresh the page to see it.

## Recipe 2: make the quality gate stricter

In `config.py`, change `MAX_MAE = 30_000` to `10_000`, then run:

```bash
make gate
```

You will see `Quality gate FAILED`, because our model's error is about $20,600. Set it to a value the
model can achieve, such as `25_000`, and it passes. Remember the random nudge in the data: no model can
get the error close to zero.

## Recipe 3: show a price range instead of one number

*"Between $403,033 and $444,269"* is more honest than a single price.

**Step 1.** In `api.py`, add two lines to `Prediction`:

```python
class Prediction(BaseModel):
    price: int
    typical_error: int
    low: int            # new
    high: int           # new
    model_version: str
```

**Step 2.** Still in `api.py`, change the end of `predict`:

```python
    error = round(metadata["metrics"]["mae"])
    return Prediction(
        price=price,
        typical_error=error,
        low=max(price - error, 0),
        high=price + error,
        model_version=metadata["git_sha"],
    )
```

**Step 3.** In `index.html`, replace the line containing `Estimates are off by`:

```javascript
$('message').textContent = 'Likely between ' + money(result.low) + ' and ' + money(result.high) + '.';
```

No retraining is needed: the model is the same, and only the answer is presented differently. Because
this range is built from the *average* error, plenty of real prices would still fall outside it.

## Recipe 4: let another model compete

In `train.py`, change the import and add one line to `candidates()`:

```python
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
```

```python
        "gradient_boosting": GradientBoostingRegressor(random_state=SEED),
```

Run `make pipeline`. When we tried it, the results were:

| Contestant | Practice-exam error |
|---|---|
| Linear regression | $19,650 |
| Gradient boosting | $21,398 |
| Random forest | $22,956 |

The newcomer beat the forest but not the straight line, so the live model would stay the same. You
didn't have to touch the API at all. Every scikit-learn model has the same `fit` and `predict`, so they
can be swapped freely.

## Recipe 5: ask a sixth question (the big one)

Let's add **garage spaces**. This touches every layer, so finishing it means you understand the app.

**1. `config.py`**: add the name and its limits.

```python
FEATURES = ["area_sqft", "bedrooms", "bathrooms", "age_years", "distance_km", "garage_spaces"]
```

```python
    "garage_spaces": (0, 3),      # inside LIMITS
```

**2. `data.py`**: invent the values, let them affect the price, and add the column.

```python
    garage = rng.integers(0, 4, rows)     # just above "price = ("
```

```python
        + 10_000 * garage                 # inside the price formula
```

```python
            "garage_spaces": garage,      # inside the table, next to distance_km
```

**3. `api.py`**: add it to the order form, inside `House`.

```python
    garage_spaces: int = limited("garage_spaces")
```

**4. `index.html`**: copy the block for *Bedrooms* and change every name. The script will find it.

```html
<div class="field"><div><label for="garage_spaces">Garage spaces</label>
  <output id="garage_spaces_out"></output></div>
  <input type="range" id="garage_spaces" min="0" max="3" value="1"></div>
```

**5. The tests and the smoke test** still order a house with only five answers. Add the sixth to both
houses in `tests/test_api.py`:

```python
"garage_spaces": 1
```

and to the request in `scripts/smoke_test.sh`:

```json
"garage_spaces":1
```

**6.** Delete the old prediction log, which lacks the new column, then rebuild everything:

```bash
rm -f logs/predictions.jsonl
make data
make pipeline
uv run ruff format .
make test
```

When we did this, three tests failed before step 5, two of them with `KeyError: 'price'`. That was the
safety net working: the API was correctly refusing orders with a missing answer.

Look at what you did **not** have to change: `train.py`, `gate.py` and `drift.py`. They read the list of
features from `config.py`, so they adapted by themselves.

## Recipe 6: allow bigger houses, and a trap

It is tempting to change the limit to `(400, 6000)`, move the slider's `max` to 6000, and stop there.
We tried it. Everything passed. But the new dataset contained **no houses above 4,000 sq ft**. The
largest was 3,707.

So the app would happily price a 6,000 sq ft mansion, having never seen anything like it. Guessing
beyond what you have studied is called **extrapolation**, and it is risky because nothing warns you.

The proper fix is to change the *data* too, for example by making sizes more varied in `generate`:

```python
area = rng.normal(2200, 1000, rows).clip(*LIMITS["area_sqft"]).round()
```

followed by `make data` and `make pipeline`. When we tried it, 62 of the 2,000 houses were above 4,000
sq ft, the largest was 5,379, and the gate still passed. Even so, the model has seen nothing near 6,000,
so a limit of about 5,000 would be more honest.

!!! careful "Careful"
    Passing tests don't prove that a change is sensible. Always ask: *has the model seen examples of
    this?*

## Recipe 7: use real sales data

1. Save your data as `data/houses.csv` with exactly the same six column names.
2. Have at least 500 rows, with no empty values and everything inside `LIMITS`. Adjust `LIMITS` and the
   sliders to suit your data.
3. Run `make pipeline`. **Don't run `make data`**: it would overwrite your file with invented houses.
4. If the gate fails, that is normal. Real prices are messier than our formula. Read the scores, decide
   what is honestly good enough, and set the bar in `config.py`.
5. Update the note on the page that says the data is invented.

Before committing, remember the repository is **public**. Never commit names, addresses or anything else
that could identify a person.

## Recipe 8: undo a bad release

The quickest way is in Render: open the service, find the earlier deploy that worked, and roll back to
it. The old box is still on the shelf, so nothing is rebuilt. Then fix the code calmly:

```bash
git switch main && git pull
git revert <commit-id>     # makes a new commit that cancels the bad one
git push
```

# 18. When something breaks

First, read the *last* few lines of the error. They usually name the real problem.

| What you see | Likely cause | What to do |
|---|---|---|
| `No such file ... models/model.joblib` | Nothing has been trained yet | `make pipeline` |
| `address already in use` | The app is already running in another terminal | Stop it there with Ctrl + C |
| `Data validation failed: ...` | The CSV broke a rule | The message names the column. Fix the data. |
| `Quality gate FAILED` | The model is too weak, or the bar is too high | Compare the scores with `config.py` |
| `ruff format --check` fails | Untidy formatting | `uv run ruff format .` |
| `422` from the API | An input is missing or out of range | Read `detail` in the reply |
| `No prediction log` or `Only N predictions logged` | Not enough visitors yet | `make serve`, then `make traffic` |
| `could not read Username for 'https://github.com'` | Git doesn't know your login | `gh auth setup-git` |
| Push refused, or the wrong name appears | The wrong GitHub account is active | `gh auth switch`, then `gh auth status` |
| `denied` while storing the image on GitHub | Happened on our first run and passed on a retry | **Re-run failed jobs** |
| The live site takes a minute to open | It was asleep (free plan) | Wait. This is normal. |
| The `deploy` job fails | Render didn't start the new version | Read the logs in the Render dashboard |

## Where to look

- **The pipeline:** <https://github.com/vamsikatar/mlops-house-price/actions>
- **The live app's logs:** the Render dashboard, under your service.
- **Which version is live:** <https://mlops-house-price-qlyp.onrender.com/health>

## What this project does not do yet

Knowing the limits of a system is part of understanding it.

- **No login and no usage limits.** Anyone with the link can call the API as often as they like.
- **No lasting record of live predictions**, so drift can't be checked on real visitors.
- **Nobody is alerted.** The numbers at `/metrics` are published, but nothing reads them yet.
- **The gate uses fixed limits.** It doesn't ask whether the new model beats the one already live.
- **Retraining by hand reuses a label.** Pressing **Run workflow** trains again and stores the new box
  under the same version name as the old one. A push always gets a fresh label.

Each of these is a good next project.

# 19. Check yourself

Try to answer before reading on. If one is difficult, go back to that chapter.

1. Why do we keep 400 houses away from the model during training?
2. The model's average error is $20,600. How do you know that is good?
3. Somebody asks for a house with 50 bedrooms. Which part of the app stops them?
4. Which single file would you open to make the quality gate stricter?
5. Why does the trained model travel inside the container?
6. The app has no errors and is fast, yet it might still be wrong. How?
7. You add a feature to `config.py` and `data.py` but forget `api.py`. What happens?

**Answers**

1. So the final score is honest. A model can memorise houses it has studied. *(Chapter 3)*
2. Because always guessing the average would be wrong by about $108,000. *(Chapters 3 and 9)*
3. Pydantic, using `LIMITS`. The reply is a 422 and the model is never asked. *(Chapter 10)*
4. `config.py`. *(Chapter 6)*
5. So that code and model are always a matching pair. *(Chapter 14)*
6. The world may have drifted away from the training data. *(Chapter 12)*
7. The model expects an input that the API never collects, so predictions fail. The tests catch it
   before your users do. *(Chapters 13 and 17)*

## A seven-day plan

| Day | Do this |
|---|---|
| 1 | Read Chapters 1 to 5. Run the app on your Mac. |
| 2 | Read Chapters 6 to 9 with the files open. Run `make experiments`. |
| 3 | Read Chapters 10 and 11. Send requests from `/docs`. |
| 4 | Read Chapter 12 and do the drift exercise. |
| 5 | Read Chapters 13 to 16 beside a real pipeline run on GitHub. |
| 6 | Do Recipe 1, and ship it to the live site. |
| 7 | Do Recipe 5 on a branch. If it works, you understand this application. |

## How the story ends

Asha's phone still rings, but less. At midnight, somebody on a train moves a slider and gets a fair
estimate. Ravi is on holiday. You know exactly what happens behind that slider, and if it ever needs to
change, you know which file to open.

# Command cheat sheet

| Command | What it does |
|---|---|
| `make setup` | Install everything |
| `make data` | Recreate the invented dataset (overwrites `houses.csv`) |
| `make train` | Train and save the best model |
| `make gate` | Check that it is good enough |
| `make pipeline` | Train, then gate |
| `make test` | Code style and tests |
| `make serve` | Run the app at <http://127.0.0.1:8000> |
| `make traffic` | Send 1,000 normal requests |
| `make traffic-shifted` | Send 1,000 unusual requests |
| `make drift` | Compare recent requests with the training data |
| `make experiments` | Browse past training runs at <http://127.0.0.1:5000> |

# Glossary

| Word | Meaning |
|---|---|
| **API** | A fixed way for one program to ask another for something |
| **Artifact** | A file produced by one pipeline job and passed to another |
| **Baseline** | A deliberately simple model used for comparison |
| **Branch** | A private copy of the code where you can make changes |
| **CI/CD** | Automatically checking, then releasing, each change |
| **Cold start** | The wait while a sleeping app wakes up |
| **Commit** | One saved version of the code, with a unique ID |
| **Container** | A running, sealed package of an app and everything it needs |
| **Cross-validation** | Several practice exams, used to compare models fairly |
| **Deploy** | Put a version where users can reach it |
| **Deploy hook** | A secret web address that tells Render to update the app |
| **Drift** | Live data moving away from the training data |
| **Endpoint** | One address of an API, such as `/predict` |
| **Environment variable** | A setting stored outside the code |
| **Exit code** | The number a program returns: 0 is success |
| **Extrapolation** | Guessing beyond anything the model has seen |
| **Feature** | One input to the model |
| **Image** | The stored package from which containers are started |
| **Inference** | Using a trained model to get an answer |
| **JSON** | A simple text format for exchanging data |
| **MAE** | Mean absolute error: the average size of the mistakes |
| **Metadata** | Information about the model, such as when it was trained |
| **Overfitting** | Memorising the examples instead of learning the pattern |
| **PSI** | Population Stability Index: one number that measures drift |
| **Pull request** | A proposal to merge a branch, checked before it is accepted |
| **R²** | How much of the variation the model explains: 1 is perfect |
| **Registry** | A storage shelf for container images |
| **Seed** | A starting number that makes randomness repeatable |
| **Smoke test** | A quick check that the app basically works |
| **Target** | What the model predicts |
| **Training/serving skew** | Preparing data differently in training and in live use |
