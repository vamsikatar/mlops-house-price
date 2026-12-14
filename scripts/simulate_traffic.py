"""Pretend to be users, so there is traffic to monitor.

uv run python scripts/simulate_traffic.py            normal buyers
uv run python scripts/simulate_traffic.py --shifted  everyone suddenly wants far-out houses
"""

import argparse

import httpx

from house_price.config import FEATURES
from house_price.data import generate

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8000")
parser.add_argument("--rows", type=int, default=1000)
parser.add_argument("--shifted", action="store_true")
args = parser.parse_args()

houses = generate(rows=args.rows, seed=123)[FEATURES]
if args.shifted:
    houses["distance_km"] = (houses["distance_km"] + 12).clip(upper=40)

with httpx.Client(base_url=args.url) as client:
    for house in houses.to_dict(orient="records"):
        client.post("/predict", json=house).raise_for_status()
print(f"Sent {len(houses)} {'shifted' if args.shifted else 'normal'} requests to {args.url}")
