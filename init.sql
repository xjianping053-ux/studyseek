-- StudySeek 手工建表 DDL（与 app/db.py 的 init_db() 等价）
-- 应用启动时会自动建库建表，正常情况下不需要手动执行本文件。

CREATE DATABASE IF NOT EXISTS studyseek;
USE studyseek;

CREATE TABLE IF NOT EXISTS documents (
    id INT AUTO_INCREMENT PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    full_text LONGTEXT,
    scope_id VARCHAR(255) DEFAULT NULL,
    uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chunks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    document_id INT NOT NULL,
    page_number INT NOT NULL,
    content TEXT NOT NULL,
    scope_id VARCHAR(255) DEFAULT NULL,
    FOREIGN KEY (document_id) REFERENCES documents(id)
);

-- 中文全文索引：应用里用 WITH PARSER ngram（不支持时静默跳过）
CREATE FULLTEXT INDEX idx_content ON chunks(content) WITH PARSER ngram;
