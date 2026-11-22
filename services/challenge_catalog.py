"""Select the challenges a user can see in the catalog."""
from models.challenge import Challenge


def catalog_challenges_for(user, ctf_status):
    """Return published challenges the user can see, ordered by category then name.

    Participants see every published, enabled challenge while the event runs.
    Admins also see disabled ones.
    """
    if not user.is_admin and ctf_status != 'running':
        return []

    query = Challenge.query.filter(Challenge.is_visible.is_(True))
    if not user.is_admin:
        query = query.filter(Challenge.is_enabled.is_(True))
    return query.order_by(Challenge.category, Challenge.name).all()
