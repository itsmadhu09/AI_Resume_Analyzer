"""
AI Resume Analyzer — powered by Google Vertex AI (Gemini)
Author: C S Madhulika
"""

import os
import json
import re

import streamlit as st
import pandas as pd
from PyPDF2 import PdfReader

# ---------------------------
# PAGE CONFIG
# ---------------------------

st.set_page_config(
    page_title="AI Resume Analyzer",
    page_icon="📄",
    layout="wide"
)

# ---------------------------
# VERTEX AI SETUP
# ---------------------------
# The app works in two modes:
#   1) AI MODE  -> Vertex AI (Gemini) does deep semantic analysis
#   2) BASIC MODE -> falls back to keyword matching if Vertex AI
#      isn't configured, so the app never crashes for a new user.
#
# To enable AI mode, set these in .streamlit/secrets.toml (see
# .streamlit/secrets.toml.example) or as environment variables:
#   GCP_PROJECT_ID, GCP_LOCATION
# and authenticate with:
#   gcloud auth application-default login
# (or provide a service-account key via GOOGLE_APPLICATION_CREDENTIALS)

VERTEX_MODEL_NAME = "gemini-1.5-flash-002"  # change in Vertex AI Model Garden if needed

def get_config_value(key, default=None):
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:
        pass
    return os.environ.get(key, default)

PROJECT_ID = get_config_value("GCP_PROJECT_ID")
LOCATION = get_config_value("GCP_LOCATION", "us-central1")

vertex_ready = False
vertex_error = None

if PROJECT_ID:
    try:
        import vertexai
        from vertexai.generative_models import GenerativeModel

        vertexai.init(project=PROJECT_ID, location=LOCATION)
        gemini_model = GenerativeModel(VERTEX_MODEL_NAME)
        vertex_ready = True
    except Exception as e:
        vertex_error = str(e)
else:
    vertex_error = "GCP_PROJECT_ID not set"

# ---------------------------
# CUSTOM CSS — glassmorphism + animated gradient
# ---------------------------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Poppins', sans-serif;
}

.stApp {
    background: linear-gradient(-45deg, #0f172a, #1e3a8a, #2563eb, #0f172a);
    background-size: 400% 400%;
    animation: gradientShift 18s ease infinite;
}

@keyframes gradientShift {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}

.block-container {
    padding-top: 2rem;
}

h1, h2, h3, p, label, span {
    color: #f8fafc !important;
}

.glass-card {
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 18px;
    padding: 1.5rem;
    backdrop-filter: blur(12px);
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.25);
    margin-bottom: 1rem;
}

div[data-testid="metric-container"] {
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.15);
    border-radius: 16px;
    padding: 18px;
    backdrop-filter: blur(10px);
    box-shadow: 0 4px 20px rgba(0,0,0,0.2);
}

section[data-testid="stSidebar"] {
    background: rgba(15, 23, 42, 0.9);
    backdrop-filter: blur(10px);
}

.stButton>button {
    border-radius: 12px;
    background: linear-gradient(90deg, #2563eb, #1e40af);
    color: white;
    border: none;
    font-weight: 600;
    padding: 0.6rem 1.4rem;
    transition: transform 0.15s ease;
}
.stButton>button:hover {
    transform: translateY(-2px);
}

.badge-ai {
    display: inline-block;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 0.8rem;
    font-weight: 600;
}
.badge-on { background: #16a34a33; color: #4ade80; border: 1px solid #4ade80; }
.badge-off { background: #f59e0b33; color: #fbbf24; border: 1px solid #fbbf24; }

[data-testid="stFileUploader"] {
    background: rgba(255,255,255,0.06);
    border-radius: 14px;
    padding: 10px;
}
</style>
""", unsafe_allow_html=True)

# ---------------------------
# HEADER
# ---------------------------

st.markdown("""
# 📄 AI Resume Analyzer
### Powered by Google Vertex AI (Gemini)

Analyze resumes, detect skills, compare with job descriptions,
and generate professional, AI-written insights.

---
""")

# ---------------------------
# SIDEBAR
# ---------------------------

with st.sidebar:
    st.title("🚀 Resume Analyzer")
    st.markdown("---")

    if vertex_ready:
        st.markdown('<span class="badge-ai badge-on">● Vertex AI: Connected</span>', unsafe_allow_html=True)
        st.caption(f"Project: `{PROJECT_ID}` · Region: `{LOCATION}`")
    else:
        st.markdown('<span class="badge-ai badge-off">● Vertex AI: Not configured</span>', unsafe_allow_html=True)
        st.caption("Running in basic keyword-matching mode.")
        with st.expander("How to enable AI mode"):
            st.write(
                "Add `GCP_PROJECT_ID` (and optionally `GCP_LOCATION`) "
                "to `.streamlit/secrets.toml`, then run "
                "`gcloud auth application-default login`."
            )

    st.markdown("---")
    st.info("""
**Features**

✅ AI-powered resume scoring
✅ Semantic skill detection
✅ Job match analysis
✅ Personalized recommendations
✅ Analytics dashboard
""")

    st.markdown("---")
    st.write("Developed by")
    st.write("**C S Madhulika**")

# ---------------------------
# SKILLS DATABASE (fallback / display taxonomy)
# ---------------------------

skills_list = [
    "python", "java", "c", "sql", "html", "css", "javascript",
    "machine learning", "power bi", "tableau", "data analysis",
    "git", "github", "numpy", "pandas", "streamlit", "fastapi",
    "docker", "cloud", "deep learning", "nlp", "excel"
]

# ---------------------------
# AI HELPERS
# ---------------------------

def extract_json(text):
    """Pull the first JSON object out of a model response."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("No JSON object found in model response")
    return json.loads(match.group(0))


def ai_analyze_resume(resume_text):
    prompt = f"""You are an expert technical recruiter. Analyze this resume and
respond with ONLY a JSON object (no markdown, no commentary) in this exact shape:

{{
  "score": <integer 0-100>,
  "skills": [<list of skills found, lowercase strings>],
  "strengths": [<2-4 short strings>],
  "weaknesses": [<2-4 short strings>],
  "recommendations": [<2-4 short actionable strings>]
}}

Resume:
\"\"\"{resume_text[:12000]}\"\"\""""

    response = gemini_model.generate_content(prompt)
    return extract_json(response.text)


def ai_job_match(resume_text, job_description):
    prompt = f"""You are an expert technical recruiter. Compare the resume to the
job description. Respond with ONLY a JSON object (no markdown, no commentary):

{{
  "match_score": <integer 0-100>,
  "matching_skills": [<strings>],
  "missing_skills": [<strings>],
  "summary": "<one or two sentence summary of fit>"
}}

Resume:
\"\"\"{resume_text[:8000]}\"\"\"

Job Description:
\"\"\"{job_description[:4000]}\"\"\""""

    response = gemini_model.generate_content(prompt)
    return extract_json(response.text)


# ---------------------------
# FALLBACK (keyword) HELPERS
# ---------------------------

def basic_analyze_resume(resume_text_lower):
    detected = [s for s in skills_list if s in resume_text_lower]
    score = min(len(detected) * 8, 100)
    return {
        "score": score,
        "skills": detected,
        "strengths": ["Detected relevant technical keywords."] if detected else [],
        "weaknesses": ["Add more measurable achievements and project details."],
        "recommendations": ["Connect Vertex AI for deeper, semantic analysis."],
    }


def basic_job_match(resume_text_lower, jd_lower):
    matching = [s for s in skills_list if s in resume_text_lower and s in jd_lower]
    missing = [s for s in skills_list if s in jd_lower and s not in resume_text_lower]
    match_score = int((len(matching) / len(skills_list)) * 100)
    return {
        "match_score": match_score,
        "matching_skills": matching,
        "missing_skills": missing,
        "summary": "Basic keyword overlap between resume and job description.",
    }


# ---------------------------
# INPUTS
# ---------------------------

col_up, col_jd = st.columns(2)

with col_up:
    uploaded_file = st.file_uploader("📄 Upload Resume (PDF)", type=["pdf"])

with col_jd:
    job_description = st.text_area("🎯 Paste Job Description", height=180)

# ---------------------------
# PROCESSING
# ---------------------------

if uploaded_file is not None:

    reader = PdfReader(uploaded_file)
    resume_text = ""
    for page in reader.pages:
        text = page.extract_text()
        if text:
            resume_text += text

    resume_text_lower = resume_text.lower()

    with st.spinner("Analyzing resume..."):
        if vertex_ready:
            try:
                result = ai_analyze_resume(resume_text)
                analysis_mode = "AI"
            except Exception as e:
                st.warning(f"Vertex AI analysis failed, falling back to basic mode. ({e})")
                result = basic_analyze_resume(resume_text_lower)
                analysis_mode = "Basic"
        else:
            result = basic_analyze_resume(resume_text_lower)
            analysis_mode = "Basic"

    resume_score = result.get("score", 0)
    detected_skills = result.get("skills", [])

    # ---------------------------
    # METRICS
    # ---------------------------

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Resume Score", f"{resume_score}/100")
    with col2:
        st.metric("Skills Found", len(detected_skills))
    with col3:
        st.metric("Profile Level", "Student")
    with col4:
        st.metric("Analysis Mode", analysis_mode)

    # ---------------------------
    # TABS
    # ---------------------------

    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 Dashboard", "📄 Resume", "🎯 Job Match", "🤖 AI Insights"
    ])

    # =====================================================
    # DASHBOARD
    # =====================================================
    with tab1:
        st.subheader("📈 Resume Analytics")
        st.progress(resume_score / 100)

        if detected_skills:
            skill_df = pd.DataFrame({
                "Skill": detected_skills,
                "Count": [1] * len(detected_skills)
            })
            st.bar_chart(skill_df.set_index("Skill"))

        st.subheader("✅ Detected Skills")
        cols = st.columns(3)
        for i, skill in enumerate(detected_skills):
            cols[i % 3].success(str(skill).title())

        st.subheader("💡 Recommendations")
        if resume_score < 60:
            st.warning("Add more technical skills, projects and certifications.")
        elif resume_score < 80:
            st.info("Good profile. Add internships and advanced projects.")
        else:
            st.success("Strong profile. Continue improving projects and coding skills.")

    # =====================================================
    # RESUME TEXT
    # =====================================================
    with tab2:
        st.subheader("📄 Extracted Resume Content")
        st.text_area("Resume Text", resume_text, height=500)

    # =====================================================
    # JOB MATCH
    # =====================================================
    with tab3:
        if job_description.strip():
            jd_lower = job_description.lower()

            with st.spinner("Comparing with job description..."):
                if vertex_ready:
                    try:
                        match_result = ai_job_match(resume_text, job_description)
                    except Exception as e:
                        st.warning(f"Vertex AI match failed, using basic mode. ({e})")
                        match_result = basic_job_match(resume_text_lower, jd_lower)
                else:
                    match_result = basic_job_match(resume_text_lower, jd_lower)

            job_match_score = match_result.get("match_score", 0)
            matching_skills = match_result.get("matching_skills", [])
            missing_skills = match_result.get("missing_skills", [])

            st.subheader("🎯 Job Match Score")
            st.progress(job_match_score / 100)
            st.success(f"{job_match_score}% Match")

            if match_result.get("summary"):
                st.markdown(f'<div class="glass-card">{match_result["summary"]}</div>', unsafe_allow_html=True)

            colm, colx = st.columns(2)
            with colm:
                st.subheader("✅ Matching Skills")
                if matching_skills:
                    for skill in matching_skills:
                        st.success(str(skill).title())
                else:
                    st.warning("No matching skills found.")
            with colx:
                st.subheader("❌ Missing Skills")
                if missing_skills:
                    for skill in missing_skills:
                        st.error(str(skill).title())
                else:
                    st.success("No missing skills detected.")
        else:
            st.info("Paste a job description to analyze compatibility.")

    # =====================================================
    # AI INSIGHTS
    # =====================================================
    with tab4:
        if analysis_mode == "AI":
            colA, colB = st.columns(2)
            with colA:
                st.subheader("💪 Strengths")
                for s in result.get("strengths", []):
                    st.markdown(f'<div class="glass-card">✅ {s}</div>', unsafe_allow_html=True)
            with colB:
                st.subheader("🔧 Areas to Improve")
                for w in result.get("weaknesses", []):
                    st.markdown(f'<div class="glass-card">⚠️ {w}</div>', unsafe_allow_html=True)

            st.subheader("📋 Recommendations")
            for r in result.get("recommendations", []):
                st.markdown(f'<div class="glass-card">💡 {r}</div>', unsafe_allow_html=True)
        else:
            st.info("Connect Vertex AI to unlock detailed AI-generated insights here.")

# ---------------------------
# FOOTER
# ---------------------------

st.markdown("---")
st.caption("Built using Python • Streamlit • Vertex AI (Gemini) • Pandas • PyPDF2")
