"""Stage 1: create the dataset and check that it is fit to train on.

The data is synthetic: we invent houses and price them with a formula plus random
noise. In a real project `generate` would be a query against a database.
"""

import numpy as np
import pandas as pd

from house_price.config import DATA_PATH, FEATURES, LIMITS, TARGET


def generate(rows: int = 2000, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    area = rng.normal(1800, 600, rows).clip(*LIMITS["area_sqft"]).round()
    bedrooms = (area / 600 + rng.normal(0, 0.7, rows)).round().clip(*LIMITS["bedrooms"])
    bathrooms = (bedrooms / 1.6 + rng.normal(0, 0.5, rows)).round().clip(*LIMITS["bathrooms"])
    age = rng.uniform(*LIMITS["age_years"], rows).round()
    distance = rng.gamma(2.5, 4, rows).clip(*LIMITS["distance_km"]).round(1)
    price = (
        80_000
        + 180 * area
        + 12_000 * bedrooms
        + 15_000 * bathrooms
        - 900 * age
        - 3_500 * distance
        + rng.normal(0, 25_000, rows)
    )
    return pd.DataFrame(
        {
            "area_sqft": area,
            "bedrooms": bedrooms.astype(int),
            "bathrooms": bathrooms.astype(int),
            "age_years": age.astype(int),
            "distance_km": distance,
            "price": price.clip(20_000).round(),
        }
    )


def validate(df: pd.DataFrame) -> None:
    """Stop the pipeline early if the data is broken. Bad data makes a bad model silently."""
    problems = []
    missing = [c for c in [*FEATURES, TARGET] if c not in df.columns]
    if missing:
        raise ValueError(f"Data validation failed: missing columns {missing}")
    if len(df) < 500:
        problems.append(f"only {len(df)} rows, need at least 500")
    if df[[*FEATURES, TARGET]].isna().any().any():
        problems.append("there are empty values")
    for column, (low, high) in LIMITS.items():
        outside = int((~df[column].dropna().between(low, high)).sum())
        if outside:
            problems.append(f"{outside} rows have {column} outside {low} to {high}")
    if (df[TARGET] <= 0).any():
        problems.append("some prices are zero or negative")
    if problems:
        raise ValueError("Data validation failed: " + "; ".join(problems))


def main() -> None:
    df = generate()
    validate(df)
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(DATA_PATH, index=False)
    print(f"Wrote {len(df)} valid rows to {DATA_PATH}")


if __name__ == "__main__":
    main()
