"""Starts the website on this computer.   python server.py [port]
   python server.py reset-password name@example.com   sets a new password for someone who is locked out."""
import sys
if sys.version_info < (3, 12): sys.exit('This website needs Python 3.12 or newer. Download it from https://www.python.org/downloads/')
import getpass, socketserver
from wsgiref.simple_server import make_server, WSGIServer, WSGIRequestHandler
from app import store, auth
from app.web import application


class Server(socketserver.ThreadingMixIn, WSGIServer): daemon_threads = True; request_queue_size = 256; allow_reuse_address = sys.platform != "win32"
class Quiet(WSGIRequestHandler):
    def log_message(s, *a): pass
    def address_string(s): return s.client_address[0]


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'reset-password':
        c = store.connect(); u = c.execute('SELECT id FROM users WHERE email=?', (sys.argv[2],)).fetchone() or sys.exit('Nobody signs in with that email address.')
        p = getpass.getpass('New password: '); w = auth.weak(p)
        if w: sys.exit(w)
        c.execute('UPDATE users SET pass=? WHERE id=?', (auth.make(p), u['id'])); c.execute('DELETE FROM sessions WHERE user_id=?', (u['id'],)); sys.exit('The password is changed.')
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    try: s = make_server('127.0.0.1', port, application, Server, Quiet)
    except OSError: sys.exit(f'Port {port} is busy. The website may already be running at http://localhost:{port}')
    print(f'Website:     http://localhost:{port}\nAdmin panel: http://localhost:{port}/admin\n\nKeep this window open. Close it to stop the website.')
    try: s.serve_forever()
    except KeyboardInterrupt: pass
