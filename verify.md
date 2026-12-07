# 验证样例：启动 → 上传 → 检索 → 证明 seekdb 与 PowerContext 真的被使用

## 0. 环境自检（30 秒）

```bash
bash check_env.sh
```

四项全绿再往下走：seekdb 端口、PowerContext HTTP、应用依赖、PowerContext SDK 解释器。
没全绿也先别放弃——应用现在**没有数据库也能启动**，只是上传/检索会报错。

## 1. 启动应用（三选一）

```bash
bash run.sh
# 或
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 5000
# 或
docker compose up -d
```

浏览器打开 <http://127.0.0.1:5000>，能看到「StudySeek / 课程资料问答助手」即启动成功。

**健康检查**（自动化评审可直接采信这一个接口）：

```bash
curl -s http://127.0.0.1:5000/health
# 期望：{"status":"ok","db":"up","detail":""}
# 若 db 为 "down"：进程活着但连不上 seekdb，见 README「环境准备 → 1. seekdb」
```

**烟雾测试**（不依赖数据库，验证应用本身能起）：

```bash
python3 -m pytest tests/ -q
# 期望：2 passed
```

> 启动报 `[Errno 98] address already in use` 说明 5000 已被占用，别重复启动：`ss -ltnp | grep :5000`。

## 2. 上传资料

- 在「上传资料」里选择 **`sample_data/测试用例.docx`**（同样支持 `.txt` / `.md` / `.pdf`）
- **预期**：绿色提示「测试用例.docx：共 1 页，写入 **11** 个片段」
  - 该文件 83 段、约 5100 字，按 500 字切一片，稳定得到 11 片
- 「已上传资料」列表出现该文件；页面底部「数据自检」的 documents +1、chunks +11

## 3. 检索

- 输入：`索引失效`
- **预期**：返回 1～5 条，每条包含
  - 文件名（测试用例.docx）
  - 页码（第 1 页）
  - 命中片段（原文摘录）
  - **相关度**（两位小数）
- 结果右上角有来源标记：
  - 绿色「**全文**」= 走了 FULLTEXT 全文索引，分数是 MySQL 真实评分
  - 灰色「**关键词**」= 全文索引不可用，自动回退到 LIKE，分数是命中次数
- 页面下方「最近检索」出现这次查询

## 4. 证明 seekdb 真的被使用

```bash
# 总片段数：应与页面「数据自检」显示的 chunks 数一致
mysql -h127.0.0.1 -P2881 -uroot -e "SELECT COUNT(*) FROM studyseek.chunks;"

# 数据确实落库：能看到刚上传的文本与页码
mysql -h127.0.0.1 -P2881 -uroot -e \
  "SELECT id, page_number, LEFT(content,40) FROM studyseek.chunks ORDER BY id DESC LIMIT 5;"

# 全文索引在生效：score 大于 0 且按相关度降序
mysql -h127.0.0.1 -P2881 -uroot -e \
  "SELECT id, page_number, MATCH(content) AGAINST('索引' IN NATURAL LANGUAGE MODE) AS score
   FROM studyseek.chunks
   WHERE MATCH(content) AGAINST('索引' IN NATURAL LANGUAGE MODE)
   ORDER BY score DESC LIMIT 3;"
```

**预期**：三条 SQL 都能返回数据；count 与页面一致；第三条 score > 0（对应页面上的绿色「全文」标记）。

> 如果库里已有历史数据，count 会比这次多，比对「上传前后的增量」即可。

## 5. 证明 PowerContext 真的被使用

```bash
# scope 是否建起来
curl -s http://127.0.0.1:8000/v1/scopes | head -c 200; echo

# 应用侧看到的 PowerContext 状态
curl -s http://127.0.0.1:5000/memory/health
# 期望：{"status":"ok",...}
```

- 回浏览器连续检索 3 个不同问题（如「事务隔离级别」「索引最左前缀」「NULL 三值逻辑」——都在测试用例.docx 里）
- 刷新页面 →「最近检索」里出现这 3 条；「常查关键词」里出现对应词（同一问题查两次会显示「×2」）

**注意**：记忆写入失败时页面不报错，只是列表为空。查日志：

```bash
grep -i powercontext /tmp/studyseek.log
```

## 6. 常见故障速查

| 现象 | 原因 | 处理 |
|---|---|---|
| 页面能开但「数据自检」报错 | `/health` 里 `db:"down"`，seekdb 没起 | 按 README 起 seekdb（2881） |
| 上传报 500 | 同上，或 `python-docx` 没装 | `pip install -r requirements.txt` |
| 「最近检索」一直空 | PowerContext 没起在 8000 | `curl http://127.0.0.1:8000/v1/scopes` |
| 结果标「关键词」而不是「全文」 | FULLTEXT 索引没建成功 | 可接受（自动回退），见第 4 节第三条 SQL 的报错信息 |

## 7. 验收记录模板（提交时直接填）

| 检查项 | 命令 / 操作 | 实测结果 |
|---|---|---|
| 应用启动 | `curl -s localhost:5000/health` | `status=___ / db=___` |
| 烟雾测试 | `python3 -m pytest tests/ -q` | ___ passed |
| seekdb 有数据 | `SELECT COUNT(*) FROM studyseek.chunks;` | ___ 条 |
| 上传成功 | 上传 `sample_data/测试用例.docx` | 共 1 页，写入 ___ 片段 |
| 检索有结果 | 输入「索引失效」 | 返回 ___ 条，含文件名与页码 |
| 检索来源 | 看结果右上角标记 | 全文 / 关键词 |
| 记忆有记录 | 刷新页面看「最近检索」 | ___ 条 |
| PowerContext 连通 | `curl -s localhost:5000/memory/health` | ___ |
