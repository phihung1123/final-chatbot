from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from pydantic import BaseModel
import tempfile, os, shutil, logging

from app.services.document_service import index_document, delete_document_from_chroma

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/index")
async def index_knowledge(
    file: UploadFile = File(...),
    document_id: str = Form(...),
    department_id: str = Form(...),
    department_code: str = Form(...)
):
    tmp_path = None
    try:
        suffix = os.path.splitext(file.filename)[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        chunk_count, collection_id = await index_document(
            file_path=tmp_path,
            document_id=document_id,
            document_name=file.filename,
            department_id=department_id,
            department_code=department_code
        )
        return {"chunk_count": chunk_count, "collection_id": collection_id, "status": "indexed"}
    except Exception as e:
        logger.error(f"Index error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.delete("/{document_id}")
async def delete_knowledge(document_id: str, department_code: str = "GENERAL"):
    try:
        await delete_document_from_chroma(document_id, department_code)
        return {"message": "Đã xóa khỏi ChromaDB"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
