import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import socket
import threading
import os
from client_protocol import ClientProtocol
from server_protocol import recv_msg


class RegisterWindow(tk.Toplevel):
    def __init__(self, master, host, port, on_register):
        super().__init__(master)
        self.title("Register")
        self.geometry("400x250")
        self.host = host
        self.port = port
        self.on_register = on_register

        self.build()

    def build(self):
        frm = tk.Frame(self, padx=10, pady=10)
        frm.pack(fill=tk.BOTH, expand=True)

        tk.Label(frm, text="Username").grid(row=0, column=0, sticky="w")
        self.username = tk.Entry(frm)
        self.username.grid(row=0, column=1)

        tk.Label(frm, text="Password").grid(row=1, column=0, sticky="w")
        self.password = tk.Entry(frm, show="*")
        self.password.grid(row=1, column=1)

        tk.Label(frm, text="Display Name").grid(row=2, column=0, sticky="w")
        self.display = tk.Entry(frm)
        self.display.grid(row=2, column=1)

        tk.Label(frm, text="Profile Pic (optional)").grid(row=3, column=0, sticky="w")
        self.profile_pic_path = tk.StringVar()
        self.profile_pic_entry = tk.Entry(frm, textvariable=self.profile_pic_path, state='readonly')
        self.profile_pic_entry.grid(row=3, column=1)
        tk.Button(frm, text="Browse", command=self.browse_pic).grid(row=3, column=2)

        tk.Button(frm, text="Register", command=self.do_register).grid(row=4, column=0, columnspan=3, pady=10)

    def browse_pic(self):
        file_path = filedialog.askopenfilename(filetypes=[("Image files", "*.png *.jpg *.jpeg *.gif")])
        if file_path:
            self.profile_pic_path.set(file_path)

    def do_register(self):
        username = self.username.get().strip()
        password = self.password.get().strip()
        display = self.display.get().strip()
        # Profile pic handling (File upload) is not implemented in base protocol; ignored

        if not username or not password:
            messagebox.showerror("Error", "Username and password are required")
            return

        try:
            conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            conn.connect((self.host, self.port))
            protocol = ClientProtocol(conn)
            resp = protocol.register(username, password, display)
            conn.close()

            if resp.startswith("REGISTER_RESP True"):
                messagebox.showinfo("Success", "Registration successful! Please login now.")
                self.on_register()
                self.destroy()
            else:
                messagebox.showerror("Registration failed", resp)
        except Exception as e:
            messagebox.showerror("Error", "Registration error: " + str(e))


class LoginWindow(tk.Tk):
    def __init__(self, host, port):
        super().__init__()
        self.title("Login")
        self.geometry("360x200")
        self.host = host
        self.port = port
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.protocol_client = None
        self.conn = None
        self.token = None

        self._build()

    def _build(self):
        frm = tk.Frame(self, padx=10, pady=10)
        frm.pack(fill=tk.BOTH, expand=True)

        tk.Label(frm, text="Username").grid(row=0, column=0, sticky="w")
        self.username_entry = tk.Entry(frm)
        self.username_entry.grid(row=0, column=1)

        tk.Label(frm, text="Password").grid(row=1, column=0, sticky="w")
        self.password_entry = tk.Entry(frm, show="*")
        self.password_entry.grid(row=1, column=1)

        btn_frame = tk.Frame(frm)
        btn_frame.grid(row=2, column=0, columnspan=2, pady=10)

        login_btn = tk.Button(btn_frame, text="Login", command=self.do_login)
        login_btn.pack(side=tk.LEFT, padx=5)

        register_btn = tk.Button(btn_frame, text="Register", command=self.open_register)
        register_btn.pack(side=tk.LEFT, padx=5)

        self.status_label = tk.Label(frm, text="", fg="red")
        self.status_label.grid(row=3, column=0, columnspan=2)

    def open_register(self):
        def after_register():
            self.focus_set()

        reg_win = RegisterWindow(self, self.host, self.port, after_register)
        reg_win.grab_set()

    def do_login(self):
        username = self.username_entry.get().strip()
        password = self.password_entry.get().strip()
        if not username or not password:
            self.status_label.config(text="Please enter username and password")
            return

        try:
            self.conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.conn.connect((self.host, self.port))
            self.protocol_client = ClientProtocol(self.conn)
            resp = self.protocol_client.login(username, password)

            if resp.startswith("LOGIN_RESP True"):
                self.token = resp.split(' ', 2)[2]
                print("Debug: Login successful, token =", self.token)
                self.status_label.config(text="Login successful", fg="green")
                self.open_chat(username)
                self.withdraw()
            else:
                self.status_label.config(text="Login failed: " + resp, fg="red")
                self.conn.close()
                self.conn = None
        except Exception as e:
            self.status_label.config(text="Login error: " + str(e), fg="red")
            if self.conn:
                self.conn.close()
                self.conn = None

    def open_chat(self, username):
        chat_win = ChatWindow(self, self.host, self.port, self.protocol_client, self.token, username)
        chat_win.protocol("WM_DELETE_WINDOW", self.on_chat_close)
        chat_win.grab_set()

    def on_chat_close(self):
        if self.conn:
            try:
                self.conn.close()
            except:
                pass
        self.token = None
        self.protocol_client = None
        self.deiconify()

    def on_close(self):
        if self.conn:
            try:
                self.conn.close()
            except:
                pass
        self.destroy()


class ChatWindow(tk.Toplevel):
    def __init__(self, master, host, port, protocol_client, token, username):
        super().__init__(master)
        self.title(f"Chat - {username}")
        self.geometry("700x500")
        self.protocol_client = protocol_client
        self.token = token
        self.username = username
        self.users = []
        self.selected_user = None
        self.listener_thread = None
        self.stop_listener = threading.Event()
        self.message_buffers = {}  # store chat history per user
        self.refresh_interval_ms = 1000
        self.after(self.refresh_interval_ms, self.auto_refresh_chat)
        self._build()
        self.load_user_list()
        self.start_listener()

    def auto_refresh_chat(self):
        if self.selected_user:
            try:
                self.load_chat_history(self.selected_user)
            except Exception:
                pass
        self.after(self.refresh_interval_ms, self.auto_refresh_chat)

    def _build(self):
        # Left panel for users list
        left_frame = tk.Frame(self, width=200)
        left_frame.pack(side=tk.LEFT, fill=tk.Y)

        tk.Label(left_frame, text="Users").pack(pady=5)
        self.users_list = tk.Listbox(left_frame)
        self.users_list.pack(fill=tk.Y, expand=True, padx=5)
        self.users_list.bind('<<ListboxSelect>>', self.on_user_select)

        self.logout_btn = tk.Button(left_frame, text="Logout", command=self.logout)
        self.logout_btn.pack(pady=5)

        # Right panel for chat display and input
        right_frame = tk.Frame(self)
        right_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.chat_display = scrolledtext.ScrolledText(right_frame, state='disabled', wrap=tk.WORD)
        self.chat_display.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        input_frame = tk.Frame(right_frame)
        input_frame.pack(fill=tk.X, padx=5, pady=5)

        self.message_entry = tk.Entry(input_frame)
        self.message_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.message_entry.bind("<Return>", self.send_message)

        self.send_btn = tk.Button(input_frame, text="Send", command=self.send_message)
        self.send_btn.pack(side=tk.LEFT, padx=5)

    def load_user_list(self):
        try:
            resp = self.protocol_client.get_users(self.token)
            print("[CLIENT DEBUG]: GET_USERS response from server:", resp, "Type:", type(resp))
            if resp.startswith("USERS"):
                user_str = resp[6:]
                self.users = [u.strip() for u in user_str.split(",") if u.strip() and u.strip() != self.username]
                print("[CLIENT DEBUG]: Parsed user list:", self.users)
                self.users_list.delete(0, tk.END)
                for user in self.users:
                    self.users_list.insert(tk.END, user)
            else:
                messagebox.showerror("Error", "Failed to get users: " + resp)
        except Exception as e:
            messagebox.showerror("Error", "Error fetching users: " + str(e))

    def on_user_select(self, event):
        if not self.users_list.curselection():
            return
        idx = self.users_list.curselection()[0]
        user = self.users_list.get(idx)
        self.selected_user = user
        self.load_chat_history(user)

    def load_chat_history(self, user):
        self.chat_display.config(state='normal')
        self.chat_display.delete(1.0, tk.END)
        chat_str = self.protocol_client.get_chat_history(self.token, user)
        has_message = False
        self.message_buffers[user] = []
        if chat_str:
            for line in chat_str.split('\n'):
                line = line.strip()
                if not line:
                    continue
                if ":" in line:
                    sender, msg = line.split(":", 1)
                    if sender == self.username:
                        display_line = f"You: {msg}\n"
                    else:
                        display_line = f"{sender}: {msg}\n"
                else:
                    display_line = line

                self.chat_display.insert(tk.END, display_line + "")
                self.message_buffers[user].append(display_line)
                has_message = True
        if not has_message:
            self.chat_display.insert(tk.END, "(No chat history)")
            self.chat_display.config(state='disabled')
            self.chat_display.see(tk.END)



    def send_message(self, event=None):
        if not self.selected_user:
            messagebox.showwarning("Warning", "Select a user to send message")
            return
        msg = self.message_entry.get().strip()
        if not msg:
            return
        try:
            resp = self.protocol_client.send_message(self.token, self.selected_user, msg)
            if resp.startswith("SEND_RESP True"):
                display_msg = f"You: {msg}"
                self.append_message(self.selected_user, display_msg)
                self.message_entry.delete(0, tk.END)
            else:
                messagebox.showerror("Error", "Failed to send message: " + resp)
        except Exception as e:
            messagebox.showerror("Error", "Error sending message: " + str(e))

    def append_message(self, user, msg):
        if user not in self.message_buffers:
            self.message_buffers[user] = []
        self.message_buffers[user].append(msg)
        if user == self.selected_user:
            self.chat_display.config(state='normal')
            self.chat_display.insert(tk.END, msg + "")
            self.chat_display.config(state='disabled')
            self.chat_display.see(tk.END)

    def start_listener(self):
        self.listener_thread = threading.Thread(target=self.listener_loop, daemon=True)
        self.stop_listener.clear()
        self.listener_thread.start()

    def listener_loop(self):
        conn = self.protocol_client.conn
        while not self.stop_listener.is_set():
            try:
                data = recv_msg(conn)
                if data is None:
                    self.show_disconnected()
                    break
                if data.startswith("MSG "):
                    parts = data[4:].split("|", 1)
                    if len(parts) == 2:
                        sender, message = parts
                        display_msg = f"{sender}: {message}"
                        if sender not in self.message_buffers:
                            self.message_buffers[sender] = []
                            self.message_buffers[sender].append(display_msg)
                            if self.selected_user == sender:
                                self.chat_display.config(state='normal')
                                self.chat_display.insert(tk.END, display_msg + "")
                                self.chat_display.config(state='disabled')
                                self.chat_display.see(tk.END)
            except Exception:
                break

    def show_disconnected(self):
        messagebox.showwarning("Disconnected", "Server connection lost.")
        self.logout()

    def logout(self):
        self.stop_listener.set()
        try:
            self.protocol_client.conn.close()
        except:
            pass
        self.destroy()
        self.master.deiconify()  # show login again


def main():
    host = "127.0.0.1"
    port = 8000
    app = LoginWindow(host, port)
    app.mainloop()


if __name__ == "__main__":
    main()
