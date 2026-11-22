"""Accepted flags for a challenge (a primary flag plus optional alternatives)."""

from datetime import datetime
from models import db
import re


class ChallengeFlag(db.Model):
    """One accepted flag for a challenge."""
    __tablename__ = 'challenge_flags'
    
    id = db.Column(db.Integer, primary_key=True)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenges.id'), nullable=False, index=True)
    
    # Flag details
    flag_value = db.Column(db.String(255), nullable=False)
    flag_label = db.Column(db.String(100))  # User-friendly label for admin
    is_case_sensitive = db.Column(db.Boolean, default=True)
    
    # Regex flag support
    is_regex = db.Column(db.Boolean, default=False)
    
    # Points override (NULL = use challenge's default points)
    points_override = db.Column(db.Integer, nullable=True)
    
    # Timestamp
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    challenge = db.relationship('Challenge', foreign_keys=[challenge_id], backref='flags')
    
    def check_flag(self, submitted_flag):
        """Check if submitted flag matches this flag
        
        Args:
            submitted_flag: The flag submitted by the user
            
        Returns:
            bool: True if flag matches, False otherwise
        """
        # Handle regex flags
        if self.is_regex:
            try:
                if self.is_case_sensitive:
                    pattern = re.compile(self.flag_value)
                else:
                    pattern = re.compile(self.flag_value, re.IGNORECASE)
                return pattern.fullmatch(submitted_flag) is not None
            except re.error:
                # Invalid regex pattern, fall back to exact match
                pass
        
        # Standard static flag comparison
        if self.is_case_sensitive:
            return submitted_flag == self.flag_value
        else:
            return submitted_flag.lower() == self.flag_value.lower()
    
    def to_dict(self, include_value=False):
        """Convert to dictionary"""
        data = {
            'id': self.id,
            'challenge_id': self.challenge_id,
            'label': self.flag_label,
            'points_override': self.points_override,
            'is_case_sensitive': self.is_case_sensitive,
            'is_regex': self.is_regex
        }
        
        if include_value:
            data['flag_value'] = self.flag_value
        
        return data
    
    def __repr__(self):
        return f'<ChallengeFlag {self.id} for Challenge {self.challenge_id}>'
