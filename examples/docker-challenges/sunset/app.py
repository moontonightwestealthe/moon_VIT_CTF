"""Sunset: a simple file forensics challenge for CyberArena.

The flag comes from the FLAG environment variable, which the platform sets per participant.
It is base64-encoded and appended after the PNG's IEND chunk, where image viewers stop reading.
"""
import base64
import os
import struct
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FLAG = os.environ.get('FLAG', 'CYS{local_test_flag}')


def png_chunk(kind, data):
    return (struct.pack('>I', len(data)) + kind + data
            + struct.pack('>I', zlib.crc32(kind + data) & 0xFFFFFFFF))


def build_png():
    width, height = 160, 90
    rows = []
    for y in range(height):
        row = bytearray(b'\x00')  # filter type: none
        for x in range(width):
            row += bytes((255 - y, 120 + y // 2, 60 + x // 2))
        rows.append(bytes(row))
    header = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    return (b'\x89PNG\r\n\x1a\n'
            + png_chunk(b'IHDR', header)
            + png_chunk(b'tEXt', b'Software\x00HolidayCam 2.1')
            + png_chunk(b'tEXt', b'Comment\x00Nothing to see here.')
            + png_chunk(b'IDAT', zlib.compress(b''.join(rows), 9))
            + png_chunk(b'IEND', b'')
            + b'\nnote=' + base64.b64encode(FLAG.encode()) + b'\n')


IMAGE = build_png()

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Sunset</title>
<style>body{font-family:Georgia,serif;max-width:40rem;margin:4rem auto;padding:0 1rem;color:#1e2530}
h1{border-top:3px solid #123a73;padding-top:.5rem}img{width:100%;image-rendering:pixelated}</style>
</head><body><h1>Lost &amp; found: photo desk</h1>
<p>A traveller left this holiday snap on a shared drive. They swear they wrote a note "inside the
photo" before uploading it, but every viewer just shows a sunset.</p>
<p><img src="/sunset.png" alt="A pixel sunset"></p>
<p><a href="/sunset.png" download>Download sunset.png</a></p></body></html>"""


class Handler(BaseHTTPRequestHandler):
    server_version = 'Sunset/1.0'

    def send(self, status, payload, content_type):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = self.path.split('?', 1)[0]
        if path == '/':
            self.send(200, PAGE.encode(), 'text/html; charset=utf-8')
        elif path == '/sunset.png':
            self.send(200, IMAGE, 'image/png')
        else:
            self.send(404, b'Not found\n', 'text/plain; charset=utf-8')

    def log_message(self, fmt, *args):
        print('%s - %s' % (self.address_string(), fmt % args))


if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', 8080), Handler).serve_forever()
