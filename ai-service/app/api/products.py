from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import logging

from app.services.document_service import index_product
from app.core.chroma_client import get_vectorstore, get_products_collection

logger = logging.getLogger(__name__)
router = APIRouter()


class ProductIndexRequest(BaseModel):
    product_id: str
    name: str
    category: str
    brand: str
    description: Optional[str] = ""
    price: float
    specifications: Optional[Dict[str, Any]] = {}


@router.post("/index")
async def index_product_endpoint(req: ProductIndexRequest):
    try:
        await index_product(req.dict())
        return {"status": "indexed", "product_id": req.product_id}
    except Exception as e:
        logger.error(f"Product index error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/search")
async def search_products(q: str, limit: int = 10):
    try:
        vectorstore = get_vectorstore(get_products_collection())
        docs = vectorstore.similarity_search_with_score(q, k=limit)
        results = []
        for doc, score in docs:
            if score < 2.0:
                results.append({
                    "content": doc.page_content,
                    "metadata": doc.metadata,
                    "score": round(float(score), 3)
                })
        return {"results": results, "query": q}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
