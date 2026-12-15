from sqlalchemy import func
from app.extensions import db
from app.models import User, Contribution, Attendance, Certificate, CommunityMember

CONTRIBUTION_TYPES = {
    "participation": {"label": "Event Participation", "default_points": 20, "icon": "bi-calendar-check"},
    "volunteer": {"label": "Volunteer Work", "default_points": 35, "icon": "bi-heart-fill"},
    "organization": {"label": "Event Organization", "default_points": 50, "icon": "bi-kanban-fill"},
    "technical": {"label": "Technical Contribution", "default_points": 45, "icon": "bi-cpu-fill"},
    "competition": {"label": "Competition Entry", "default_points": 40, "icon": "bi-lightning-charge-fill"},
    "winning": {"label": "Winning Position", "default_points": 100, "icon": "bi-trophy-fill"},
}

ACHIEVEMENT_LEVELS = [
    {"name": "Campus Explorer", "min_points": 0, "color": "secondary", "icon": "bi-compass"},
    {"name": "Active Contributor", "min_points": 50, "color": "info", "icon": "bi-star"},
    {"name": "Community Builder", "min_points": 150, "color": "primary", "icon": "bi-people-fill"},
    {"name": "Campus Leader", "min_points": 300, "color": "indigo", "icon": "bi-award-fill"},
    {"name": "CampusSync Legend", "min_points": 500, "color": "warning", "icon": "bi-gem"},
]


def get_achievement_level(points: int) -> dict:
    current = ACHIEVEMENT_LEVELS[0]
    next_level = None
    for idx, lvl in enumerate(ACHIEVEMENT_LEVELS):
        if points >= lvl["min_points"]:
            current = lvl
            next_level = ACHIEVEMENT_LEVELS[idx + 1] if idx + 1 < len(ACHIEVEMENT_LEVELS) else None
    progress = 100
    if next_level:
        span = next_level["min_points"] - current["min_points"]
        earned = points - current["min_points"]
        progress = min(100, max(0, int((earned / span) * 100))) if span > 0 else 100
    return {"current": current, "next": next_level, "progress": progress}


def get_student_badges(user: User) -> list[dict]:
    attended = Attendance.query.filter_by(user_id=user.id, status="present").count()
    certs = Certificate.query.filter_by(user_id=user.id).count()
    communities = CommunityMember.query.filter_by(user_id=user.id).count()
    wins = Contribution.query.filter_by(user_id=user.id, contribution_type="winning").count()
    volunteers = Contribution.query.filter_by(user_id=user.id, contribution_type="volunteer").count()
    points = user.total_points

    badges = [
        {
            "title": "First Step",
            "desc": "Attended your first campus event",
            "icon": "bi-rocket-takeoff-fill",
            "earned": attended >= 1,
            "color": "#4F46E5",
        },
        {
            "title": "Dedicated Participant",
            "desc": "Attended 5 or more verified events",
            "icon": "bi-calendar2-check-fill",
            "earned": attended >= 5,
            "color": "#0EA5E9",
        },
        {
            "title": "Community Connector",
            "desc": "Joined at least 2 student communities",
            "icon": "bi-diagram-3-fill",
            "earned": communities >= 2,
            "color": "#8B5CF6",
        },
        {
            "title": "Certified Achiever",
            "desc": "Earned 2 or more verified certificates",
            "icon": "bi-patch-check-fill",
            "earned": certs >= 2,
            "color": "#10B981",
        },
        {
            "title": "Helping Hand",
            "desc": "Completed verified volunteer work",
            "icon": "bi-hand-thumbs-up-fill",
            "earned": volunteers >= 1,
            "color": "#F59E0B",
        },
        {
            "title": "Podium Finisher",
            "desc": "Achieved a winning position in a competition",
            "icon": "bi-trophy-fill",
            "earned": wins >= 1 or points >= 250,
            "color": "#EC4899",
        },
    ]
    return badges


def get_leaderboard(limit: int = 10) -> list[dict]:
    rows = (
        db.session.query(
            User,
            func.coalesce(func.sum(Contribution.points), 0).label("total_points"),
        )
        .outerjoin(Contribution, Contribution.user_id == User.id)
        .filter(User.role == "student", User.is_active.is_(True))
        .group_by(User.id)
        .order_by(func.coalesce(func.sum(Contribution.points), 0).desc(), User.full_name.asc())
        .limit(limit)
        .all()
    )
    results = []
    for rank, (user, pts) in enumerate(rows, start=1):
        results.append({
            "rank": rank,
            "user": user,
            "points": int(pts),
            "level": get_achievement_level(int(pts))["current"]["name"],
        })
    return results
