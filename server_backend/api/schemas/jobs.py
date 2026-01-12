from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime

class JobBase(BaseModel):
    study_id: str
    pipeline_name: str = "mri_pipeline"

class JobCreate(JobBase):
    pass

class Job(JobBase):
    id: str
    status: str
    current_stage: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    error: Optional[str] = None

    class Config:
        from_attributes = True
