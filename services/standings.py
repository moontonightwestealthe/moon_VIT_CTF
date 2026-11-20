"""One access policy for HTTP and socket standings, including durable freezes."""
import json
from datetime import datetime
from models.settings import Settings
from services.scoring import ScoringService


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
    snapshot = frozen_snapshot()
    if snapshot and not user.is_admin:
        return snapshot.get('rows', [])
    from services.cache import cache_service
    key = 'scoreboard:individual'
    rows = cache_service.get(key)
    if rows is None:
        rows = ScoringService.get_scoreboard()
        cache_service.set(key, rows, ttl=60)
    return rows
