"""Profit engine: net profit for every (mandi, selling day) combination.

Net Profit = (Selling Price x Quantity) - Transport - Storage - Spoilage Loss
"""

REFERENCE_KM = 100          # farmer's transport estimate is assumed to be for 100 km
DAY_LABELS = ["Today", "Tomorrow", "In 2 days"]
PRICE_KEYS = ["current_price", "tomorrow_price", "day2_price"]
WEATHER_FACTOR = {"Low": 1.0, "Medium": 1.25, "High": 1.6}   # multiplies spoilage


def evaluate_options(farmer: dict, markets: list) -> list:
    qty = farmer["quantity"]
    max_days = farmer["max_storage_days"]
    transport_per_km = farmer["transport_cost"] / REFERENCE_KM
    storage_per_day = farmer["storage_cost"] / max(max_days, 1)
    daily_spoilage = farmer["spoilage_pct"] / max(max_days, 1)

    options = []
    for m in markets:
        transport = transport_per_km * m["distance_km"]
        # Part of the spoilage happens in transit (longer trip = more loss).
        transit_spoilage = farmer["spoilage_pct"] * 0.1 * m["distance_km"] / REFERENCE_KM
        for day, key in enumerate(PRICE_KEYS):
            if day > max_days:      # cannot store longer than the farmer allows
                continue
            price = m[key]
            spoil_pct = min((transit_spoilage + daily_spoilage * day) * WEATHER_FACTOR[m["weather_risk"]], 60)
            gross = price * qty
            storage = storage_per_day * day
            spoilage_loss = gross * spoil_pct / 100
            net = gross - transport - storage - spoilage_loss
            options.append({
                "market": m["name"], "district": m["district"], "day": day,
                "day_label": DAY_LABELS[day], "price": round(price, 2),
                "distance_km": m["distance_km"], "weather_risk": m["weather_risk"],
                "revenue": round(gross, 2), "transport": round(transport, 2),
                "storage": round(storage, 2), "spoilage_pct": round(spoil_pct, 2),
                "spoilage_loss": round(spoilage_loss, 2), "net_profit": round(net, 2),
            })
    return options


def best_option(options: list) -> dict:
    return max(options, key=lambda o: o["net_profit"])
