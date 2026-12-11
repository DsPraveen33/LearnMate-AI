# LearnMate AI — Agentic Personalized Learning Platform

**IBM SkillsBuild × AICTE Internship Project**

LearnMate AI is an intelligent learning companion that creates personalized, goal-driven course pathways, provides interactive tutoring with IBM Granite, and keeps each learner's progress in their own secure workspace. Built with React, FastAPI, IBM watsonx.ai and IBM Cloudant, it adapts the learning experience to the student's current skills, goals and activity.

## What LearnMate AI can do

| Capability | Experience |
|---|---|
| **Personalized AI roadmaps** | Generate a structured, milestone-based curriculum from a learner's goal and current skills, then save it to their workspace. |
| **AI study mentor** | Ask IBM Granite questions and retrieve saved conversation history after signing in again. |
| **Course Explorer** | Search and filter the catalog, enroll in courses, withdraw, re-enroll and preserve previous progress. |
| **Skill assessments** | Diagnose knowledge gaps and track demonstrated competencies. |
| **Progress dashboard** | View completed courses, learning tasks, milestones and weekly activity. |
| **Personal student accounts** | Register, sign in and access learning data isolated to the authenticated student. |
| **Cloud persistence** | Keep learning roadmaps, student profiles, enrollments, assessments, progress and mentor history in IBM Cloudant. |

## Architecture

```mermaid
flowchart LR
    A[React + TypeScript UI] --> B[FastAPI REST API]
    B --> C[IBM Cloudant Lite]
    B --> D[IBM watsonx.ai / Granite]
    D --> B
    C --> B
```

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI, Pydantic |
| AI | IBM watsonx.ai, IBM Granite |
| Production database | IBM Cloudant Lite, IAM authentication |
| Local development/testing | SQLite / SQLAlchemy; isolated automated tests |
| Deployment configuration | Render backend and Vercel frontend |

## Run locally on Windows

Open a terminal in the project root and run the backend:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uvicorn app.main:app --reload --port 8000
```

Set `WATSONX_API_KEY`, `WATSONX_PROJECT_ID`, `WATSONX_URL` and `WATSONX_MODEL_ID` in `backend/.env` to enable live IBM watsonx.ai calls. Never commit your actual credentials.

In another terminal, from the project root:

```powershell
cd frontend
npm ci
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npm run dev
```

Set `VITE_API_URL=http://localhost:8000` in `frontend/.env`. Open the URL reported by Vite. API documentation is available at `http://localhost:8000/docs`.

## IBM Cloud database (production)

LearnMate uses IBM Cloudant IAM authentication to store user profiles, hashed credentials, course enrollments, progress, assessments, roadmaps and mentor conversations as private JSON documents. The application service credential needs the **Writer** role on the provisioned Cloudant instance; no account-wide access is required. Create the `learnmate` non-partitioned database first in the Cloudant dashboard. [IBM Cloudant connection guide](https://cloud.ibm.com/docs/Cloudant?topic=Cloudant-connecting).

Configure the API backend's private environment, never the public React frontend:

```dotenv
APP_ENV=production
DATABASE_PROVIDER=cloudant
CLOUDANT_URL=https://YOUR-INSTANCE.cloudantnosqldb.appdomain.cloud
CLOUDANT_API_KEY=YOUR_SCOPED_SERVICE_KEY
CLOUDANT_DATABASE=learnmate
```

Use the actual service credential from IBM Cloud, not the placeholders. Set the same secret environment variables on Render for production. The startup checks the cloud database and seeds the shared catalog, not demo student accounts. `/health` checks the actual database connection. SQLite remains available for local development and automated tests; the separately provisioned Cloudant service is the selected production database. The Lite plan is intended for small development workloads and has rate and storage limits.

Existing local SQLite data is not automatically moved to Cloudant; preserve the old database and plan any necessary data migration separately.

## Verification and live testing

The latest IBM Cloudant integration was verified with a local browser-based workflow connected to the actual IBM Cloud database and IBM watsonx.ai service:

- **59 backend tests passed**, including account isolation, enrollment, Cloudant document operations and mocked AI service behavior.
- Frontend production build passed.
- Live sign-up, sign-in, enrollment and course completion were verified.
- Live Granite mentor responses and AI roadmap generation were verified.
- Course progress, the saved roadmap and mentor history were restored after signing out and signing back in.
- Temporary verification records were removed after testing.

The source code and deployment configuration are provided here; the hosted deployment must be configured with the private service credentials before using the Cloudant-backed production version.


```powershell
# From backend, with the virtual environment active
python -m pytest -q
# From frontend
npm run build
```

The `backend/tests/test_enrollment.py` tests cover enrollment, duplicate requests, withdrawal, retained completion and separate student records. Live watsonx.ai calls require valid IBM Cloud credentials and are not covered by the mock service tests.

## More information

- [Architecture](ARCHITECTURE.md)
- [API documentation](API_DOCUMENTATION.md)
- [Project presentation documentation](docs/PROJECT_PRESENTATION.md)
- [Legacy Flask application](docs/LEGACY_FLASK.md)
