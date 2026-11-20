from datetime import datetime

from flask import has_request_context
from flask_login import current_user

from models import db


class ActUnlock(db.Model):
    """Track the ACTs each participant can access."""

    __tablename__ = 'act_unlocks'

    id = db.Column(db.Integer, primary_key=True)
    act = db.Column(db.String(20), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    unlocked_by_challenge_id = db.Column(db.Integer, db.ForeignKey('challenges.id', ondelete='SET NULL'))
    unlocked_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship('User', backref='act_unlocks')
    challenge = db.relationship('Challenge', backref='act_unlocks')

    @staticmethod
    def unlock_act(act, user_id, challenge_id=None):
        if act in ActUnlock.get_unlocked_acts(user_id):
            return False
        db.session.add(ActUnlock(act=act, user_id=user_id, unlocked_by_challenge_id=challenge_id))
        return True

    @staticmethod
    def get_unlocked_acts(user_id):
        if has_request_context() and current_user.is_authenticated and current_user.is_admin:
            return ['ACT I', 'ACT II', 'ACT III', 'ACT IV', 'ACT V']
        acts = ActUnlock.query.filter_by(user_id=user_id).order_by(ActUnlock.unlocked_at)
        return list(dict.fromkeys(['ACT I', *(record.act for record in acts)]))
