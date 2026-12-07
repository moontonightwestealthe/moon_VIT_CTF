from datetime import datetime
from flask import current_app, has_request_context, url_for
from flask_login import UserMixin
from sqlalchemy.dialects.mysql import VARCHAR
from sqlalchemy.orm import deferred
from models import db
from utils.identity import split_vit_name

GOOGLE_DOMAIN = 'vitstudent.ac.in'
_display_name_type = db.String(40).with_variant(
    db.String(40, collation='NOCASE'), 'sqlite'
).with_variant(VARCHAR(40, charset='ascii', collation='ascii_general_ci'), 'mysql', 'mariadb')


class User(UserMixin, db.Model):
    """User model for authentication and profile"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    google_sub = db.Column(db.String(255), unique=True)
    
    # User info
    full_name = db.Column(db.String(120))
    display_name = deferred(db.Column(_display_name_type, nullable=True, unique=True, index=True))
    avatar_filename = db.Column(db.String(120), nullable=True)
    admin_granted = db.Column('is_admin', db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    
    # Timestamps & Tracking
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    last_ip_address = db.Column(db.String(45), nullable=True)
    
    # Relationships
    submissions = db.relationship('Submission', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    solves = db.relationship('Solve', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    
    @property
    def public_name(self):
        return split_vit_name(self.full_name, self.username)[0]

    @property
    def reg_no(self):
        return split_vit_name(self.full_name, self.username)[1]

    @property
    def avatar_url(self):
        if not self.avatar_filename:
            return None
        if has_request_context():
            return url_for('auth.serve_avatar', filename=self.avatar_filename)
        return f'/avatars/{self.avatar_filename}'

    def public_profile(self):
        name, reg_no = split_vit_name(self.full_name, self.username)
        return {'public_name': name, 'reg_no': reg_no, 'avatar_url': self.avatar_url}

    @property
    def is_configured_admin(self):
        return bool(self.email and self.email.lower().endswith('@vitstudent.ac.in') and self.email.lower() in current_app.config['GOOGLE_ADMIN_EMAILS'])

    @property
    def is_admin(self):
        return bool(self.google_sub and self.is_configured_admin)

    @classmethod
    def current_admins(cls):
        """Return accounts that have admin access under the current configuration."""
        candidates = cls.query.filter(
            cls.google_sub.isnot(None),
            cls.email.in_(current_app.config['GOOGLE_ADMIN_EMAILS']),
        )
        # Apply the property for exact email matching even on case-insensitive databases.
        return [user for user in candidates if user.is_admin]

    def get_id(self):
        return f'{self.id}:{self.google_sub}'
    
    def get_score(self):
        """Calculate user's total score dynamically (solves - hint costs)
        
        For dynamic challenges: Recalculates based on current challenge value
        For static challenges: Uses stored points_earned
        """
        from models.hint import HintUnlock

        solve_points = sum(solve.get_current_points() for solve in self.solves)
        hint_costs = db.session.query(db.func.sum(HintUnlock.cost_paid)).filter_by(user_id=self.id).scalar() or 0
        return int(solve_points) - int(hint_costs)
    
    def get_solves_count(self):
        """Get number of challenges solved (excludes manual adjustments)"""
        return self.solves.filter(db.text('challenge_id IS NOT NULL')).count()
    
    def has_solved(self, challenge_id):
        """Check if user has solved a challenge"""
        return self.solves.filter_by(challenge_id=challenge_id).first() is not None
    
    def to_dict(self, include_email=False):
        """Convert user to dictionary"""
        data = {
            'id': self.id,
            'username': self.username,
            'full_name': self.full_name,
            'is_admin': self.is_admin,
            'score': self.get_score(),
            'solves': self.get_solves_count(),
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
        if include_email:
            data['email'] = self.email
        return data
    
    def __repr__(self):
        return f'<User {self.username}>'
