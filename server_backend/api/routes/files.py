from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Header
from sqlalchemy.orm import Session
from sqlalchemy import text
from api.dependencies import get_db
from minio import Minio
from pathlib import Path
import os
import uuid
import io
import json

router = APIRouter(prefix="/files", tags=["files"])

# MinIO Client
# Note: In docker-compose, service name is 'minio'. 
# Access key/Secret should match docker-compose environment variables.
# MinIO Client
# Note: In docker-compose, service name is 'minio'. 
# Access key/Secret should match docker-compose environment variables.
minio_host = os.getenv("MINIO_HOST", "localhost")
minio_client = Minio(
    f"{minio_host}:9000",
    access_key=os.getenv("MINIO_ROOT_USER", "minioadmin"),
    secret_key=os.getenv("MINIO_ROOT_PASSWORD", "minioadmin"),
    secure=False
)

# Ensure bucket exists
try:
    if not minio_client.bucket_exists("files"):
        minio_client.make_bucket("files")
except Exception as e:
    print(f"Warning: MinIO connection failed or bucket check failed: {e}")

def init_db(db: Session):
    try:
        db.execute(text("""
            CREATE TABLE IF NOT EXISTS files (
                id SERIAL PRIMARY KEY,
                filename TEXT,
                size INT,
                content_type TEXT,
                minio_path TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        # Migration for user_id
        try:
             db.execute(text("ALTER TABLE files ADD COLUMN IF NOT EXISTS user_id TEXT"))
        except:
             pass
        try:
             db.execute(text("ALTER TABLE files ADD COLUMN IF NOT EXISTS has_3d_model BOOLEAN DEFAULT FALSE"))
             db.execute(text("ALTER TABLE files ADD COLUMN IF NOT EXISTS model_minio_path TEXT"))
        except:
             pass
        db.commit()
    except Exception as e:
        print(f"DB Init failed: {e}")
        db.rollback()

@router.get("/internal/model")
async def get_internal_model():
    """Serve the static internal structures PLY model."""
    from fastapi.responses import FileResponse
    import os
    
    # Path inside the container
    internal_path = Path("/app/assets/base_models/internal_structures.ply")
    
    print(f"Internal Model Request. Looking at: {internal_path}")
    
    if not internal_path.exists():
        print(f"❌ Internal model NOT FOUND at {internal_path}")
        # List dir to debug
        try:
            parent = internal_path.parent
            print(f"Contents of {parent}: {list(parent.glob('*'))}")
        except Exception as e:
            print(f"Could not list parent: {e}")
            
        raise HTTPException(status_code=404, detail="Internal structures model not found")
        
    print(f"✅ Serving internal model from {internal_path}")
    return FileResponse(str(internal_path), media_type="application/octet-stream")


@router.get("/internal/complete_brain")
async def get_complete_brain_model():
    """Serve the static complete brain PLY model for demo."""
    from fastapi.responses import FileResponse
    import os
    
    # Path inside the container
    model_path = Path("/app/assets/base_models/complete_brain.ply")
    
    print(f"Demo Model Request. Looking at: {model_path}")
    
    if not model_path.exists():
        print(f"❌ Demo model NOT FOUND at {model_path}")
        raise HTTPException(status_code=404, detail="Complete brain model not found")
        
    print(f"✅ Serving demo model from {model_path}")
    return FileResponse(str(model_path), media_type="application/octet-stream")


@router.post("/upload")
async def upload_file(
    file: UploadFile = File(...), 
    user_id: str = Header(None, alias="X-User-ID"),
    db: Session = Depends(get_db)
):
    init_db(db)
    
    try:
        # Read content
        content = await file.read()
        size = len(content)
        file_id = str(uuid.uuid4())
        minio_path = f"{file_id}-{file.filename}"
        
        # Upload to MinIO
        try:
             minio_client.put_object(
                "files",
                minio_path,
                io.BytesIO(content),
                size,
                content_type=file.content_type
            )
        except Exception as e:
            print(f"❌ MinIO Upload Failed: {e}")
            raise HTTPException(status_code=500, detail=f"Storage Error: {str(e)}")
        
        # Save to DB and get ID
        result = db.execute(text("""
            INSERT INTO files (filename, size, content_type, minio_path, user_id)
            VALUES (:filename, :size, :content_type, :minio_path, :user_id)
            RETURNING id
        """), {
            "filename": file.filename,
            "size": size,
            "content_type": file.content_type,
            "minio_path": minio_path,
            "user_id": user_id or "anonymous"
        })
        file_id_db = result.fetchone()[0]
        db.commit()
        
        return {"status": "success", "filename": file.filename, "id": file_id_db}
    except Exception as e:
        print(f"Upload failed: {e}")
        # Improve detail
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/list")
def list_files(
    user_id: str = Header(None, alias="X-User-ID"),
    db: Session = Depends(get_db)
):
    init_db(db)
    try:
        # Filter by user_id if provided (for test user isolation)
        if user_id:
            query = text("""
                SELECT id, filename, size, content_type, minio_path, created_at, has_3d_model 
                FROM files 
                WHERE user_id = :user_id 
                ORDER BY created_at DESC
            """)
            result = db.execute(query, {"user_id": user_id})
        else:
            # Fallback for older files or admin view
            query = text("""
                SELECT id, filename, size, content_type, minio_path, created_at, has_3d_model 
                FROM files 
                ORDER BY created_at DESC
            """)
            result = db.execute(query)

        files = []
        for row in result:
            files.append({
                "id": row[0],
                "filename": row[1],
                "size": row[2],
                "content_type": row[3],
                "minio_path": row[4],
                "created_at": str(row[5]),
                "has_3d_model": row[6] if len(row) > 6 else False
            })
        return files
    except Exception as e:
        print(f"List failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{file_id}/model")
async def get_3d_model(file_id: int, db: Session = Depends(get_db)):
    # Get user access check here if needed, skipping for prototype speed
    res = db.execute(text("SELECT model_minio_path FROM files WHERE id = :id"), {"id": file_id}).fetchone()
    
    if not res or not res[0]:
        raise HTTPException(status_code=404, detail="Model not found")
        
    minio_path = res[0]
    
    try:
        # Get stream
        response = minio_client.get_object("files", minio_path)
        
        # Generator to stream
        def iterfile():
            try:
                for data in response.stream(32*1024):
                    yield data
            finally:
                response.close()
                response.release_conn()

        from fastapi.responses import StreamingResponse
        return StreamingResponse(iterfile(), media_type="application/octet-stream")
        
    except Exception as e:
        print(f"Failed to retrieve model: {e}")
        raise HTTPException(status_code=500, detail="Could not retrieve model file")

@router.get("/{file_id}/metadata")
async def get_model_metadata(file_id: int, db: Session = Depends(get_db)):
    """Fetch metadata (legend) for the trained model."""
    res = db.execute(text("SELECT model_minio_path FROM files WHERE id = :id"), {"id": file_id}).fetchone()
    
    if not res or not res[0]:
        raise HTTPException(status_code=404, detail="Model info not found")
        
    minio_path = res[0]
    # Assume JSON is stored next to PLY
    json_path = minio_path.replace('.ply', '.json')
    
    try:
        response = minio_client.get_object("files", json_path)
        data = json.load(response)
        response.close()
        response.release_conn()
        return data
    except Exception as e:
        print(f"Metadata not found for {minio_path}: {e}")
        # Return default if missing, so frontend doesn't break
        return {
            "atlas": "Default",
            "regions": {
                "1": {"name": "Left Hemisphere", "color": [90, 130, 200]},
                "2": {"name": "Right Hemisphere", "color": [200, 110, 100]}
            }
        }



