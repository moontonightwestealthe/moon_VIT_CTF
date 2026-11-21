from datetime import datetime
from flask import current_app
from flask_login import UserMixin
from models import db

GOOGLE_DOMAIN = 'vitstudent.ac.in'


class User(UserMixin, db.Model):
    """User model for authentication and profile"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    google_sub = db.Column(db.String(255), unique=True)
    
    # User info
    full_name = db.Column(db.String(120))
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
    def is_configured_admin(self):
        return self.email in current_app.config['GOOGLE_ADMIN_EMAILS']

    @property
    def is_admin(self):
        return bool(self.google_sub and (self.admin_granted or self.is_configured_admin))

    @classmethod
    def current_admins(cls):
        """Return accounts that have admin access under the current configuration."""
        candidates = cls.query.filter(
            cls.google_sub.isnot(None),
            db.or_(cls.admin_granted.is_(True), cls.email.in_(current_app.config['GOOGLE_ADMIN_EMAILS'])),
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
