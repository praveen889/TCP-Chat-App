import sqlite3
from config.setting import DB_PATH

SCHEMA = [
    "CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, salt TEXT, hashed TEXT, display_name TEXT, profile_pic BLOB, created_at INTEGER)",
    "CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY, sender TEXT, receiver TEXT, content TEXT, ts INTEGER)",
    "CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, event TEXT, details TEXT, ts INTEGER)"
]

def init_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    cur = conn.cursor()
    for s in SCHEMA:
        cur.execute(s)
    conn.commit()
    return conn
