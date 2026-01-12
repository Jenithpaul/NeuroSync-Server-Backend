from sqlalchemy.orm import Session
from api.schemas.mri import MRIStudyCreate, MRIStudy
from typing import List
from datetime import datetime

# Mock generic DB wrapper for now, would be SQLAlchemy models in real impl
class MRIService:
    def __init__(self, db: Session):
        self.db = db

    def list_studies(self) -> List[MRIStudy]:
        # Implement actual DB query
        return []

    def register_study(self, study: MRIStudyCreate):
        # Implement insert
        return MRIStudy(id=1, created_at=datetime.now(), **study.dict())
    
    def get_study(self, study_id: str):
        # Implement get
        return None
