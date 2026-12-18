from contextlib import asynccontextmanager
import os
from logger import logger
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes.BaseAI import router as AIrouter
from routes.student import router as student_router
from routes.auth import router as auth_router
from routes.assesments import router as assesment_router
from routes.skills import router as skills_router
from routes.certifications import router as certifications_router
from routes.project import router as project_router
from routes.resume import router as resume_router
from routes.admin import router as admin_router

from models.basemodel import Base
from database.database import engine

@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="SkillSyncAI",
    description="A platform that syncs student skills, projects & certifications powered by AI.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

def _configured_cors_origins() -> list[str]:
    """Read explicit deployment origins while retaining known local/demo origins."""
    defaults = {
        "http://localhost:5173",
        "http://localhost:5175",
        "https://skillsyncai-1-dx50.onrender.com",
    }
    configured = {
        origin.strip().rstrip("/")
        for origin in os.getenv("CORS_ORIGINS", "").split(",")
        if origin.strip()
    }
    # Wildcard origins are deliberately ignored because credentialed requests
    # are enabled and must be restricted to explicit trusted origins.
    configured.discard("*")
    return sorted(defaults | configured)


cors_origins = _configured_cors_origins()

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["health"])
def root():
    logger.info("Home endpoint accessed")
    return {"message": "Welcome to SkillSyncAI API 🚀", "docs": "/docs"}


app.include_router(auth_router,           prefix="/auth",           tags=["Auth"])
app.include_router(AIrouter,              prefix="/ai",             tags=["AI"])
app.include_router(student_router,        prefix="/students",       tags=["Students"])
app.include_router(skills_router,         prefix="/skills",         tags=["Skills"])
app.include_router(certifications_router, prefix="/certifications", tags=["Certifications"])
app.include_router(project_router,        prefix="/projects",       tags=["Projects & Resumes"])
app.include_router(resume_router,         prefix="/resume",         tags=["Resumes"])
app.include_router(assesment_router,      prefix="/assesment",      tags=["assesment"])
app.include_router(admin_router,          prefix="/admin",          tags=["Admin"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)