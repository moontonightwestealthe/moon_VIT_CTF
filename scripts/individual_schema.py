"""Upgrade databases created before the individual OAuth competition."""

import json
import re
from datetime import datetime

from sqlalchemy import inspect, select, text

from models import db
from models.branching import ChallengeFlag
from models.challenge import Challenge
from models.settings import Settings
from utils.flag_hmac import DEFAULT_FLAG_PREFIX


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


def _upgrade_dynamic_flag_prefix(connection):
    schema = inspect(connection)
    if not schema.has_table('challenges'):
        return

    challenges = Challenge.__table__
    candidates = select(challenges.c.id, challenges.c.flag).where(
        challenges.c.docker_enabled.is_(True), challenges.c.flag.like('CYS{%')
    )
    if schema.has_table('challenge_flags'):
        flags = ChallengeFlag.__table__
        static_primary = select(flags.c.id).where(
            flags.c.challenge_id == challenges.c.id,
            flags.c.flag_label == 'Primary Flag',
            flags.c.flag_value == challenges.c.flag,
        ).exists()
        candidates = candidates.where(~static_primary)

    for challenge_id, flag in connection.execute(candidates).all():
        # Generated seeds contain 48 lowercase hex digits. Match the prefix case exactly.
        if re.fullmatch(r'CYS\{[0-9a-f]{48}\}', flag):
            connection.execute(text(
                'UPDATE challenges SET flag = :new_flag '
                'WHERE id = :challenge_id AND docker_enabled = TRUE AND flag = :old_flag'
            ), {'new_flag': DEFAULT_FLAG_PREFIX + flag[3:], 'challenge_id': challenge_id, 'old_flag': flag})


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
        _upgrade_dynamic_flag_prefix(connection)

    snapshot = Settings.get('scoreboard_snapshot')
    if snapshot:
        snapshot = json.loads(snapshot)
        if 'rows' not in snapshot:
            from services.scoring import ScoringService

            snapshot = {'at': datetime.utcnow().isoformat() + 'Z', 'rows': ScoringService.get_scoreboard()}
            Settings.set('scoreboard_snapshot', json.dumps(snapshot))
