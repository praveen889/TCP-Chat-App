from database.message_dao import MessageDAO

class ChatController:
    def __init__(self, message_dao: MessageDAO, audit):
        self.message_dao = message_dao
        self.audit = audit

    def handle_send(self, sender, receiver, content):
        self.message_dao.save_message(sender, receiver, content)
        self.audit.log('message_sent', f'{sender}->{receiver}')

    def get_chat_history(self, user1, user2):
        try:
            return self.message_dao.fetch_messages_between(user1, user2)
        except Exception as e:
            self.audit.log('error', f'Failed o get chat history: {e}')
            return []

