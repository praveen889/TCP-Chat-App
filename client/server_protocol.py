import struct

HEADER_LEN = 4

def recv_msg(conn):
    header = conn.recv(HEADER_LEN)
    if not header or len(header) < HEADER_LEN:
        return None
    length = struct.unpack('!I', header)[0]
    data = b''
    while len(data) < length:
        chunk = conn.recv(length - len(data))
        if not chunk:
            return None
        data += chunk
    return data.decode('utf-8')

def send_msg(conn, text: str):
    b = text.encode('utf-8')
    header = struct.pack('!I', len(b))
    conn.sendall(header + b)