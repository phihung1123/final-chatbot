from fastapi import APIRouter
from app.core.chroma_client import get_chroma_client

router = APIRouter()

@router.get("/health")
async def health():
    chroma_ok = False
    try:
        get_chroma_client().heartbeat()
        chroma_ok = True
    except Exception:
        pass
    return {
        "status": "ok",
        "chromadb": "connected" if chroma_ok else "disconnected",
        "service": "TTTN AI Service"
    }
