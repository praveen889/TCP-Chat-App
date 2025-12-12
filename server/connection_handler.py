import threading
import ssl
import traceback
from protocol import recv_msg, send_msg, get_chat_history
from utils.ip_utils import get_peer_ip
from security.rate_limiter import LoginRateLimiter, MessageRateLimiter
from controller.auth_controller import AuthController
from controller.chat_controller import ChatController
from database.user_dao import UserDAO

class ConnectionHandler(threading.Thread):
    def __init__(self, conn, addr, context):
        super().__init__(daemon=True)
        self.conn = conn
        self.addr = addr
        self.server = context['server']
        self.conn_id = f"{addr[0]}:{addr[1]}"
        self.logged_in_user = None
        self.login_rl = context['login_rl']
        self.msg_rl = context['msg_rl']
        self.auth_ctrl = context['auth_ctrl']
        self.chat_ctrl = context['chat_ctrl']
        self.audit = context['audit']

    def run(self):
        ip = self.addr[0]
        try:
            while True:
                raw = recv_msg(self.conn)
                if raw is None:
                    break
                # Expect simple command format: CMD json_payload
                if not raw.strip():
                    continue
                parts = raw.split(' ', 1)
                cmd = parts[0].upper()
                payload = parts[1] if len(parts) > 1 else ''

                if cmd == 'REGISTER':
                    # payload: username|password|display_name
                    u, p, d = payload.split('|')
                    ok, res = self.auth_ctrl.register(u, p, d or None)
                    send_msg(self.conn, f'REGISTER_RESP {ok} {res}')

                elif cmd == 'LOGIN':
                    if not self.login_rl.allow(ip):
                        send_msg(self.conn, 'LOGIN_RESP False rate_limited')
                        self.audit.log('login_rate_limited', ip)
                        continue
                    u, p = payload.split('|')
                    ok, res = self.auth_ctrl.login(u, p)
                    if ok:
                        self.logged_in_user = u
                        self.server.register_active(self)
                        send_msg(self.conn, f'LOGIN_RESP True {res}')
                    else:
                        send_msg(self.conn, f'LOGIN_RESP False {res}')

                elif cmd == 'SEND':
                    # payload: token|receiver|message
                    token, receiver, message = payload.split('|',2)
                    # validate token
                    from security.tokens import validate_token
                    if not validate_token(token):
                        send_msg(self.conn, 'SEND_RESP False invalid_token')
                        continue
                    # message rate limiting per user
                    # if not self.msg_rl.allow(self.logged_in_user or self.conn_id):
                    #     send_msg(self.conn, 'SEND_RESP False msg_rate_limited')
                    #     self.audit.log('msg_rate_limited', self.logged_in_user or self.conn_id)
                    #     # optionally disconnect
                    #     self.conn.close()
                    #     break
                    # Save and forward
                    self.chat_ctrl.handle_send(self.logged_in_user, receiver, message)
                    # broadcast to receiver if online
                    self.server.send_to_user(receiver, f'MSG {self.logged_in_user}|{message}')
                    send_msg(self.conn, 'SEND_RESP True ok')
                elif cmd == 'GET_USERS':
                    # payload is expected to be token
                    token = payload.strip()

                    from security.tokens import validate_token, get_username_from_token
                    if not validate_token(token):
                        send_msg(self.conn, 'ERR invalid_token')
                        continue

                    username = get_username_from_token(token)
                    # Assuming your server maintains active users or has a user list
                    users = self.server.get_registered_users()
                    print(f"[SERVER DEBUG] All users from DB: {users}")
                    print(f"[SERVER DEBUG] Username from token: {username}")

                    # Exclude requesting user
                    users_list = [u for u in users if u != username]
                    users_str = ",".join(users_list)

                    send_msg(self.conn, f"USERS {users_str}")

                elif cmd == 'CHAT_HISTORY':
                    print(f"[SERVER DEBUG] CHAT_HISTORY command {self.conn_id} with payload: {payload}")
                    token_peer = payload.split('|', 1)
                    if len(token_peer) != 2:
                        send_msg(self.conn, 'ERR invalid_payload')
                        continue
                    token, peer = token_peer
                    from security.tokens import validate_token, get_username_from_token
                    if not validate_token(token):
                        send_msg(self.conn, 'ERR invalid_token')
                        continue
                    username = get_username_from_token(token)
                    try:
                        messages = self.chat_ctrl.get_chat_history(username, peer)
                        if messages:
                            messages_str = '\n'.join(f"{m['sender']}:{m['message']}" for m in messages)
                        else:
                            messages_str = ""
                        send_msg(self.conn, f"CHAT_HISTORY_RESP {messages_str}\n")
                    except Exception as e:
                        send_msg(self.conn, f"ERR internal_server_error\n: {e}")
                        
                elif cmd == 'PING':
                    send_msg(self.conn, 'PONG')

                elif cmd == 'LOGOUT':
                    send_msg(self.conn, 'LOGOUT_RESP True')
                    break

                else:
                    send_msg(self.conn, 'ERR unknown_command')
        except Exception as e:
            traceback.print_exc()
        finally:
            try:
                self.server.unregister_active(self)
            except Exception:
                pass
            try:
                self.conn.close()
            except Exception:
                pass
            self.audit.log('disconnect', self.conn_id)
