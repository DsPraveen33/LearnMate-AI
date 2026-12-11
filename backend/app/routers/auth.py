import hashlib
import hmac
import secrets
import time
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from app.database.records import first_record
from app.database.cloudant import CloudantConflict
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models.db_models import Student, StudentAccount, LoginSession, LearningRoadmap, StudentProgress, AssessmentResult
from app.models.schemas import StudentResponse

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

class Registration(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

class AuthResponse(BaseModel):
    token: str
    student: StudentResponse

def password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    hashed = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    return salt.hex() + ":" + hashed.hex()

def verify_password(password: str, stored: str) -> bool:
    try:
        salt, _ = stored.split(":", 1)
        return hmac.compare_digest(password_hash(password, bytes.fromhex(salt)), stored)
    except (ValueError, TypeError):
        return False

def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

def session_token(request: Request) -> str:
    authorization = request.headers.get("Authorization", "")
    if not authorization.startswith("Bearer ") or len(authorization) > 200:
        raise HTTPException(401, "Please sign in first.")
    return authorization[7:]

def current_student(request: Request, db: Session = Depends(get_db)) -> Student:
    session = db.get(LoginSession, token_digest(session_token(request)))
    if not session or session.expires_at <= int(time.time()):
        raise HTTPException(401, "Session expired. Please sign in again.")
    student = db.get(Student, session.student_id)
    if student is None:
        raise HTTPException(401, "Student account no longer exists.")
    return student

def new_session(db: Session, student: Student) -> AuthResponse:
    token = secrets.token_urlsafe(32)
    db.add(LoginSession(token_hash=token_digest(token), student_id=student.id, expires_at=int(time.time()) + 7*86400))
    db.commit()
    return AuthResponse(token=token, student=StudentResponse.model_validate(student))

@router.post("/register", response_model=AuthResponse, status_code=201)
def register(data: Registration, db: Session = Depends(get_db)):
    email = str(data.email).strip().lower()
    if not data.name.strip():
        raise HTTPException(422, "Please enter your name.")
    if first_record(db, Student, {"email": email}, case_insensitive=("email",)):
        raise HTTPException(409, "An account already exists for this email.")
    student = Student(name=data.name.strip(), email=email, title="Student", track="", career_goal="", current_streak=0, total_hours=0, level=1, xp_points=0)
    try:
        db.add(student); db.flush()
        db.add(StudentAccount(student_id=student.id, password_hash=password_hash(data.password)))
        return new_session(db, student)
    except (IntegrityError, CloudantConflict):
        db.rollback()
        raise HTTPException(409, "An account already exists for this email.") from None

@router.post("/login", response_model=AuthResponse)
def login(data: Credentials, db: Session = Depends(get_db)):
    student = first_record(db, Student, {"email": str(data.email).strip().lower()}, case_insensitive=("email",))
    account = db.get(StudentAccount, student.id) if student else None
    if not account or not verify_password(data.password, account.password_hash):
        raise HTTPException(401, "Incorrect email or password.")
    return new_session(db, student)

@router.get("/me", response_model=StudentResponse)
def me(student: Student = Depends(current_student)):
    return student

@router.post("/logout", status_code=204)
def logout(request: Request, student: Student = Depends(current_student), db: Session = Depends(get_db)):
    session = db.get(LoginSession, token_digest(session_token(request)))
    if session:
        db.delete(session); db.commit()

async def authorize_student_request(request: Request, db: Session = Depends(get_db)):
    path = request.url.path.rstrip("/")
    if not path.startswith("/api/") or path.startswith("/api/auth/"):
        return
    student = current_student(request, db)
    request.state.student_id = student.id
    parts = path.split("/")[2:]
    group = parts[0]
    method = request.method
    target = parts[1] if len(parts) > 1 else None
    if group in ("courses", "skills"):
        if method != "GET": raise HTTPException(403, "The shared catalog is read-only for students.")
        return
    def own(value):
        if str(value) != str(student.id): raise HTTPException(403, "You can only access your own learning data.")
    if group == "students":
        if not target or method == "DELETE": raise HTTPException(403, "Use your own profile or sign up.")
        own(target); return
    models = {"roadmaps": LearningRoadmap, "progress": StudentProgress, "assessments": AssessmentResult}
    if group not in (*models, "mentor"):
        raise HTTPException(403, "Access denied.")
    if target and target.isdigit() and group in models:
        row = db.get(models[group], int(target))
        if row is None or row.student_id != student.id:
            raise HTTPException(404, "Record not found.")
        return
    if method == "POST":
        try: body = await request.json()
        except Exception: raise HTTPException(422, "Expected JSON request.") from None
        if not isinstance(body, dict): raise HTTPException(422, "Expected JSON object.")
        own(body.get("student_id"))
    else:
        own(request.query_params.get("student_id"))
