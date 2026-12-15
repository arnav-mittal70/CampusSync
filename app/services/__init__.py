from app.services.qr_service import generate_event_qr, slugify
from app.services.certificate_service import generate_certificate_pdf
from app.services.points_service import (
    CONTRIBUTION_TYPES,
    ACHIEVEMENT_LEVELS,
    get_achievement_level,
    get_student_badges,
    get_leaderboard,
)
