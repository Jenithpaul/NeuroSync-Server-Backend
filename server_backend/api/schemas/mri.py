from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class MRIStudyBase(BaseModel):
    patient_id: str
    study_id: str
    modality: str = "T1w"
    file_path: str

class MRIStudyCreate(MRIStudyBase):
    pass

class MRIStudy(MRIStudyBase):
    id: int
    created_at: datetime
    is_processed: bool = False
    
    class Config:
        from_attributes = True
