# client/client_protocol.py
# Protocol helpers used by the client UI. Uses server.protocol's framed send/recv.
from server_protocol import send_msg, recv_msg


class ClientProtocol:
    def __init__(self, conn):
        self.conn = conn

    def register(self, username, password, display_name=''):
        send_msg(self.conn, f'REGISTER {username}|{password}|{display_name}')
        return recv_msg(self.conn)

    def login(self, username, password):
        send_msg(self.conn, f'LOGIN {username}|{password}')
        return recv_msg(self.conn)

    def get_users(self, token):
        send_msg(self.conn, f'GET_USERS {token}')
        return recv_msg(self.conn)

    def send_message(self, token, receiver, message):
        send_msg(self.conn, f'SEND {token}|{receiver}|{message}')
        return recv_msg(self.conn)

    def raw_recv(self):
        return recv_msg(self.conn)
    
    def get_chat_history(self, token, user):
        send_msg(self.conn, f'CHAT_HISTORY {token}|{user}')
        self.conn.settimeout(5)
        try:
            resp = recv_msg(self.conn)
        except Exception:
            return None
        finally:
            self.conn.settimeout(None)

        if resp is None:
            return None
        if not resp.startswith("CHAT_HISTORY_RESP"):
            return None
        return resp[len("CHAT_HISTORY_RESP"):].strip()

