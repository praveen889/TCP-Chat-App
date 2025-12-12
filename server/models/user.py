class User:
    def __init__(self, username, display_name=None):
        self.username = username
        self.display_name = display_name or username
