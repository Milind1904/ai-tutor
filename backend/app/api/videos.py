import os
import shutil
import uuid
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status, Request, BackgroundTasks
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session as DBSession
from app.database.base import get_db
from app.db import models
from app.api.deps import get_current_user
from app.services.ai_tasks import process_video_for_ai
import os
from fastapi import Request, HTTPException
from fastapi.responses import StreamingResponse

router = APIRouter()

# Define where videos will be stored on the server
UPLOAD_DIR = "uploads/videos"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/upload")
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user),
    db: DBSession = Depends(get_db)
):
    """
    Securely uploads a video, ensures the user is an admin, and triggers AI ingestion.
    """
    # 1. Security Check: Only admins can upload content
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, 
            detail="Not authorized to upload videos. Admin access required."
        )

    # 2. File Validation: Ensure it is actually a video
    if not file.content_type.startswith("video/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Invalid file type. Please upload a video."
        )

    # 3. Generate a safe, unique filename using UUID
    file_extension = file.filename.split(".")[-1]
    unique_filename = f"{uuid.uuid4()}.{file_extension}"
    file_path = os.path.join(UPLOAD_DIR, unique_filename)

    # 4. Save the video to the local disk
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, 
            detail=f"Could not save file: {str(e)}"
        )

    # 5. Trigger the AI background task
    background_tasks.add_task(process_video_for_ai, unique_filename, file_path)

    # 6. Return success immediately while AI processes in the background
    return {
        "message": "Video uploaded successfully. AI is processing it in the background.",
        "filename": unique_filename,
        "saved_path": file_path
    }


@router.get("/stream/{filename}")
def stream_video(filename: str, request: Request): 
    # NOTE: If you have a Depends(get_current_user) here, REMOVE it temporarily!
    
    video_path = f"uploads/videos/{filename}" 
    
    if not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="Video not found")
        
    file_size = os.path.getsize(video_path)
    range_header = request.headers.get("range")
    
    if range_header:
        # Browser says: "Give me this specific chunk"
        start_str = range_header.replace("bytes=", "").split("-")[0]
        start = int(start_str) if start_str else 0
        # Serve 2MB chunks for smooth browser buffering
        end = min(start + (2 * 1024 * 1024) - 1, file_size - 1)
        status_code = 206
    else:
        # Browser didn't ask for a chunk. Tell it the REAL full size.
        start = 0
        end = file_size - 1
        status_code = 200
        
    content_length = (end - start) + 1
    
    # Safely yield the file in tiny 64KB pieces to protect RAM
    def iterfile():
        with open(video_path, "rb") as f:
            f.seek(start)
            remaining = content_length
            while remaining > 0:
                data = f.read(min(65536, remaining))
                if not data:
                    break
                yield data
                remaining -= len(data)
                
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(content_length),
        "Content-Type": "video/mp4",
    }
    
    if status_code == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"
        
    return StreamingResponse(
        iterfile(), 
        status_code=status_code, 
        headers=headers
    )
    
    # 3. Create a generator that reads the file chunk by chunk
    def file_iterator(file_path, offset, bytes_to_read):
        with open(file_path, "rb") as f:
            f.seek(offset)
            bytes_read = 0
            while bytes_read < bytes_to_read:
                # Read in 1MB chunks to save server RAM
                chunk = f.read(min(1024 * 1024, bytes_to_read - bytes_read))
                if not chunk:
                    break
                bytes_read += len(chunk)
                yield chunk

    # 4. Set the exact headers the browser needs to understand the stream
    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(chunk_size),
        "Content-Type": "video/mp4",
    }
    
    return StreamingResponse(
        file_iterator(video_path, start, chunk_size), 
        status_code=status_code, 
        headers=headers
    )