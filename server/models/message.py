class Message:
    def __init__(self, sender, receiver, content, ts):
        self.sender = sender
        self.receiver = receiver
        self.content = content
        self.ts = ts
