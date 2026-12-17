# How to use this book

This book explains one small application completely: the house price estimator that is live at
<https://mlops-house-price-qlyp.onrender.com>. By the end you should be able to say what every file
does, why it exists, and how to change it without breaking anything.

It assumes you have seen a little Python and have heard words like "model" and "API". Everything
else is explained when it first appears.

**First read.** Go from front to back and don't worry about remembering details. The story carries you.

**Second read.** Sit at your computer with the project open, and type the commands as you go.

**After that.** Use it as a reference. Chapter 17 has step-by-step recipes for changing the app,
Chapter 18 helps when something breaks, and the glossary at the end explains every term.

You will see three kinds of box:

!!! idea "Big idea"
    A concept worth remembering long after you forget the code.

!!! try "Try it"
    Something to run. Type the commands in a terminal, inside the project folder.

!!! careful "Careful"
    A mistake that is easy to make.

@@toc

# 1. The story begins

Imagine it is your first day at a small estate agency called **Maple & Stone**.

The owner, Asha, has a problem. All day long people phone and ask the same question: *"What would my
house sell for?"* One experienced agent, Ravi, can answer. He asks five things (how big, how many
bedrooms, how many bathrooms, how old, how far from the centre), thinks for a moment, and names a
price. He is usually close.

But Ravi can only take one call at a time, he goes on holiday, and one day he will retire. Asha turns
to you:

> "Can you put Ravi's judgement on a website, so anyone can use it at any hour?"

That is the whole project. Everything in this book exists to answer that one sentence.

## Why this is harder than it sounds

Your first thought might be: train a model, done. Training the model *is* quick. In this project it
takes one line of code. But think about what Asha actually asked for, and questions appear:

- What if the old sales records contain mistakes?
- How do you know the model is good enough to show to customers?
- How does somebody with a phone, and no Python, use it?
- It works on your laptop. Will it work on another computer?
- Next month you improve it. How do you replace the old one without an outage?
- What if the new one is *worse*?
- In a year the housing market changes. How will you notice?

The answers to those questions are called **MLOps**, short for Machine Learning Operations. It is the
work of getting a model to real users, and keeping it trustworthy after that.

!!! idea "Big idea"
    A model on your laptop helps nobody. MLOps is everything between "it works on my machine" and
    "people rely on it every day".

## One honest note

Maple & Stone is made up, and so is its data. The 2,000 houses in this project were invented by a
small program. That turns out to be useful for learning: because *we* wrote the secret pricing
formula, we can check whether the model discovers it. (It does. Wait for Chapter 8.)

# 2. The whole journey on one page

To keep the pieces straight, picture a **restaurant that sells one dish**. We will return to this
picture in every chapter.

| In the restaurant | In this project | File |
|---|---|---|
| Checking the ingredients are fresh | Validating the data | `data.py` |
| Cooking, and writing down the recipe | Training the model | `train.py` |
| The head chef tastes it before it leaves | The quality gate | `gate.py` |
| The waiter who takes orders | The API | `api.py` |
| The menu the customer sees | The web page | `index.html` |
| A sealed lunchbox that travels anywhere | The container | `Dockerfile` |
| The kitchen's conveyor belt | The CI/CD pipeline | `ci-cd.yml` |
| The shop on the high street | The hosting company | Render |
| Noticing that customers' tastes changed | Drift monitoring | `drift.py` |

There are really **two journeys** in this project. Keep them separate in your mind and the rest
becomes much easier.

## Journey one: how a new version reaches users

This happens whenever *you* change something and push it to GitHub.

<div class="flow">
<div>You push code</div><div>Test</div><div>Train</div><div class="key">Quality gate</div><div>Build container</div><div>Deploy</div><div>Live</div>
</div>

If any box fails, the belt stops. In our runs this takes a couple of minutes, and the old version
keeps serving customers in the meantime.

## Journey two: how a user gets a price

This happens every time somebody moves a slider on the page.

<div class="flow">
<div>User moves a slider</div><div>Page sends 5 numbers</div><div class="key">API checks them</div><div>Model calculates</div><div>Price goes back</div>
</div>

No training happens here. The model was finished long before the user arrived, just as a restaurant
does not invent the recipe while you wait.

!!! idea "Big idea"
    **Training** is slow and happens rarely, in the kitchen. **Serving** (also called *inference* or
    *prediction*) is fast and happens constantly, at the counter. Almost every ML system in the world
    is split this way.

# 3. Six ideas to learn first

These six ideas explain nearly every decision in the code.

## Idea 1: a model is a recipe made of numbers

Ravi's judgement could be written like this: start with a base price, add something for each square
foot, add a bit per bedroom, take some off for age and distance.

> price = base + (a × area) + (b × bedrooms) + (c × bathrooms) + (d × age) + (e × distance)

A **model** is that sentence with the letters filled in. **Training** is the process of finding the
best values for the letters by studying past sales. This particular type of model is called **linear
regression**: "regression" means it predicts a number, "linear" means each input simply pushes the
answer up or down in a straight line.

The inputs are called **features**. The thing we predict, the price, is called the **target**.

## Idea 2: never mark your own homework

Suppose a student sees the exam answers while revising, then scores 100%. You have learned nothing
about the student. Models are the same. If you test a model on houses it studied, it can look
brilliant just by memorising them. That failure is called **overfitting**.

So before training we lock away 20% of the houses. The model studies 1,600 and is examined on the
400 it has never seen. This is the **train/test split**.

## Idea 3: practice exams

We want to compare two models and choose the better one. If we used the final exam to choose, we would
be peeking again. So we use practice exams, called **cross-validation**:

1. Cut the 1,600 study houses into five equal piles of 320.
2. Train on four piles, test on the fifth.
3. Repeat five times, so every pile gets one turn as the test.
4. Average the five scores.

The model with the best average wins. Only then does it sit the real exam, once.

## Idea 4: two ways to score a guess

**Mean absolute error (MAE)** is the average size of the mistake. If three guesses are wrong by
$10,000, $20,000 and $30,000, the MAE is $20,000. Lower is better, and anyone can understand it.
Ours is about **$20,600**.

**R²** (say "R squared") asks how much of the difference between houses the model can explain. A score
of 1 is perfect, and 0 is no better than always guessing the average price. Ours is **0.96**: the
model accounts for about 96% of why some houses cost more than others.

## Idea 5: compare with something silly

Is a $20,600 error good? You can't tell without a comparison. So we also score a deliberately lazy
model that answers the average price for every house. That is the **baseline**, and its error is about
**$108,000**. Now we know our model is genuinely useful.

## Idea 6: the world moves

A model is frozen at the moment it was trained, but the world is not. If buyers suddenly want houses
far from the city, the model is being asked about something it rarely studied, and may be wrong
without giving any error message. This movement is called **drift**, and we watch for it.

!!! idea "Big idea"
    Normal software breaks when somebody changes the code. A model can go wrong when *nobody changed
    anything*, because the world outside moved. That is why ML needs extra care after launch.

# 4. The toolbox: every technology and why

You do not need to memorise this chapter. Skim it now, and come back when a name appears.

## Tools that make the model

| Tool | What it is | Why we use it | Instead of |
|---|---|---|---|
| **Python** | The programming language | Nearly every ML library is written for it | R, Julia |
| **NumPy** | Fast maths on lists of numbers | Invents our houses and does the drift maths | Plain Python loops, which are far slower |
| **pandas** | Tables in code, like a spreadsheet you can program | Reads the CSV, checks columns, feeds the model | Polars, or SQL |
| **scikit-learn** | A toolbox of ready-made ML models | Ideal for tables of numbers, and small | PyTorch or TensorFlow, which suit images and language and would be huge overkill here |
| **joblib** | Saves a Python object to a file | Turns the trained model into `model.joblib` | `pickle`, which is similar but less efficient for large arrays |
| **MLflow** | A lab notebook that fills itself in | Records every training run so you can compare them | Writing results in a spreadsheet by hand |

## Tools that serve the model

| Tool | What it is | Why we use it | Instead of |
|---|---|---|---|
| **FastAPI** | Turns Python functions into web addresses | Little code, checks inputs for us, writes its own documentation page | Flask (you would write the checks yourself) or Django (built for bigger sites) |
| **Pydantic** | Describes what valid data looks like | Rejects a house with -5 sq ft before it reaches the model | A pile of `if` statements |
| **Uvicorn** | The engine that listens for web requests and passes them to FastAPI | FastAPI can't listen on its own | Hypercorn, Gunicorn |
| **HTML, CSS, JavaScript** | The languages of web pages | One page with five sliders needs nothing more | React, which would add a lot for one page |
| **prometheus-client** | Counts things and publishes the counts | The standard format that monitoring tools read | Searching through log files |

## Tools that keep quality up

| Tool | What it is | Why we use it | Instead of |
|---|---|---|---|
| **pytest** | Runs tests | The most widely used Python test tool | `unittest`, which needs more typing |
| **Ruff** | Checks and tidies code style | One very fast tool for both jobs | Flake8, Black and isort together |
| **httpx** | Sends web requests from Python | Lets tests and our fake customers call the API | `requests` |

## Tools that ship it

| Tool | What it is | Why we use it | Instead of |
|---|---|---|---|
| **Git** | Remembers every version of every file | Undo, history, and a unique ID for each version | Folders named `final_v2_REAL` |
| **GitHub** | Stores the Git project online | Free, and has automation built in | GitLab, Bitbucket |
| **GitHub Actions** | Runs commands on GitHub's computers after each push | Already connected to the code | Jenkins, which you would have to host |
| **Docker** | Packs an app and everything it needs into one image | Ends "but it works on my machine" | Installing everything by hand on each server |
| **GHCR** | GitHub's storage shelf for container images | Same login as the code | Docker Hub |
| **Render** | Runs the container on the internet | Free plan, simple to learn | AWS, Google Cloud, Azure: more powerful, far more to learn |
| **uv** | Installs Python and the exact libraries needed | Very fast, and records exact versions | pip with virtualenv |
| **Make** | Gives long commands short names | `make train` is easy to remember | Copying commands from notes |

!!! idea "Big idea"
    Notice the pattern in the "why" column. We chose the **smallest tool that does the job**. Reaching
    for Kubernetes or deep learning here would make the project look impressive and be harder to run.

# 5. A map of the project

```text
MLOPS/
├── src/house_price/          the application itself
│   ├── config.py             settings everybody shares
│   ├── data.py               1. make and check the data
│   ├── train.py              2. train and choose a model
│   ├── gate.py               3. is it good enough?
│   ├── api.py                4. answer requests
│   ├── static/index.html        the web page
│   └── drift.py              7. has the world moved?
├── tests/                    checks that run before every release
├── scripts/
│   ├── smoke_test.sh         "is the live app really working?"
│   └── simulate_traffic.py   pretend customers
├── data/houses.csv           2,000 invented houses
├── Dockerfile                5. how to pack the container
├── .github/workflows/ci-cd.yml   6. the conveyor belt
├── Makefile                  short names for long commands
├── pyproject.toml            which libraries we need
├── uv.lock                   the exact version of each one
└── docs/                     guides, including this book
```

Two folders appear only after you run things: `models/` (the trained model) and `logs/` (the record
of predictions). They are listed in `.gitignore`, so Git leaves them out. They are *products* of the
code, like bread from a bakery. You keep the recipe, and bake again when you need to.

## Which file talks to which

`config.py` sits in the middle and everybody reads from it. The Python files borrow a few functions
from each other, but each stage hands its *result* to the next one as a **saved file**:

<div class="flow">
<div>data.py</div><div class="file">houses.csv</div><div>train.py</div><div class="file">model.joblib + metadata.json</div><div>gate.py and api.py</div><div class="file">predictions.jsonl</div><div>drift.py</div>
</div>

That is a deliberate choice. Because each step only needs the previous step's file, you can run,
test or replace any step on its own.

## The small files nobody mentions

| File | What it does |
|---|---|
| `Makefile` | A list of shortcuts. `make train` runs `uv run python -m house_price.train`. Open it to see what any `make` command really does. |
| `simulate_traffic.py` | Creates pretend houses and sends them to the running app one by one. With `--shifted`, every house is 12 km further out. |
| `__init__.py` | An empty file that tells Python "this folder is a package you can import from". |
| `.python-version` | Says which Python to use: 3.13. |
| `.gitignore` | Things Git must not store: trained models, logs, secrets. |
| `.claude/launch.json` | Lets the Claude app start the project for a preview. The app itself doesn't need it. |

!!! try "Try it"
    Open a terminal in the project folder and run these one at a time.

        make setup
        make pipeline
        make serve

    Then visit <http://127.0.0.1:8000>. Press **Ctrl + C** in the terminal to stop the app.
