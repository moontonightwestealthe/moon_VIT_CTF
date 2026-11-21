"""Select the challenges a user can see in the catalog."""
from flask import current_app

from models import db
from models.act_unlock import ActUnlock
from models.challenge import Challenge
from models.settings import Settings


def catalog_challenges_for(user, ctf_status):
    """Return (challenge, act name, locked) entries and their ACT context."""
    is_admin = user.is_admin
    if not is_admin and ctf_status != 'running':
        return [], [], False

    act_system_enabled = Settings.get('act_system_enabled', False, type='bool')
    query = Challenge.query.filter(db.or_(Challenge.is_visible.is_(True), Challenge.is_hidden.is_(True)))
    category_order = (Challenge.category, Challenge.name)
    order = (Challenge.act, *category_order) if act_system_enabled else category_order
    try:
        challenges = query.order_by(*order).all()
    except Exception as e:
        current_app.logger.warning(f"Error loading challenges with ACT system: {e}")
        act_system_enabled = False
        challenges = query.order_by(*category_order).all()

    unlocked_acts = []
    if act_system_enabled:
        try:
            unlocked_acts = ActUnlock.get_unlocked_acts(user.id)
        except Exception as e:
            current_app.logger.warning(f"Error loading ACT unlocks: {e}")
            act_system_enabled = False

    entries = []
    for challenge in challenges:
        act_name = (challenge.act or 'Uncategorized') if act_system_enabled else 'Challenges'
        if not is_admin:
            if act_system_enabled and act_name not in unlocked_acts:
                continue
            if not challenge.is_enabled:
                continue
        locked = not challenge.is_unlocked_for_user(user.id)
        if not is_admin and locked and (challenge.is_hidden or not challenge.is_visible):
            continue
        entries.append((challenge, act_name, locked))

    return entries, unlocked_acts, act_system_enabled
