from fastapi import APIRouter, Depends, HTTPException
from typing import List
from sqlalchemy.orm import Session
from api.dependencies import get_db
from api.schemas.mri import MRIStudy, MRIStudyCreate
from api.services.mri_service import MRIService

router = APIRouter(prefix="/mri", tags=["MRI"])

@router.get("/", response_model=List[MRIStudy])
def list_studies(db: Session = Depends(get_db)):
    service = MRIService(db)
    return service.list_studies()

@router.post("/", response_model=MRIStudy)
def register_study(study: MRIStudyCreate, db: Session = Depends(get_db)):
    service = MRIService(db)
    return service.register_study(study)
