from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for, current_app
from flask_login import login_required, current_user
from models import db
from models.act_unlock import ActUnlock
from models.challenge import Challenge
from models.submission import Submission, Solve
from models.file import ChallengeFile
from models.user import User
from services.scoring import ScoringService
from services.cache import cache_service
from services.websocket import WebSocketService
from utils.audit import log_audit_event
from routes.arena import arena_page
from security_utils import CSRFProtection
from datetime import datetime
import re

challenges_bp = Blueprint('challenges', __name__, url_prefix='/challenges')


# Blueprint-level exception handler to ensure AJAX calls get JSON errors
@challenges_bp.errorhandler(Exception)
def _handle_challenges_exception(error):
    from werkzeug.exceptions import HTTPException
    if isinstance(error, HTTPException):
        return jsonify(success=False, message=error.description), error.code
    import traceback
    current_app.logger.error(f"Unhandled exception in challenges blueprint: {error}\n{traceback.format_exc()}")
    # Return JSON for AJAX/Fetch callers to avoid JSON.parse errors on HTML 500 pages
    return jsonify({'success': False, 'message': 'Internal server error'}), 500

@challenges_bp.route('/')
@challenges_bp.get('/api/catalog', defaults={'as_json': True}, endpoint='catalog')
@login_required
def list_challenges(as_json=False):
    from models.settings import Settings
    
    # Check CTF status
    ctf_status = Settings.get_ctf_status()
    if not as_json:
        page = arena_page()
        if page is not None:
            return page
    elif not current_user.is_admin and ctf_status != 'running':
        start = Settings.get('ctf_start_time', type='datetime')
        return jsonify(challenges=[], status=ctf_status, start=start.isoformat() + 'Z' if start else None)
    
    # Check if CTF has started (admins bypass this check)
    if not current_user.is_admin and ctf_status == 'not_started':
        start_time = Settings.get('ctf_start_time', type='datetime')
        return render_template('countdown.html', 
                             start_time=start_time,
                             page_title='Challenges',
                             return_url=url_for('challenges.list_challenges'))
    
    # If CTF is paused or ended, show status page instead of challenges
    if not current_user.is_admin and ctf_status in ('paused', 'ended'):
        return render_template('ctf_status.html', status=ctf_status)
    
    # Load all challenges that are either visible OR hidden but potentially unlockable
    # Note: solves relationship is lazy='dynamic', so we can't eager load it
    # We query both visible and hidden challenges, then filter by is_unlocked_for_user() later
    
    # Check if ACT system is enabled (optional feature)
    act_system_enabled = Settings.get('act_system_enabled', default=False, type='bool')
    
    try:
        if act_system_enabled:
            # ACT system enabled - order by act, category, name
            challenges = Challenge.query.filter(
                db.or_(
                    Challenge.is_visible == True,
                    Challenge.is_hidden == True  # Include hidden challenges (prerequisites, flag unlocks)
                )
            ).order_by(Challenge.act, Challenge.category, Challenge.name).all()
        else:
            # ACT system disabled - order by category, name only
            challenges = Challenge.query.filter(
                db.or_(
                    Challenge.is_visible == True,
                    Challenge.is_hidden == True
                )
            ).order_by(Challenge.category, Challenge.name).all()
    except Exception as e:
        # Fallback if ACT column doesn't exist or other error
        current_app.logger.warning(f"Error loading challenges with ACT system: {e}")
        act_system_enabled = False
        challenges = Challenge.query.filter(
            db.or_(
                Challenge.is_visible == True,
                Challenge.is_hidden == True
            )
        ).order_by(Challenge.category, Challenge.name).all()
    
    # Get unlocked ACTs for user (only if ACT system is enabled)
    unlocked_acts = []
    if act_system_enabled:
        try:
            unlocked_acts = ActUnlock.get_unlocked_acts(current_user.id)
        except Exception as e:
            # If ActUnlock doesn't work, disable ACT system
            current_app.logger.warning(f"Error loading ACT unlocks: {e}")
            act_system_enabled = False
            unlocked_acts = []
    
    # Batch check which challenges are solved (single query instead of N queries)
    # This is the key optimization - replaces N individual queries with 1 batch query
    challenge_ids = [c.id for c in challenges]
    solved_ids = {solve.challenge_id for solve in Solve.query.filter(
        Solve.user_id == current_user.id, Solve.challenge_id.in_(challenge_ids)
    )}
    
    # Organize challenges by ACT, then by category within each ACT (or just by category if ACT system disabled)
    acts = {}
    for challenge in challenges:
        # Get ACT name (only if ACT system enabled)
        if act_system_enabled:
            act_name = getattr(challenge, 'act', None) or 'Uncategorized'
            
            # Check if ACT is unlocked (skip if not, unless admin)
            if not current_user.is_admin and act_name not in unlocked_acts:
                continue
        else:
            # ACT system disabled - use single category
            act_name = 'Challenges'
        
        # Check if challenge is enabled
        if not current_user.is_admin and not challenge.is_enabled:
            continue

        # Check if challenge is unlocked for user
        locked = not challenge.is_unlocked_for_user(current_user.id)
        if not current_user.is_admin and locked and (challenge.is_hidden or not challenge.is_visible):
            continue  # Never disclose hidden challenges before they unlock.
        
        # Initialize ACT dict if needed
        if act_name not in acts:
            acts[act_name] = {}
        
        # Initialize category within ACT if needed
        if challenge.category not in acts[act_name]:
            acts[act_name][challenge.category] = []
        
        # Check if solved (using pre-loaded data)
        solved = challenge.id in solved_ids
        
        challenge_data = challenge.to_dict(include_flag=False)
        challenge_data['solved'] = solved
        challenge_data['locked'] = locked
        if locked and not current_user.is_admin:
            challenge_data['description'] = 'Complete the prerequisites to unlock this challenge.'
        
        # Add prerequisite info if locked
        if challenge.unlock_mode == 'prerequisite':
            missing = challenge.get_missing_prerequisites(current_user.id)
            if missing:
                challenge_data['locked'] = True
                challenge_data['missing_prerequisites'] = [c.name for c in missing]
        
        acts[act_name][challenge.category].append(challenge_data)
    
    if as_json:
        return jsonify(challenges=[challenge for categories in acts.values()
                                   for items in categories.values() for challenge in items],
                       status=ctf_status, act_system=act_system_enabled)
    return render_template('challenges.html',
                          acts=acts, 
                          unlocked_acts=unlocked_acts, 
                          act_system_enabled=act_system_enabled)


@challenges_bp.route('/<int:challenge_id>')
@challenges_bp.get('/<int:challenge_id>/api', defaults={'as_json': True}, endpoint='challenge_data')
@login_required
def view_challenge(challenge_id, as_json=False):
    """View challenge details"""
    from models.settings import Settings
    
    challenge = Challenge.query.get_or_404(challenge_id)

    if not as_json:
        page = arena_page()
        if page is not None:
            return page
    elif not current_user.is_admin and Settings.get_ctf_status() != 'running':
        return jsonify(success=False, message='The event is currently unavailable.'), 403
    
    # Check if challenge is enabled
    if not current_user.is_admin and not challenge.is_enabled:
        if as_json:
            return jsonify(success=False, message='Challenge not found'), 404
        flash('Challenge not found', 'error')
        return redirect(url_for('challenges.list_challenges'))

    # Check if challenge is unlocked for this specific user
    # This handles both visible challenges and hidden/prerequisite/flag-unlocked challenges
    if not current_user.is_admin:
        if not challenge.is_unlocked_for_user(current_user.id):
            if as_json:
                return jsonify(success=False, message='Challenge not found'), 404
            flash('Challenge not found', 'error')
            return redirect(url_for('challenges.list_challenges'))
    
    solved = challenge.is_solved_by_user(current_user.id)

    challenge_data = challenge.to_dict(include_flag=False)
    challenge_data['solved'] = solved
    
    # Get challenge files and images
    challenge_files = ChallengeFile.query.filter_by(challenge_id=challenge_id, is_image=False).all()
    files_data = [f.to_dict() for f in challenge_files]
    
    challenge_images = ChallengeFile.query.filter_by(challenge_id=challenge_id, is_image=True).all()
    images_data = [{'url': img.get_download_url(), 'original_filename': img.original_filename, 'id': img.id} for img in challenge_images]
    
    # Get hints
    from models.hint import Hint
    hints = Hint.query.filter_by(challenge_id=challenge_id).order_by(Hint.order).all()
    hints_data = []
    for hint in hints:
        # Check if unlocked
        unlocked = hint.is_unlocked_by_user(current_user.id)
        can_unlock, reason = hint.can_unlock(current_user.id)
        
        hint_info = {
            'id': hint.id,
            'cost': hint.cost,
            'order': hint.order,
            'unlocked': unlocked,
            'can_unlock': can_unlock,
            'locked_reason': reason,
        }
        
        if unlocked or current_user.is_admin:
            hint_info['content'] = hint.content
        
        hints_data.append(hint_info)
    
    # Check if challenge has branching (multiple paths)
    from models.branching import ChallengeFlag, ChallengeUnlock
    challenge_flags = ChallengeFlag.query.filter_by(challenge_id=challenge_id).all()
    has_branching = len(challenge_flags) > 1
    challenge_data['has_branching'] = has_branching
    
    # Get unlocked paths for this user
    unlocked_paths = []
    if solved and has_branching:
        user_id = current_user.id
        
        # Find all flags from THIS challenge that unlock other challenges
        unlocking_flags = ChallengeFlag.query.filter(
            ChallengeFlag.challenge_id == challenge_id,
            ChallengeFlag.unlocks_challenge_id.isnot(None)
        ).all()
        
        # For each unlocking flag, check if user has unlocked it
        for flag in unlocking_flags:
            unlock = ChallengeUnlock.query.filter_by(
                unlocked_by_flag_id=flag.id, user_id=user_id
            ).first()
            
            if unlock:
                unlocked_challenge = Challenge.query.get(flag.unlocks_challenge_id)
                if unlocked_challenge:
                    unlocked_paths.append({
                        'id': unlocked_challenge.id,
                        'challenge_name': unlocked_challenge.name,
                        'category': unlocked_challenge.category,
                        'flag_label': flag.flag_label if flag.flag_label else 'primary flag'
                    })
    
    challenge_data['unlocked_paths'] = unlocked_paths
    
    solvers = [
        {'name': solve.user.username, 'solved_at': solve.solved_at}
        for solve in Solve.query.filter_by(challenge_id=challenge_id).join(User).order_by(Solve.solved_at)
    ]
    
    challenge_data['solvers'] = solvers
    challenge_data['solver_count'] = len(solvers)
    
    if as_json:
        return jsonify(challenge=challenge_data, files=files_data, images=images_data, hints=hints_data)
    return render_template('challenge_detail.html',
                          challenge=challenge_data, 
                          files=files_data,
                          images=images_data,
                          hints=hints_data)


def _test_admin_flag(challenge, submitted_flag):
    matched_flag = challenge.check_flag(submitted_flag, user_id=current_user.id) if submitted_flag else None
    is_correct = matched_flag is not None
    log_audit_event(
        user_id=current_user.id,
        action='ADMIN_TEST_FLAG',
        details={'challenge_id': challenge.id, 'is_correct': is_correct},
    )
    if is_correct:
        return jsonify(success=True, message='Correct flag (admin test, not scored)', test=True), 200
    return jsonify(success=False, message='Incorrect flag (admin test)', test=True), 400


@challenges_bp.route('/<int:challenge_id>/submit', methods=['POST'])
@login_required
@CSRFProtection.csrf_protect()
def submit_flag(challenge_id):
    """Submit a flag for a challenge"""
    from models.settings import Settings
    
    # Check CTF status
    ctf_status = None if current_user.is_admin else Settings.get_ctf_status()
    
    if ctf_status == 'not_started':
        start_time = Settings.get('ctf_start_time')
        return jsonify({
            'success': False, 
            'message': f'CTF has not started yet. Starts at: {start_time.strftime("%Y-%m-%d %H:%M UTC") if start_time else "TBD"}'
        }), 403
    
    if ctf_status == 'ended':
        end_time = Settings.get('ctf_end_time')
        return jsonify({
            'success': False, 
            'message': f'CTF has ended. Ended at: {end_time.strftime("%Y-%m-%d %H:%M UTC") if end_time else "Unknown"}'
        }), 403
    
    if ctf_status == 'paused':
        return jsonify({
            'success': False, 
            'message': 'CTF is currently paused by administrators. Please wait for it to resume.'
        }), 403
    
    challenge = Challenge.query.get_or_404(challenge_id)
    
    # Check if challenge is unlocked for this specific user
    if not current_user.is_admin:
        if not challenge.is_unlocked_for_user(current_user.id):
            return jsonify({'success': False, 'message': 'Challenge not found'}), 404
    
    # Check if challenge is enabled
    if not challenge.is_enabled and not current_user.is_admin:
        return jsonify({
            'success': False, 
            'message': 'This challenge is temporarily disabled. Please try again later.'
        }), 403
    
    submitted_flag = request.form.get('flag', '').strip()
    
    if not submitted_flag and not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Please enter a flag'}), 400
    
    
    
    solve_lock_key = f"solve_lock:{challenge_id}:{current_user.id}"
    if not cache_service.redis_client.set(solve_lock_key, "1", nx=True, ex=10):
        return jsonify({
            'success': False,
            'message': 'Please wait a moment before resubmitting.'
        }), 429
    try:
        if current_user.is_admin:
            return _test_admin_flag(challenge, submitted_flag)

        # TOCTOU FIX: Acquire row-level lock on the Challenge row BEFORE checking
        # already_solved. This serializes concurrent flag submissions for the same
        # challenge, preventing double-solve and double first-blood race conditions.
        # The lock is held until the transaction commits or rolls back.
        Challenge.query.filter_by(id=challenge_id).with_for_update().first()
        already_solved = challenge.is_solved_by_user(current_user.id)

        # Check if this challenge has branching flags (allows re-submission for different paths)
        from models.branching import ChallengeFlag
        challenge_flags = ChallengeFlag.query.filter_by(challenge_id=challenge_id).all()
        has_branching = len(challenge_flags) > 1

        # If already solved and challenge has no branching, reject submission
        if already_solved and not has_branching:
            return jsonify({'success': False, 'message': 'This challenge has already been solved'}), 400

        # Check max attempts limit (0 means unlimited)
        if challenge.max_attempts and challenge.max_attempts > 0:
            user_attempts = Submission.query.filter_by(challenge_id=challenge_id, user_id=current_user.id).count()
            if user_attempts >= challenge.max_attempts:
                return jsonify({
                    'success': False,
                    'message': f'Maximum attempts ({challenge.max_attempts}) reached for this challenge'
                }), 400

        # Rate limiting check (prevent brute force)
        rate_limit_key = f'submissions:{current_user.id}:{challenge_id}'
        is_allowed, remaining = cache_service.check_rate_limit(rate_limit_key, limit=10, window=60)

        if not is_allowed:
            return jsonify({
                'success': False,
                'message': 'Too many attempts. Please wait before trying again.'
            }), 429

        # Check the flag
        matched_flag = challenge.check_flag(submitted_flag, user_id=current_user.id)
        is_correct = matched_flag is not None

        # Create submission record
        submission = Submission(
            user_id=current_user.id,
            challenge_id=challenge_id,
            submitted_flag=submitted_flag,
            is_correct=is_correct,
            ip_address=request.remote_addr
        )
        db.session.add(submission)

        log_audit_event(
            user_id=current_user.id,
            action='SUBMIT_FLAG',
            details={'challenge_id': challenge_id, 'is_correct': is_correct}
        )

        if is_correct:
            participant_solves = challenge.participant_solves()
            current_solve_count = participant_solves.count()
            points = ScoringService.calculate_dynamic_points(challenge, solve_count=current_solve_count)

            # Check if flag has a points override
            if hasattr(matched_flag, 'points_override') and matched_flag.points_override:
                points = matched_flag.points_override

            # Check if this is first blood (first solve of this challenge)
            is_first_blood = False
            first_blood_bonus = Settings.get('first_blood_bonus', 0, type='int')

            existing_solve = participant_solves.with_for_update().first()
            if existing_solve is None:
                is_first_blood = True
                points += max(first_blood_bonus, 0)

            solve = Solve(
                user_id=current_user.id,
                challenge_id=challenge_id,
                flag_id=matched_flag.id if hasattr(matched_flag, 'id') else None,
                points_earned=points,
                is_first_blood=is_first_blood
            )
            db.session.add(solve)

            # Auto-stop container if challenge has one (cleanup after solve)
            if challenge.docker_enabled:
                try:
                    from services.container_manager import container_orchestrator
                    stop_result = container_orchestrator.stop_container(challenge_id, current_user.id, force=True)
                    if stop_result.get('success'):
                        current_app.logger.info(f"Auto-stopped container for solved challenge {challenge_id} by user {current_user.id}")
                    else:
                        current_app.logger.warning(f"Failed to auto-stop container for solved challenge {challenge_id}: {stop_result.get('error', 'Unknown error')}")
                except Exception as e:
                    current_app.logger.error(f"Error auto-stopping container for solved challenge {challenge_id}: {e}")

            # Handle challenge unlocking via flags and prerequisites
            from models.branching import ChallengeUnlock, ChallengePrerequisite
            unlocked_challenges = []
            unlocked_act = None

            # Handle ACT unlocking if this challenge unlocks a new ACT (only if ACT system enabled)
            act_system_enabled = Settings.get('act_system_enabled', default=False, type='bool')
            if act_system_enabled and challenge.unlocks_act:
                act_unlocked = ActUnlock.unlock_act(
                    act=challenge.unlocks_act,
                    user_id=current_user.id,
                    challenge_id=challenge_id
                )
                if act_unlocked:
                    unlocked_act = challenge.unlocks_act
                    current_app.logger.info(
                        f"ACT {challenge.unlocks_act} unlocked for "
                        f"user {current_user.id} "
                        f"by solving challenge {challenge_id} ({challenge.name})"
                    )

            # Check if solving this challenge unlocks any prerequisite-gated challenges
            prerequisite_dependents = ChallengePrerequisite.query.filter_by(
                prerequisite_challenge_id=challenge_id
            ).all()

            for dependent in prerequisite_dependents:
                dependent_challenge = dependent.challenge

                # Check if all prerequisites are now met for this dependent challenge
                if dependent_challenge.unlock_mode == 'prerequisite':
                    # Use the model's method to check if now unlocked
                    if dependent_challenge.is_unlocked_for_user(current_user.id):
                        unlocked_challenges.append({
                            'id': dependent_challenge.id,
                            'name': dependent_challenge.name,
                            'category': dependent_challenge.category
                        })
                        current_app.logger.info(
                            f"Challenge {dependent_challenge.id} ({dependent_challenge.name}) now visible for "
                            f"user {current_user.id} "
                            f"after completing prerequisite {challenge_id} ({challenge.name})"
                        )

            if hasattr(matched_flag, 'unlocks_challenge_id') and matched_flag.unlocks_challenge_id:
                existing_unlock = ChallengeUnlock.query.filter_by(
                    challenge_id=matched_flag.unlocks_challenge_id, user_id=current_user.id
                ).first()

                if existing_unlock:
                    # Path already unlocked, inform user but don't create duplicate
                    unlocked_challenge = Challenge.query.get(matched_flag.unlocks_challenge_id)
                    return jsonify({
                        'success': False,
                        'message': f'You have already unlocked the path to "{unlocked_challenge.name if unlocked_challenge else "this challenge"}" with a different flag.'
                    }), 400

                unlock_record = ChallengeUnlock(
                    user_id=current_user.id,
                    challenge_id=matched_flag.unlocks_challenge_id,
                    unlocked_by_flag_id=matched_flag.id
                )
                db.session.add(unlock_record)

                # Get the unlocked challenge details
                unlocked_challenge = Challenge.query.get(matched_flag.unlocks_challenge_id)
                if unlocked_challenge:
                    # Do NOT modify is_hidden/is_visible - challenge stays hidden globally
                    # Visibility is controlled per-user via ChallengeUnlock + is_unlocked_for_user()
                    unlocked_challenges.append({
                        'id': unlocked_challenge.id,
                        'name': unlocked_challenge.name,
                        'category': unlocked_challenge.category
                    })
                    current_app.logger.info(
                        f"Challenge {unlocked_challenge.id} ({unlocked_challenge.name}) unlocked for "
                        f"user {current_user.id} "
                        f"via flag {matched_flag.id}"
                    )

            # Scores are automatically calculated from Solve records

            try:
                db.session.commit()
            except Exception as commit_err:
                db.session.rollback()
                # Handle duplicate solve (race condition with concurrent submissions)
                err_msg = str(commit_err).lower()
                if 'unique' in err_msg or 'duplicate' in err_msg or 'integrity' in err_msg:
                    return jsonify({'success': False, 'message': 'This challenge has already been solved'}), 400
                raise

            # Invalidate caches
            cache_service.invalidate_scoreboard()
            cache_service.invalidate_challenge(challenge_id)
            cache_service.invalidate_user(current_user.id)

            # Emit WebSocket events for live updates
            solve_data = {
                'user': current_user.username,
                'challenge': challenge.name,
                'category': challenge.category,
                'points': points,
                'timestamp': datetime.utcnow().isoformat()
            }
            WebSocketService.emit_new_solve(solve_data)

            # Update challenge points (may have changed)
            new_points = challenge.get_current_points()
            if new_points != points:
                WebSocketService.emit_challenge_update({
                    'id': challenge.id,
                    'name': challenge.name,
                    'points': new_points
                })

            WebSocketService.emit_scoreboard_update(ScoringService.get_scoreboard(limit=100))

            message = 'Correct flag! Challenge solved!'

            # Add info about unlocked challenges
            response_data = {
                'success': True,
                'message': message,
                'points': points,
                'first_blood': is_first_blood,
            }

            # Add ACT unlock notification
            if unlocked_act:
                response_data['unlocked_act'] = unlocked_act
                response_data['message'] += f'{unlocked_act} has been unlocked!'

            if unlocked_challenges:
                unlocked_names = ', '.join([c['name'] for c in unlocked_challenges])
                response_data['unlocked_challenges'] = unlocked_challenges
                response_data['message'] += f' New challenge(s) unlocked: {unlocked_names}!'

            return jsonify(response_data)
        else:
            db.session.commit()

            # Calculate remaining attempts if limited
            attempts_remaining = None
            if challenge.max_attempts and challenge.max_attempts > 0:
                attempts_used = Submission.query.filter_by(challenge_id=challenge_id, user_id=current_user.id).count()
                attempts_remaining = challenge.max_attempts - attempts_used

            response = {
                'success': False,
                'message': 'Incorrect flag'
            }

            if attempts_remaining is not None:
                response['attempts_remaining'] = attempts_remaining
                if attempts_remaining > 0:
                    response['message'] += f' ({attempts_remaining} attempts remaining)'

            return jsonify(response), 400
    finally:
        cache_service.redis_client.delete(solve_lock_key)


@challenges_bp.route('/<int:challenge_id>/explore', methods=['POST'])
@login_required
@CSRFProtection.csrf_protect()
def explore_flag(challenge_id):
    """Submit an additional flag for an already-solved challenge to unlock more paths (no points awarded)"""
    from models.settings import Settings
    from models.branching import ChallengeFlag, ChallengeUnlock
    
    # Check CTF status
    ctf_status = None if current_user.is_admin else Settings.get_ctf_status()
    
    if ctf_status == 'not_started':
        start_time = Settings.get('ctf_start_time')
        return jsonify({
            'success': False, 
            'message': f'CTF has not started yet. Starts at: {start_time.strftime("%Y-%m-%d %H:%M UTC") if start_time else "TBD"}'
        }), 403
    
    if ctf_status == 'ended':
        end_time = Settings.get('ctf_end_time')
        return jsonify({
            'success': False, 
            'message': f'CTF has ended. Ended at: {end_time.strftime("%Y-%m-%d %H:%M UTC") if end_time else "Unknown"}'
        }), 403
    
    if ctf_status == 'paused':
        return jsonify({
            'success': False, 
            'message': 'CTF is currently paused by administrators. Please wait for it to resume.'
        }), 403
    
    challenge = Challenge.query.get_or_404(challenge_id)
    if current_user.is_admin:
        return _test_admin_flag(challenge, request.form.get('flag', '').strip())

    if not challenge.is_unlocked_for_user(current_user.id):
        return jsonify({'success': False, 'message': 'Challenge not found'}), 404
    
    # Check if already solved (must be solved to explore)
    already_solved = challenge.is_solved_by_user(current_user.id)
    
    if not already_solved:
        return jsonify({
            'success': False, 
            'message': 'You must solve this challenge first before exploring additional paths'
        }), 403
    
    # Check if this challenge has branching flags
    challenge_flags = ChallengeFlag.query.filter_by(challenge_id=challenge_id).all()
    has_branching = len(challenge_flags) > 1
    
    if not has_branching:
        return jsonify({
            'success': False, 
            'message': 'This challenge has no additional paths to explore'
        }), 400
    
    submitted_flag = request.form.get('flag', '').strip()
    
    if not submitted_flag:
        return jsonify({'success': False, 'message': 'Please enter a flag'}), 400
    
    # Rate limiting check (prevent brute force)
    rate_limit_key = f'explore:{current_user.id}:{challenge_id}'
    is_allowed, remaining = cache_service.check_rate_limit(rate_limit_key, limit=10, window=60)
    
    if not is_allowed:
        return jsonify({
            'success': False,
            'message': 'Too many attempts. Please wait before trying again.'
        }), 429
    
    # Check the flag
    matched_flag = challenge.check_flag(submitted_flag, user_id=current_user.id)
    
    if not matched_flag:
        return jsonify({'success': False, 'message': 'Incorrect flag'}), 400
    
    # Check if this specific flag unlocks anything
    if not hasattr(matched_flag, 'unlocks_challenge_id') or not matched_flag.unlocks_challenge_id:
        return jsonify({
            'success': False, 
            'message': 'This flag does not unlock any additional paths'
        }), 400
    
    existing_unlock = ChallengeUnlock.query.filter_by(
        challenge_id=matched_flag.unlocks_challenge_id, user_id=current_user.id
    ).first()
    
    if existing_unlock:
        return jsonify({
            'success': False, 
            'message': 'You have already unlocked this path'
        }), 400
    
    # Create unlock record (no points, no solve record - just unlocking).
    unlock_record = ChallengeUnlock(
        user_id=current_user.id,
        challenge_id=matched_flag.unlocks_challenge_id,
        unlocked_by_flag_id=matched_flag.id
    )
    db.session.add(unlock_record)
    
    # Get the unlocked challenge details
    unlocked_challenge = Challenge.query.get(matched_flag.unlocks_challenge_id)
    
    # Do NOT modify is_hidden/is_visible - challenge stays hidden globally
    # Visibility is controlled per-user via ChallengeUnlock + is_unlocked_for_user()
    
    db.session.commit()
    
    # Invalidate caches
    cache_service.invalidate_challenge(challenge_id)
    cache_service.invalidate_challenge(matched_flag.unlocks_challenge_id)
    
    response_data = {
        'success': True,
        'message': 'Correct flag! New path unlocked!',
        'unlocked_challenges': []
    }
    
    if unlocked_challenge:
        response_data['unlocked_challenges'].append({
            'id': unlocked_challenge.id,
            'name': unlocked_challenge.name,
            'category': unlocked_challenge.category
        })
    
    return jsonify(response_data)


@challenges_bp.route('/solves/<int:challenge_id>')
@login_required
def challenge_solves(challenge_id):
    """Get list of users who solved a challenge (Admin only)"""
    # Restrict to admin only - removed public access
    if not current_user.is_admin:
        return jsonify({'error': 'Admin access required'}), 403
    
    challenge = Challenge.query.get_or_404(challenge_id)
    
    solves = Solve.query.filter_by(challenge_id=challenge_id)\
        .order_by(Solve.solved_at.asc()).all()
    
    solve_list = []
    for solve in solves:
        if solve.user:
            solve_list.append({
                'name': solve.user.username,
                'type': 'user',
                'solved_at': solve.solved_at.isoformat(),
                'points': solve.points_earned,
                'is_first_blood': solve.is_first_blood
            })
    return jsonify({
        'challenge': challenge.name,
        'solves': solve_list
    })
