"""Collect the versions of every technology the platform runs, for vulnerability checks.

Admin-only: an exact version list is a ready-made exploit shopping list for anyone else.
Everything is read live where possible so the list cannot drift from what is deployed.
"""
import json
import platform
import ssl
import subprocess
from importlib import metadata
from pathlib import Path

from flask import current_app
from sqlalchemy import text

from models import db

ROOT = Path(__file__).resolve().parent.parent

# Libraries vendored into static/vendor (see static/vendor/README.md) or loaded from a CDN.
BROWSER_LIBRARIES = [
    ('Bootstrap', '5.3.0', 'static/vendor'),
    ('Bootstrap Icons', '1.10.0', 'static/vendor'),
    ('Socket.IO client', '4.5.4', 'static/vendor and cdn.socket.io (admin notifications)'),
]


def _safe(fn):
    try:
        return fn()
    except Exception as error:  # noqa: BLE001 - one broken probe must not hide the rest
        current_app.logger.warning('Version probe failed: %s', error)
        return None


def _os_release():
    data = {}
    for line in Path('/etc/os-release').read_text().splitlines():
        key, _, value = line.partition('=')
        data[key] = value.strip('"')
    return data.get('PRETTY_NAME')


def _runtime():
    rows = [
        ('Python', platform.python_version()),
        ('OpenSSL (Python)', ssl.OPENSSL_VERSION.removeprefix('OpenSSL ')),
        ('App container OS', _safe(_os_release) or platform.platform()),
    ]
    # Written by the Docker frontend build stage, outside the publicly served dist folder.
    node = Path(current_app.config['ARENA_DIST']).parent / 'node-version.txt'
    if node.is_file():
        rows.append(('Node.js (frontend build)', node.read_text().strip()))
    rows.append(('Database server', _safe(lambda: db.session.execute(text('SELECT VERSION()')).scalar())))

    def redis_version():
        from services.cache import cache_service
        return cache_service.redis_client.info('server').get('redis_version')
    rows.append(('Redis server', _safe(redis_version)))

    def docker_cli():
        out = subprocess.run(['docker', '--version'], capture_output=True, text=True, timeout=5)
        return out.stdout.strip().removeprefix('Docker version ') or None
    rows.append(('Docker CLI (app container)', _safe(docker_cli)))
    return [{'name': name, 'version': version} for name, version in rows if version]


def _docker():
    from services.container_manager import container_orchestrator

    container_orchestrator._ensure_docker_client()
    client = container_orchestrator.docker_client
    if client is None:
        return [], [], []

    host = []
    info = _safe(client.version) or {}
    if info:
        host.append({'name': 'Docker Engine', 'version': info.get('Version')})
        host.append({'name': 'containerd', 'version': next(
            (c.get('Version') for c in info.get('Components', []) if c.get('Name') == 'containerd'), None)})
        host.append({'name': 'Docker API', 'version': info.get('ApiVersion')})
    details = _safe(client.info) or {}
    if details:
        host.append({'name': 'Host OS', 'version': details.get('OperatingSystem')})
        host.append({'name': 'Host kernel', 'version': details.get('KernelVersion')})

    def describe(image, label):
        env = dict(item.split('=', 1) for item in (image.attrs.get('Config', {}).get('Env') or []) if '=' in item)
        versions = {k.removesuffix('_VERSION').title(): v for k, v in env.items()
                    if k.endswith('_VERSION') and not k.startswith(('GPG', 'PIP', 'SETUPTOOLS', 'WHEEL'))}
        return {
            'name': label,
            'image': ', '.join(image.tags) or image.short_id,
            'versions': versions,
            'created': (image.attrs.get('Created') or '')[:10],
        }

    services = []
    for container in sorted(_safe(client.containers.list) or [], key=lambda c: c.name):
        labels = container.labels or {}
        if 'com.docker.compose.service' not in labels:
            continue  # challenge instances are listed by image below
        services.append(describe(container.image, labels['com.docker.compose.service']))

    from models.challenge import Challenge
    challenges = []
    for name, image_name in (Challenge.query.with_entities(Challenge.name, Challenge.docker_image)
                             .filter(Challenge.docker_image.isnot(None)).order_by(Challenge.name)):
        image = _safe(lambda: client.images.get(image_name))
        if image is not None:
            challenges.append(describe(image, name))
        else:
            challenges.append({'name': name, 'image': image_name, 'versions': {}, 'created': 'not pulled'})
    return [row for row in host if row['version']], services, challenges


def _frontend_packages():
    package = json.loads((ROOT / 'frontend' / 'package.json').read_text())
    lock = json.loads((ROOT / 'frontend' / 'package-lock.json').read_text())['packages']
    rows = []
    for section, scope in (('dependencies', 'runtime'), ('devDependencies', 'build')):
        for name in sorted(package.get(section, {})):
            rows.append({'name': name, 'version': lock.get(f'node_modules/{name}', {}).get('version'),
                         'scope': scope})
    return rows


def collect_versions():
    host, services, challenges = _safe(_docker) or ([], [], [])
    python_packages = sorted(
        ({'name': dist.metadata['Name'], 'version': dist.version} for dist in metadata.distributions()),
        key=lambda row: row['name'].lower(),
    )
    return {
        'runtime': _runtime(),
        'host': host,
        'services': services,
        'challenge_images': challenges,
        'python_packages': python_packages,
        'frontend_packages': _safe(_frontend_packages) or [],
        'browser_libraries': [{'name': n, 'version': v, 'source': s} for n, v, s in BROWSER_LIBRARIES],
    }
