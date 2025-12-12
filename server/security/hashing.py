import os
import hashlib

# PBKDF2 password hashing
def hash_password(password: str, salt: bytes = None, iterations: int = 200_000):
    if salt is None:
        salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, iterations)
    return salt.hex(), dk.hex()

def verify_password(password: str, salt_hex: str, dk_hex: str, iterations: int = 200_000):
    salt = bytes.fromhex(salt_hex)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, iterations)
    return dk.hex() == dk_hex
