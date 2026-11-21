import math
from sqlalchemy.orm import load_only
from models.challenge import Challenge
from models.submission import Solve
from models.user import User
from utils.identity import split_vit_name

class ScoringService:
    """Service for managing challenge scoring and calculations"""
    
    @staticmethod
    def calculate_dynamic_points(challenge, solve_count=None, decay_function=None):
        """
        Calculate dynamic points for a challenge based on solve count
        Supports both logarithmic and parabolic decay functions
        """
        if not challenge.is_dynamic:
            return challenge.initial_points
        
        if solve_count is None:
            solve_count = challenge.get_solves_count()
        
        if solve_count <= 1:
            return challenge.initial_points
            
        # Shift so decay begins AFTER the first solve
        solve_count -= 1
        
        # If we've reached the decay threshold, return minimum
        if solve_count >= challenge.decay_solves:
            return challenge.minimum_points
        
        # Get decay function from Settings or config
        from flask import current_app
        from models.settings import Settings
        
        if decay_function is None:
            decay_function = Settings.get('decay_function')
        if not decay_function:
            decay_function = current_app.config.get('DECAY_FUNCTION', 'logarithmic')
        
        max_points = challenge.initial_points
        min_points = challenge.minimum_points
        decay = challenge.decay_solves
        
        if decay_function == 'parabolic':
            # Parabolic decay (CTFd-style)
            # Formula: value = (((minimum - initial) / (decay²)) * (solves²)) + initial
            # Steeper decrease early on, then levels out
            points = (((min_points - max_points) / (decay ** 2)) * (solve_count ** 2)) + max_points
            points = math.ceil(points)
        else:
            # Logarithmic decay (default)
            # Smooth, gradual decrease using natural log
            points = max_points - (max_points - min_points) * \
                     (math.log(solve_count + 1) / math.log(decay + 1))
            points = int(points)
        
        return max(points, min_points)
    
    @staticmethod
    def get_scoreboard(limit=None, *, admin_ids=None):
        """
        Get scoreboard with rankings
        
        Args:
            limit: Maximum number of entries to return
            admin_ids: Current admin IDs, when already loaded by the standings service
        
        Returns:
            List of dictionaries with score information
        """
        from collections import defaultdict
        from models import db
        from models.hint import HintUnlock
        from models.settings import Settings

        if admin_ids is None:
            admin_ids = [user.id for user in User.current_admins()]

        # Read scalar rows in bulk: no lazy relationships or per-entrant queries.
        challenges = {c.id: c for c in Challenge.query.all()}
        solves = db.session.query(
            Solve.user_id, Solve.challenge_id, Solve.points_earned, Solve.is_first_blood, Solve.solved_at
        ).filter(Solve.user_id.isnot(None), Solve.user_id.not_in(admin_ids)).all()
        counts = defaultdict(int)
        for solve in solves:
            if solve.challenge_id is not None:
                counts[solve.challenge_id] += 1
        decay = Settings.get('decay_function')
        bonus = Settings.get('first_blood_bonus', 0, type='int')
        values = {cid: ScoringService.calculate_dynamic_points(c, counts[cid], decay)
                  for cid, c in challenges.items() if c.is_dynamic}
        user_scores = defaultdict(int)
        user_counts = defaultdict(int)
        user_last = {}
        last_challenge_solves = {}
        user_first = defaultdict(int)
        for solve in solves:
            user_id = solve.user_id
            points = values.get(solve.challenge_id, solve.points_earned)
            if solve.challenge_id is not None:
                user_counts[user_id] += 1
                last_solve = last_challenge_solves.get(user_id)
                if solve.solved_at and (last_solve is None or solve.solved_at > last_solve):
                    last_challenge_solves[user_id] = solve.solved_at
                if solve.is_first_blood:
                    user_first[user_id] += 1
                    if solve.challenge_id in values:
                        points += bonus
            user_scores[user_id] += points
            if solve.solved_at and (user_id not in user_last or solve.solved_at > user_last[user_id]):
                user_last[user_id] = solve.solved_at

        for user_id, cost in db.session.query(HintUnlock.user_id, db.func.sum(HintUnlock.cost_paid)).group_by(HintUnlock.user_id):
            user_scores[user_id] -= int(cost)

        entrants = User.query.options(load_only(
            User.id, User.username, User.full_name, User.display_name, User.avatar_filename,
        )).filter(
            User.is_active.is_(True), User.id.not_in(admin_ids)
        )
        scoreboard = []
        for entrant in entrants:
            last = user_last.get(entrant.id)
            _, reg_no = split_vit_name(entrant.full_name, entrant.username)
            scoreboard.append(dict(id=entrant.id, name=entrant.username, affiliation=entrant.full_name or '',
                                   **entrant.public_profile(), reg_no=reg_no,
                                   score=user_scores[entrant.id], solves=user_counts[entrant.id],
                                   last_solve=last.isoformat() if last else None))
        def rank_key(entry):
            last_solve = last_challenge_solves.get(entry['id'])
            return (-entry['score'], last_solve.isoformat() if last_solve else '9999', entry['id'])

        scoreboard.sort(key=rank_key)

        # Add rankings
        for rank, entry in enumerate(scoreboard, 1):
            entry['rank'] = rank
            entry['first_bloods'] = user_first[entry['id']]
        
        # Apply limit if specified
        if limit:
            scoreboard = scoreboard[:limit]
        
        return scoreboard
    
    @staticmethod
    def get_challenge_statistics():
        """Get statistics for all challenges"""
        challenges = Challenge.query.filter_by(is_visible=True, is_enabled=True).all()
        
        stats = []
        for challenge in challenges:
            solves = challenge.get_solves_count()
            submissions = challenge.get_submissions_count()
            
            stats.append({
                'id': challenge.id,
                'name': challenge.name,
                'category': challenge.category,
                'points': challenge.get_current_points(),
                'solves': solves,
                'submissions': submissions,
                'solve_rate': (solves / submissions * 100) if submissions > 0 else 0
            })
        
        return stats
    
    @staticmethod
    def get_user_progress(user_id):
        """Get detailed progress for a user"""
        from models import db
        from models.settings import Settings
        from services.challenge_catalog import catalog_challenges_for
        from services.standings import standings_for

        user = db.session.get(User, user_id)
        if not user:
            return None
        entries, _, _ = catalog_challenges_for(user, Settings.get_ctf_status())
        progress = {
            'total_score': 0,
            'challenges_solved': 0,
            'solves': [],
            'rank': None,
            'total_points_available': sum(challenge.get_current_points() for challenge, _, _ in entries),
            'first_bloods': 0,
        }
        if user.is_admin:
            progress['is_admin'] = True
            return progress
        
        solves = Solve.query.filter_by(user_id=user_id).filter(Solve.challenge_id.isnot(None)).all()
        progress.update(
            total_score=user.get_score(),
            challenges_solved=len(solves),
            rank=next((row['rank'] for row in standings_for(user) if row['id'] == user.id), None),
            first_bloods=sum(1 for solve in solves if solve.is_first_blood),
        )
        
        for solve in solves:
            # Skip if challenge has been deleted
            if not solve.challenge:
                continue
                
            progress['solves'].append({
                'challenge_id': solve.challenge_id,
                'challenge_name': solve.challenge.name,
                'category': solve.challenge.category,
                'docker_enabled': solve.challenge.docker_enabled,
                'points_earned': solve.points_earned,
                'is_first_blood': solve.is_first_blood,
                'solved_at': solve.solved_at.isoformat()
            })
        
        return progress
