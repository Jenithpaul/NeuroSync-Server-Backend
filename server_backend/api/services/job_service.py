import json
import uuid
from datetime import datetime
from sqlalchemy.orm import Session
from redis import Redis
from api.schemas.jobs import JobCreate, Job
from config.constants import JOB_EVENTS_CHANNEL

class JobService:
    def __init__(self, db: Session, redis_client: Redis):
        self.db = db
        self.redis = redis_client

    def _init_db(self):
        from sqlalchemy import text
        try:
            self.db.execute(text("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    study_id TEXT,
                    pipeline_name TEXT,
                    status TEXT,
                    created_at TIMESTAMP,
                    updated_at TIMESTAMP
                )
            """))
            self.db.commit()
        except Exception as e:
            print(f"Error initializing jobs table: {e}")
            self.db.rollback()

    def create_job(self, job_in: JobCreate) -> Job:
        self._init_db()
        
        job_id = str(uuid.uuid4())
        now = datetime.now()
        
        # 1. Create DB Record
        from sqlalchemy import text
        try:
             self.db.execute(text("""
                INSERT INTO jobs (id, study_id, pipeline_name, status, created_at, updated_at)
                VALUES (:id, :study_id, :pipeline_name, :status, :created_at, :updated_at)
            """), {
                "id": job_id,
                "study_id": str(job_in.study_id),
                "pipeline_name": job_in.pipeline_name,
                "status": "PENDING",
                "created_at": now,
                "updated_at": now
            })
             self.db.commit()
        except Exception as e:
            print(f"Failed to insert job: {e}")
            self.db.rollback()
            raise e

        # 2. Publish Event
        event = {
            "type": "JOB_CREATED",
            "job_id": job_id,
            "pipeline": job_in.pipeline_name,
            "payload": {
                "study_id": job_in.study_id
            }
        }
        self.redis.publish(JOB_EVENTS_CHANNEL, json.dumps(event))
        
        return Job(
            id=job_id,
            study_id=job_in.study_id,
            pipeline_name=job_in.pipeline_name,
            status="PENDING",
            created_at=now,
            updated_at=now
        )

    def get_job(self, job_id: str):
        self._init_db()
        from sqlalchemy import text
        try:
            result = self.db.execute(text("""
                SELECT id, study_id, pipeline_name, status, created_at, updated_at
                FROM jobs WHERE id = :id
            """), {"id": job_id}).fetchone()
            
            if not result:
                return None
                
            return Job(
                id=result[0],
                study_id=result[1],
                pipeline_name=result[2],
                status=result[3],
                created_at=result[4],
                updated_at=result[5]
            )
        except Exception as e:
            print(f"Error fetching job: {e}")
            return None
