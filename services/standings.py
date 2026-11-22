"""One access policy for HTTP and socket standings, including durable freezes."""
import json
from datetime import datetime
from sqlalchemy.orm import load_only
from models.settings import Settings
from models.user import User
from services.scoring import ScoringService
from utils.identity import split_vit_name


def _with_identity(row, profile=None):
    if profile is None and 'public_name' in row:
        return row
    row = dict(row)
    affiliation = row.pop('affiliation', None)
    username = row.pop('username', row.get('name'))
    row.pop('display_name', None)
    if profile is None:
        name, reg_no = split_vit_name(affiliation, username)
        profile = {'public_name': name, 'reg_no': reg_no, 'avatar_url': row.get('avatar_url')}
    return {**row, **profile, 'name': profile['public_name']}


def frozen_snapshot():
    raw = Settings.get('scoreboard_snapshot')
    return json.loads(raw) if raw else None


def set_frozen(enabled):
    if enabled and not frozen_snapshot():
        snapshot = {
            'at': datetime.utcnow().isoformat() + 'Z',
            'rows': ScoringService.get_scoreboard(),
        }
        Settings.set('scoreboard_snapshot', json.dumps(snapshot))
    elif not enabled:
        Settings.set('scoreboard_snapshot', None)


def standings_for(user):
    if not user.is_authenticated:
        return []
    if not user.is_admin and (not Settings.is_ctf_started() or not Settings.get('scoreboard_visible', True, type='bool')):
        return []
    admin_ids = sorted(admin.id for admin in User.current_admins())
    snapshot = frozen_snapshot()
    if snapshot and not user.is_admin:
        excluded = set(admin_ids)
        participants = [row for row in snapshot.get('rows', []) if row['id'] not in excluded]
        profiles = {
            user.id: user.public_profile()
            for user in User.query.options(load_only(
                User.id, User.username, User.full_name, User.avatar_filename,
            )).filter(User.id.in_([row['id'] for row in participants]))
        }
        return [
            {**_with_identity(row, profiles.get(row['id'])), 'rank': rank}
            for rank, row in enumerate(participants, 1)
        ]
    from services.cache import cache_service
    key = 'scoreboard:individual'
    cached = cache_service.get(key)
    if isinstance(cached, dict) and cached.get('admin_ids') == admin_ids:
        return [_with_identity(row) for row in cached['rows']]
    rows = ScoringService.get_scoreboard(admin_ids=admin_ids)
    cache_service.set(key, {'admin_ids': admin_ids, 'rows': rows}, ttl=60)
    return rows
