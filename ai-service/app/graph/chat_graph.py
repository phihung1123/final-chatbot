"""
LangGraph chatbot graph - luồng xử lý chính của chatbot nội bộ TTTN

Luồng:
1. retrieve_context: Tìm kiếm tài liệu liên quan từ ChromaDB theo phòng ban
2. retrieve_products: Nếu câu hỏi liên quan sản phẩm, tìm trong catalog
3. generate_answer: Tạo câu trả lời dựa trên context + lịch sử chat
"""

from typing import TypedDict, Annotated, List, Optional
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, AIMessage, SystemMessage
from langchain.text_splitter import RecursiveCharacterTextSplitter
import operator
import logging

from app.core.config import settings
from app.core.chroma_client import get_vectorstore, get_department_collection, get_products_collection

logger = logging.getLogger(__name__)

llm = ChatOpenAI(
    model=settings.OPENAI_MODEL,
    openai_api_key=settings.OPENAI_API_KEY,
    temperature=0.3,
    streaming=False
)


class ChatState(TypedDict):
    message: str
    department_code: str
    department_id: str
    user_id: str
    history: List[dict]
    system_prompt: str
    knowledge_context: str
    product_context: str
    sources: List[dict]
    answer: str
    tokens: int
    needs_product_search: bool


def is_product_query(message: str) -> bool:
    """Phát hiện câu hỏi về sản phẩm"""
    keywords = [
        "laptop", "linh kiện", "ram", "ssd", "ổ cứng", "cpu", "gpu", "màn hình",
        "giá", "bao nhiêu", "mua", "bán", "tồn kho", "còn hàng", "so sánh",
        "dell", "asus", "lenovo", "hp", "apple", "macbook", "acer", "samsung",
        "core i", "ryzen", "rtx", "phụ kiện", "sạc", "cáp", "chuột", "bàn phím"
    ]
    msg_lower = message.lower()
    return any(kw in msg_lower for kw in keywords)


async def retrieve_knowledge_context(state: ChatState) -> dict:
    """Node 1: Tìm tài liệu nội bộ theo phòng ban từ ChromaDB"""
    try:
        collection_name = get_department_collection(state["department_code"])
        vectorstore = get_vectorstore(collection_name)
        docs = vectorstore.similarity_search_with_score(state["message"], k=settings.TOP_K_RESULTS)

        context_parts = []
        sources = []
        for doc, score in docs:
            if score < 1.5:  # Ngưỡng relevance
                context_parts.append(doc.page_content)
                sources.append({
                    "documentId": doc.metadata.get("document_id", ""),
                    "documentName": doc.metadata.get("document_name", ""),
                    "chunk": doc.page_content[:200],
                    "score": round(float(score), 3)
                })

        return {
            "knowledge_context": "\n\n".join(context_parts) if context_parts else "",
            "sources": sources,
            "needs_product_search": is_product_query(state["message"])
        }
    except Exception as e:
        logger.error(f"Knowledge retrieval error: {e}")
        return {
            "knowledge_context": "",
            "sources": [],
            "needs_product_search": is_product_query(state["message"])
        }


async def retrieve_product_context(state: ChatState) -> dict:
    """Node 2: Tìm thông tin sản phẩm nếu cần"""
    if not state.get("needs_product_search"):
        return {"product_context": ""}

    try:
        vectorstore = get_vectorstore(get_products_collection())
        docs = vectorstore.similarity_search_with_score(state["message"], k=5)

        product_parts = []
        for doc, score in docs:
            if score < 1.8:
                product_parts.append(doc.page_content)

        return {"product_context": "\n\n".join(product_parts) if product_parts else ""}
    except Exception as e:
        logger.error(f"Product retrieval error: {e}")
        return {"product_context": ""}


async def generate_answer(state: ChatState) -> dict:
    """Node 3: Tạo câu trả lời từ LLM"""
    # Xây dựng system prompt
    base_system = state.get("system_prompt") or (
        f"Bạn là trợ lý AI nội bộ của công ty TTTN - chuyên bán laptop, linh kiện và phụ kiện máy tính. "
        f"Phòng ban: {state['department_code']}. Luôn trả lời bằng tiếng Việt, thân thiện và chính xác."
    )

    context_parts = []
    if state.get("knowledge_context"):
        context_parts.append(f"=== TÀI LIỆU NỘI BỘ ===\n{state['knowledge_context']}")
    if state.get("product_context"):
        context_parts.append(f"=== CATALOG SẢN PHẨM ===\n{state['product_context']}")

    if context_parts:
        system_content = (
            f"{base_system}\n\n"
            f"Dựa trên thông tin sau để trả lời:\n\n"
            + "\n\n".join(context_parts) +
            "\n\nNếu thông tin không đủ, hãy thành thật nói rằng bạn không có dữ liệu đó."
        )
    else:
        system_content = (
            f"{base_system}\n\n"
            "Không tìm thấy tài liệu liên quan. Hãy trả lời dựa trên kiến thức chung, "
            "và cho biết bạn không tìm thấy thông tin trong hệ thống nội bộ."
        )

    messages = [SystemMessage(content=system_content)]

    # Thêm lịch sử chat (tối đa 8 turns)
    for msg in state.get("history", [])[-8:]:
        if msg["role"] == "user":
            messages.append(HumanMessage(content=msg["content"]))
        elif msg["role"] == "assistant":
            messages.append(AIMessage(content=msg["content"]))

    messages.append(HumanMessage(content=state["message"]))

    try:
        response = await llm.ainvoke(messages)
        answer = response.content
        tokens = response.usage_metadata.get("total_tokens", 0) if hasattr(response, "usage_metadata") else 0
    except Exception as e:
        logger.error(f"LLM error: {e}")
        answer = "Xin lỗi, hệ thống AI đang gặp sự cố. Vui lòng thử lại sau."
        tokens = 0

    return {"answer": answer, "tokens": tokens}


def should_search_products(state: ChatState) -> str:
    """Conditional edge: quyết định có tìm sản phẩm không"""
    return "retrieve_products" if state.get("needs_product_search") else "generate"


def build_chat_graph():
    """Xây dựng LangGraph pipeline"""
    graph = StateGraph(ChatState)

    graph.add_node("retrieve_knowledge", retrieve_knowledge_context)
    graph.add_node("retrieve_products", retrieve_product_context)
    graph.add_node("generate", generate_answer)

    graph.set_entry_point("retrieve_knowledge")
    graph.add_conditional_edges(
        "retrieve_knowledge",
        should_search_products,
        {"retrieve_products": "retrieve_products", "generate": "generate"}
    )
    graph.add_edge("retrieve_products", "generate")
    graph.add_edge("generate", END)

    return graph.compile()


# Singleton compiled graph
_chat_graph = None


def get_chat_graph():
    global _chat_graph
    if _chat_graph is None:
        _chat_graph = build_chat_graph()
    return _chat_graph
