"""One access policy for HTTP and socket standings, including durable freezes."""
import json
from datetime import datetime
from models.settings import Settings
from models.user import User
from services.scoring import ScoringService
from utils.identity import split_vit_name


def _with_identity(row):
    if 'display_name' in row and 'reg_no' in row:
        return row
    display_name, reg_no = split_vit_name(row.get('affiliation'), row['name'])
    row = dict(row)
    row.setdefault('display_name', display_name)
    row.setdefault('reg_no', reg_no)
    return row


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
        participants = (row for row in snapshot.get('rows', []) if row['id'] not in excluded)
        return [dict(_with_identity(row), rank=rank) for rank, row in enumerate(participants, 1)]
    from services.cache import cache_service
    key = 'scoreboard:individual'
    cached = cache_service.get(key)
    if isinstance(cached, dict) and cached.get('admin_ids') == admin_ids:
        return [_with_identity(row) for row in cached['rows']]
    rows = ScoringService.get_scoreboard(admin_ids=admin_ids)
    cache_service.set(key, {'admin_ids': admin_ids, 'rows': rows}, ttl=60)
    return rows
