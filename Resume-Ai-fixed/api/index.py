import os
import io
import platform
from datetime import datetime, timedelta
from typing import List

from fastapi import FastAPI, HTTPException, Depends, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from jose import JWTError, jwt
from passlib.context import CryptContext

import api.models as models
import api.database as db

load_dotenv()

app = FastAPI(title="Resume AI Backend")

SECRET_KEY = os.getenv("JWT_SECRET", "supersecretkeychangeinprod")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")
security = HTTPBearer()

ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "*")

if ALLOWED_ORIGINS == "*":
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=ALLOWED_ORIGINS.split(","),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

OS_NAME = platform.system()
OS_VERSION = platform.release()
OS_PLATFORM = platform.platform()

def verify_password(plain_password, hashed_password):
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except Exception:
        return False

def get_password_hash(password):
    return pwd_context.hash(password.strip())

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("user_id")
        user = db.users.get(user_id)
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

@app.get("/")
async def root():
    return {"message": "Resume AI Backend Running"}

@app.get("/api/health")
async def health():
    return {"status": "ok"}

@app.get("/api/os")
async def get_os():
    return {"os": OS_NAME, "version": OS_VERSION, "platform": OS_PLATFORM, "node": platform.node()}

class UserLogin(BaseModel):
    email: str
    password: str

@app.post("/api/auth/signup")
async def signup(user: models.UserCreate):
    try:
        for u in db.users.values():
            if u["email"] == user.email:
                raise HTTPException(status_code=400, detail="Email already registered")
        user_dict = user.model_dump()
        user_dict["password"] = get_password_hash(user.password)
        user_id = db.db.create_user(user_dict)
        saved_user = db.users[user_id]
        token = create_access_token({"user_id": user_id})
        return {"token": token, "user": models.UserOut(**saved_user)}
    except HTTPException:
        raise
    except Exception as e:
        print("SIGNUP ERROR:", e)
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/auth/login")
async def login(login_data: UserLogin):
    for user in db.users.values():
        if user["email"] == login_data.email:
            if verify_password(login_data.password, user["password"]):
                token = create_access_token({"user_id": user["id"]})
                return {"token": token, "user": models.UserOut(**user)}
            else:
                raise HTTPException(status_code=401, detail="Incorrect password")
    raise HTTPException(status_code=401, detail="User not found")

@app.get("/api/auth/me", response_model=models.UserOut)
async def me(current_user: dict = Depends(get_current_user)):
    return models.UserOut(**current_user)

# Specific routes BEFORE wildcard routes
@app.get("/api/jobs/employer/my-jobs", response_model=List[models.JobOut])
async def get_my_jobs(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "employer":
        raise HTTPException(status_code=403, detail="Only employers can view their jobs")
    return [models.JobOut(**j) for j in db.db.get_jobs(current_user["id"])]

@app.get("/api/jobs")
async def get_jobs(current_user: dict = Depends(get_current_user)):
    if current_user["role"] == "employer":
        return [models.JobOut(**j) for j in db.db.get_jobs(current_user["id"])]

    user_resumes = db.db.get_resumes(current_user["id"])
    if not user_resumes:
        return []

    # Filter out garbage resumes uploaded before the fix was applied
    # (they all have the literal string "parsed content" as their text)
    GARBAGE_VALUES = {"parsed content", "parsed content\n", ""}
    valid_resumes = [
        r for r in user_resumes
        if r.get("content", "").strip() not in GARBAGE_VALUES
        and len(r.get("content", "").strip()) > 50
    ]

    if not valid_resumes:
        # All uploaded resumes are garbage — tell user to re-upload
        print("DEBUG: No valid resume content found. User must re-upload resume.")
        return []

    # Combine text from all valid resumes for matching
    combined_text = " ".join(r["content"] for r in valid_resumes).lower()
    print(f"DEBUG: {len(valid_resumes)} valid resume(s), {len(combined_text)} chars")
    print(f"DEBUG: Preview: {combined_text[:300]}")

    # Skill alias map: canonical skill → list of alternate forms to also check
    SKILL_ALIASES = {
        "react": ["react.js", "reactjs", "react native", "react/redux"],
        "javascript": ["js", "es6", "es2015", "ecmascript", "node.js", "nodejs"],
        "nodejs": ["node.js", "node js", "javascript", "js"],
        "python": ["py ", "python3", "python 3", "python2"],
        "machine learning": ["ml", "machine-learning", "machinelearning", "ai/ml", "artificial intelligence"],
        "deep learning": ["dl", "deep-learning", "neural network", "neural networks"],
        "sql": ["mysql", "postgresql", "sqlite", "mssql", "t-sql", "pl/sql", "database"],
        "postgresql": ["postgres", "pg", "psql"],
        "docker": ["containerization", "containers", "dockerfile"],
        "kubernetes": ["k8s", "kubectl", "helm"],
        "aws": ["amazon web services", "amazon aws", "ec2", "s3", "lambda", "cloud"],
        "git": ["github", "gitlab", "bitbucket", "version control"],
        "api": ["rest api", "restful", "graphql", "web api", "apis", "restful api"],
        "rest": ["restful", "rest api", "http api"],
        "tensorflow": ["tf", "keras", "tensorflow/keras"],
        "pytorch": ["torch", "libtorch"],
        "pandas": ["dataframe", "data manipulation"],
        "numpy": ["np", "numerical python"],
        "ci/cd": ["ci cd", "cicd", "continuous integration", "continuous deployment", "jenkins", "github actions", "gitlab ci"],
        "linux": ["unix", "ubuntu", "debian", "centos", "bash", "shell"],
        "spring boot": ["spring", "springboot", "spring framework"],
        "microservices": ["microservice", "micro services", "service mesh"],
        "typescript": ["ts ", ".ts", "tsx"],
        "mongodb": ["mongo", "nosql", "mongoose"],
        "terraform": ["infrastructure as code", "iac", "infra as code"],
        "figma": ["ui design", "ux design", "wireframe", "sketch"],
        "wireframing": ["wireframe", "mockup", "prototype"],
        "prototyping": ["prototype", "figma", "adobe xd"],
        "penetration testing": ["pen test", "pentest", "ethical hacking", "security testing"],
        "firewall": ["network security", "security", "iptables", "palo alto"],
        "security": ["cybersecurity", "infosec", "information security"],
        "data analysis": ["data analytics", "analytics", "business intelligence", "bi", "tableau", "power bi"],
        "ios": ["swift", "xcode", "objective-c"],
        "android": ["kotlin", "android studio", "gradle"],
        "react native": ["expo", "cross-platform mobile"],
        "mobile": ["ios", "android", "react native", "flutter", "swift", "kotlin"],
        "html": ["html5"],
        "css": ["css3", "sass", "scss", "less", "tailwind", "bootstrap"],
        "java": ["jvm", "j2ee", "jakarta"],
    }

    def skill_in_text(skill: str, text: str) -> bool:
        """Check if a skill or any of its aliases appears in the resume text."""
        skill_lower = skill.lower()
        # Direct match
        if skill_lower in text:
            return True
        # Check aliases
        for alias in SKILL_ALIASES.get(skill_lower, []):
            if alias.lower() in text:
                return True
        return False

    matched_jobs = []
    for job in db.jobs.values():
        score = sum(1 for skill in job["requirements"] if skill_in_text(skill, combined_text))
        if score > 0:
            job_copy = dict(job)
            job_copy["match_score"] = round((score / len(job["requirements"])) * 100, 1)
            matched_jobs.append(job_copy)

    matched_jobs.sort(key=lambda x: x["match_score"], reverse=True)
    print(f"DEBUG: Matched {len(matched_jobs)} jobs")
    return matched_jobs

@app.get("/api/jobs/{job_id}", response_model=models.JobOut)
async def get_job(job_id: str, current_user: dict = Depends(get_current_user)):
    job = db.db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return models.JobOut(**job)

@app.post("/api/jobs", response_model=models.JobOut)
async def create_job(job: models.JobCreate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "employer":
        raise HTTPException(status_code=403, detail="Only employers can post jobs")
    job_id = db.db.create_job(job.model_dump(), current_user["id"])
    return models.JobOut(**db.jobs[job_id])

@app.get("/api/resumes", response_model=List[models.ResumeOut])
async def get_resumes(current_user: dict = Depends(get_current_user)):
    return [models.ResumeOut(**r) for r in db.db.get_resumes(current_user["id"])]

# ── DEBUG: see what text is stored for your resumes ──────────────────────────
@app.get("/api/debug/resumes")
async def debug_resumes(current_user: dict = Depends(get_current_user)):
    resumes = db.db.get_resumes(current_user["id"])
    return [
        {
            "id": r["id"],
            "filename": r["filename"],
            "content_length": len(r.get("content", "")),
            "content_preview": r.get("content", "")[:300],
            "is_garbage": r.get("content", "").strip() in {"parsed content", ""}
                          or len(r.get("content", "").strip()) <= 50
        }
        for r in resumes
    ]

def extract_text_from_pdf(file_bytes: bytes) -> str:
    try:
        import PyPDF2
        reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
        return text
    except Exception as e:
        print(f"PDF extraction error: {e}")
        return ""

def extract_text_from_docx(file_bytes: bytes) -> str:
    try:
        from docx import Document
        doc = Document(io.BytesIO(file_bytes))
        return "\n".join([para.text for para in doc.paragraphs])
    except Exception as e:
        print(f"DOCX extraction error: {e}")
        return ""

@app.post("/api/resumes/upload", response_model=models.ResumeOut)
async def upload_resume(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    if current_user["role"] != "job_seeker":
        raise HTTPException(status_code=403, detail="Only job seekers can upload resumes")

    filename = file.filename.lower()
    if not (filename.endswith(".pdf") or filename.endswith(".docx")):
        raise HTTPException(status_code=400, detail="Only PDF and DOCX files are supported")

    file_bytes = await file.read()

    if filename.endswith(".pdf"):
        content = extract_text_from_pdf(file_bytes)
    else:
        content = extract_text_from_docx(file_bytes)

    print(f"DEBUG upload: extracted {len(content)} chars from {file.filename}")
    print(f"DEBUG upload preview: {content[:200]}")

    if not content.strip():
        raise HTTPException(
            status_code=400,
            detail="Could not extract text from the file. Make sure it is not a scanned image PDF."
        )

    resume_data = {"filename": file.filename, "content": content}
    resume_id = db.db.create_resume(resume_data, current_user["id"])
    return models.ResumeOut(**db.resumes[resume_id])

@app.post("/api/resumes", response_model=models.ResumeOut)
async def create_resume(resume: models.ResumeCreate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "job_seeker":
        raise HTTPException(status_code=403, detail="Only job seekers can upload resumes")
    resume_id = db.db.create_resume(resume.model_dump(), current_user["id"])
    return models.ResumeOut(**db.resumes[resume_id])

@app.get("/api/applications", response_model=List[models.ApplicationOut])
async def get_applications(current_user: dict = Depends(get_current_user)):
    return [
        models.ApplicationOut(**application)
        for application in db.applications.values()
        if application["user_id"] == current_user["id"]
    ]

@app.post("/api/applications", response_model=models.ApplicationOut)
async def create_application(application: models.ApplicationCreate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "job_seeker":
        raise HTTPException(status_code=403, detail="Only job seekers can apply")
    if not db.db.get_job(application.job_id):
        raise HTTPException(status_code=404, detail="Job not found")
    if not any(r["user_id"] == current_user["id"] for r in db.resumes.values()):
        raise HTTPException(status_code=400, detail="Must have a resume to apply")
    app_id = db.db.create_application(application.model_dump(), current_user["id"])
    return models.ApplicationOut(**db.applications[app_id])
