import os
import re
from pypdf import PdfReader
from app.db import get_connection


def extract_text(file_path: str, filename: str):
    ext = os.path.splitext(filename)[1].lower()
    if ext == ".pdf":
        return extract_pdf(file_path)
    if ext == ".docx":
        return extract_docx(file_path)
    with open(file_path, "r", encoding="utf-8") as f:
        return [(1, f.read())]


def extract_pdf(file_path: str):
    reader = PdfReader(file_path)
    pages = []
    for i, page in enumerate(reader.pages, 1):
        text = page.extract_text()
        if text:
            pages.append((i, text))
    return pages


def extract_docx(file_path: str):
    from docx import Document
    doc = Document(file_path)
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return [(1, text)] if text else []


def chunk_text(text: str, page: int, size: int = 500):
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    if len(text) <= size:
        return [(page, text)]
    chunks = []
    for i in range(0, len(text), size):
        chunks.append((page, text[i : i + size]))
    return chunks


def ingest_file(file_path: str, filename: str, scope_id: str = None):
    pages = extract_text(file_path, filename)
    total_pages = len(pages)
    full_text = "\n".join(text for _, text in pages)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO documents (filename, full_text, scope_id) VALUES (%s, %s, %s)", (filename, full_text, scope_id))
    doc_id = cur.lastrowid
    count = 0
    for page_num, text in pages:
        for _, chunk in chunk_text(text, page_num):
            cur.execute(
                "INSERT INTO chunks (document_id, page_number, content, scope_id) VALUES (%s, %s, %s, %s)",
                (doc_id, page_num, chunk, scope_id),
            )
            count += 1
    conn.commit()
    cur.close()
    conn.close()
    return total_pages, count
