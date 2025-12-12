import sqlite3
import time

class AuditDAO:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def log(self, event, details=''):
        cur = self.conn.cursor()
        cur.execute('INSERT INTO audit (event, details, ts) VALUES (?, ?, ?)', (event, details, int(time.time())))
        self.conn.commit()

