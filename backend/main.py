"""
AI Resume Analyzer — FastAPI backend
Uses the Gemini API (free tier) for AI-generated resume feedback.
Get a free key at: https://aistudio.google.com/apikey
"""

import os
import re
import json
from io import BytesIO
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from PyPDF2 import PdfReader
from dotenv import load_dotenv

# Load .env from this file's own folder, regardless of what directory
# the app was launched from (fixes silent failures with Code Runner / IDEs).
ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

genai_available = False
genai = None

if not GEMINI_API_KEY or GEMINI_API_KEY == "your_key_here":
    print(f"[AI] No GEMINI_API_KEY found. Looked for .env at: {ENV_PATH}")
else:
    try:
        import google.generativeai as genai
        genai.configure(api_key=GEMINI_API_KEY)
        genai_available = True
        print("[AI] Gemini configured successfully. AI feedback is ENABLED.")
    except ModuleNotFoundError as e:
        print(f"[AI] google-generativeai is not installed in this Python environment: {e}")
        print("[AI] Fix: pip install google-generativeai")
    except Exception as e:
        print(f"[AI] Gemini setup failed: {e}")

app = FastAPI(
    title="AI Resume Analyzer API",
    version="2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------
# Skills database
# ---------------------------------------------------------------------

SKILLS_DB = [
    "python", "java", "c++", "c", "sql", "html", "css", "javascript", "typescript",
    "react", "node.js", "fastapi", "django", "flask", "machine learning", "deep learning",
    "nlp", "computer vision", "tensorflow", "pytorch", "scikit-learn", "power bi", "tableau",
    "data analysis", "data visualization", "git", "github", "docker", "kubernetes", "aws",
    "azure", "gcp", "numpy", "pandas", "streamlit", "excel", "rest api", "agile", "linux",
    "plc", "scada", "cloud computing", "generative ai", "prompt engineering", "transformers",
]


def extract_text_from_pdf(file_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(file_bytes))
    text = ""
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text += page_text + "\n"
    return text.strip()


def detect_skills(text: str) -> List[str]:
    text_lower = text.lower()
    found = []
    for skill in SKILLS_DB:
        pattern = r"\b" + re.escape(skill) + r"\b"
        if re.search(pattern, text_lower):
            found.append(skill)
    return found


def compute_resume_score(skills_found: List[str], resume_text: str) -> int:
    base = min(len(skills_found) * 6, 70)
    length_bonus = min(len(resume_text) // 500, 15)
    has_email = 1 if re.search(r"[\w.\-]+@[\w.\-]+", resume_text) else 0
    has_phone = 1 if re.search(r"\d{10}", re.sub(r"[\s\-()]", "", resume_text)) else 0
    contact_bonus = (has_email + has_phone) * 5
    return min(base + length_bonus + contact_bonus, 100)


def ai_feedback(resume_text: str, job_description: Optional[str]) -> dict:
    if not genai_available:
        return {
            "summary": "AI feedback is disabled. Add a free GEMINI_API_KEY in backend/.env to enable it.",
            "strengths": [],
            "improvements": [],
        }

    model = genai.GenerativeModel(GEMINI_MODEL)
    jd_block = (
        f"\nConsider this target job description for relevance:\n{job_description[:3000]}"
        if job_description and job_description.strip()
        else ""
    )
    prompt = f"""You are a professional resume reviewer.
Analyze the resume below and identify what the candidate should learn or improve
to be more competitive. Reply with ONLY valid JSON matching exactly this schema:
{{
  "summary": "2-3 sentence overview of the candidate",
  "strengths": ["short bullet", "short bullet", "short bullet"],
  "improvements": ["specific skill or action to learn/improve", "short bullet", "short bullet"]
}}

Resume:
{resume_text[:6000]}
{jd_block}
"""

    response = None
    last_error = None

    # Try structured JSON mode first; fall back for older SDK versions that
    # don't support generation_config / response_mime_type.
    try:
        response = model.generate_content(
            prompt,
            generation_config=genai.types.GenerationConfig(
                response_mime_type="application/json",
                temperature=0.4,
            ),
        )
    except Exception as e:
        last_error = e
        print(f"[AI] Structured JSON mode failed ({e}); retrying in plain text mode.")
        try:
            response = model.generate_content(prompt)
        except Exception as e2:
            last_error = e2
            print(f"[AI] Plain-text generate_content also failed: {e2}")
            return {
                "summary": "AI feedback could not be generated right now. Please try again.",
                "strengths": [],
                "improvements": [],
                "error": str(e2),
            }

    try:
        raw = response.text.strip()
        # Pull out the {...} block even if the model added stray text/fences around it.
        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if not match:
            raise ValueError(f"No JSON object found in model response: {raw[:300]!r}")
        parsed = json.loads(match.group(0))
        parsed.setdefault("summary", "")
        parsed.setdefault("strengths", [])
        parsed.setdefault("improvements", [])
        return parsed
    except Exception as e:
        print(f"[AI] generate_content failed: {e}")
        return {
            "summary": "AI feedback could not be generated right now. Please try again.",
            "strengths": [],
            "improvements": [],
            "error": str(e),
        }


@app.get("/")
def root():
    return {"status": "ok", "message": "AI Resume Analyzer API is running", "ai_enabled": genai_available}


@app.post("/analyze")
async def analyze(resume: UploadFile = File(...), job_description: Optional[str] = Form(None)):
    file_bytes = await resume.read()
    resume_text = extract_text_from_pdf(file_bytes)

    skills_found = detect_skills(resume_text)
    resume_score = compute_resume_score(skills_found, resume_text)

    result = {
        "resume_text": resume_text,
        "skills_found": skills_found,
        "resume_score": resume_score,
    }

    if job_description and job_description.strip():
        jd_lower = job_description.lower()
        jd_skills = [s for s in SKILLS_DB if re.search(r"\b" + re.escape(s) + r"\b", jd_lower)]
        matching = [s for s in skills_found if s in jd_skills]
        missing = [s for s in jd_skills if s not in skills_found]
        job_match_score = int((len(matching) / len(jd_skills)) * 100) if jd_skills else 0
        result.update(
            {
                "job_match_score": job_match_score,
                "matching_skills": matching,
                "missing_skills": missing,
                "jd_skills": jd_skills,
            }
        )

    result["ai"] = ai_feedback(resume_text, job_description)

    return JSONResponse(result)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)