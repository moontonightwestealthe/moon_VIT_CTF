"""Harbor Lane: a simple self-contained OSINT challenge for CyberArena.

Everything is fictional and served by this container: a bakery site, a small social network
("Crumbs"), and a staff portal that resets accounts with a security question.
The flag comes from the FLAG environment variable, which the platform sets per participant.
"""
import html
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

FLAG = os.environ.get('FLAG', 'CYS{local_test_flag}')
PORTAL_USER = 'mira'
PET_NAME = 'biscuit'

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>
<style>body{{font-family:Georgia,serif;max-width:40rem;margin:4rem auto;padding:0 1rem;color:#1e2530}}
h1{{border-top:3px solid #123a73;padding-top:.5rem}}nav a{{margin-right:1rem}}
.post{{border-left:3px solid #c9a227;padding:.25rem 1rem;margin:1rem 0;background:#fbf8ef}}
.muted{{color:#5b6573;font-size:.9rem}}input{{font:inherit;padding:.2rem .4rem}}
code{{background:#e9eef6;padding:.1rem .3rem}}</style>
</head><body>{nav}<h1>{title}</h1>{body}</body></html>"""

BAKERY_NAV = '<nav><a href="/">Home</a><a href="/team">Our team</a><a href="/portal">Staff portal</a></nav>'
CRUMBS_NAV = '<nav><a href="/crumbs">Crumbs</a></nav>'

PROFILES = {
    'mira_bakes': {
        'name': 'Mira O.',
        'bio': 'Flour, butter, early mornings. Head baker somewhere by the harbour.',
        'posts': [
            ('3 days ago', 'Sourdough number 400 this year. Still not bored.'),
            ('2 weeks ago', 'Five years ago today I brought home my very first pet. Happy gotcha day, '
                            'Biscuit! Still the best boy, still steals croissants.'),
            ('1 month ago', 'Back at Harbor Lane at 5am again. The ovens do not light themselves.'),
        ],
    },
    'theo_ferments': {
        'name': 'Theo P.',
        'bio': 'Pastry, coffee and bad puns.',
        'posts': [('1 week ago', 'Laminated dough is just croissant origami.')],
    },
}


class Handler(BaseHTTPRequestHandler):
    server_version = 'HarborLane/1.0'

    def send_page(self, status, title, body, nav=BAKERY_NAV):
        payload = PAGE.format(title=html.escape(title), body=body, nav=nav).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        url = urlsplit(self.path)
        path, query = url.path.rstrip('/') or '/', parse_qs(url.query)

        if path == '/':
            self.send_page(200, 'Harbor Lane Bakery', '<p>Fresh bread by the water since 2011.</p>'
                           '<p>Our staff portal uses security questions, so nobody ever needs a '
                           'password manager.</p>')
        elif path == '/team':
            self.send_page(200, 'Our team', '<p><strong>Mira Okafor</strong>, head baker. Staff '
                           'portal usernames are first names in lower case. Mira shares her bakes on '
                           'Crumbs as <code>@mira_bakes</code>.</p>'
                           '<p><strong>Theo Park</strong>, pastry chef. On Crumbs as '
                           '<code>@theo_ferments</code>.</p>')
        elif path == '/crumbs':
            self.send_page(200, 'Crumbs', '<p>The social network for people who bake.</p>'
                           '<form action="/crumbs/profile"><label>Find a baker: @'
                           '<input name="u" placeholder="handle"></label> <button>Go</button></form>',
                           nav=CRUMBS_NAV)
        elif path in ('/crumbs/profile',) or path.startswith('/crumbs/@'):
            handle = (query.get('u', [''])[0] if path == '/crumbs/profile' else path[len('/crumbs/@'):])
            handle = handle.strip().lstrip('@').lower()
            profile = PROFILES.get(handle)
            if not profile:
                self.send_page(404, 'Crumbs', '<p>No baker by that handle.</p>', nav=CRUMBS_NAV)
                return
            posts = ''.join(f'<div class="post"><p>{html.escape(text)}</p>'
                            f'<p class="muted">{html.escape(when)}</p></div>'
                            for when, text in profile['posts'])
            self.send_page(200, f"{profile['name']} (@{handle})",
                           f"<p>{html.escape(profile['bio'])}</p>{posts}", nav=CRUMBS_NAV)
        elif path == '/portal':
            user = query.get('user', [''])[0].strip().lower()
            answer = query.get('answer', [''])[0].strip().lower()
            form = ('<form><p><label>Username <input name="user"></label></p>'
                    '<p><label>Security question: what was the name of your first pet? '
                    '<input name="answer"></label></p><button>Reset password</button></form>')
            if not user and not answer:
                self.send_page(200, 'Staff portal', '<p>Forgot your password? Answer your security '
                               'question.</p>' + form)
            elif user == PORTAL_USER and answer == PET_NAME:
                self.send_page(200, 'Staff portal', '<p>Welcome back, Mira. Your recovery code is:</p>'
                               f'<p><code>{html.escape(FLAG)}</code></p>')
            else:
                self.send_page(403, 'Staff portal', '<p>That answer does not match our records.</p>' + form)
        else:
            self.send_page(404, 'Not found', '<p>Nothing here.</p>')

    def log_message(self, fmt, *args):
        print('%s - %s' % (self.address_string(), fmt % args))


if __name__ == '__main__':
    ThreadingHTTPServer(('0.0.0.0', 8080), Handler).serve_forever()
