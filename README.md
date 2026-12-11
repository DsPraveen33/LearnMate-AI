# LearnMate – Personalized Course Pathways

**IBM SkillsBuild AICTE-2026 | Problem Statement 12**

LearnMate is a full-stack web application that generates a personalized, stage-by-stage
learning roadmap for any student based on their name, area of interest, skill level,
learning goal, and available study hours.  The AI backbone is **IBM Granite**
(`ibm/granite-13b-instruct-v2`) running on **IBM watsonx.ai** (IBM Cloud Lite).

---

## Features

| # | Feature |
|---|---------|
| 1 | Student intake form — collects name, interest, skill level, goal, and weekly hours |
| 2 | AI-generated personalized roadmap via **IBM Granite (watsonx.ai)** |
| 3 | Roadmap with 4–6 learning stages, topics, projects/practice, resources, and duration |
| 4 | Interactive **progress tracker** — mark each stage as completed |
| 5 | Visual progress bar and completion percentage |
| 6 | **Adaptive roadmap** — update interest / level / goal / hours and regenerate instantly |
| 7 | Built-in fallback engine (no credentials needed for demo/testing) |
| 8 | Clean, responsive, student-friendly UI |
| 9 | Fully runnable with a single command |

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.10+ · Flask 3 |
| AI | IBM Granite 13B Instruct v2 via IBM watsonx.ai REST API |
| Auth | IBM IAM token exchange |
| Frontend | Vanilla HTML5 / CSS3 / ES6 JavaScript (no framework) |
| Config | python-dotenv |

---

## Project Structure

```
LearnMate_AI/
├── app.py               ← Flask application & IBM Granite integration
├── requirements.txt     ← Python dependencies
├── .env.example         ← Template for IBM credentials
├── .env                 ← Your actual credentials (not committed)
├── templates/
│   ├── index.html       ← Student intake form
│   └── roadmap.html     ← Roadmap display & progress tracker
├── static/
│   ├── style.css        ← Responsive stylesheet
│   └── main.js          ← Client-side logic (form, roadmap, tracker, adapt)
└── README.md
```

---

## Setup Instructions

### Prerequisites

- Python 3.10 or higher
- `pip` (bundled with Python)
- An **IBM Cloud Lite** account (free) — only required for live Granite AI calls

### 1 — Clone / open the project

```bash
cd path/to/LearnMate_AI
```

### 2 — Create a virtual environment

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS / Linux
python3 -m venv venv
source venv/bin/activate
```

### 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### 4 — Configure IBM Granite credentials (optional for local demo)

Copy `.env.example` to `.env` and fill in your values:

```bash
copy .env.example .env      # Windows
# or
cp .env.example .env        # macOS / Linux
```

Edit `.env`:

```
IBM_API_KEY=<your IBM Cloud API key>
IBM_PROJECT_ID=<your watsonx.ai project ID>
IBM_REGION=us-south
```

> **Where to get these values**
>
> 1. Sign in at <https://cloud.ibm.com> (Lite account is free).
> 2. Create a **watsonx.ai** service instance.
> 3. Inside watsonx.ai Studio, create a **Project** and copy the **Project ID**.
> 4. Go to **Manage → Access (IAM) → API keys** and generate an API key.
>
> **If you skip this step**, LearnMate will use its built-in rule-based roadmap
> engine — the app is fully functional for demos without any IBM credentials.

### 5 — Run the application

```bash
python app.py
```

The server starts on **http://127.0.0.1:5000**.

---

## Usage

1. Open **http://127.0.0.1:5000** in your browser.
2. Fill in the five fields on the intake form and click **Generate My Roadmap**.
3. LearnMate calls IBM Granite and displays your personalized roadmap.
4. Expand any stage to view topics, projects, and resources.
5. Click **Mark as Completed** (or the circle icon) to track your progress.
6. Click **✏️ Adapt My Roadmap** in the header to change your interest, level, goal, or hours and regenerate.

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/generate` | Generate a new roadmap from a student profile |
| `GET`  | `/api/profile`  | Return the current session profile |
| `POST` | `/api/progress` | Update stage completion status |
| `GET`  | `/api/progress` | Retrieve current progress |
| `POST` | `/api/adapt`    | Regenerate roadmap with updated profile |

### Sample `POST /api/generate` payload

```json
{
  "name":     "Priya Sharma",
  "interest": "Data Science",
  "level":    "Beginner",
  "goal":     "Land a data analyst role within 6 months",
  "hours":    "12"
}
```

---

## IBM Cloud Lite Compatibility

- Uses the **free tier** of IBM watsonx.ai — no billing required.
- Model: `ibm/granite-13b-instruct-v2` (available under Lite).
- Authentication: IBM IAM API key → short-lived bearer token (handled automatically).
- No data is stored outside your IBM Cloud project.

---

## License

This project is submitted as part of the **IBM SkillsBuild AICTE Internship 2026**.
