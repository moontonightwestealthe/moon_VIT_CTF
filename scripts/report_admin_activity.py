"""Report historical activity for current admins without changing the database."""

import os
from pathlib import Path
import sys

from flask import Flask

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import config
from models import db
import models.challenge  # Register Challenge for the activity models' relationships.
from models.hint import HintUnlock
from models.submission import Solve, Submission
from models.user import User


def report_admin_activity():
    admins = sorted(User.current_admins(), key=lambda admin: admin.id)
    if not admins:
        print('No admin accounts found.')
        return

    admin_ids = [admin.id for admin in admins]
    counts = {}
    for model in (Solve, HintUnlock, Submission):
        counts[model] = dict(
            db.session.query(model.user_id, db.func.count(model.id))
            .filter(model.user_id.in_(admin_ids))
            .group_by(model.user_id)
            .all()
        )

    for admin in admins:
        print(
            f'{admin.id} ({admin.username}) '
            f'solves={counts[Solve].get(admin.id, 0)} '
            f'hint_unlocks={counts[HintUnlock].get(admin.id, 0)} '
            f'submissions={counts[Submission].get(admin.id, 0)}'
        )


if __name__ == '__main__':
    # Use the same configuration as the web app without its startup jobs or schema writes.
    app = Flask(__name__)
    app.config.from_object(config[os.getenv('FLASK_ENV', 'development')])
    db.init_app(app)
    with app.app_context():
        report_admin_activity()
