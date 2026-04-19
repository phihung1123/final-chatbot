from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from app.api import chat, knowledge, products, health
from app.core.config import settings
from app.core.chroma_client import init_chroma

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(" AI Service khởi động...")
    await init_chroma()
    logger.info(" ChromaDB đã kết nối")
    yield
    logger.info(" AI Service tắt")


app = FastAPI(
    title="TTTN AI Service",
    description="AI Service sử dụng LangGraph + Chroma cho chatbot nội bộ",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api")
app.include_router(chat.router, prefix="/api/chat")
app.include_router(knowledge.router, prefix="/api/knowledge")
app.include_router(products.router, prefix="/api/products")
