# LearnMate AI — Personalized Course Pathways

An IBM SkillsBuild / AICTE internship project that combines personalized learning roadmaps, the IBM watsonx.ai mentor, skills assessments and a personal learning workspace.

## Features

- Registration and sign-in with isolated student data
- AI-generated career roadmaps and contextual mentor chat using IBM Granite
- Searchable course catalog with enrollment, withdrawal and re-enrollment that retains progress
- Enrollment filters for active, completed and available courses
- Skill assessments, task tracking and a personal progress dashboard

## Main application

The current app is the **React + TypeScript frontend** in `frontend/` and the **FastAPI backend** in `backend/`, backed by SQLite by default. The older Flask demo is documented in [Legacy Flask demo](docs/LEGACY_FLASK.md).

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

## Verification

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
