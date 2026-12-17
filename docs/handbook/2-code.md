# 6. config.py: the house rules

Every kitchen has a sheet of rules on the wall. Ours is `config.py`. It does nothing by itself; other
files look things up in it.

@@code src/house_price/config.py

**`FEATURES` and `TARGET`.** The five questions Ravi asks, and the answer he gives. The order matters:
the model expects its inputs in exactly this order every time, so everybody uses this one list.

**`LIMITS`.** The smallest and largest value allowed for each feature. `(400, 4000)` is a *tuple*, a
small fixed pair. These limits are used twice: once to check the training data, and again to check
each visitor's request. One rule, written once, can't disagree with itself.

**The quality bar.** `MIN_R2`, `MAX_MAE` and `MIN_IMPROVEMENT_OVER_BASELINE` are the head chef's
standards. The underscore in `30_000` is only there for human eyes. Python reads it as 30000.

**`model_dir()` and `prediction_log()`.** These ask the computer, "has anybody set a special location?"
`os.getenv("MODEL_DIR", "models")` reads an **environment variable**, a setting that lives outside the
code, and uses `"models"` if there isn't one. That lets the tests use a temporary folder without
touching your real model.

!!! idea "Big idea"
    Put each rule in **one place**. If the maximum area were written separately in three files, one day
    somebody would change two of them.

# 7. data.py: checking the ingredients

Maple & Stone has no real sales records, so this file does two jobs: it **invents** houses, and it
**inspects** them.

@@code src/house_price/data.py

## Inventing believable houses: `generate`

`np.random.default_rng(seed)` creates a dice-roller. The **seed** is a starting number that makes the
dice repeatable: seed 42 always produces the same 2,000 houses. Without it, every run would give
slightly different results and you could never tell whether *your change* made the difference.

Then each feature is rolled in a realistic way:

| Line | In plain words |
|---|---|
| `rng.normal(1800, 600, rows)` | Most houses are near 1,800 sq ft, with fewer very small or very large ones |
| `.clip(*LIMITS["area_sqft"])` | Anything below 400 or above 4,000 is pulled back to the limit |
| `area / 600 + ...` | Bigger houses get more bedrooms, with some randomness |
| `rng.uniform(...)` | Every age from 0 to 80 is equally likely |
| `rng.gamma(2.5, 4, rows)` | Most houses are fairly near the centre, with a long tail of distant ones |

The `*` in `.clip(*LIMITS["area_sqft"])` unpacks the pair, so it means the same as `.clip(400, 4000)`.

Then comes the **secret formula**, the truth the model will have to discover:

> price = 80,000 + 180 × area + 12,000 × bedrooms + 15,000 × bathrooms − 900 × age − 3,500 × distance
> + a random nudge

The random nudge (`rng.normal(0, 25_000, rows)`) stands for everything we did not measure: a lovely
garden, a noisy road. It also means **no model can ever be perfect**. Some of the price is luck.

## Inspecting them: `validate`

This is the more important half, because you would keep it even with real data. It asks:

1. Are all the columns there?
2. Are there at least 500 houses?
3. Are any values empty?
4. Is everything within its limits?
5. Are all the prices above zero?

Notice that it collects every complaint in a list called `problems` and reports them together. Fixing
five problems in one go is much nicer than discovering them one run at a time. A missing column is the
exception: it stops at once, because the later checks would crash without it.

`raise ValueError(...)` stops the program with a message. That is the point. A model will happily train
on nonsense and *never complain*, so something else has to.

!!! idea "Big idea"
    In ordinary code, a bug usually crashes. In ML, bad data produces a confident wrong answer. Check
    data at the door.

## Two bits of Python you will see everywhere

**The list comprehension.** `[c for c in [*FEATURES, TARGET] if c not in df.columns]` reads almost like
English: "each column `c` that we need, if it isn't in the table".

**The main block.** `if __name__ == "__main__":` means "only do this when the file is run directly".
So `python -m house_price.data` creates the CSV, while `import`ing the file merely borrows its
functions.

# 8. train.py: the cooking

Now the part everybody thinks is the whole job. Look at how little of the file is actually
"machine learning".

@@code src/house_price/train.py

## The two contestants: `candidates`

**Linear regression** is the straight-line recipe from Chapter 3.

**Random forest** is a crowd of 100 decision trees. Each tree asks a chain of yes/no questions ("Is it
over 2,000 sq ft? Is it older than 30?") and reaches a price; the forest averages them. It can learn
complicated patterns that a straight line can't.

`make_pipeline(StandardScaler(), LinearRegression())` glues two steps together. The **scaler** puts
every feature on a similar scale, since area is in the thousands while bathrooms are 1 to 4.

To be honest, plain linear regression would give the same prices without the scaler. It is here as a
good habit, because many other models need it. What matters is *where* it lives: **inside** the saved
model. If preparation were done separately, the API could forget it or do it differently, and every
price would be quietly wrong. That bug is so common it has a name, **training/serving skew**.

## The contest: `train`

Follow it step by step:

1. `validate(df)`: inspect the ingredients again. The file might have been edited since.
2. `train_test_split(...)`: lock 20% of the houses away for the final exam.
3. `cross_val_score(..., cv=5)`: five practice exams for each contestant.
4. `winner = min(cv_mae, key=cv_mae.get)`: the name with the smallest error.
5. `.fit(x_train, y_train)`: **this is the training.** One line. The winner studies all 1,600 houses.
6. `predict` on the locked-away houses, and score the result.
7. Score the lazy `DummyRegressor` too, for comparison.
8. Pack everything we know into `metadata`.

One oddity: scikit-learn always treats *higher* scores as better, so it reports errors as negative
numbers. That is why the code says `neg_mean_absolute_error` and then flips the sign with
`-scores.mean()`.

## What happened when we ran it

| Contestant | Average error in practice exams |
|---|---|
| **Linear regression** | **$19,650** |
| Random forest | $22,956 |

The simple model won, because the prices really do follow a straight-line formula.

Here is the best moment in the project. We can open up the trained model and compare what it learned
with the secret formula it was never shown:

| | Secret formula | What the model learned |
|---|---|---|
| Base price | 80,000 | 80,119 |
| Per square foot | +180 | +180 |
| Per bedroom | +12,000 | +12,687 |
| Per bathroom | +15,000 | +13,653 |
| Per year of age | −900 | −906 |
| Per km from the centre | −3,500 | −3,436 |

It rebuilt Ravi's judgement from examples alone. You can now price a house by hand. For 1,800 sq ft,
3 bedrooms, 2 bathrooms, 20 years old and 8 km out:

> 80,119 + (180 × 1,800) + (12,687 × 3) + (13,653 × 2) − (906 × 20) − (3,436 × 8) ≈ $423,900

The live app answers **$423,651**. The small gap is only because the numbers in the table are rounded.
There is no magic inside.

## What gets saved: `main`

- **`model.joblib`** is the trained model itself, a file of about 1.5 KB.
- **`metadata.json`** is its birth certificate: when it was trained, from which version of the code, how
  well it scored, and a summary of the houses it studied (used in Chapter 12).
- **MLflow** gets a copy of everything, so you can compare this run with older ones.

!!! try "Try it"
    Run `make train` twice, then `make experiments`, and open <http://127.0.0.1:5000>. Every run is
    listed with its scores.

# 9. gate.py: the head chef's taste test

Before the dish leaves the kitchen, somebody has to taste it.

@@code src/house_price/gate.py

`failures` takes the scores and returns a list of complaints. An empty list means the model passes. The
line worth understanding is this one:

> improvement = 1 − (our error ÷ the lazy model's error)

With our numbers that is 1 − (20,618 ÷ 108,104) = 0.81, so the model is **81% better** than guessing
the average. We demand at least 50%.

## How a small script can stop a whole release

Every program hands back a number when it finishes, called its **exit code**. Zero means "all fine".
Anything else means "something went wrong". `sys.exit("some message")` prints the message and returns 1.
GitHub Actions checks that number after each step. If it isn't zero, the belt stops.

!!! idea "Big idea"
    Replace "it looks fine to me" with a rule that a machine enforces, every single time, even late on
    a Friday.

# 10. api.py: the waiter

A customer doesn't walk into the kitchen. They tell a waiter what they want, the waiter checks the
order makes sense, and the dish comes back. An **API** (Application Programming Interface) is that
waiter: a fixed, polite way for one program to ask another for something.

@@code src/house_price/api.py

This is the longest file, so take it in pieces.

## The order form: `House`

`class House(BaseModel)` describes a valid order. `area_sqft: float = limited("area_sqft")` says: this
must be a number, and within the limits from `config.py`. Inside `limited`, `ge` means "greater than or
equal" and `le` means "less than or equal".

You never have to call this check. FastAPI sees that `predict` expects a `House`, so it checks each
request first. If somebody sends -5 square feet, `predict` is never called, and they get a **422**
reply explaining what was wrong.

| Code | Meaning |
|---|---|
| 200 | Fine, here is your answer |
| 404 | That address doesn't exist |
| 422 | I understood you, but those values aren't allowed |
| 500 | Something broke on our side |

`Prediction` does the same for the reply: it promises that every answer has these three parts.

## Opening time: `lifespan`

Everything before `yield` happens once, when the app starts. Loading the model here, and not inside
`predict`, means we read the file once, not for every visitor.

It also gives us a free safety check. If the model file is missing, the app **refuses to start**, so a
broken release can't begin serving people.

## The doors: `@app.get` and `@app.post`

The line starting with `@` above a function is a **decorator**. It attaches the function to a web
address. `@app.get("/health")` means "when someone visits /health, run this".

| Address | Who uses it | What it returns |
|---|---|---|
| `GET /` | People | The web page |
| `GET /health` | Render, and our smoke test | "ok" and the running version |
| `GET /model-info` | You | Which model is live, and its scores |
| `POST /predict` | The page, or any other program | A price |
| `GET /metrics` | Monitoring tools | Counts and timings |

**GET** means "give me something". **POST** means "here is some information, do something with it".

## The main event: `predict`

1. `house.model_dump()` turns the checked order into a plain dictionary.
2. `pd.DataFrame([row])[FEATURES]` makes a table with one row, with columns in the agreed order.
3. `.predict(...)[0]` asks the model. It returns a list, so we take the first answer.
4. `max(price, 0)` makes sure we never show a negative price. A straight line doesn't know that a tiny,
   old, distant house can't cost less than nothing.
5. The inputs and price are added to a log file, one line per prediction, for the drift check.
6. The price goes back, along with the typical error and the version that calculated it.

## The doorman: `record_metrics`

**Middleware** wraps around every request, like a doorman who clicks a counter as each person enters and
leaves. This one notes how long the request took and how it ended.

`status = 500` looks strange at first. It is a pessimistic starting guess: if the code crashes before
producing a reply, the guess is already correct. `finally` means "do this whatever happens".

The comment about "random URLs" is a lesson from real life. If we counted every address exactly as
typed, a robot trying thousands of made-up addresses would create thousands of separate counters and
fill the memory. Unknown addresses are all counted together as `unknown`.

!!! try "Try it"
    With `make serve` running, open <http://127.0.0.1:8000/docs>. FastAPI built that page from your
    code. Click **POST /predict**, then **Try it out**, and send an area of -5 to see a 422.

# 11. index.html: the menu

This is the only part Asha's customers ever see. It is one file with three languages: **HTML** for the
content, **CSS** (inside `<style>`) for the looks, and **JavaScript** (inside `<script>`) for the
behaviour.

Here is one slider:

```html
<input type="range" id="bedrooms" min="1" max="6" value="3">
```

The `id` is the important part. It is **exactly the same word** as the feature in `config.py`. The
script collects every slider by its `id`, so a correctly named slider is sent to the API automatically.

And here is the script that does all the work:

@@code src/house_price/static/index.html 57-92

**`showValues`** updates the numbers next to the sliders.

**`estimate`** is Journey Two in code:

1. `fetch('/predict', ...)` sends the five numbers to the API as **JSON**, a simple text format such as
   `{"bedrooms": 3}`.
2. `await` means "wait for the reply without freezing the page".
3. The price is written into the page.
4. If anything fails, `catch` shows a friendly message.

Two small tricks make it feel smooth:

**Waiting for you to finish.** Dragging a slider fires dozens of events. `setTimeout(estimate, 200)`
waits until you pause for a fifth of a second, and only then asks for a price. This is called
**debouncing**.

**Ignoring late replies.** If you move a slider twice, the first answer might arrive *after* the second.
Each request takes a number (`++latest`), and a reply is ignored if a newer request has been sent since.

# 12. drift.py: noticing the world has moved

Six months pass. The website is popular. Nothing has crashed. But a new train line has opened, and
suddenly everybody is asking about houses 25 km away. The model saw very few of those.

How would you know? There is no error. Real sale prices take months to arrive, so you can't check the
answers yet. But you *can* check whether the **questions** have changed.

@@code src/house_price/drift.py

## The idea: sort into buckets and compare

**At training time**, `build_reference` takes each feature and cuts it into about ten buckets holding
roughly equal numbers of houses. It saves the bucket edges and how full each one was.

**Later**, `check` drops the visitors' houses into the *same* buckets. If they fill up in the same
proportions, nothing has changed. If one bucket overflows while another empties, something has.

The **Population Stability Index (PSI)** squeezes that comparison into one number. Here it is with only
three buckets of distance:

| Bucket | Training share | Live share | (live − training) × ln(live ÷ training) |
|---|---|---|---|
| Near | 50% | 20% | −0.30 × −0.916 = 0.275 |
| Middle | 30% | 30% | 0 |
| Far | 20% | 50% | +0.30 × +0.916 = 0.275 |
| | | **PSI** | **0.55** |

| PSI | Meaning |
|---|---|
| Below 0.1 | Stable |
| 0.1 to 0.2 | Keep an eye on it |
| Above 0.2 | Drift: investigate |

So 0.55 is clear drift. These cut-offs are a widely used rule of thumb, not a law of nature.

Three details in the code:

- `np.clip(expected, 1e-4, None)` replaces an empty bucket with a tiny number, because you can't divide
  by zero.
- `np.unique` removes repeated edges. Bedrooms only has six possible values, so ten different buckets
  are impossible.
- `MIN_ROWS = 200` refuses to judge on too few visitors. Three odd customers are not a trend.

## What to do when it goes off

Drift is a smoke alarm, not a fire. Ask *why* first. Is it a real change in buyers? A broken slider?
One person playing with the site? If it is real, collect newer sales, retrain, and let the pipeline
ship it.

!!! try "Try it"
    Leave `make serve` running, and use a second terminal:

        make traffic
        make drift
        make traffic-shifted
        make drift

    The first check says "No drift". The second reports DRIFT on `distance_km`. It ends with an error
    on purpose, so that an automatic job could turn it into an alert.

!!! careful "Careful"
    This works on your Mac, not on the live site. Render's free plan wipes the disk on every restart,
    so the live prediction log does not last. A real system would save predictions in a database.
