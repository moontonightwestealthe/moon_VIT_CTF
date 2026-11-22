"""Postcard: a simple two-layer crypto challenge for CyberArena.

The flag comes from the FLAG environment variable, which the platform sets per participant.
It is Caesar-shifted, then base64-encoded.
"""
import base64
import html
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FLAG = os.environ.get('FLAG', 'CYS{local_test_flag}')
SHIFT = 7


def caesar(text, shift):
    out = []
    for ch in text:
        if 'a' <= ch <= 'z':
            out.append(chr((ord(ch) - 97 + shift) % 26 + 97))
        elif 'A' <= ch <= 'Z':
            out.append(chr((ord(ch) - 65 + shift) % 26 + 65))
        else:
            out.append(ch)
    return ''.join(out)


CIPHERTEXT = base64.b64encode(caesar(FLAG, SHIFT).encode()).decode()

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Postcard</title>
<style>body{{font-family:Georgia,serif;max-width:40rem;margin:4rem auto;padding:0 1rem;color:#1e2530}}
h1{{border-top:3px solid #123a73;padding-top:.5rem}}
.card{{border:1px dashed #8a6d3b;background:#fffaf0;padding:1.25rem;line-height:1.6}}
code{{background:#e9eef6;padding:.2rem .4rem;word-break:break-all}}</style>
</head><body><h1>Intercepted postcard</h1><div class="card">
<p>Dear J,</p><p>The weather in Rome is perfect. As promised, here is the code. Julius would be proud:
the letters only took a short walk.</p>
<p><code>{code}</code></p><p>Wish you were here,<br>M.</p></div>
<p><a href="/postcard.txt">Download as text</a></p></body></html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = 'Postcard/1.0'

    def send(self, status, body, content_type):
        payload = body.encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = self.path.split('?', 1)[0]
        if path == '/':
            self.send(200, PAGE.format(code=html.escape(CIPHERTEXT)), 'text/html; charset=utf-8')
        elif path == '/postcard.txt':
            self.send(200, CIPHERTEXT + '\n', 'text/plain; charset=utf-8')
        else:
            self.send(404, 'Not found\n', 'text/plain; charset=utf-8')

    def log_message(self, fmt, *args):
        print('%s - %s' % (self.address_string(), fmt % args))


if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', 8080), Handler).serve_forever()
