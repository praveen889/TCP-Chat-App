import hmac
import hashlib
import time
from config.setting import TOKEN_SECRET

TOKEN_TTL = 60 * 60 * 24  # 1 day

def generate_token(username: str) -> str:
    ts = str(int(time.time()))
    payload = f"{username}:{ts}"
    sig = hmac.new(TOKEN_SECRET, payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}:{sig}"

def validate_token(token: str) -> bool:
    try:
        parts = token.split(':')
        if len(parts) != 3:
            return False
        username, ts, sig = parts
        payload = f"{username}:{ts}"
        expected = hmac.new(TOKEN_SECRET, payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, sig):
            return False
        if int(time.time()) - int(ts) > TOKEN_TTL:
            return False
        return True
    except Exception:
        return False
    
def get_username_from_token(token: str) -> str | None:
    try:
        parts = token.split(':')
        if len(parts) != 3:
            return None
        username, ts, sig = parts
        if validate_token(token):
            return username
        else:
            return None
    except Exception:
        return None

