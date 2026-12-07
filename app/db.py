import mysql.connector

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 2881,
    "user": "root",
    "password": "",
    "database": "studyseek",
}


def get_connection(database: str = "studyseek"):
    config = {**DB_CONFIG, "database": database}
    return mysql.connector.connect(**config)


def init_db():
    conn = get_connection(database=None)
    cur = conn.cursor()
    cur.execute("CREATE DATABASE IF NOT EXISTS studyseek")
    cur.close()
    conn.close()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INT AUTO_INCREMENT PRIMARY KEY,
            filename VARCHAR(255) NOT NULL,
            full_text LONGTEXT,
            scope_id VARCHAR(255) DEFAULT NULL,
            uploaded_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id INT AUTO_INCREMENT PRIMARY KEY,
            document_id INT NOT NULL,
            page_number INT NOT NULL,
            content TEXT NOT NULL,
            scope_id VARCHAR(255) DEFAULT NULL,
            FOREIGN KEY (document_id) REFERENCES documents(id)
        )
    """)
    # 添加 scope_id 字段（如果不存在）
    try:
        cur.execute("ALTER TABLE documents ADD COLUMN scope_id VARCHAR(255) DEFAULT NULL AFTER full_text")
    except mysql.connector.Error:
        pass
    try:
        cur.execute("ALTER TABLE chunks ADD COLUMN scope_id VARCHAR(255) DEFAULT NULL AFTER content")
    except mysql.connector.Error:
        pass
    try:
        cur.execute("DROP INDEX idx_content ON chunks")
    except mysql.connector.Error:
        pass
    try:
        cur.execute("CREATE FULLTEXT INDEX idx_content ON chunks(content) WITH PARSER ngram")
    except mysql.connector.Error:
        pass
    conn.commit()
    cur.close()
    conn.close()
