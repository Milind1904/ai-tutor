import os
import uuid
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, BackgroundTasks, status
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.base import get_db
from app.db import models
from app.api.deps import get_current_user
from app.services.document_tasks import process_document_for_ai

UPLOAD_DIR = "uploads/documents"
os.makedirs(UPLOAD_DIR, exist_ok=True)

router = APIRouter()


class DocumentResponse(BaseModel):
    id: str
    title: str
    file_type: str
    course_id: Optional[str]
    chroma_key: str
    status: str

    class Config:
        from_attributes = True


@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str = Form(...),
    course_id: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")

    ext = (file.filename or "").rsplit(".", 1)[-1].lower()
    if ext not in ("pdf", "ppt", "pptx"):
        raise HTTPException(status_code=400, detail="Only PDF, PPT, PPTX files accepted")

    doc_id = uuid.uuid4()
    filename = f"{doc_id}.{ext}"
    file_path = os.path.join(UPLOAD_DIR, filename)

    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)

    doc = models.Document(
        id=doc_id,
        title=title,
        file_path=file_path,
        file_type=ext,
        course_id=uuid.UUID(course_id) if course_id else None,
        chroma_key=f"doc_{doc_id}",
        status="processing",
        uploaded_by=current_user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    background_tasks.add_task(process_document_for_ai, str(doc_id), file_path, ext)

    return {
        "id": str(doc.id),
        "title": doc.title,
        "file_type": doc.file_type,
        "course_id": str(doc.course_id) if doc.course_id else None,
        "chroma_key": doc.chroma_key,
        "status": doc.status,
    }


@router.get("/", response_model=List[DocumentResponse])
def list_documents(
    course_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    q = db.query(models.Document)
    if course_id:
        q = q.filter(models.Document.course_id == uuid.UUID(course_id))
    else:
        q = q.filter(models.Document.course_id.is_(None))
    docs = q.all()
    return [
        {
            "id": str(d.id),
            "title": d.title,
            "file_type": d.file_type,
            "course_id": str(d.course_id) if d.course_id else None,
            "chroma_key": d.chroma_key,
            "status": d.status,
        }
        for d in docs
    ]


@router.get("/{doc_id}", response_model=DocumentResponse)
def get_document(
    doc_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "id": str(doc.id),
        "title": doc.title,
        "file_type": doc.file_type,
        "course_id": str(doc.course_id) if doc.course_id else None,
        "chroma_key": doc.chroma_key,
        "status": doc.status,
    }


@router.delete("/{doc_id}", status_code=204)
def delete_document(
    doc_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin only")

    doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete from ChromaDB
    try:
        import chromadb
        client = chromadb.PersistentClient(path="./chroma_data")
        col = client.get_collection("lecture_transcripts")
        ids = col.get(where={"session_id": doc.chroma_key})["ids"]
        if ids:
            col.delete(ids=ids)
    except Exception:
        pass

    # Delete file from disk
    try:
        os.remove(doc.file_path)
    except FileNotFoundError:
        pass

    db.delete(doc)
    db.commit()
    return Response(status_code=204)
