from app.models import Submission, User
from app import db
from datetime import datetime

# AWDP scoring implementation based on provided spec images:
# - Dynamic base score: score = (x-1)^2 * ((50 - a) / s^2) + a
#   where a = initial problem score (e.g., 500), s = number of teams, x = solve rank (1-based)
# - Rank bonus (加成) for top 20: percentage of a according to table (1:5% ... 20:3.1%)

RANK_BONUS_PERCENTS = [
    0.05, 0.049, 0.048, 0.047, 0.046,
    0.045, 0.044, 0.043, 0.042, 0.041,
    0.04, 0.039, 0.038, 0.037, 0.036,
    0.035, 0.034, 0.033, 0.032, 0.031,
]


def compute_awdp_award(challenge, user, active_round=None):
    """Compute awarded points for a correct solve according to AWDP rules.

    challenge: Challenge model instance (has .points and .id and .contest_id)
    user: User model instance who solved
    active_round: ContestRound instance or None

    Returns a float (rounded to 2 decimals).
    """
    a = float(challenge.points or 0.0)

    # determine s: number of participating teams. If contest exists, try to count distinct users who belong to contest.
    try:
        s = db.session.query(User.id).count() or 1
    except Exception:
        s = 1
    s = max(1, int(s))

    # count prior distinct solvers for this challenge in the active round (if provided), otherwise overall
    q = db.session.query(Submission.user_id).filter(Submission.challenge_id == challenge.id, Submission.correct == True)
    if active_round and active_round.start_at and active_round.end_at:
        q = q.filter(Submission.created_at >= active_round.start_at, Submission.created_at <= active_round.end_at)
    try:
        prev_solvers = q.distinct().count() or 0
    except Exception:
        prev_solvers = 0

    x = prev_solvers + 1

    # dynamic base
    base_dynamic = (x - 1) ** 2 * ((50.0 - a) / (s ** 2)) + a

    # rank bonus
    bonus = 0.0
    if 1 <= x <= len(RANK_BONUS_PERCENTS):
        bonus = a * RANK_BONUS_PERCENTS[x - 1]

    final = base_dynamic + bonus
    # round to 2 decimals as spec
    try:
        final = round(float(final), 2)
    except Exception:
        final = float(final)
    return final
