"""
LearnMate – Personalized Course Pathways
Flask backend with IBM Granite (watsonx.ai) integration
"""

import os
import json
import re
import requests
from flask import Flask, request, jsonify, render_template, session
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "learnmate-dev-secret-2026")

# ── IBM watsonx.ai configuration ──────────────────────────────────────────────
IBM_API_KEY       = os.environ.get("IBM_API_KEY", "")
IBM_PROJECT_ID    = os.environ.get("IBM_PROJECT_ID", "")
IBM_REGION        = os.environ.get("IBM_REGION", "us-south")
WATSONX_URL       = f"https://{IBM_REGION}.ml.cloud.ibm.com"
IAM_TOKEN_URL     = "https://iam.cloud.ibm.com/identity/token"

# Model: IBM Granite (available on IBM Cloud Lite)
GRANITE_MODEL_ID  = os.environ.get("IBM_MODEL_ID", "ibm/granite-13b-instruct-v2")


def get_iam_token() -> str:
    """Exchange IBM API key for a short-lived IAM bearer token."""
    resp = requests.post(
        IAM_TOKEN_URL,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={
            "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
            "apikey": IBM_API_KEY,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["access_token"]


def call_granite(prompt: str) -> str:
    """Send a prompt to IBM Granite via watsonx.ai and return the generated text."""
    token = get_iam_token()
    url   = f"{WATSONX_URL}/ml/v1/text/generation?version=2023-05-29"
    payload = {
        "model_id": GRANITE_MODEL_ID,
        "project_id": IBM_PROJECT_ID,
        "input": prompt,
        "parameters": {
            "decoding_method": "greedy",
            "max_new_tokens": 1200,
            "min_new_tokens": 100,
            "stop_sequences": ["<|endoftext|>"],
            "temperature": 0.7,
        },
    }
    resp = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        json=payload,
        timeout=60,
    )
    resp.raise_for_status()
    data = resp.json()
    return data["results"][0]["generated_text"].strip()


def parse_granite_roadmap(raw: str) -> dict:
    """Read the roadmap JSON even if Granite includes introductory text."""
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", raw):
        try:
            roadmap, _ = decoder.raw_decode(raw[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(roadmap, dict) and isinstance(roadmap.get("stages"), list) and roadmap["stages"]:
            return roadmap
    raise ValueError("Granite did not return a complete roadmap")


def build_prompt(profile: dict) -> str:
    """Construct the structured prompt for Granite."""
    return f"""You are LearnMate, an expert learning advisor.
A student has provided the following profile:
- Name: {profile['name']}
- Area of Interest: {profile['interest']}
- Current Skill Level: {profile['level']}
- Learning Goal: {profile['goal']}
- Available Study Hours per Week: {profile['hours']}

Generate a personalized course roadmap as valid JSON (no markdown, no extra text).
The JSON must follow this exact schema:
{{
  "summary": "<2-sentence personalised intro for the student>",
  "stages": [
    {{
      "id": 1,
      "title": "<stage title>",
      "duration": "<e.g. 2 weeks>",
      "topics": ["topic1", "topic2", "topic3"],
      "projects": ["project/practice item 1", "project/practice item 2"],
      "resources": ["resource 1", "resource 2"]
    }}
  ],
  "total_duration": "<total estimated duration>",
  "tips": ["tip1", "tip2", "tip3"]
}}
Produce 4 to 6 stages appropriate for the skill level and weekly hours.
Return ONLY the JSON object – no explanation, no markdown fences."""


def fallback_roadmap(profile: dict) -> dict:
    """
    Returns a static rule-based roadmap when IBM credentials are not configured
    or when an API call fails.  Keeps the app fully runnable without credentials.
    """
    interest = profile.get("interest", "Technology")
    level    = profile.get("level", "Beginner")
    hours    = int(profile.get("hours", 5))
    name     = profile.get("name", "Student")

    # Weeks per stage scaled by weekly hours
    pace = max(1, round(10 / hours))

    roadmaps = {
        "Frontend Development": [
            {"id":1,"title":"HTML & CSS Fundamentals","duration":f"{pace} weeks",
             "topics":["HTML5 structure","CSS selectors","Box model","Flexbox","Responsive design"],
             "projects":["Build a personal portfolio page","Recreate a landing page"],
             "resources":["MDN Web Docs","freeCodeCamp HTML/CSS"]},
            {"id":2,"title":"JavaScript Essentials","duration":f"{pace} weeks",
             "topics":["Variables & data types","DOM manipulation","Events","ES6+ features","Fetch API"],
             "projects":["Interactive to-do list","Weather app using public API"],
             "resources":["javascript.info","Eloquent JavaScript (free book)"]},
            {"id":3,"title":"React & Component Architecture","duration":f"{pace+1} weeks",
             "topics":["JSX","Props & State","Hooks (useState, useEffect)","React Router","Context API"],
             "projects":["Build a notes app","Movie search application"],
             "resources":["React official docs","Scrimba React course"]},
            {"id":4,"title":"Tooling & Deployment","duration":f"{pace} weeks",
             "topics":["Git & GitHub","npm / Vite","Environment variables","Vercel / Netlify deployment"],
             "projects":["Deploy portfolio to Vercel","Open-source contribution"],
             "resources":["Git documentation","Vercel getting-started guide"]},
        ],
        "Data Science": [
            {"id":1,"title":"Python & Data Libraries","duration":f"{pace} weeks",
             "topics":["Python basics","NumPy","Pandas","Data cleaning","Matplotlib"],
             "projects":["Exploratory data analysis on a CSV dataset"],
             "resources":["Kaggle Python course","Real Python tutorials"]},
            {"id":2,"title":"Statistics & Probability","duration":f"{pace} weeks",
             "topics":["Descriptive statistics","Distributions","Hypothesis testing","Correlation"],
             "projects":["Statistical report on a public dataset"],
             "resources":["Khan Academy Statistics","Think Stats (free book)"]},
            {"id":3,"title":"Machine Learning Fundamentals","duration":f"{pace+1} weeks",
             "topics":["Supervised learning","Regression & Classification","Decision Trees","scikit-learn"],
             "projects":["House price predictor","Iris classification"],
             "resources":["scikit-learn docs","Andrew Ng ML course"]},
            {"id":4,"title":"Model Evaluation & Deployment","duration":f"{pace} weeks",
             "topics":["Cross-validation","Metrics (F1, AUC)","Pickle / ONNX","Flask REST API for models"],
             "projects":["Deploy a model as a REST API","Kaggle competition submission"],
             "resources":["MLflow docs","Fast.ai practical deep learning"]},
        ],
        "Cybersecurity": [
            {"id":1,"title":"Networking & OS Fundamentals","duration":f"{pace} weeks",
             "topics":["TCP/IP","DNS & HTTP","Linux basics","File permissions","Processes"],
             "projects":["Set up a Linux VM","Capture packets with Wireshark"],
             "resources":["Professor Messer CompTIA Network+","OverTheWire: Bandit"]},
            {"id":2,"title":"Security Concepts","duration":f"{pace} weeks",
             "topics":["CIA triad","Encryption basics","PKI & TLS","Authentication","Common vulnerabilities"],
             "projects":["OWASP Juice Shop (first 5 challenges)"],
             "resources":["OWASP Top 10","Cybrary Security+ course"]},
            {"id":3,"title":"Ethical Hacking & Pen Testing","duration":f"{pace+1} weeks",
             "topics":["Reconnaissance","Scanning (Nmap)","Exploitation basics","Metasploit","Reporting"],
             "projects":["TryHackMe beginner path rooms","CTF competition entry"],
             "resources":["TryHackMe","HackTheBox starting point"]},
            {"id":4,"title":"Defensive Security & Compliance","duration":f"{pace} weeks",
             "topics":["SIEM basics","Incident response","Log analysis","GDPR / ISO 27001 overview"],
             "projects":["Set up a home SIEM with Splunk Free","Write an incident response plan"],
             "resources":["Splunk free training","NIST Cybersecurity Framework"]},
        ],
        "UI/UX": [
            {"id":1,"title":"Design Principles & Research","duration":f"{pace} weeks",
             "topics":["Design thinking","User research","Personas","Journey maps","Heuristics"],
             "projects":["Conduct 3 user interviews","Create a persona document"],
             "resources":["Nielsen Norman Group articles","Google UX Design Certificate (Coursera)"]},
            {"id":2,"title":"Wireframing & Prototyping","duration":f"{pace} weeks",
             "topics":["Information architecture","Low-fi wireframes","High-fi mockups","Figma basics"],
             "projects":["Wireframe a mobile app","Clickable Figma prototype"],
             "resources":["Figma tutorials","Balsamiq Mockups docs"]},
            {"id":3,"title":"Visual Design & Accessibility","duration":f"{pace} weeks",
             "topics":["Typography","Colour theory","Grid systems","WCAG 2.1 accessibility","Design systems"],
             "projects":["Build a mini design system in Figma","Audit an existing site for accessibility"],
             "resources":["Material Design guidelines","A11y Project"]},
            {"id":4,"title":"Usability Testing & Handoff","duration":f"{pace} weeks",
             "topics":["Usability testing","A/B testing basics","Dev handoff with Figma","Design metrics"],
             "projects":["Run a usability test session","Export a design spec for developers"],
             "resources":["Maze user testing tool","Figma Dev Mode docs"]},
        ],
    }

    # Pick the closest matching roadmap key
    matched_key = "Frontend Development"
    for key in roadmaps:
        if key.lower() in interest.lower() or interest.lower() in key.lower():
            matched_key = key
            break

    stages = roadmaps[matched_key]

    # For Intermediate/Advanced, skip or merge early stages
    if level == "Intermediate" and len(stages) > 2:
        stages = stages[1:]
    elif level == "Advanced" and len(stages) > 2:
        stages = stages[2:]

    total_weeks = sum(int(re.search(r"\d+", s["duration"]).group()) for s in stages)

    return {
        "summary": (
            f"Hi {name}! Based on your interest in {interest} and your {level.lower()} skill level, "
            f"here is a focused roadmap tailored to your goal: \"{profile.get('goal','')}\"."
        ),
        "stages": stages,
        "total_duration": f"{total_weeks} weeks (~{round(total_weeks/4)} months)",
        "tips": [
            f"With {hours} hours/week, aim to complete one topic per study session.",
            "Build projects as early as possible — hands-on practice accelerates learning.",
            "Join a community (Discord, Reddit, local meetups) to stay motivated.",
        ],
    }


# ── Routes ────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/roadmap")
def roadmap_page():
    return render_template("roadmap.html")


@app.route("/api/generate", methods=["POST"])
def generate_roadmap():
    """Generate a roadmap from the student profile."""
    profile = request.get_json(force=True)
    required = ["name", "interest", "level", "goal", "hours"]
    for field in required:
        if not profile.get(field):
            return jsonify({"error": f"Missing field: {field}"}), 400

    # Store profile in session for later adapt calls
    session["profile"] = profile
    session["progress"] = {}

    # Try IBM Granite; fall back gracefully if credentials absent
    if IBM_API_KEY and IBM_PROJECT_ID:
        try:
            raw   = call_granite(build_prompt(profile))
            roadmap = parse_granite_roadmap(raw)
        except Exception as exc:
            app.logger.warning("Granite call failed (%s), using fallback.", exc)
            roadmap = fallback_roadmap(profile)
    else:
        app.logger.info("IBM credentials not set – using built-in roadmap engine.")
        roadmap = fallback_roadmap(profile)

    session["roadmap"] = roadmap
    return jsonify(roadmap)


@app.route("/api/progress", methods=["POST"])
def update_progress():
    """Mark a stage as completed or incomplete."""
    data      = request.get_json(force=True)
    stage_id  = str(data.get("stage_id"))
    completed = bool(data.get("completed"))

    progress = session.get("progress", {})
    progress[stage_id] = completed
    session["progress"] = progress
    session.modified    = True
    return jsonify({"progress": progress})


@app.route("/api/progress", methods=["GET"])
def get_progress():
    return jsonify({"progress": session.get("progress", {})})


@app.route("/api/adapt", methods=["POST"])
def adapt_roadmap():
    """Re-generate roadmap after the student updates their profile."""
    updates = request.get_json(force=True)
    profile = session.get("profile", {})
    profile.update({k: v for k, v in updates.items() if v})
    session["profile"]   = profile
    session["progress"]  = {}   # reset progress on adaptation
    session.modified     = True

    if IBM_API_KEY and IBM_PROJECT_ID:
        try:
            raw     = call_granite(build_prompt(profile))
            roadmap = parse_granite_roadmap(raw)
        except Exception as exc:
            app.logger.warning("Granite adapt call failed (%s), using fallback.", exc)
            roadmap = fallback_roadmap(profile)
    else:
        roadmap = fallback_roadmap(profile)

    session["roadmap"] = roadmap
    return jsonify(roadmap)


@app.route("/api/profile", methods=["GET"])
def get_profile():
    return jsonify(session.get("profile", {}))


if __name__ == "__main__":
    app.run(debug=True, port=5000)
