"""One contribution ledger drives progress, award reveals and rankings."""
from sqlalchemy import and_, case, func, select

from .community_domain import badges
from .db import BadgeAward, Contribution, User, UserProfile


ATTENDANCE_UNITS = 150
MIN_VERIFIED_MINUTES = 15


def score_for_units(units: int) -> int:
    """Compute floor(100 * cube_root(units)) exactly at every activity level."""
    scaled = units * 100 ** 3
    lower, upper = 0, 1
    while upper ** 3 <= scaled:
        lower, upper = upper, upper * 2
    while lower + 1 < upper:
        candidate = (lower + upper) // 2
        if candidate ** 3 <= scaled:
            lower = candidate
        else:
            upper = candidate
    return lower


def volunteer_units(events: int, minutes: int) -> int:
    return events * ATTENDANCE_UNITS + minutes


def community_points(events: int, minutes: int, helps: int) -> int:
    # The first shift clears the rounding floor by itself. Each later verified
    # effort adds one point even when its cube-root gain rounds to zero.
    return score_for_units(volunteer_units(events, minutes)) + max(0, events + helps - 1)


def activity_breakdown(events: int, minutes: int) -> dict:
    return {'attendance': events * ATTENDANCE_UNITS, 'volunteer_time': minutes}


def totals(db, user_id):
    row = db.execute(select(
        func.coalesce(func.sum(Contribution.attendance), 0),
        func.coalesce(func.sum(Contribution.minutes), 0),
        func.coalesce(func.sum(Contribution.points), 0),
        func.coalesce(func.sum(case((and_(Contribution.source_key.like('help:%'), Contribution.minutes >= MIN_VERIFIED_MINUTES), 1), else_=0)), 0),
        func.coalesce(func.sum(case((Contribution.source_key.like('idea-outcome:%'), 1), else_=0)), 0),
    ).where(Contribution.user_id == user_id)).one()
    return dict(zip(('events', 'minutes', 'points', 'helps', 'organizes'), row))


def record_contribution(db, contribution):
    # Lock the recipient so two hosts reaching the same milestone serialize.
    db.scalar(select(UserProfile.user_id).where(UserProfile.user_id == contribution.user_id).with_for_update())
    before = badges(**totals(db, contribution.user_id))
    db.add(contribution)
    db.flush()
    after = badges(**totals(db, contribution.user_id))
    for old, new in zip(before, after):
        if new['earned'] and not old['earned'] and not db.get(BadgeAward, (contribution.user_id, new['id'])):
            db.add(BadgeAward(user_id=contribution.user_id, badge_id=new['id'],
                              project_id=contribution.project_id, earned_at=contribution.created_at))


def rankings(db, locality=''):
    contributions = select(
        Contribution.user_id, func.sum(Contribution.attendance).label('events'),
        func.sum(Contribution.minutes).label('minutes'), func.sum(Contribution.points).label('points'),
        func.sum(case((and_(Contribution.source_key.like('help:%'), Contribution.minutes >= MIN_VERIFIED_MINUTES), 1), else_=0)).label('helps'),
    ).group_by(Contribution.user_id).subquery()
    eligible = db.execute(select(
        User.id, User.name, UserProfile.preferences,
        contributions.c.events, contributions.c.minutes, contributions.c.points, contributions.c.helps,
    ).join(UserProfile, UserProfile.user_id == User.id).join(contributions, contributions.c.user_id == User.id)
        .where(~User.email.endswith('@example.invalid'))
    )
    members = []
    for user_id, name, preferences, events, minutes, points, helps in eligible:
        units = volunteer_units(events, minutes)
        if not preferences.get('leaderboard_opt_in', True) or not units:
            continue
        area = ', '.join(preferences.get(x, '') for x in ('city', 'region', 'country') if preferences.get(x))
        if locality and locality.casefold() not in area.casefold():
            continue
        balance = community_points(events, minutes, helps)
        members.append(dict(user_id=user_id, name=name, locality=area, events=events,
                            minutes=minutes, points=points, public_profile=bool(preferences.get('public_profile')),
                            activity_units=units, community_points=balance, score=balance))
    members.sort(key=lambda x: (-x['community_points'], -x['activity_units'], -x['minutes'], x['name'].casefold(), x['user_id']))
    return [{**member, 'rank': index} for index, member in enumerate(members, 1)]
