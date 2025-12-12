import sqlite3
import time

class MessageDAO:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def save_message(self, sender, receiver, content):
        cur = self.conn.cursor()
        cur.execute('INSERT INTO messages (sender, receiver, content, ts) VALUES (?, ?, ?, ?)',
                    (sender, receiver, content, int(time.time())))
        self.conn.commit()

    def get_recent(self, limit=100):
        cur = self.conn.cursor()
        cur.execute('SELECT sender, receiver, content, ts FROM messages ORDER BY id DESC LIMIT ?', (limit,))
        return cur.fetchall()

    def fetch_messages_between(self, user1, user2):
        cur = self.conn.cursor()
        query = """
            SELECT sender, content, ts
            FROM messages
            WHERE (sender=? AND receiver=?) OR (sender=? AND receiver=?)
            ORDER BY ts ASC
        """
        cur.execute(query, (user1, user2, user2, user1))
        rows = cur.fetchall()
        messages = [{'sender': r[0], 'message': r[1], 'timestamp': r[2]} for r in rows]
        return messages
