import chromadb
from chromadb.config import Settings
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

_chroma_client = None
_embeddings = None


async def init_chroma():
    global _chroma_client, _embeddings
    try:
        # ✅ Dùng local Chroma (KHÔNG cần server)
        _chroma_client = chromadb.Client(
            Settings(
                persist_directory="./chroma_db"  # lưu DB local
            )
        )

        # test connection
        _chroma_client.heartbeat()

        # embeddings
        _embeddings = OpenAIEmbeddings(
            model=settings.EMBEDDING_MODEL,
            openai_api_key=settings.OPENAI_API_KEY
        )

        logger.info("✅ ChromaDB local initialized")

    except Exception as e:
        logger.error(f"❌ ChromaDB error: {e}")
        raise


def get_chroma_client():
    return _chroma_client


def get_embeddings():
    return _embeddings


def get_vectorstore(collection_name: str) -> Chroma:
    return Chroma(
        client=_chroma_client,
        collection_name=collection_name,
        embedding_function=_embeddings
    )


def get_department_collection(department_code: str) -> str:
    """Tên collection theo phòng ban"""
    return f"dept_{department_code.lower()}_knowledge"


def get_products_collection() -> str:
    return "products_catalog"