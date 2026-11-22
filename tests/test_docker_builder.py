import io
import json
import stat
import tarfile
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest import mock

from tests.ui_fixture import seed, app
from services import docker_builder as builder
from services.docker_builder import UploadError


def make_zip(path, entries):
    """entries: list of (name, data) or (name, data, unix_mode)."""
    with zipfile.ZipFile(path, 'w') as archive:
        for entry in entries:
            name, data, *mode = entry
            info = zipfile.ZipInfo(name)
            if mode:
                info.external_attr = mode[0] << 16
            archive.writestr(info, data)
    return path


def make_tar(path, members, mode='w'):
    """members: list of TarInfo-producing tuples (name, data, type, linkname)."""
    with tarfile.open(path, mode) as archive:
        for name, data, kind, link in members:
            info = tarfile.TarInfo(name)
            info.type = kind
            info.linkname = link or ''
            payload = data.encode() if isinstance(data, str) else data
            info.size = len(payload) if kind == tarfile.REGTYPE else 0
            archive.addfile(info, io.BytesIO(payload) if kind == tarfile.REGTYPE else None)
    return path


DOCKERFILE = 'FROM python:3.12-slim\nEXPOSE 8000\nCMD ["python", "-m", "http.server"]\n'


class ArchiveSafety(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.dest = self.tmp / 'out'

    def assertRejected(self, archive):
        with self.assertRaises(UploadError):
            builder.safe_extract(archive, self.dest)
        outside = [p for p in self.tmp.rglob('*') if 'evil' in p.name and self.dest not in p.parents]
        self.assertEqual(outside, [])

    def test_zip_traversal_and_absolute_paths(self):
        self.assertRejected(make_zip(self.tmp / 'a.zip', [('../evil.txt', 'x')]))
        self.assertRejected(make_zip(self.tmp / 'b.zip', [('/evil.txt', 'x')]))
        self.assertRejected(make_zip(self.tmp / 'c.zip', [('C:/evil.txt', 'x')]))
        self.assertRejected(make_zip(self.tmp / 'd.zip', [('ok/..\\..\\evil.txt', 'x')]))

    def test_zip_symlink(self):
        self.assertRejected(make_zip(self.tmp / 's.zip', [('evil', '/etc/passwd', stat.S_IFLNK | 0o777)]))

    def test_tar_traversal_links_and_devices(self):
        self.assertRejected(make_tar(self.tmp / 'a.tar', [('../evil', 'x', tarfile.REGTYPE, None)]))
        self.assertRejected(make_tar(self.tmp / 'b.tar', [('evil', '', tarfile.SYMTYPE, '/etc/passwd')]))
        self.assertRejected(make_tar(self.tmp / 'c.tar', [('evil', '', tarfile.LNKTYPE, 'Dockerfile')]))
        self.assertRejected(make_tar(self.tmp / 'd.tar', [('evil', '', tarfile.CHRTYPE, None)]))
        self.assertRejected(make_tar(self.tmp / 'e.tar', [('evil', '', tarfile.FIFOTYPE, None)]))

    def test_entry_and_size_budgets(self):
        archive = make_zip(self.tmp / 'many.zip', [(f'f{i}', 'x') for i in range(5)])
        with mock.patch.object(builder, 'MAX_ENTRIES', 3):
            self.assertRaises(UploadError, builder.safe_extract, archive, self.dest)
        big = make_tar(self.tmp / 'big.tar.gz', [('Dockerfile', 'x' * 5000, tarfile.REGTYPE, None)], 'w:gz')
        with mock.patch.object(builder, 'MAX_UNCOMPRESSED', 1000):
            self.assertRaises(UploadError, builder.safe_extract, big, self.tmp / 'big')

    def test_valid_archives_and_context_discovery(self):
        root_zip = make_zip(self.tmp / 'root.zip', [('Dockerfile', DOCKERFILE), ('app/main.py', 'print(1)')])
        builder.safe_extract(root_zip, self.dest)
        self.assertEqual(builder.find_context(self.dest.resolve()), self.dest.resolve())
        self.assertEqual((self.dest / 'app' / 'main.py').read_text(), 'print(1)')

        nested = make_tar(self.tmp / 'nested.tgz', [('hello/Dockerfile', DOCKERFILE, tarfile.REGTYPE, None),
                                                    ('hello/challenge.yml', 'name: Hi', tarfile.REGTYPE, None)], 'w:gz')
        out = self.tmp / 'nested'
        builder.safe_extract(nested, out)
        self.assertEqual(builder.find_context(out.resolve()).name, 'hello')

        two = make_zip(self.tmp / 'two.zip', [('a/Dockerfile', DOCKERFILE), ('b/Dockerfile', DOCKERFILE)])
        builder.safe_extract(two, self.tmp / 'two')
        self.assertRaises(UploadError, builder.find_context, (self.tmp / 'two').resolve())

    def test_archive_kind(self):
        self.assertEqual(builder.archive_kind(make_zip(self.tmp / 'k.zip', [('Dockerfile', DOCKERFILE)])), 'zip')
        self.assertEqual(builder.archive_kind(make_tar(self.tmp / 'k.tar', [('Dockerfile', DOCKERFILE, tarfile.REGTYPE, None)])), 'tar')
        self.assertEqual(builder.archive_kind(make_tar(self.tmp / 'i.tar', [('manifest.json', '[]', tarfile.REGTYPE, None)])), 'image')
        junk = self.tmp / 'junk.bin'
        junk.write_bytes(b'not an archive')
        self.assertRaises(UploadError, builder.archive_kind, junk)


class Manifest(unittest.TestCase):
    def test_valid_manifest(self):
        data, warnings = builder.parse_manifest(
            'name: Roman\ncategory: Crypto\ndifficulty: EASY\npoints: "50"\nflag_mode: dynamic\n'
            'flag_prefix: VIT\nflag_path: /flag.txt\nhints:\n  - {content: Caesar, cost: 10}\n  - Plain text hint\n')
        self.assertEqual(warnings, [])
        self.assertEqual(data['difficulty'], 'easy')
        self.assertEqual(data['points'], 50)
        self.assertEqual(data['hints'], [{'content': 'Caesar', 'cost': 10}, {'content': 'Plain text hint', 'cost': 0}])

    def test_invalid_and_unknown(self):
        self.assertRaises(UploadError, builder.parse_manifest, 'name: [unclosed')
        self.assertRaises(UploadError, builder.parse_manifest, '- just\n- a list\n')
        self.assertEqual(builder.parse_manifest(''), ({}, []))
        data, warnings = builder.parse_manifest(
            'name: X\ncolour: red\npoints: lots\ndifficulty: brutal\nflag_path: flag.txt\n'
            'flag_prefix: "bad prefix!"\nhints: [{cost: 5}]\n')
        self.assertEqual(data, {'name': 'X', 'hints': []})
        self.assertEqual(len(warnings), 6)

    def test_python_tags_are_not_executed(self):
        self.assertRaises(UploadError, builder.parse_manifest, "name: !!python/object/apply:os.system ['echo hi']")

    def test_image_tag(self):
        when = datetime(2026, 11, 21, 18, 30, 5)
        self.assertEqual(builder.image_tag('Roman Challenge!', when), 'cyberarena/roman-challenge:20261121183005')
        self.assertEqual(builder.image_tag('hello-web.tar.gz', when), 'cyberarena/hello-web:20261121183005')
        self.assertEqual(builder.image_tag('###', when), 'cyberarena/challenge:20261121183005')


class Jobs(unittest.TestCase):
    def setUp(self):
        seed()
        self.ctx = app.app_context()
        self.ctx.push()
        self.root = Path(tempfile.mkdtemp())
        app.config['DOCKER_UPLOAD_FOLDER'] = str(self.root)
        self.client = mock.MagicMock()
        self.image = mock.MagicMock(attrs={'Config': {'ExposedPorts': {'8000/tcp': {}}}})
        self.client.images.get.return_value = self.image
        patcher = mock.patch.object(builder, '_docker_client', return_value=self.client)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.ctx.pop)

    def run_job(self, make):
        job_id = builder.new_job_id()
        folder = builder.upload_dir(app, job_id)
        archive = make(folder / 'upload')
        builder.start_job(app, job_id=job_id, archive_path=archive, filename=archive.name,
                          sha256='0' * 64, user_id=1, run_inline=True)
        self.assertFalse(folder.exists(), 'work folder must be removed')
        return builder.get_job(job_id)

    def test_build_success_allows_image(self):
        self.client.api.build.return_value = iter([{'stream': 'Step 1/3 : FROM python'}, {'stream': 'Successfully built'}])
        job = self.run_job(lambda base: make_zip(base.with_suffix('.zip'), [
            ('Dockerfile', DOCKERFILE), ('challenge.yml', 'name: Hello Web\npoints: 100\nextra: 1\n')]))
        self.assertEqual(job['status'], 'done', job)
        self.assertTrue(job['image'].startswith('cyberarena/hello-web:'))
        self.assertEqual(job['exposed_ports'], ['8000/tcp'])
        self.assertEqual(job['manifest'], {'name': 'Hello Web', 'points': 100})
        self.assertEqual(len(job['warnings']), 1)
        self.assertIn('Successfully built', job['log'])
        from models.settings import DockerSettings
        self.assertTrue(DockerSettings.get_config().is_image_allowed(job['image']))
        kwargs = self.client.api.build.call_args.kwargs
        self.assertTrue(kwargs['rm'] and kwargs['forcerm'] and kwargs['decode'])

    def test_build_error_and_missing_expose(self):
        self.client.api.build.return_value = iter([{'error': 'boom', 'errorDetail': {'message': 'boom'}}])
        job = self.run_job(lambda base: make_zip(base.with_suffix('.zip'), [('Dockerfile', DOCKERFILE)]))
        self.assertEqual((job['status'], job['error']), ('error', 'Build failed: boom'))

        self.client.api.build.return_value = iter([])
        self.image.attrs = {'Config': {}}
        job = self.run_job(lambda base: make_zip(base.with_suffix('.zip'), [('Dockerfile', DOCKERFILE)]))
        self.assertEqual(job['status'], 'error')
        self.assertIn('EXPOSE', job['error'])

    def test_unsafe_archive_fails_job_without_building(self):
        job = self.run_job(lambda base: make_zip(base.with_suffix('.zip'), [('../evil', 'x')]))
        self.assertEqual(job['status'], 'error')
        self.client.api.build.assert_not_called()

    def test_saved_image_is_loaded_and_tagged(self):
        loaded = mock.MagicMock(tags=['vendor/thing:1'], short_id='sha256:abc')
        self.client.images.load.return_value = [loaded]
        job = self.run_job(lambda base: make_tar(base.with_suffix('.tar'), [
            ('manifest.json', json.dumps([{'RepoTags': ['vendor/thing:1']}]), tarfile.REGTYPE, None)]))
        self.assertEqual(job['status'], 'done', job)
        self.assertEqual(job['kind'], 'image')
        repository, version = job['image'].rsplit(':', 1)
        loaded.tag.assert_called_once_with(repository, version)
        self.client.api.build.assert_not_called()

    def test_get_job_rejects_bad_ids(self):
        self.assertIsNone(builder.get_job('../../etc'))
        self.assertIsNone(builder.get_job('0' * 32))


if __name__ == '__main__':
    unittest.main()
