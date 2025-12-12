import socket
import threading
import ssl
import logging
import time
import os
import sqlite3
import tkinter as tk
from tkinter import simpledialog, messagebox, scrolledtext
from config.setting import SERVER_HOST, SERVER_PORT, SSL_CERT, SSL_KEY, LOG_PATH, AUDIT_PATH, ADMIN_USERNAME, ADMIN_PASSWORD, DB_PATH
from database.db_init import init_db
from database.user_dao import UserDAO
from database.message_dao import MessageDAO
from database.audit_dao import AuditDAO
from controller.auth_controller import AuthController
from controller.chat_controller import ChatController
from security.rate_limiter import LoginRateLimiter, MessageRateLimiter
from connection_handler import ConnectionHandler

# Path to uploaded project zip (provided by environment / upload)
PROJECT_ZIP_PATH = '/mnt/data/chat-app.zip'

# ChatServer (starts/stops TCP server in background thread)
class ChatServer:
    def __init__(self, host=SERVER_HOST, port=SERVER_PORT, use_ssl=False):
        self.host = host
        self.port = port
        self.use_ssl = use_ssl
        self.active = {}  # username -> ConnectionHandler
        self._running = threading.Event()
        self._server_thread = None

        # logging
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        logging.basicConfig(filename=LOG_PATH, level=logging.INFO,
                            format='%(asctime)s %(levelname)s %(message)s')
        self.logger = logging.getLogger('chat_server')

        # DB and DAOs
        # init_db returns sqlite3.Connection
        self.conn = init_db()
        self.user_dao = UserDAO(self.conn)
        self.msg_dao = MessageDAO(self.conn)
        self.audit = AuditDAO(self.conn)

        # Controllers
        self.auth_ctrl = AuthController(self.user_dao, self.audit)
        self.chat_ctrl = ChatController(self.msg_dao, self.audit)

        # Rate limiters
        self.login_rl = LoginRateLimiter()
        self.msg_rl = MessageRateLimiter()

        # Underlying socket
        self._sock = None

    def start(self):
        if self._running.is_set():
            return
        self._running.set()
        self._server_thread = threading.Thread(target=self._serve, daemon=True)
        self._server_thread.start()
        self.logger.info(f'Server starting on {self.host}:{self.port}')
        try:
            self.audit.log('server_start', f'{self.host}:{self.port}')
        except Exception:
            pass

    def stop(self):
        if not self._running.is_set():
            return
        self._running.clear()
        try:
            if self._sock:
                try:
                    self._sock.close()
                except Exception:
                    pass
        finally:
            self.logger.info('Server stopped')
            try:
                self.audit.log('server_stop', '')
            except Exception:
                pass

    def _serve(self):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((self.host, self.port))
            s.listen(5)
            self._sock = s
            while self._running.is_set():
                try:
                    s.settimeout(1.0)
                    try:
                        conn, addr = s.accept()
                    except socket.timeout:
                        continue
                    self.logger.info(f'Connection from {addr}')
                    # Optionally wrap with SSL if configured
                    if self.use_ssl and SSL_CERT and SSL_KEY:
                        context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
                        context.load_cert_chain(SSL_CERT, SSL_KEY)
                        try:
                            conn = context.wrap_socket(conn, server_side=True)
                        except Exception as e:
                            self.logger.exception('SSL wrap failed')
                            conn.close()
                            continue

                    ctx = {
                        'server': self,
                        'login_rl': self.login_rl,
                        'msg_rl': self.msg_rl,
                        'auth_ctrl': self.auth_ctrl,
                        'chat_ctrl': self.chat_ctrl,
                        'audit': self.audit
                    }
                    handler = ConnectionHandler(conn, addr, ctx)
                    handler.start()
                except Exception:
                    self.logger.exception('Error in server loop')
                    time.sleep(0.1)

    # Called by handler when a user logs in
    def register_active(self, handler):
        if handler.logged_in_user:
            self.active[handler.logged_in_user] = handler
            self.logger.info(f'user active: {handler.logged_in_user}')

    def get_registered_users(self):
        try:
            return self.user_dao.get_all_usernames()
        except Exception as e:
            self.logger.error(f"Failed to fetch registered users: {e}")
            return []

    # Called by handler when a user disconnects
    def unregister_active(self, handler):
        if handler.logged_in_user and handler.logged_in_user in self.active:
            try:
                del self.active[handler.logged_in_user]
                self.logger.info(f'user offline: {handler.logged_in_user}')
            except KeyError:
                pass

    def send_to_user(self, username, text):
        h = self.active.get(username)
        if h:
            try:
                from server.protocol import send_msg
                send_msg(h.conn, text)
            except Exception:
                pass

    def active_count(self):
        return len(self.active)

    def active_users(self):
        return list(self.active.keys())


# Tkinter based server admin GUI
class ServerGUI:
    POLL_INTERVAL = 2000  # ms

    def __init__(self, root):
        self.root = root
        self.root.title('Chat Server Admin')
        self.server = ChatServer()

        # Start with login prompt
        self.show_login()

    def show_login(self):
        dlg = tk.Toplevel(self.root)
        dlg.title('Admin Login')
        dlg.geometry('300x150')
        dlg.transient(self.root)
        dlg.grab_set()

        tk.Label(dlg, text='Username:').pack(pady=(10,0))
        user_entry = tk.Entry(dlg)
        user_entry.pack()
        tk.Label(dlg, text='Password:').pack(pady=(10,0))
        pass_entry = tk.Entry(dlg, show='*')
        pass_entry.pack()

        status = tk.Label(dlg, text='')
        status.pack()

        def attempt_login():
            u = user_entry.get().strip()
            p = pass_entry.get().strip()
            # Admin credentials loaded from settings (or .env)
            if u == (ADMIN_USERNAME or '') and p == (ADMIN_PASSWORD or ''):
                dlg.destroy()
                self.build_dashboard()
            else:
                status.config(text='Invalid credentials', fg='red')

        btn = tk.Button(dlg, text='Login', command=attempt_login)
        btn.pack(pady=10)

        # prefill for convenience (remove in production)
        user_entry.insert(0, ADMIN_USERNAME or '')
        pass_entry.insert(0, ADMIN_PASSWORD or '')

    def build_dashboard(self):
        # Top frame: controls
        top = tk.Frame(self.root)
        top.pack(fill='x', padx=8, pady=6)

        self.status_label = tk.Label(top, text='Server stopped', fg='red')
        self.status_label.pack(side='left')

        start_btn = tk.Button(top, text='Start Server', command=self.start_server)
        start_btn.pack(side='left', padx=6)
        stop_btn = tk.Button(top, text='Stop Server', command=self.stop_server)
        stop_btn.pack(side='left')

        btn_zip = tk.Button(top, text='Show Uploaded ZIP Path', command=self.show_project_zip)
        btn_zip.pack(side='right')

        # Middle: active users and audit
        mid = tk.Frame(self.root)
        mid.pack(fill='both', expand=True, padx=8, pady=6)

        left = tk.Frame(mid)
        left.pack(side='left', fill='y')
        tk.Label(left, text='Active Users').pack()
        self.active_list = tk.Listbox(left, height=10, width=25)
        self.active_list.pack(padx=4, pady=4)

        right = tk.Frame(mid)
        right.pack(side='right', fill='both', expand=True)
        tk.Label(right, text='Audit Trail (recent)').pack()
        self.audit_list = tk.Listbox(right, height=10)
        self.audit_list.pack(fill='both', expand=True, padx=4, pady=4)

        # Bottom: logs viewer
        bottom = tk.Frame(self.root)
        bottom.pack(fill='both', expand=True, padx=8, pady=6)
        tk.Label(bottom, text='Server Logs').pack()
        self.log_text = scrolledtext.ScrolledText(bottom, height=15, state='disabled')
        self.log_text.pack(fill='both', expand=True)

        # populate initial
        self.refresh_ui()
        # schedule polling
        self.root.after(self.POLL_INTERVAL, self.poll)

    def show_project_zip(self):
        # Developer-provided uploaded zip path (local file)
        messagebox.showinfo('Uploaded file', f'Uploaded project zip path:{PROJECT_ZIP_PATH}')

    def start_server(self):
        try:
            self.server.start()
            self.status_label.config(text=f'Running on {self.server.host}:{self.server.port}', fg='green')
            self.append_log('Server started from GUI')
        except Exception as e:
            messagebox.showerror('Error', f'Failed to start server: {e}')

    def stop_server(self):
        try:
            self.server.stop()
            self.status_label.config(text='Server stopped', fg='red')
            self.append_log('Server stopped from GUI')
        except Exception as e:
            messagebox.showerror('Error', f'Failed to stop server: {e}')

    def append_log(self, text):
        try:
            with open(LOG_PATH, 'a') as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {text}")
        except Exception:
            pass
        self.refresh_logs()

    def refresh_ui(self):
        # active users
        self.active_list.delete(0, tk.END)
        for u in self.server.active_users():
            self.active_list.insert(tk.END, u)
        # audit
        self.refresh_audit()
        # logs
        self.refresh_logs()

    def refresh_logs(self):
        try:
            txt = ''
            if os.path.exists(LOG_PATH):
                with open(LOG_PATH, 'r') as f:
                    # show last ~1000 chars to keep UI snappy
                    data = f.read()
                    txt = data[-10000:]
            self.log_text.config(state='normal')
            self.log_text.delete('1.0', tk.END)
            self.log_text.insert(tk.END, txt)
            self.log_text.config(state='disabled')
        except Exception:
            pass

    def refresh_audit(self):
        try:
            # Read recent audit rows directly from DB
            cur = self.server.conn.cursor()
            cur.execute('SELECT ts, event, details FROM audit ORDER BY id DESC LIMIT 50')
            rows = cur.fetchall()
            self.audit_list.delete(0, tk.END)
            for ts, event, details in rows:
                tstr = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(ts))
                self.audit_list.insert(tk.END, f"{tstr} {event} {details}")
        except Exception:
            pass

    def poll(self):
        # periodic UI refresh
        self.refresh_ui()
        self.root.after(self.POLL_INTERVAL, self.poll)


def main():
    root = tk.Tk()
    root.geometry('900x700')
    app = ServerGUI(root)
    root.mainloop()

if __name__ == '__main__':
    main()
