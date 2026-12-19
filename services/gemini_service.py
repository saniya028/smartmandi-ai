"""Gemini integration (official Google Gen AI SDK: google-genai).

Gemini is the DECISION ENGINE, not just a chatbot. The profit engine computes exact
numbers for every option; Gemini then reads the farmer's inputs + all options, chooses
the best market/day (weighing risk, not only raw profit), explains why, compares options,
estimates confidence, and gives negotiation advice. If no working key is configured, a
rule-based fallback keeps the app running (clearly flagged in the UI).

Set your key in the .env file:  GEMINI_API_KEY=your_key_here
"""
from google import genai
from google.genai import types
import json
import os
from dotenv import load_dotenv

load_dotenv()

LANGUAGES = {"en": "English", "te": "Telugu (తెలుగు)", "hi": "Hindi (हिन्दी)"}
MODEL = os.getenv("GEMINI_MODEL", "gemini-3pytho.5-flash")

# Official client setup, exactly as documented by Google.
# (Skipped only when no real key is present, so the app can still start and use the fallback.)
_key = (os.getenv("GEMINI_API_KEY") or "").strip()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY")) if _key and not _key.startswith("your_") else None


def _explain(e: Exception) -> str:
    """Turn common Gemini errors into a hint the user can act on."""
    msg = str(e)
    if "403" in msg or "PERMISSION_DENIED" in msg:
        return ("403 Forbidden - Google rejected the API key (invalid, revoked/leaked, restricted, or the "
                "Generative Language API is not enabled for its project). Create a new key at "
                "https://aistudio.google.com/apikey and put it in .env. Details: " + msg)
    if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
        return "Quota/rate limit reached for this key. Wait a minute or check your AI Studio quota. Details: " + msg
    return msg


def _call_gemini(prompt: str, as_json: bool, system: str = "") -> str:
    """Single place where the app talks to Gemini."""
    if client is None:
        raise RuntimeError("GEMINI_API_KEY is not set in .env")
    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.3,
            system_instruction=system or None,
            response_mime_type="application/json" if as_json else None,
        ),
    )
    return response.text


def _compact(o):
    """Short option record to keep the prompt small."""
    return {k: o[k] for k in ("market", "day", "day_label", "price", "distance_km", "weather_risk",
                              "transport", "storage", "spoilage_pct", "spoilage_loss", "net_profit")}


def analyze(farmer: dict, options: list, engine_best: dict, language: str):
    """Ask Gemini to pick the best option. Returns (ai_dict, chosen, alt, source, error)."""
    lang = LANGUAGES.get(language, "English")
    prompt = f"""You are the decision engine of SmartMandi AI, advising an Indian farmer where and when to sell.
Farmer inputs: {json.dumps(farmer)}
All options (each already includes exact transport, storage, spoilage and net profit in Rs):
{json.dumps([_compact(o) for o in options])}
The pure highest-profit option is: {engine_best['market']} on day {engine_best['day']}.

Pick the best option. Normally choose the highest net profit, but choose a slightly lower one only if
risk (weather, long distance, spoilage, price volatility) clearly justifies it, and say so.
Return ONLY JSON with this shape:
{{"best_market": "<exact market name>", "best_day": <0|1|2>,
 "summary": "<2 sentence plain-language recommendation>",
 "reasoning": "<short paragraph explaining why>",
 "comparison": [{{"option": "<market - day label>", "net_profit": <number>, "verdict": "<one short line>"}}],
 "risks": ["<risk>", ...], "confidence": <0-100 integer>,
 "negotiation_tips": ["<tip>", ...],
 "alternative": {{"market": "<exact market name>", "day": <0|1|2>, "why": "<one line>"}}}}
"comparison" must cover the 5 most relevant options. Write ALL text values in {lang}; keep market names as given.
Use simple words a farmer understands."""
    try:
        ai = json.loads(_call_gemini(prompt, as_json=True))
        chosen = _find(options, ai.get("best_market"), ai.get("best_day")) or engine_best
        alt = _find(options, ai.get("alternative", {}).get("market"), ai.get("alternative", {}).get("day"))
        if not alt or alt is chosen:
            alt = _runner_up(options, chosen)
        ai["confidence"] = max(0, min(100, int(ai.get("confidence", 70))))
        return ai, chosen, alt, "gemini", None
    except Exception as e:  # missing key, network, quota, bad JSON...
        return _fallback(options, engine_best), engine_best, _runner_up(options, engine_best), "fallback", _explain(e)


def _find(options, market, day):
    try:
        return next(o for o in options if o["market"] == market and o["day"] == int(day))
    except Exception:
        return None


def _runner_up(options, chosen):
    rest = [o for o in options if o is not chosen and o["market"] != chosen["market"]] or options
    return max(rest, key=lambda o: o["net_profit"])


def _fallback(options, best):
    """Rule-based answer used only when Gemini is unreachable."""
    top = sorted(options, key=lambda o: -o["net_profit"])[:5]
    return {
        "summary": f"Sell at {best['market']} {best['day_label'].lower()} for the highest net profit "
                   f"(Rs {best['net_profit']:,.0f}). (Offline estimate - add a Gemini key for AI analysis.)",
        "reasoning": "This option has the highest net profit after transport, storage and spoilage.",
        "comparison": [{"option": f"{o['market']} - {o['day_label']}", "net_profit": o["net_profit"],
                        "verdict": f"Spoilage {o['spoilage_pct']}%, weather risk {o['weather_risk']}"} for o in top],
        "risks": ["Prices can change before you arrive.", f"Weather risk at {best['market']}: {best['weather_risk']}."],
        "confidence": 60,
        "negotiation_tips": ["Ask two or three traders for rates before selling.", "Show your grade-A produce first."],
    }


def chat(question: str, context: dict, language: str) -> str:
    """Answer a farmer's question using the analysis as context."""
    lang = LANGUAGES.get(language, "English")
    system = ("You are SmartMandi AI, a friendly advisor for Indian farmers. Answer ONLY using the analysis data "
              f"given. Be brief (max 5 sentences), practical, and reply in {lang}. Quote rupee figures from the data.")
    prompt = f"Analysis data:\n{json.dumps(context)}\n\nFarmer's question: {question}"
    try:
        return _call_gemini(prompt, as_json=False, system=system)
    except Exception as e:
        return f"AI assistant unavailable ({_explain(e)}). Check GEMINI_API_KEY in .env and restart."
