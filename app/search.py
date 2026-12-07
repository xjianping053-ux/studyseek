import mysql.connector

from app.db import get_connection

MODE_FULLTEXT = "fulltext"
MODE_LIKE = "like"


def _snippet(content: str, keyword: str, before: int = 200, after: int = 300) -> str:
    idx = content.lower().find(keyword.lower())
    if idx == -1:
        return content[:500]
    start = max(0, idx - before)
    end = min(len(content), idx + len(keyword) + after)
    return content[start:end]


def _fulltext_rows(cur, query: str, limit: int, scope_id: str = None):
    scope_clause = "AND c.scope_id = %s" if scope_id else ""
    sql = f"""
        SELECT c.id, c.page_number, c.content, c.document_id, d.filename,
               MATCH(c.content) AGAINST (%s IN NATURAL LANGUAGE MODE) AS score
        FROM chunks c
        JOIN documents d ON c.document_id = d.id
        WHERE MATCH(c.content) AGAINST (%s IN NATURAL LANGUAGE MODE)
        {scope_clause}
        ORDER BY score DESC
        LIMIT %s
    """
    params = [query, query]
    if scope_id:
        params.append(scope_id)
    params.append(limit)
    cur.execute(sql, tuple(params))
    return cur.fetchall()


def _like_rows(cur, query: str, limit: int, scope_id: str = None):
    scope_clause = "AND c.scope_id = %s" if scope_id else ""
    sql = f"""
        SELECT c.id, c.page_number, c.content, c.document_id, d.filename
        FROM chunks c
        JOIN documents d ON c.document_id = d.id
        WHERE c.content LIKE %s
        {scope_clause}
        ORDER BY c.id DESC
        LIMIT %s
    """
    params = [f"%{query}%"]
    if scope_id:
        params.append(scope_id)
    params.append(limit)
    cur.execute(sql, tuple(params))
    return cur.fetchall()


def _history_rows(cur, keyword: str, limit: int, scope_id: str = None, exclude_ids=None):
    scope_clause = "AND c.scope_id = %s" if scope_id else ""
    exclude_clause = ""
    params = [f"%{keyword}%"]
    if exclude_ids:
        placeholders = ",".join(["%s"] * len(exclude_ids))
        exclude_clause = f"AND c.document_id NOT IN ({placeholders})"
        params.extend(exclude_ids)
    if scope_id:
        params.append(scope_id)
    params.append(limit)
    sql = f"""
        SELECT c.id, c.page_number, c.content, c.document_id, d.filename
        FROM chunks c
        JOIN documents d ON c.document_id = d.id
        WHERE c.content LIKE %s
        {exclude_clause}
        {scope_clause}
        ORDER BY c.id DESC
        LIMIT %s
    """
    cur.execute(sql, tuple(params))
    return cur.fetchall()


def search(query: str, limit: int = 5, extra_keywords: list[str] = None, scope_id: str = None):
    """优先全文检索（MATCH ... AGAINST，返回真实相关度）；索引不可用时回退到 LIKE。"""
    conn = get_connection()
    mode = MODE_FULLTEXT
    rows = []

    try:
        cur = conn.cursor(dictionary=True)
        rows = _fulltext_rows(cur, query, limit, scope_id)
        if not rows:
            rows = _like_rows(cur, query, limit, scope_id)
            mode = MODE_LIKE
        cur.close()
    except mysql.connector.Error:
        try:
            cur.close()
        except Exception:
            pass
        cur = conn.cursor(dictionary=True)
        rows = _like_rows(cur, query, limit, scope_id)
        mode = MODE_LIKE
        cur.close()

    results = []
    for row in rows:
        content = row["content"]
        if mode == MODE_FULLTEXT:
            score = round(float(row.get("score") or 0), 4)
        else:
            score = content.lower().count(query.lower()) or 1
        results.append(
            {
                "filename": row["filename"],
                "page_number": row["page_number"],
                "document_id": row["document_id"],
                "snippet": _snippet(content, query),
                "score": score,
                "score_mode": mode,
            }
        )

    # 用历史检索词做补充召回，只补到 limit 条，不超出「最多 5 条」的约定
    if extra_keywords and len(results) < limit:
        seen_docs = {r["document_id"] for r in results}
        try:
            cur = conn.cursor(dictionary=True)
            for kw in extra_keywords:
                if len(results) >= limit:
                    break
                if kw in query:
                    continue
                room = limit - len(results)
                for row in _history_rows(cur, kw, room, scope_id, exclude_ids=list(seen_docs)):
                    if len(results) >= limit:
                        break
                    content = row["content"]
                    results.append(
                        {
                            "filename": row["filename"],
                            "page_number": row["page_number"],
                            "document_id": row["document_id"],
                            "snippet": _snippet(content, kw),
                            "score": 0.5,
                            "score_mode": MODE_LIKE,
                            "from_history": kw,
                        }
                    )
                    seen_docs.add(row["document_id"])
            cur.close()
        except mysql.connector.Error:
            pass

    conn.close()
    return results[:limit]
