import json
import os
import shutil
import subprocess
import sys
from datetime import datetime


def _resolve_python() -> str:
    """找到能 import powercontext 的解释器；可用 POWERCONTEXT_PY 覆盖。"""
    candidates = [
        os.environ.get("POWERCONTEXT_PY", ""),
        "/home/xjianping/powercontext/.venv/bin/python",
        os.path.expanduser("~/powercontext/.venv/bin/python"),
        os.path.expanduser("~/.local/share/uv/tools/powercontext/bin/python"),
        shutil.which("python3") or "",
    ]
    for path in candidates:
        if path and os.path.exists(path):
            return path
    return sys.executable


POWERCONTEXT_PY = _resolve_python()
POWERCONTEXT_URL = os.environ.get("POWERCONTEXT_URL", "http://127.0.0.1:8000")
SCOPE_ID = "scp_5cgxzvs1ype89kp1w5vn8h7yan"

STOP_WORDS = {"的", "了", "是", "在", "和", "与", "或", "吗", "呢", "怎么", "如何", "什么", "为什么", "啊", "呀", "哦", "嗯", "吧", "吗", "么", "怎样", "怎样", "哪个", "那些", "这些", "这个", "那个", "一个", "一些", "所有", "每个", "任何"}


def record_search(query: str, filenames: list[str], scope_id: str = None):
    sid = scope_id or SCOPE_ID
    try:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        summary = f"搜索：{query} | 命中：{len(filenames)} 条 | 文件：{', '.join(filenames[:3])} | 时间：{now}"
        script = f'''
import asyncio
import sys
from powercontext.client import PowerContextClient
from powercontext.http import RememberMemoryRequest

async def main():
    try:
        client = PowerContextClient(base_url="{POWERCONTEXT_URL}")
        req = RememberMemoryRequest(
            scope_id="{sid}",
            kind="memory",
            text="""{summary}""",
            reason="search_history"
        )
        result = await client.remember_memory(req)
        print("OK: " + str(result), file=sys.stderr)
    except Exception as e:
        print("ERROR: " + str(e), file=sys.stderr)

asyncio.run(main())
'''
        result = subprocess.run([POWERCONTEXT_PY, "-c", script], capture_output=True, text=True, timeout=10)
        if result.stderr:
            print(f"PowerContext record: {result.stderr.strip()}", file=__import__('sys').stderr)
    except Exception as e:
        print(f"PowerContext record error: {e}", file=__import__('sys').stderr)


def get_recent(limit: int = 10, scope_id: str = None):
    sid = scope_id or SCOPE_ID
    try:
        script = f'''
import asyncio
import json
from collections import OrderedDict
from powercontext.client import PowerContextClient
from powercontext.http import ListMemoryEntriesRequest

async def main():
    client = PowerContextClient(base_url="{POWERCONTEXT_URL}")
    req = ListMemoryEntriesRequest(scope_id="{sid}")
    result = await client.list_atomic_memories(req)
    grouped = OrderedDict()
    if result and hasattr(result, 'items') and result.items:
        for m in result.items:
            text = m.text if hasattr(m, 'text') else str(m)
            if not text.startswith("搜索："):
                continue
            parts = text.split(" | ")
            query_part = parts[0] if parts else text
            time_part = ""
            for p in parts:
                if p.startswith("时间："):
                    time_part = p.replace("时间：", "")
                    break
            if query_part in grouped:
                grouped[query_part]["count"] += 1
            else:
                grouped[query_part] = {{"text": query_part, "count": 1, "time": time_part}}
    memories = list(grouped.values())[:{limit}]
    print(json.dumps(memories, ensure_ascii=False))

asyncio.run(main())
'''
        result = subprocess.run([POWERCONTEXT_PY, "-c", script], capture_output=True, text=True, timeout=10)
        if result.stdout:
            return json.loads(result.stdout)
    except Exception as e:
        print(f"PowerContext list error: {e}", file=__import__('sys').stderr)
    return []


def get_recent_queries(scope_id: str = None, limit: int = 5):
    """获取最近的搜索查询（未分组，用于相关性判断）"""
    sid = scope_id or SCOPE_ID
    try:
        script = f'''
import asyncio
import json
from powercontext.client import PowerContextClient
from powercontext.http import ListMemoryEntriesRequest

async def main():
    client = PowerContextClient(base_url="{POWERCONTEXT_URL}")
    req = ListMemoryEntriesRequest(scope_id="{sid}")
    result = await client.list_atomic_memories(req)
    queries = []
    if result and hasattr(result, 'items') and result.items:
        for m in result.items:
            text = m.text if hasattr(m, 'text') else str(m)
            if text.startswith("搜索：") and " | " in text:
                query = text.split("搜索：")[1].split(" | ")[0]
                queries.append({{"text": query}})
    seen = set()
    unique = []
    for q in queries:
        if q["text"] not in seen:
            seen.add(q["text"])
            unique.append(q)
    print(json.dumps(unique[:{limit}], ensure_ascii=False))

asyncio.run(main())
'''
        result = subprocess.run([POWERCONTEXT_PY, "-c", script], capture_output=True, text=True, timeout=10)
        if result.stdout:
            return json.loads(result.stdout)
    except Exception as e:
        print(f"PowerContext recent queries error: {e}", file=__import__('sys').stderr)
    return []


def get_weak_points(scope_id: str = None):
    sid = scope_id or SCOPE_ID
    try:
        script = f'''
import asyncio
import json
from collections import Counter
from powercontext.client import PowerContextClient
from powercontext.http import ListMemoryEntriesRequest

async def main():
    client = PowerContextClient(base_url="{POWERCONTEXT_URL}")
    req = ListMemoryEntriesRequest(scope_id="{sid}")
    result = await client.list_atomic_memories(req)
    queries = []
    if result and hasattr(result, 'items') and result.items:
        for m in result.items:
            text = m.text if hasattr(m, 'text') else str(m)
            if text.startswith("搜索：") and " | " in text:
                query = text.split("搜索：")[1].split(" | ")[0]
                queries.append(query)
    counter = Counter(queries)
    weak = [f"「{{q}}」搜索了 {{c}} 次" for q, c in counter.most_common(10) if c >= 1]
    print(json.dumps(weak, ensure_ascii=False))

asyncio.run(main())
'''
        result = subprocess.run([POWERCONTEXT_PY, "-c", script], capture_output=True, text=True, timeout=10)
        if result.stdout:
            return json.loads(result.stdout)
    except Exception as e:
        print(f"PowerContext weak points error: {e}", file=__import__('sys').stderr)
    return []


def get_history_keywords(current_query: str, scope_id: str = None, limit: int = 5):
    """从最近的历史检索中提取关键词，用于扩展当前查询"""
    sid = scope_id or SCOPE_ID
    try:
        script = f'''
import asyncio
import json
from powercontext.client import PowerContextClient
from powercontext.http import ListMemoryEntriesRequest

STOP_WORDS = {json.dumps(list(STOP_WORDS), ensure_ascii=False)}

async def main():
    client = PowerContextClient(base_url="{POWERCONTEXT_URL}")
    req = ListMemoryEntriesRequest(scope_id="{sid}")
    result = await client.list_atomic_memories(req)
    keywords = []
    if result and hasattr(result, 'items') and result.items:
        for m in result.items[:20]:
            text = m.text if hasattr(m, 'text') else str(m)
            if text.startswith("搜索：") and " | " in text:
                query = text.split("搜索：")[1].split(" | ")[0]
                for word in query:
                    if word not in STOP_WORDS and len(word.strip()) > 0:
                        keywords.append(word)
    seen = set()
    unique = []
    for k in keywords:
        if k not in seen:
            seen.add(k)
            unique.append(k)
    print(json.dumps(unique[:10], ensure_ascii=False))

asyncio.run(main())
'''
        result = subprocess.run([POWERCONTEXT_PY, "-c", script], capture_output=True, text=True, timeout=10)
        if result.stdout:
            return json.loads(result.stdout)
    except Exception as e:
        print(f"PowerContext keywords error: {e}")
    return []


def check_health():
    """检查 PowerContext 是否可达"""
    try:
        script = f'''
import asyncio
import json
from powercontext.client import PowerContextClient
from powercontext.http import SearchMemoryRequest

async def main():
    try:
        client = PowerContextClient(base_url="{POWERCONTEXT_URL}")
        req = SearchMemoryRequest(scope_id="{SCOPE_ID}", query="test")
        result = await client.search_memory(req)
        print(json.dumps({{"status": "ok", "hits_count": len(result.hits) if result.hits else 0}}))
    except Exception as e:
        print(json.dumps({{"status": "error", "message": str(e)}}))

asyncio.run(main())
'''
        result = subprocess.run([POWERCONTEXT_PY, "-c", script], capture_output=True, text=True, timeout=5)
        if result.stdout:
            return json.loads(result.stdout)
    except Exception as e:
        return {"status": "error", "message": str(e)}
    return {"status": "error", "message": "No response"}


def ensure_scope(user_id: str):
    """为匿名用户创建 PowerContext Scope，返回真实的 scope_id"""
    try:
        script = f'''
import asyncio
import json
import urllib.request

async def main():
    try:
        data = json.dumps({{
            "title": "StudySeek User",
            "summary": "Anonymous session for {user_id}",
            "idempotency_key": "{user_id}"
        }}).encode()
        req = urllib.request.Request(
            "{POWERCONTEXT_URL}/v1/scopes",
            data=data,
            headers={{"Content-Type": "application/json"}},
            method="POST"
        )
        resp = urllib.request.urlopen(req, timeout=5)
        result = json.loads(resp.read())
        scope_id = result.get("id", result.get("scope_id", ""))
        print(json.dumps({{"status": "ok", "scope_id": scope_id}}))
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            req2 = urllib.request.Request("{POWERCONTEXT_URL}/v1/scopes", method="GET")
            resp2 = urllib.request.urlopen(req2, timeout=5)
            scopes = json.loads(resp2.read())
            for s in scopes:
                if s.get("idempotency_key") == "{user_id}" or "{user_id}" in s.get("summary", ""):
                    print(json.dumps({{"status": "ok", "scope_id": s.get("id", s.get("scope_id", ""))}}))
                    return
            print(json.dumps({{"status": "error", "message": "Scope not found"}}))
        except Exception as e2:
            print(json.dumps({{"status": "error", "message": str(e2)[:100]}}))
    except Exception as e:
        print(json.dumps({{"status": "error", "message": str(e)[:100]}}))

asyncio.run(main())
'''
        result = subprocess.run([POWERCONTEXT_PY, "-c", script], capture_output=True, text=True, timeout=10)
        if result.stdout:
            return json.loads(result.stdout)
    except Exception as e:
        return {"status": "error", "message": str(e)}
    return {"status": "error", "message": "No response"}
