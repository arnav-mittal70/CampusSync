from app.routes.public import public_bp
from app.routes.auth import auth_bp
from app.routes.student import student_bp
from app.routes.organization import org_bp
from app.routes.admin import admin_bp

__all__ = ["public_bp", "auth_bp", "student_bp", "org_bp", "admin_bp"]
