# CareerAI

A student-friendly career guidance web application built with **Flask**, **HTML/CSS/JavaScript**, **ReportLab**, and **Google Gemini** (`google-genai`).

## Features

1. **Home** — Hero section, how it works, overview of 4 career fields, and a clear "Find my career" call to action.
2. **Assessment** — Education level, favourite subjects, and 1–5 ratings for all 10 strengths: technology, creativity, communication, analysis, helping, business, science, leadership, writing, and practical work.
3. **Results** — Top 3 careers calculated **deterministically in Python** with match percentages, reasons, skills, and step-by-step roadmaps. Google Gemini is used **only** for natural-language explanations, and results still work seamlessly when Gemini is unavailable.
4. **Explore** — 24 careers across **Science**, **Commerce**, **Arts**, and **Vocational** fields (6 each), with search, field filtering, full detail roadmaps, and side-by-side comparison of 2–3 careers.
5. **AI Chat** — Friendly career counsellor that remembers conversation history, with suggested questions, typing indicator, Clear chat button, and clear error states.
6. **PDF Report** — Clean preview page (`/report`) and server-side downloadable PDF report (`/api/report/pdf`).

## Setup

```bash
cd careerai
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and add your server-side API key:

```env
GEMINI_API_KEY=your_actual_gemini_api_key
```

The Gemini model name is kept in **one config variable** in `config.py`, defaulting to `gemini-3.5-flash-lite`:

```python
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
```

## Run Locally

```bash
python app.py
```

Then visit `http://127.0.0.1:5000`.

## Testing

```bash
pytest -v
```

## Guidance Note

- `GEMINI_API_KEY` is read strictly on the server from `.env` (never sent to the browser). `.env` is listed in `.gitignore`.
- Results are presented as exploratory career guidance, **not** a validated aptitude or psychometric test.
- Career data, AI prompts, and reports intentionally exclude invented salaries, pay ranges, or unverified statistics.
