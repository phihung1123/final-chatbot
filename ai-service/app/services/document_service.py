"""
Service xử lý và index tài liệu vào ChromaDB
Hỗ trợ: PDF, DOCX, TXT, XLSX, CSV, MD
"""

import os
import logging
from pathlib import Path
from typing import List, Tuple

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document

from app.core.config import settings
from app.core.chroma_client import get_vectorstore, get_department_collection

logger = logging.getLogger(__name__)


def extract_text_from_pdf(file_path: str) -> str:
    """Trích xuất text từ PDF"""
    from pypdf import PdfReader
    reader = PdfReader(file_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    return text


def extract_text_from_docx(file_path: str) -> str:
    """Trích xuất text từ DOCX"""
    from docx import Document as DocxDocument
    doc = DocxDocument(file_path)
    return "\n".join([p.text for p in doc.paragraphs if p.text.strip()])


def extract_text_from_xlsx(file_path: str) -> str:
    """Trích xuất text từ XLSX"""
    import openpyxl
    wb = openpyxl.load_workbook(file_path)
    text_parts = []
    for sheet in wb.sheetnames:
        ws = wb[sheet]
        text_parts.append(f"Sheet: {sheet}")
        for row in ws.iter_rows(values_only=True):
            row_text = " | ".join([str(c) for c in row if c is not None])
            if row_text.strip():
                text_parts.append(row_text)
    return "\n".join(text_parts)


def extract_text_from_csv(file_path: str) -> str:
    import csv
    rows = []
    with open(file_path, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        for row in reader:
            rows.append(" | ".join(row))
    return "\n".join(rows)


def extract_text(file_path: str) -> str:
    """Tự động detect và extract text"""
    ext = Path(file_path).suffix.lower()
    extractors = {
        ".pdf": extract_text_from_pdf,
        ".docx": extract_text_from_docx,
        ".xlsx": extract_text_from_xlsx,
        ".xls": extract_text_from_xlsx,
        ".csv": extract_text_from_csv,
        ".txt": lambda p: open(p, "r", encoding="utf-8").read(),
        ".md": lambda p: open(p, "r", encoding="utf-8").read(),
    }
    extractor = extractors.get(ext)
    if not extractor:
        raise ValueError(f"Định dạng '{ext}' không được hỗ trợ")
    return extractor(file_path)


async def index_document(
    file_path: str,
    document_id: str,
    document_name: str,
    department_id: str,
    department_code: str
) -> Tuple[int, str]:
    """
    Index tài liệu vào ChromaDB
    Returns: (số chunk, collection_name)
    """
    logger.info(f"📄 Indexing document: {document_name} cho phòng ban {department_code}")

    # Extract text
    text = extract_text(file_path)
    if not text.strip():
        raise ValueError("File không có nội dung")

    # Chunk text
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
        separators=["\n\n", "\n", ".", "!", "?", " ", ""]
    )
    chunks = splitter.split_text(text)
    logger.info(f" Chia thành {len(chunks)} chunks")

    # Tạo Documents với metadata
    docs = [
        Document(
            page_content=chunk,
            metadata={
                "document_id": document_id,
                "document_name": document_name,
                "department_id": department_id,
                "department_code": department_code,
                "chunk_index": i,
                "source": file_path
            }
        )
        for i, chunk in enumerate(chunks)
    ]

    # Xóa chunks cũ của document này nếu có
    collection_name = get_department_collection(department_code)
    vectorstore = get_vectorstore(collection_name)

    try:
        # Xóa docs cũ theo document_id
        existing = vectorstore._collection.get(where={"document_id": document_id})
        if existing["ids"]:
            vectorstore._collection.delete(ids=existing["ids"])
            logger.info(f"🗑️ Đã xóa {len(existing['ids'])} chunks cũ")
    except Exception as e:
        logger.warning(f"Không thể xóa chunks cũ: {e}")

    # Add documents
    vectorstore.add_documents(docs)
    logger.info(f"✅ Đã index {len(docs)} chunks vào collection '{collection_name}'")

    return len(docs), collection_name


async def delete_document_from_chroma(document_id: str, department_code: str):
    """Xóa tài liệu khỏi ChromaDB"""
    try:
        collection_name = get_department_collection(department_code)
        vectorstore = get_vectorstore(collection_name)
        existing = vectorstore._collection.get(where={"document_id": document_id})
        if existing["ids"]:
            vectorstore._collection.delete(ids=existing["ids"])
            logger.info(f"✅ Đã xóa {len(existing['ids'])} chunks của document {document_id}")
    except Exception as e:
        logger.error(f"Lỗi xóa document khỏi Chroma: {e}")


async def index_product(product_data: dict):
    """Index sản phẩm vào Chroma"""
    from app.core.chroma_client import get_products_collection
    
    text = (
        f"Tên sản phẩm: {product_data['name']}\n"
        f"Danh mục: {product_data['category']}\n"
        f"Thương hiệu: {product_data['brand']}\n"
        f"Giá: {product_data['price']:,.0f} VNĐ\n"
        f"Mô tả: {product_data.get('description', '')}\n"
        f"Thông số kỹ thuật: {product_data.get('specifications', {})}"
    )

    doc = Document(
        page_content=text,
        metadata={
            "product_id": product_data["product_id"],
            "name": product_data["name"],
            "category": product_data["category"],
            "brand": product_data["brand"],
            "price": product_data["price"]
        }
    )

    vectorstore = get_vectorstore(get_products_collection())
    try:
        existing = vectorstore._collection.get(where={"product_id": product_data["product_id"]})
        if existing["ids"]:
            vectorstore._collection.delete(ids=existing["ids"])
    except Exception:
        pass

    vectorstore.add_documents([doc])
    logger.info(f"✅ Đã index sản phẩm: {product_data['name']}")
