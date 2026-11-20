from pathlib import Path

from flask import Blueprint, current_app, send_from_directory


arena_bp = Blueprint('arena', __name__)


def arena_page():
    dist = Path(current_app.config['ARENA_DIST'])
    if current_app.config['SERVE_ARENA'] and (dist / 'index.html').is_file():
        return send_from_directory(dist, 'index.html', max_age=0)
    return None


@arena_bp.get('/arena-assets/<path:filename>')
def assets(filename):
    return send_from_directory(current_app.config['ARENA_DIST'], filename)
