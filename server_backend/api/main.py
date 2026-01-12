from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routes import mri, jobs
from config.settings import get_settings

settings = get_settings()

app = FastAPI(title=settings.APP_NAME)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for dev make sure to restrict in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(mri.router)
app.include_router(jobs.router)
from api.routes import files
app.include_router(files.router)
from api.routes import processing
app.include_router(processing.router)

@app.get("/health")
def health_check():
    return {"status": "ok", "version": "1.0.0"}
