"""SmartMandi AI - Flask backend. Run: python app.py"""
import json
import re
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

load_dotenv()  # reads GEMINI_API_KEY from .env

from services import gemini_service
from services.market_data import get_market_data
from services.profit_engine import best_option, evaluate_options

app = Flask(__name__)
SUBMISSIONS = Path(__file__).parent / "data" / "submissions.json"   # local JSON "database"


def validate(d: dict):
    """Validate every field; returns (clean_data, errors_by_field)."""
    errors, c = {}, {}

    def text(key, label, lo, hi, pattern=None):
        v = str(d.get(key, "")).strip()
        if not lo <= len(v) <= hi or (pattern and not re.fullmatch(pattern, v)):
            errors[key] = f"{label} must be {lo}-{hi} characters" + (" (letters only)" if pattern else "")
        c[key] = v

    def num(key, label, lo, hi, integer=False):
        try:
            v = float(d.get(key))
            if not lo <= v <= hi:
                raise ValueError
            c[key] = int(v) if integer else v
        except (TypeError, ValueError):
            errors[key] = f"{label} must be a number between {lo} and {hi}"

    text("farmer_name", "Farmer name", 2, 60)
    text("crop", "Crop name", 2, 40, r"[A-Za-z ]+")
    num("quantity", "Quantity (kg)", 1, 1_000_000)
    text("location", "Location", 2, 80)
    num("max_storage_days", "Maximum storage days", 0, 30, integer=True)
    num("transport_cost", "Transportation cost", 0, 10_000_000)
    num("storage_cost", "Storage cost", 0, 10_000_000)
    num("spoilage_pct", "Spoilage percentage", 0, 100)
    if d.get("quality") not in ("A", "B", "C"):
        errors["quality"] = "Choose quality A, B or C"
    c["quality"] = d.get("quality")
    try:
        hd = datetime.strptime(str(d.get("harvest_date")), "%Y-%m-%d").date()
        if abs((date.today() - hd).days) > 90:
            raise ValueError
        c["harvest_date"] = hd.isoformat()
    except ValueError:
        errors["harvest_date"] = "Enter a valid harvest date within 90 days of today"
    return c, errors


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/market")
def market():
    """Market preview for the home-page price board."""
    return jsonify(get_market_data(request.args.get("crop", "Tomato"), "A"))


@app.route("/api/analyze", methods=["POST"])
def analyze():
    farmer, errors = validate(request.get_json(force=True, silent=True) or {})
    if errors:
        return jsonify({"errors": errors}), 400
    language = request.get_json().get("language", "en")

    markets = get_market_data(farmer["crop"], farmer["quality"])       # 1. simulated data
    options = evaluate_options(farmer, markets)                       # 2. profit engine
    engine_best = best_option(options)
    ai, chosen, alt, source, err = gemini_service.analyze(farmer, options, engine_best, language)  # 3. Gemini decides

    result = {
        "farmer": farmer, "markets": markets, "options": options, "engine_best": engine_best,
        "chosen": chosen, "alternative": alt, "ai": ai, "ai_source": source, "ai_error": err,
        "summary": {"revenue": chosen["revenue"],
                    "expenses": round(chosen["transport"] + chosen["storage"] + chosen["spoilage_loss"], 2),
                    "net_profit": chosen["net_profit"]},
        # compact context reused by the chat assistant
        "chat_context": {"farmer": farmer, "recommended": chosen, "alternative": alt,
                         "top_options": sorted(options, key=lambda o: -o["net_profit"])[:8],
                         "ai_reasoning": ai.get("reasoning")},
    }
    _save(farmer, chosen)
    return jsonify(result)


@app.route("/api/chat", methods=["POST"])
def chat():
    b = request.get_json(force=True, silent=True) or {}
    q = str(b.get("question", "")).strip()[:500]
    if not q:
        return jsonify({"error": "Please type a question"}), 400
    return jsonify({"answer": gemini_service.chat(q, b.get("context", {}), b.get("language", "en"))})


def _save(farmer, chosen):
    """Append the submission to a local JSON file (demo database)."""
    try:
        rows = json.loads(SUBMISSIONS.read_text()) if SUBMISSIONS.exists() else []
        rows.append({"time": datetime.now().isoformat(), "farmer": farmer, "recommended": chosen})
        SUBMISSIONS.write_text(json.dumps(rows[-100:], indent=2))
    except Exception:
        pass


if __name__ == "__main__":
    app.run(debug=True, port=5000)
