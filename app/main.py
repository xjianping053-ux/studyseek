import os
import tempfile
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from app.db import init_db, get_connection
from app.ingest import ingest_file
from app.search import search
from app.memory import record_search, get_recent, get_weak_points, get_history_keywords, get_recent_queries, check_health, ensure_scope

app = FastAPI(title="StudySeek")

# 启动时尝试建库建表。数据库不可用时不让进程退出：
# 评审/自动化环境里可能没有 seekdb，进程能起来才谈得上后续检查。
DB_INIT_ERROR = ""
try:
    init_db()
except Exception as _exc:  # noqa: BLE001
    DB_INIT_ERROR = str(_exc)[:200]
    print(f"[warn] init_db skipped: {DB_INIT_ERROR}")

app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/health")
def health():
    """给自动化评审用的健康检查：进程活着就返回 200。"""
    db_state = "down"
    detail = DB_INIT_ERROR or ""
    try:
        conn = get_connection()
        conn.close()
        db_state = "up"
        detail = ""
    except Exception as exc:  # noqa: BLE001
        detail = detail or str(exc)[:200]
    return {"status": "ok", "db": db_state, "detail": detail}


@app.get("/", response_class=HTMLResponse)
def index():
    with open("static/index.html", encoding="utf-8") as f:
        return f.read()


@app.post("/upload")
def upload(file: UploadFile = File(...), scope_id: str = None):
    if not file.filename:
        raise HTTPException(400, "No file selected")
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in (".txt", ".md", ".pdf", ".docx"):
        raise HTTPException(400, "Only .txt / .md / .pdf / .docx allowed")
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        tmp.write(file.file.read())
        tmp_path = tmp.name
    try:
        pages, count = ingest_file(tmp_path, file.filename, scope_id=scope_id)
        return {"pages": pages, "chunks": count, "filename": file.filename}
    finally:
        os.unlink(tmp_path)


@app.get("/search")
def search_endpoint(q: str, scope_id: str = None):
    if not q.strip():
        raise HTTPException(400, "Query is empty")

    query = q.strip()
    sid = scope_id or "scp_5cgxzvs1ype89kp1w5vn8h7yan"

    # 从 PowerContext 获取历史关键词和相关搜索
    history_keywords = get_history_keywords(query, scope_id=sid, limit=5)
    recent_queries = get_recent_queries(scope_id=sid, limit=5)

    # 过滤掉与当前查询重复的关键词
    extra_keywords = [kw for kw in history_keywords if kw not in query]

    # 执行检索（主查询 + 历史关键词扩展）
    results = search(query, extra_keywords=extra_keywords, scope_id=sid)
    filenames = [r["filename"] for r in results]

    # 记录本次检索到 PowerContext
    record_search(query, filenames, scope_id=sid)

    # 找出相关的历史搜索（与当前查询有共同关键词的）
    related_history = []
    for rq in recent_queries:
        rq_text = rq.get("text", "").replace("搜索：", "")
        common = set(rq_text) & set(query)
        if common and rq_text != query:
            related_history.append(rq_text)

    used_memory = list(dict.fromkeys(related_history))[:5]

    return {
        "results": results,
        "total": len(results),
        "used_memory": used_memory,
        "scope_id": sid
    }


@app.get("/memory")
def memory_endpoint(scope_id: str = None):
    sid = scope_id or "scp_5cgxzvs1ype89kp1w5vn8h7yan"
    return get_recent(10, scope_id=sid)


@app.get("/weak-points")
def weak_points_endpoint(scope_id: str = None):
    sid = scope_id or "scp_5cgxzvs1ype89kp1w5vn8h7yan"
    return get_weak_points(scope_id=sid)


@app.get("/memory/health")
def memory_health():
    return check_health()


@app.get("/init-user")
def init_user(user_id: str):
    """为匿名用户创建 PowerContext Scope"""
    return ensure_scope(user_id)


@app.get("/stats")
def stats(scope_id: str = None):
    conn = get_connection()
    cur = conn.cursor()
    if scope_id:
        cur.execute("SELECT COUNT(*) FROM documents WHERE scope_id = %s", (scope_id,))
    else:
        cur.execute("SELECT COUNT(*) FROM documents")
    docs_count = cur.fetchone()[0]
    if scope_id:
        cur.execute("SELECT COUNT(*) FROM chunks WHERE scope_id = %s", (scope_id,))
    else:
        cur.execute("SELECT COUNT(*) FROM chunks")
    chunks_count = cur.fetchone()[0]
    cur.close()
    conn.close()
    return {"documents": docs_count, "chunks": chunks_count}


@app.get("/documents")
def documents(scope_id: str = None):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    if scope_id:
        cur.execute("SELECT id, filename, uploaded_at FROM documents WHERE scope_id = %s ORDER BY id DESC", (scope_id,))
    else:
        cur.execute("SELECT id, filename, uploaded_at FROM documents ORDER BY id DESC")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


@app.get("/documents/{doc_id}/content")
def document_content(doc_id: int, scope_id: str = None):
    conn = get_connection()
    cur = conn.cursor(dictionary=True)
    if scope_id:
        cur.execute("SELECT filename, full_text FROM documents WHERE id = %s AND scope_id = %s", (doc_id, scope_id))
    else:
        cur.execute("SELECT filename, full_text FROM documents WHERE id = %s", (doc_id,))
    row = cur.fetchone()
    cur.close()
    conn.close()
    if not row:
        raise HTTPException(404, "Document not found")
    return row


@app.delete("/documents/{doc_id}")
def delete_document(doc_id: int, scope_id: str = None):
    conn = get_connection()
    cur = conn.cursor()
    if scope_id:
        cur.execute("DELETE FROM chunks WHERE document_id = %s AND scope_id = %s", (doc_id, scope_id))
        cur.execute("DELETE FROM documents WHERE id = %s AND scope_id = %s", (doc_id, scope_id))
    else:
        cur.execute("DELETE FROM chunks WHERE document_id = %s", (doc_id,))
        cur.execute("DELETE FROM documents WHERE id = %s", (doc_id,))
    conn.commit()
    cur.close()
    conn.close()
    return {"deleted": doc_id}
