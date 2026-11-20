"""Upgrade databases created before the individual OAuth competition."""

import json
from datetime import datetime

from sqlalchemy import inspect, text

from models import db
from models.settings import Settings


def ensure_individual_schema():
    with db.engine.begin() as connection:
        columns = {column['name'] for column in inspect(connection).get_columns('users')}
        if 'google_sub' not in columns:
            connection.execute(text('ALTER TABLE users ADD COLUMN google_sub VARCHAR(255) NULL'))

        user_schema = inspect(connection)
        indexes = user_schema.get_indexes('users') + user_schema.get_unique_constraints('users')
        if not any(index['column_names'] == ['google_sub'] and index.get('unique', True) for index in indexes):
            connection.execute(text('CREATE UNIQUE INDEX uq_users_google_sub ON users (google_sub)'))

        if 'password_hash' in columns:
            connection.execute(text('ALTER TABLE users DROP COLUMN password_hash'))

        if inspect(connection).has_table('flag_abuse_attempts'):
            connection.execute(text('DROP TABLE flag_abuse_attempts'))

    snapshot = Settings.get('scoreboard_snapshot')
    if snapshot:
        snapshot = json.loads(snapshot)
        if 'rows' not in snapshot:
            from services.scoring import ScoringService

            snapshot = {'at': datetime.utcnow().isoformat() + 'Z', 'rows': ScoringService.get_scoreboard()}
            Settings.set('scoreboard_snapshot', json.dumps(snapshot))
