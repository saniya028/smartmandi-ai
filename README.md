# SmartMandi AI - Sell Smart, Not Fast

Farmers enter their harvest details; the app compares 6 mandis x 3 selling days (today, tomorrow, in 2 days),
calculates net profit after transport, storage and spoilage, and **Gemini picks the best option**, explains why,
compares alternatives, estimates confidence, lists risks and gives negotiation tips in English, Telugu or Hindi.

## How Gemini is used (decision engine)
1. `services/profit_engine.py` computes exact numbers for every option.
2. `services/gemini_service.py` sends the farmer inputs + all options to Gemini, which returns a structured JSON
   decision (best market/day, reasoning, comparison, risks, confidence, negotiation tips, alternative).
3. The chat assistant answers follow-up questions using that analysis as context.
If no key is set, a rule-based fallback runs and the UI shows a notice.

## Folder structure
```
smartmandi-ai/
  app.py                  Flask routes + validation
  services/               market_data.py, profit_engine.py, gemini_service.py
  data/mandis.json        demo mandis (submissions.json is the local DB)
  templates/index.html    single-page UI
  static/css, static/js   styles and logic (Chart.js via CDN)
  requirements.txt  .env.example
```

## Setup
```bash
cd smartmandi-ai
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
```
**Paste your Gemini API key** in `.env` (get one free at https://aistudio.google.com/apikey):
```
GEMINI_API_KEY=AIza...your key...
GEMINI_MODEL=gemini-2.5-flash
```
Run:
```bash
python app.py
```
Open http://127.0.0.1:5000 and click **Start analysis** then **Fill demo data**.

## Assumptions (demo)
- Prices are simulated per crop and day (see `market_data.py`); replace with Agmarknet/eNAM for production.
- Your transport estimate is treated as the cost for 100 km and scaled by each mandi's distance.
- Your storage estimate covers the full storage period; spoilage % is spread over those days, plus a transit loss.
- Weather risk (Low/Medium/High) is simulated and increases spoilage.
- "Download as PDF" opens the print dialog; choose Save as PDF (works for Telugu/Hindi text).

## Demo script (2 minutes)
Fill demo data > show the board prices > show Gemini's pick and confidence meter > switch language to Telugu and rerun >
ask "Can I wait two days?" in the chat > download the PDF.
