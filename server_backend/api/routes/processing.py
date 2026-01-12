"""
NeuroSync Processing API Routes
================================

Handles 3D model generation using the modular pipeline.
"""

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from sqlalchemy import text
from api.dependencies import get_db
from minio import Minio
import os
import json
from pathlib import Path

router = APIRouter(prefix="/process", tags=["process"])

minio_client = Minio(
    "minio:9000",
    access_key=os.getenv("MINIO_ROOT_USER", "minioadmin"),
    secret_key=os.getenv("MINIO_ROOT_PASSWORD", "minioadmin"),
    secure=False
)

TEMP_DIR = Path("/tmp/neurosync")
TEMP_DIR.mkdir(parents=True, exist_ok=True)

ASSETS_DIR = Path("/app/assets")
OUTPUT_DIR = Path("/tmp/neurosync_output")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def process_3d_task(
    file_id: int, 
    filename: str, 
    minio_path: str, 
    user_id: str, 
    db_session_factory,
    rebuild: bool = False
):
    """
    Background task for 3D processing using modular pipeline.
    
    Steps:
    1. Download MRI from MinIO
    2. Run 4-step pipeline
    3. Upload results to MinIO
    4. Update database
    """
    print(f"\n🧠 Starting 3D Processing for {filename}...")
    print(f"   Rebuild: {rebuild}")
    
    db = db_session_factory()
    local_mri_path = None
    
    try:
        # 1. Download file from MinIO
        local_mri_path = TEMP_DIR / minio_path.replace('/', '_')
        local_mri_path.parent.mkdir(parents=True, exist_ok=True)
        minio_client.fget_object("files", minio_path, str(local_mri_path))
        print(f"   ✅ Downloaded: {local_mri_path.name}")
        
        # 2. Run modular pipeline
        from modules.mri_extraction import create_pipeline
        
        pipeline = create_pipeline(
            assets_path=str(ASSETS_DIR),
            output_path=str(OUTPUT_DIR)
        )
        
        patient_id = f"{user_id}_{file_id}"
        result = pipeline.process(
            mri_path=str(local_mri_path),
            patient_id=patient_id,
            rebuild=rebuild
        )
        
        if not result.get("success"):
            raise Exception(result.get("error", "Pipeline failed"))
        
        # 3. Upload results to MinIO
        outputs = result.get("outputs", {})
        
        # Upload labeled PLY
        labeled_ply = outputs.get("labeled_ply")
        if labeled_ply and Path(labeled_ply).exists():
            ply_minio_path = f"3d/{file_id}_labeled.ply"
            minio_client.fput_object("files", ply_minio_path, labeled_ply)
            print(f"   ✅ Uploaded: {ply_minio_path}")
        else:
            raise Exception("No labeled PLY generated")
        
        # Upload labels JSON
        labels_json = outputs.get("labels_json")
        if labels_json and Path(labels_json).exists():
            json_minio_path = f"3d/{file_id}_labels.json"
            minio_client.fput_object("files", json_minio_path, labels_json)
            print(f"   ✅ Uploaded: {json_minio_path}")
        
        # 4. Update database
        db.execute(text("""
            UPDATE files 
            SET has_3d_model = TRUE, 
                model_minio_path = :model_path
            WHERE id = :id
        """), {"model_path": ply_minio_path, "id": file_id})
        db.commit()
        
        print(f"✅ 3D processing complete for {filename}")
        
    except Exception as e:
        print(f"❌ 3D processing failed: {e}")
        import traceback
        traceback.print_exc()
        
        # Mark as failed
        try:
            db.execute(text("""
                UPDATE files SET has_3d_model = FALSE WHERE id = :id
            """), {"id": file_id})
            db.commit()
        except:
            pass
            
    finally:
        # Cleanup temp file
        try:
            if local_mri_path and local_mri_path.exists():
                local_mri_path.unlink()
        except:
            pass
        db.close()


@router.post("/create_3d/{file_id}")
async def create_3d_model(
    file_id: int, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Trigger 3D model generation for an uploaded MRI file.
    
    Pipeline Steps:
    1. MRI Data Extraction
    2. Skull Stripping
    3. Base Model Morphing
    4. Glasser Atlas Labeling
    """
    res = db.execute(text("""
        SELECT filename, minio_path, user_id 
        FROM files WHERE id = :id
    """), {"id": file_id}).fetchone()
    
    if not res:
        raise HTTPException(status_code=404, detail="File not found")
        
    filename, minio_path, user_id = res
    
    # Ensure columns exist
    try:
        db.execute(text("ALTER TABLE files ADD COLUMN IF NOT EXISTS has_3d_model BOOLEAN DEFAULT FALSE"))
        db.execute(text("ALTER TABLE files ADD COLUMN IF NOT EXISTS model_minio_path TEXT"))
        db.commit()
    except:
        db.rollback()

    from api.dependencies import SessionLocal
    background_tasks.add_task(
        process_3d_task, 
        file_id, filename, minio_path, 
        user_id or "anonymous",
        SessionLocal,
        False  # rebuild=False
    )
    
    return {
        "status": "processing_started", 
        "file_id": file_id,
        "message": "4-step pipeline started (extraction → skull strip → morphing → labeling)"
    }


@router.post("/rebuild_3d/{file_id}")
async def rebuild_3d_model(
    file_id: int, 
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    """
    Rebuild 3D model for an already-processed file.
    
    Use this to regenerate without re-uploading the MRI file.
    """
    res = db.execute(text("""
        SELECT filename, minio_path, user_id 
        FROM files WHERE id = :id
    """), {"id": file_id}).fetchone()
    
    if not res:
        raise HTTPException(status_code=404, detail="File not found")
        
    filename, minio_path, user_id = res

    # Set has_3d_model = False so UI knows it's processing
    try:
        db.execute(text("UPDATE files SET has_3d_model = FALSE WHERE id = :id"), {"id": file_id})
        db.commit()
    except Exception as e:
        print(f"Failed to reset model status: {e}")

    from api.dependencies import SessionLocal
    background_tasks.add_task(
        process_3d_task, 
        file_id, filename, minio_path, 
        user_id or "anonymous",
        SessionLocal,
        True  # rebuild=True
    )
    
    return {
        "status": "rebuild_started", 
        "file_id": file_id,
        "message": "Rebuilding 3D model with latest pipeline"
    }


@router.get("/status/{file_id}")
async def get_processing_status(file_id: int, db: Session = Depends(get_db)):
    """Get the processing status of a file."""
    res = db.execute(text("""
        SELECT has_3d_model, model_minio_path 
        FROM files WHERE id = :id
    """), {"id": file_id}).fetchone()
    
    if not res:
        raise HTTPException(status_code=404, detail="File not found")
    
    has_model, model_path = res
    
    return {
        "file_id": file_id,
        "has_3d_model": has_model or False,
        "model_path": model_path,
        "status": "completed" if has_model else "pending"
    }


@router.get("/labels/{file_id}")
async def get_model_labels(file_id: int):
    """Get Glasser Atlas labels for a 3D model."""
    labels_path = f"3d/{file_id}_labels.json"
    
    try:
        response = minio_client.get_object("files", labels_path)
        data = json.loads(response.read().decode())
        response.close()
        response.release_conn()
        return data
    except Exception:
        raise HTTPException(status_code=404, detail="Labels not found")


@router.get("/regions")
async def get_available_regions():
    """Get all available Glasser Atlas regions."""
    lookup_path = ASSETS_DIR / "glasser_lookup.json"
    
    if lookup_path.exists():
        with open(lookup_path, 'r') as f:
            return json.load(f)
    
    return {"error": "Glasser lookup not found"}
