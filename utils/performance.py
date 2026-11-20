from functools import wraps
from flask import g
from models import db
from sqlalchemy import event
from sqlalchemy.engine import Engine
import time

# Query performance tracking (development only)
def track_queries(f):
    """Decorator to track database queries for a request"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        g.query_count = 0
        g.query_time = 0
        return f(*args, **kwargs)
    return decorated_function


# Add indexes for frequently queried columns
PERFORMANCE_INDEXES = {
    'users': ['username', 'email', 'is_admin'],
    'challenges': ['name', 'category', 'is_visible', 'is_enabled'],
    'submissions': ['user_id', 'challenge_id', 'is_correct', 'submitted_at'],
    'solves': ['user_id', 'challenge_id', 'solved_at'],
    'settings': ['key'], 
    'challenge_files': ['challenge_id'],
    'hints': ['challenge_id'],
    'hint_unlocks': ['user_id', 'hint_id'],
}

# Common query optimizations
EAGER_LOADING = {
    # When loading challenges, also load files and hints
    'challenge_list': {
        'model': 'Challenge',
        'joinedload': ['files', 'hints']
    },
    
    # When loading solves, also load user and challenge
    'solve_list': {
        'model': 'Solve',
        'joinedload': ['user', 'challenge']
    },
    
    # When loading submissions, also load user and challenge
    'submission_list': {
        'model': 'Submission',
        'joinedload': ['user', 'challenge']
    },
    
}


def optimize_query(query, eager_load=None):
    """
    Optimize a query by adding eager loading
    
    Usage:
        from utils.performance import optimize_query
        
        # Load challenges with files
        query = Challenge.query.filter_by(is_visible=True)
        query = optimize_query(query, ['files', 'hints'])
        challenges = query.all()
    """
    from sqlalchemy.orm import joinedload
    
    if eager_load:
        for relation in eager_load:
            query = query.options(joinedload(relation))
    
    return query


def get_cached_setting(key, default=None):
    """
    Get a setting value with Redis caching
    Falls back to Settings.get() if cache miss
    """
    from models.settings import Settings
    from services.cache import cache_service
    
    # Try cache first
    cache_key = f'setting:{key}'
    value = cache_service.get(cache_key)
    
    if value is None:
        # Cache miss, get from database
        value = Settings.get(key, default)
        # Cache for 5 minutes
        cache_service.set(cache_key, value, timeout=300)
    
    return value


def batch_load_challenges(challenge_ids):
    """
    Load multiple challenges in a single query
    More efficient than loading one by one
    """
    from models.challenge import Challenge
    from sqlalchemy.orm import joinedload
    
    challenges = Challenge.query.filter(
        Challenge.id.in_(challenge_ids)
    ).options(
        joinedload(Challenge.files),
        joinedload(Challenge.hints)
    ).all()
    
    return {c.id: c for c in challenges}


def batch_load_users(user_ids):
    """
    Load multiple users in a single query
    """
    from models.user import User
    from sqlalchemy.orm import joinedload
    
    users = User.query.filter(
        User.id.in_(user_ids)
    ).all()
    
    return {u.id: u for u in users}


def batch_check_solves(user_id, challenge_ids):
    """
    Check if user has solved multiple challenges in one query
    More efficient than checking one by one
    """
    from models.submission import Solve
    
    solves = Solve.query.filter(
        Solve.user_id == user_id,
        Solve.challenge_id.in_(challenge_ids)
    ).all()
    
    return {s.challenge_id for s in solves}
