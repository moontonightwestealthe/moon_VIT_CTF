"""Backstage: a two-step web challenge for CyberArena.

The flag comes from the FLAG environment variable, which the platform sets per participant.
"""
import base64
import html
import json
import os
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FLAG = os.environ.get('FLAG', 'CYS{local_test_flag}')
HIDDEN_PATH = '/backstage-7f3a'

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<style>body{{font-family:Georgia,serif;max-width:40rem;margin:4rem auto;padding:0 1rem;color:#1e2530}}
h1{{border-top:3px solid #123a73;padding-top:.5rem}}code{{background:#e9eef6;padding:.1rem .3rem}}</style>
</head><body><h1>{title}</h1>{body}</body></html>"""


def encode_session(data):
    return base64.b64encode(json.dumps(data).encode()).decode()


def decode_session(value):
    try:
        data = json.loads(base64.b64decode(value, validate=True))
        return data if isinstance(data, dict) else None
    except (ValueError, TypeError):
        return None


class Handler(BaseHTTPRequestHandler):
    server_version = 'Backstage/1.0'

    def send_page(self, status, title, body, cookie=None, content_type='text/html; charset=utf-8'):
        payload = (PAGE.format(title=html.escape(title), body=body)
                   if content_type.startswith('text/html') else body).encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(payload)))
        if cookie:
            self.send_header('Set-Cookie', cookie)
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = self.path.split('?', 1)[0]
        if path == '/':
            cookie = 'session=' + encode_session({'user': 'visitor', 'role': 'guest'}) + '; Path=/; HttpOnly'
            self.send_page(200, 'Riverside Theatre', '<p>Welcome to the Riverside Theatre box office. '
                           'Tonight\'s show is sold out.</p><p>Crawlers are asked to respect our '
                           'house rules.</p>', cookie=cookie)
        elif path == '/robots.txt':
            self.send_page(200, '', f'User-agent: *\nDisallow: {HIDDEN_PATH}\n',
                           content_type='text/plain; charset=utf-8')
        elif path == HIDDEN_PATH:
            jar = SimpleCookie(self.headers.get('Cookie', ''))
            session = decode_session(jar['session'].value) if 'session' in jar else None
            if not session:
                self.send_page(401, 'Backstage', '<p>No session. Visit the front of house first.</p>')
            elif session.get('role') != 'staff':
                role = html.escape(str(session.get('role')))
                self.send_page(403, 'Backstage', f'<p>Staff only. Your role is <code>{role}</code>.</p>')
            else:
                self.send_page(200, 'Backstage', f'<p>Call sheet for tonight:</p><p><code>{html.escape(FLAG)}</code></p>')
        else:
            self.send_page(404, 'Not found', '<p>Nothing here.</p>')

    def log_message(self, fmt, *args):
        pass


if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', 8080), Handler).serve_forever()
