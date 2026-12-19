"""Simulated mandi (market) data.

Prices are generated from a seed made of (crop + today's date), so the demo is
stable during a session but changes daily. Swap `get_market_data` for a real
Agmarknet / eNAM API call to go live.
"""
import hashlib
import json
import random
from datetime import date
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Typical base wholesale price in Rs/kg for common crops (demo values).
CROP_BASE_PRICE = {
    "tomato": 22, "onion": 18, "potato": 20, "chilli": 120, "rice": 24,
    "maize": 21, "cotton": 68, "turmeric": 135, "groundnut": 62, "wheat": 26,
}
DEFAULT_BASE_PRICE = 30
# Quality grade multiplies the price a buyer will pay.
QUALITY_FACTOR = {"A": 1.0, "B": 0.9, "C": 0.78}


def load_mandis():
    with open(DATA_DIR / "mandis.json", encoding="utf-8") as f:
        return json.load(f)


def get_market_data(crop: str, quality: str):
    """Return one record per mandi with today / tomorrow / day-after prices."""
    seed = int(hashlib.md5(f"{crop.lower()}{date.today()}".encode()).hexdigest(), 16)
    rng = random.Random(seed)
    base = CROP_BASE_PRICE.get(crop.strip().lower(), DEFAULT_BASE_PRICE) * QUALITY_FACTOR[quality]

    markets = []
    for m in load_mandis():
        today = base * m["demand_factor"] * rng.uniform(0.95, 1.05)
        tomorrow = today * (1 + rng.uniform(-0.06, 0.08))      # short-term fluctuation
        day2 = tomorrow * (1 + rng.uniform(-0.07, 0.09))
        markets.append({
            **m,
            "current_price": round(today, 2),
            "tomorrow_price": round(tomorrow, 2),
            "day2_price": round(day2, 2),
            # Weather risk simulation: affects spoilage in the profit engine.
            "weather_risk": rng.choice(["Low", "Low", "Medium", "High"]),
        })
    return markets
