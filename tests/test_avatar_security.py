"""Profile picture uploads must never store or serve anything but re-encoded pixels."""
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from tests.ui_fixture import app, seed

SETTINGS = '/api/profile/settings'
SHELL = b'<?php system($_GET["c"]); ?><script>alert(document.domain)</script><html><body>x'


def picture(fmt='PNG', size=(64, 48), mode='RGB', **save):
    output = io.BytesIO()
    Image.new(mode, size, (200, 30, 30) if mode == 'RGB' else 0).save(output, fmt, **save)
    return output.getvalue()


class AvatarSecurityTests(unittest.TestCase):
    def setUp(self):
        seed()
        folder = self.enterContext(TemporaryDirectory(dir=Path.cwd()))
        self.folder = Path(folder)
        self.enterContext(patch.dict(app.config, {'AVATAR_UPLOAD_FOLDER': folder}))
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session['_user_id'] = '2:fixture-player'
            from tests.ui_fixture import register_test_session
            register_test_session(session)
            session['_fresh'] = True
        self.token = self.client.get('/api/session').json['csrf_token']

    def upload(self, data, name):
        response = self.client.post(SETTINGS, data={'avatar': (io.BytesIO(data), name)},
                                    content_type='multipart/form-data', headers={'X-CSRF-Token': self.token})
        response.request.input_stream.close()
        return response

    def stored(self):
        return [path.read_bytes() for path in self.folder.iterdir()]

    def test_polyglot_payloads_are_stripped(self):
        for fmt, name in (('PNG', 'shell.png'), ('JPEG', 'shell.jpg'), ('WEBP', 'shell.webp')):
            with self.subTest(fmt=fmt):
                response = self.upload(picture(fmt) + SHELL, name)
                self.assertEqual(response.status_code, 200)
                (data,) = self.stored()
                self.assertNotIn(b'<?php', data)
                self.assertNotIn(b'<script', data)
                with Image.open(io.BytesIO(data)) as image:
                    self.assertEqual(image.format, fmt)

    def test_metadata_is_removed(self):
        exif = Image.Exif()
        exif[0x010F] = 'GPS-LEAK-CAMERA'
        response = self.upload(picture('JPEG', exif=exif.tobytes()), 'photo.jpg')
        self.assertEqual(response.status_code, 200)
        (data,) = self.stored()
        self.assertNotIn(b'GPS-LEAK-CAMERA', data)

    def test_rejects_disguised_and_hostile_files(self):
        cases = {
            'shell.php': b'<?php echo 1; ?>',
            'shell.png.php': picture('PNG'),
            'page.png': b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR' + SHELL,  # valid magic, broken image
            'vector.svg': b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>',
            'anim.gif': picture('GIF'),
            'gif-as.png': picture('GIF'),
            'png-as.jpg': picture('PNG'),
            'huge.png': picture('PNG', size=(5000, 5000), mode='1'),
        }
        for name, data in cases.items():
            with self.subTest(name=name):
                self.assertEqual(self.upload(data, name).status_code, 400)
        self.assertEqual(self.stored(), [])

    def test_large_images_are_downscaled(self):
        self.assertEqual(self.upload(picture('PNG', size=(2000, 1000)), 'wide.png').status_code, 200)
        (data,) = self.stored()
        with Image.open(io.BytesIO(data)) as image:
            self.assertEqual(max(image.size), 512)

    def test_served_with_locked_down_headers(self):
        url = self.upload(picture('PNG'), 'me.png').json['avatar_url']
        with self.client.get(url) as response:
            self.assertEqual(response.mimetype, 'image/png')
            self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')
            self.assertIn('sandbox', response.headers['Content-Security-Policy'])
            self.assertIn("default-src 'none'", response.headers['Content-Security-Policy'])
        for bad in ('../../app.py', 'x.php', 'a' * 32 + '.html', 'A' * 32 + '.png'):
            with self.subTest(bad=bad):
                self.assertEqual(self.client.get(f'/avatars/{bad}').status_code, 404)


if __name__ == '__main__':
    unittest.main()
