# AI Resume Analyzer

Upload a resume PDF, get an instant score, detected skills, a job-description match
score, and AI-written feedback — powered by the free Gemini API.

**Stack:** FastAPI backend · vanilla HTML/CSS/JS frontend · Vanta.js animated background · Gemini AI

---

## 1. Get a free Gemini API key

1. Go to https://aistudio.google.com/apikey
2. Sign in with a Google account and click **Create API key** — no credit card required.
3. Copy the key.

## 2. Backend setup

```bash
cd backend
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env          # Windows: copy .env.example .env
# then open .env and paste your key into GEMINI_API_KEY=

uvicorn main:app --reload
```

The API runs at `http://localhost:8000`. Visit `http://localhost:8000/` — you should
see `{"status": "ok", ...}`.

## 3. Frontend setup

No build step needed. Just open `frontend/index.html` in your browser
(or serve it, e.g. `python -m http.server 5500` from the `frontend/` folder and
visit `http://localhost:5500`).

Make sure the backend is running first — the frontend calls
`http://localhost:8000/analyze`.

## 4. Use it

1. Drag a resume PDF into the upload box (or click to browse).
2. Optionally paste a job description for a match score.
3. Click **Analyze Resume**.

## Project structure

```
resume-analyzer/
├── backend/
│   ├── main.py            # FastAPI app: PDF parsing, scoring, Gemini feedback
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
└── README.md
```

## Notes

- Everything here runs on free tiers: the Gemini API free tier and running the
  app locally cost nothing.
- If `GEMINI_API_KEY` isn't set, the app still works — scoring and skill detection
  run locally, and the AI Feedback panel just explains that AI is disabled.
- CORS is wide open (`allow_origins=["*"]`) for local development. Tighten this
  before deploying publicly.
