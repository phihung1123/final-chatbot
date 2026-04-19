from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import logging

from app.graph.chat_graph import get_chat_graph

logger = logging.getLogger(__name__)
router = APIRouter()


class HistoryMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    message: str
    session_id: str
    department_code: str
    department_id: str
    user_id: str
    history: List[HistoryMessage] = []
    system_prompt: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    sources: List[dict] = []
    tokens: int = 0
    session_id: str


@router.post("", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """Endpoint chat chính - chạy qua LangGraph pipeline"""
    try:
        graph = get_chat_graph()

        initial_state = {
            "message": req.message,
            "department_code": req.department_code,
            "department_id": req.department_id,
            "user_id": req.user_id,
            "history": [m.dict() for m in req.history],
            "system_prompt": req.system_prompt or "",
            "knowledge_context": "",
            "product_context": "",
            "sources": [],
            "answer": "",
            "tokens": 0,
            "needs_product_search": False
        }

        result = await graph.ainvoke(initial_state)

        return ChatResponse(
            answer=result["answer"],
            sources=result.get("sources", []),
            tokens=result.get("tokens", 0),
            session_id=req.session_id
        )

    except Exception as e:
        logger.error(f"Chat error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Lỗi AI service: {str(e)}")
