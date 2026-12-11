from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from app.database.cloudant import CloudantError, CloudantSession
from app.routers.auth import router as auth_router, authorize_student_request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from app.database.session import init_db, get_db
from app.routers import (
    students_router,
    skills_router,
    courses_router,
    assessments_router,
    roadmaps_router,
    progress_router,
    mentor_router,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables on application startup
    init_db()
    yield


app = FastAPI(
    title="LearnMate AI",
    description="Agentic AI Personalized Course Pathways - Production Backend API",
    version="1.0.0",
    lifespan=lifespan,
    dependencies=[Depends(authorize_student_request)],
    docs_url="/docs",
    redoc_url="/redoc",
)

@app.exception_handler(CloudantError)
async def cloudant_error_handler(request: Request, exc: CloudantError):
    return JSONResponse(status_code=exc.status, content={"detail": str(exc)})


# CORS configuration for Vite frontend (local dev & Vercel deployment)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(auth_router)
app.include_router(students_router)
app.include_router(skills_router)
app.include_router(courses_router)
app.include_router(assessments_router)
app.include_router(roadmaps_router)
app.include_router(progress_router)
app.include_router(mentor_router)


@app.get(
    "/",
    tags=["Root"],
    summary="Root Welcome Endpoint",
    description="Confirms backend status and connectivity.",
)
def home():
    return {
        "message": "Welcome to LearnMate AI",
        "status": "Backend running successfully",
        "version": "1.0.0",
    }


@app.get(
    "/health",
    tags=["Root"],
    summary="Health Check Endpoint",
    description="Returns service health status for load balancers and container probes.",
)
def health(db: Session = Depends(get_db)):
    try:
        if isinstance(db, CloudantSession):
            db.ping()
        else:
            db.execute(text("SELECT 1"))
    except (SQLAlchemyError, CloudantError):
        raise HTTPException(status_code=503, detail="Database is unavailable.") from None
    return {"status": "healthy", "database": "connected"}
