from database.user_dao import UserDAO
from security.hashing import hash_password, verify_password
from security.tokens import generate_token

class AuthController:
    def __init__(self, user_dao: UserDAO, audit):
        self.user_dao = user_dao
        self.audit = audit

    def register(self, username, password, display_name=None):
        existing = self.user_dao.get_user(username)
        if existing:
            return False, 'user_exists'
        salt, hashed = hash_password(password)
        self.user_dao.add_user(username, salt, hashed, display_name)
        self.audit.log('register', username)
        return True, 'ok'

    def login(self, username, password):
        user = self.user_dao.get_user(username)
        if not user:
            return False, 'no_such_user'
        if verify_password(password, user['salt'], user['hashed']):
            token = generate_token(username)
            self.audit.log('login', username)
            return True, token
        return False, 'bad_credentials'
