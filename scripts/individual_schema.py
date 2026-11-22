"""Upgrade databases created before the individual OAuth competition."""

import json
from datetime import datetime

from sqlalchemy import inspect, text

from models import db
from models.settings import Settings


GATING_TABLES = ('challenge_unlocks', 'challenge_prerequisites', 'act_unlocks', 'act_releases')
GATING_COLUMNS = {
    'challenge_flags': ('unlocks_challenge_id',),
    'challenges': ('act', 'is_hidden', 'unlock_mode', 'unlocks_act'),
}


def _drop_challenge_gating(connection):
    """Remove the retired prerequisite, flag-unlock and ACT tables and columns. Challenges are linear."""
    for table in GATING_TABLES:
        if inspect(connection).has_table(table):
            connection.execute(text(f'DROP TABLE {table}'))

    for table, retired in GATING_COLUMNS.items():
        schema = inspect(connection)
        if not schema.has_table(table):
            continue
        present = {column['name'] for column in schema.get_columns(table)} & set(retired)
        if not present:
            continue
        # MariaDB refuses to drop a column that a foreign key or index still uses.
        for key in schema.get_foreign_keys(table):
            if key.get('name') and present & set(key['constrained_columns']):
                connection.execute(text(f'ALTER TABLE {table} DROP FOREIGN KEY {key["name"]}'))
        for index in inspect(connection).get_indexes(table):
            if present & set(index['column_names']):
                on_table = '' if connection.dialect.name == 'sqlite' else f' ON {table}'
                connection.execute(text(f'DROP INDEX {index["name"]}{on_table}'))
        for column in sorted(present):
            connection.execute(text(f'ALTER TABLE {table} DROP COLUMN {column}'))

    if inspect(connection).has_table('settings'):
        settings = Settings.__table__
        connection.execute(settings.delete().where(settings.c.key == 'act_system_enabled'))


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

        _drop_challenge_gating(connection)

    snapshot = Settings.get('scoreboard_snapshot')
    if snapshot:
        snapshot = json.loads(snapshot)
        if 'rows' not in snapshot:
            from services.scoring import ScoringService

            snapshot = {'at': datetime.utcnow().isoformat() + 'Z', 'rows': ScoringService.get_scoreboard()}
            Settings.set('scoreboard_snapshot', json.dumps(snapshot))
