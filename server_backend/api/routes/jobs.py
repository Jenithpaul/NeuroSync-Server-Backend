from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from redis import Redis
from api.dependencies import get_db, get_redis
from api.schemas.jobs import Job, JobCreate
from api.services.job_service import JobService

router = APIRouter(prefix="/jobs", tags=["Jobs"])

@router.post("/", response_model=Job)
def create_job(job: JobCreate, db: Session = Depends(get_db), redis_client: Redis = Depends(get_redis)):
    service = JobService(db, redis_client)
    return service.create_job(job)

@router.get("/{job_id}", response_model=Job)
def get_job_status(job_id: str, db: Session = Depends(get_db), redis_client: Redis = Depends(get_redis)):
    service = JobService(db, redis_client)
    job = service.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
