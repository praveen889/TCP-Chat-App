# client/client_main.py
# Entry point for client. Run as module:
# python -m client.client_main
import sys
import os

# fix path when running directly (optional)
if __name__ == "__main__" and __package__ is None:
    # run as module with -m recommended; if user runs python client/client_main.py,
    # adjust package context to allow absolute imports to work when project root is CWD.
    package_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if package_dir not in sys.path:
        sys.path.insert(0, package_dir)

from client.client_gui import ChatWindow

def main():
    # Use default host/port used by server settings. If server on another host, pass args or change here.
    host = "127.0.0.1"
    port = 9000
    app = ChatWindow(host, port)
    app.mainloop()

if __name__ == "__main__":
    main()
