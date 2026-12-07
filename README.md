# StudySeek — 课程资料问答助手

**线上展示站**：<https://studyseek-rqfpdmzl67m.qoder.zone>（含 40 秒操作录屏）
**代码仓库**：<https://github.com/LiHengCao06/OceanBase-powercontext-2026/tree/2026-competition-qoder/qoder>

上传课件 / 论文 / 笔记（`.txt` / `.md` / `.pdf` / `.docx`），用自然语言提问，返回相关片段与出处（文件名 + 页码），并记住你的检索历史。

## 技术组成

| 组成 | 作用 | 端口 |
|---|---|---|
| seekdb（MySQL 协议） | 存文档正文与切片，提供全文索引 | `127.0.0.1:2881` |
| PowerContext（HTTP API） | 保存每次检索记录，首页复现「最近检索」 | `127.0.0.1:8000` |
| FastAPI + 单页 HTML | 上传 / 检索 / 记忆展示 | `127.0.0.1:5000` |

> 应用（5000）和 PowerContext（8000）必须是不同端口，不要都写 8000。

## 环境要求

- Ubuntu 22.04（VirtualBox 虚拟机）
- Python 3.11+，依赖装在系统 Python：`fastapi`、`uvicorn`、`mysql-connector-python`、`pypdf`、`python-multipart`、`requests`
- seekdb 已启动并监听 `2881`（user=root，空密码）
- PowerContext 已启动并监听 `8000`（提供检索记忆）
- [uv](https://docs.astral.sh/uv/)（安装 PowerContext 用）

依赖缺失时：

```bash
/usr/bin/python3 -m pip install -r requirements.txt
```

## 环境准备（评审 / 换机必读）

**必需**：seekdb（存储与检索）+ PowerContext（检索记忆）+ 本应用。
三者缺一，应用虽然能启动，但对应功能不可用：没有 PowerContext，「最近检索」「常查关键词」会一直是空的。

装完先跑一次自检，全绿再启动：

```bash
bash check_env.sh
```

### 1. seekdb（2881）

任选一种装法：

```bash
# 方式 A：Docker（最省事）
docker run -d --name seekdb -p 2881:2881 -p 2886:2886 \
  -v ./data:/var/lib/oceanbase oceanbase/seekdb:latest

# 方式 B：Linux 二进制一键安装
curl -fsSL https://obportal.s3.ap-southeast-1.amazonaws.com/download-center/opensource/seekdb/seekdb_install.sh | bash
```

确认能连：

```bash
mysql -h127.0.0.1 -P2881 -uroot -e "SELECT 1"
```

`app/db.py` 默认连 `root` / 空密码；如果你的实例设了密码，改 `DB_CONFIG` 里的 `password`。

### 2. PowerContext（8000）

本项目每次检索都会往它写一条记忆，首页从它读「最近检索」与「常查关键词」。

需要 Python 3.11+ 和 [uv](https://docs.astral.sh/uv/)。安装（一次性）：

```bash
git clone https://github.com/oceanbase/powercontext.git ~/powercontext
cd ~/powercontext
uv sync --python 3.12
```

写一份最小配置（SQLite 存储、不启 Dashboard、不接 MCP）：

```bash
cat > ~/powercontext/.env <<'EOF'
POWERCONTEXT_SERVER_HTTP_HOST=127.0.0.1
POWERCONTEXT_SERVER_HTTP_PORT=8000
POWERCONTEXT_SERVER_ACCESS_MODE=disabled
POWERCONTEXT_SERVER_DASHBOARD_ENABLED=false
POWERCONTEXT_SERVER_DATABASE_KIND=sqlite
POWERCONTEXT_SERVER_MCP_ENABLED=false
EOF
```

启动（**必须在 `~/powercontext` 目录下执行**，`uv run` 要用该目录的虚拟环境）：

```bash
cd ~/powercontext
uv run powercontext server run --env-file .env        # 前台，保持终端
# 或者后台常驻：
# cd ~/powercontext && nohup uv run powercontext server run --env-file .env > ~/pc.log 2>&1 &
```

确认能连：

```bash
curl -s http://127.0.0.1:8000/v1/scopes          # 返回 JSON
curl -s http://127.0.0.1:5000/memory/health      # 应用起来后：{"status":"ok",...}
```

SDK 解释器就是 `~/powercontext/.venv/bin/python`，`app/memory.py` 会自动探测到，不用手动配。

如果 Server 没监听 8000，用 `POWERCONTEXT_URL` 指向实际地址（见下一节）。

### 3. 本应用（5000）

先把代码拿下来（评审克隆团队仓库后，作品在 `qoder/` 子目录）：

```bash
git clone -b 2026-competition-qoder https://github.com/LiHengCao06/OceanBase-powercontext-2026.git
cd OceanBase-powercontext-2026/qoder
/usr/bin/python3 -m pip install -r requirements.txt
```

`app/memory.py` 通过 **PowerContext 的 Python SDK** 访问服务，而 SDK 可能不在应用的 Python 环境里，所以会按顺序探测解释器：

1. 环境变量 `POWERCONTEXT_PY`
2. `/home/xjianping/powercontext/.venv/bin/python`（原作者环境）
3. `~/powercontext/.venv/bin/python`（克隆仓库 + `uv sync` 的位置）
4. `~/.local/share/uv/tools/powercontext/bin/python`（`uv tool install` 的默认位置）
5. 系统 `python3`

用 `uv tool install` 安装的话，第 3 条通常能自动命中，**不需要手动设置**。仍然不行时显式指定：

```bash
export POWERCONTEXT_PY=~/.local/share/uv/tools/powercontext/bin/python
export POWERCONTEXT_URL=http://127.0.0.1:8000
```

探测失败不会阻止启动：记忆相关接口返回空列表，上传与检索照常工作。

## 启动

三种启动方式，任选一种：

| 方式 | 命令 | 说明 |
|---|---|---|
| 一键脚本 | `bash run.sh` | 自动装依赖并启动（默认 5000，`PORT=8000 bash run.sh` 换端口） |
| 手动 | `python3 -m uvicorn app.main:app --host 0.0.0.0 --port 5000` | 需先 `pip install -r requirements.txt` |
| Docker | `docker compose up -d` | 一起起 seekdb + 应用（PowerContext 仍需另起） |

```bash
# 在作品目录（克隆后的 OceanBase-powercontext-2026/qoder）下执行
/usr/bin/python3 -m uvicorn app.main:app --host 0.0.0.0 --port 5000
```

浏览器打开 <http://127.0.0.1:5000>

**健康检查**：<http://127.0.0.1:5000/health> 返回 `{"status":"ok","db":"up"}` 表示应用与数据库都正常；
`db:"down"` 表示进程已启动但连不上 seekdb（此时上传/检索会报错，页面仍可打开）。

```bash
curl -s http://127.0.0.1:5000/health
```

需要后台常驻：

```bash
nohup /usr/bin/python3 -m uvicorn app.main:app --host 0.0.0.0 --port 5000 > /tmp/studyseek.log 2>&1 &
```

启动时会调用 `app/db.py` 的 `init_db()` 自动建库建表，**不需要手动执行 init.sql**；init.sql 只是等价的手工 DDL。

如果报 `[Errno 98] address already in use`，说明 5000 端口已有实例在跑，先查：

```bash
ss -ltnp | grep :5000
```

## 目录结构

```
app/main.py          FastAPI 入口、路由
app/db.py            seekdb 连接与建表
app/ingest.py        PDF / 文本 / DOCX 解析、按页切块入库
app/search.py        检索（FULLTEXT 优先，LIKE 回退）
app/memory.py        PowerContext 读写（检索记忆、常查关键词）
static/index.html    单页界面
init.sql             手工建表 DDL（与 app/db.py 等价）
verify.md            验收步骤与验证命令
check_env.sh         环境自检（seekdb / PowerContext / 依赖 / SDK）
run.sh               一键装依赖并启动
Dockerfile           容器化启动
docker-compose.yml   seekdb + 应用一起起
tests/test_smoke.py  不依赖数据库的烟雾测试
sample_data/         验证用样例（测试用例.docx）
site/                静态展示站（Qoder Sites 发布用）
qoder使用记录.doc     Qoder 开发与使用记录
```

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/upload?scope_id=` | 上传文件，返回页数与片段数 |
| GET | `/search?q=&scope_id=` | 检索，返回 ≤5 条（文件名 / 页码 / 摘录 / 相关度） |

检索优先走 **FULLTEXT 全文检索**（`MATCH ... AGAINST IN NATURAL LANGUAGE MODE`），相关度是 MySQL 给出的真实评分；
如果全文索引没建成功（例如数据库不支持中文分词器），会自动回退到 `LIKE` 匹配，此时相关度显示为关键词命中次数。
| GET | `/memory?scope_id=` | 最近检索（来自 PowerContext） |
| GET | `/weak-points?scope_id=` | 常查关键词（来自 PowerContext） |
| GET | `/stats?scope_id=` | 数据自检：documents / chunks 行数 |
| GET | `/documents` | 已上传资料列表 |
| GET | `/documents/{id}/content` | 查看原文 |
| DELETE | `/documents/{id}` | 删除资料 |
| GET | `/init-user?user_id=` | 建匿名用户 scope |
| GET | `/memory/health` | PowerContext 连通性 |

浏览器首次访问会在 `localStorage` 里生成匿名 user id，并调用 `/init-user` 换一个真实 scope；换不到时回退到 `app/main.py` 里的默认 scope。

## 常见问题

- **依赖下载慢**：加国内镜像，`pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple`
- **起不来，报 Errno 98**：端口被占，`ss -ltnp | grep :5000` 查一下，别重复启动
- **seekdb 连不上**：确认 2881 在监听；`mysql -h127.0.0.1 -P2881 -uroot -e "SELECT 1"`
- **上传 PDF 报错**：确认 `pypdf` 已安装
- **检索无结果**：点页面底部「数据自检」，确认 chunks 表里有数据
- **最近检索一直是空的**：PowerContext 没起或不在 8000；`curl -s http://127.0.0.1:8000/v1/scopes`
