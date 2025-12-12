import sqlite3
import time

class UserDAO:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def add_user(self, username, salt, hashed, display_name=None, profile_pic=None):
        cur = self.conn.cursor()
        cur.execute('INSERT INTO users (username, salt, hashed, display_name, profile_pic, created_at) VALUES (?, ?, ?, ?, ?, ?)',
                    (username, salt, hashed, display_name or username, profile_pic, int(time.time())))
        self.conn.commit()

    def get_user(self, username):
        cur = self.conn.cursor()
        cur.execute('SELECT username, salt, hashed, display_name FROM users WHERE username=?', (username,))
        row = cur.fetchone()
        if not row:
            return None
        return {'username': row[0], 'salt': row[1], 'hashed': row[2], 'display_name': row[3]}

    def update_profile_pic(self, username, blob):
        cur = self.conn.cursor()
        cur.execute('UPDATE users SET profile_pic=? WHERE username=?', (blob, username))
        self.conn.commit()

    def get_all_usernames(self):
        cur = self.conn.cursor()
        cur.execute('SELECT username FROM users')
        rows = cur.fetchall()
        user_list = [row[0] for row in rows]
        print("[SERVER DEBUG]: Users in DB:", user_list)
        return user_list