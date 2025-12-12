import socket

def get_peer_ip(conn):
    try:
        return conn.getpeername()[0]
    except Exception:
        return 'unknown'
