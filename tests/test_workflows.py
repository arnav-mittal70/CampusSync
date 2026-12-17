import os
from datetime import datetime, timedelta, timezone
import pytest
from app import create_app
from app.extensions import db
from app.models import User, Organization, Event, Attendance, Certificate, Category


def _login(client, email, password):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )


def _logout(client):
    return client.post("/auth/logout", follow_redirects=True)


def test_student_and_org_registration_login(client):
    # 1. Student registration & login
    resp = client.post(
        "/auth/register/student",
        data={
            "full_name": "Jane Doe",
            "student_id_number": "ST-101",
            "email": "jane@campussync.edu",
            "department": "CS",
            "year_of_study": "2nd Year",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Welcome back, Jane" in resp.data
    _logout(client)

    resp = _login(client, "jane@campussync.edu", "Password123")
    assert b"Welcome back, Jane" in resp.data
    _logout(client)

    # 2. Organization registration & login (pending verification)
    resp = client.post(
        "/auth/register/organization",
        data={
            "org_name": "AI Robotics Club",
            "org_type": "Technical Society",
            "full_name": "Alex Org",
            "email": "robotics@campussync.edu",
            "password": "OrgPassword123",
            "confirm_password": "OrgPassword123",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"AI Robotics Club" in resp.data
    assert b"Organization Pending Admin Verification" in resp.data

    # Unverified org cannot publish events
    resp = client.get("/organization/events/create", follow_redirects=True)
    assert b"pending admin verification" in resp.data


def test_event_registration_capacity_qr_attendance_points_and_certificates(app, client):
    with app.app_context():
        cat = Category.query.first()
        org_user = User(email="org@test.edu", full_name="Org Lead", role="organization", is_active=True)
        org_user.set_password("OrgPass123")
        db.session.add(org_user)
        db.session.flush()
        org = Organization(user_id=org_user.id, name="Tech Guild", org_type="Club", is_verified=True)
        db.session.add(org)

        s1 = User(email="s1@test.edu", full_name="Student One", role="student", is_active=True)
        s1.set_password("StudPass123")
        s2 = User(email="s2@test.edu", full_name="Student Two", role="student", is_active=True)
        s2.set_password("StudPass123")
        db.session.add_all([s1, s2])
        db.session.commit()
        cat_id = cat.id

    # 3. Verified organization creates event with max_participants=1
    _login(client, "org@test.edu", "OrgPass123")
    future_start = (datetime.now(timezone.utc) + timedelta(days=5)).strftime("%Y-%m-%dT%H:%M")
    future_deadline = (datetime.now(timezone.utc) + timedelta(days=4)).strftime("%Y-%m-%dT%H:%M")
    resp = client.post(
        "/organization/events/create",
        data={
            "title": "Micro Hackathon",
            "category_id": cat_id,
            "description": "A focused 1-seat test hackathon.",
            "venue": "Lab 101",
            "max_participants": 1,
            "points_value": 30,
            "event_date": future_start,
            "registration_deadline": future_deadline,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Micro Hackathon" in resp.data

    with app.app_context():
        ev = Event.query.filter_by(title="Micro Hackathon").first()
        assert ev is not None
        assert ev.qr_code_path is not None
        # Verify test QR was written into isolated temp folder, not app/static/uploads
        assert os.path.exists(os.path.join(app.config["UPLOAD_FOLDER"], "qr", os.path.basename(ev.qr_code_path)))
        ev_id = ev.id
        qr_token = ev.qr_token

    _logout(client)

    # 4. Student 1 registers
    _login(client, "s1@test.edu", "StudPass123")
    resp = client.post(f"/student/events/{ev_id}/register", follow_redirects=True)
    assert b"Successfully registered" in resp.data

    # Duplicate registration prevented
    resp = client.post(f"/student/events/{ev_id}/register", follow_redirects=True)
    assert b"already registered" in resp.data

    # QR check-in fails while organizer has QR paused
    resp = client.get(f"/student/qr-checkin/{qr_token}", follow_redirects=True)
    assert b"currently closed by the organizer" in resp.data
    _logout(client)

    # 5. Capacity validation: Student 2 cannot register when full
    _login(client, "s2@test.edu", "StudPass123")
    resp = client.post(f"/student/events/{ev_id}/register", follow_redirects=True)
    assert b"maximum participant capacity" in resp.data
    _logout(client)

    # 6 & 7. Organizer activates QR check-in
    _login(client, "org@test.edu", "OrgPass123")
    client.post(f"/organization/attendance/{ev_id}/toggle-qr", follow_redirects=True)
    _logout(client)

    # Student 1 visits GET /student/qr-checkin/<token> -> must ONLY show confirmation page, NOT record attendance
    _login(client, "s1@test.edu", "StudPass123")
    get_confirm = client.get(f"/student/qr-checkin/{qr_token}")
    assert get_confirm.status_code == 200
    assert b"Confirm Attendance Check-In" in get_confirm.data
    with app.app_context():
        assert Attendance.query.filter_by(event_id=ev_id).count() == 0

    # Student 1 submits POST /student/qr-checkin -> records verified attendance + points
    resp = client.post("/student/qr-checkin", data={"token": qr_token}, follow_redirects=True)
    assert b"Attendance verified" in resp.data

    # Duplicate QR check-in prevented
    resp = client.post("/student/qr-checkin", data={"token": qr_token}, follow_redirects=True)
    assert b"already verified" in resp.data
    _logout(client)

    # 8 & 9. Organizer records extra contribution & issues PDF certificate
    _login(client, "org@test.edu", "OrgPass123")
    with app.app_context():
        s1_id = User.query.filter_by(email="s1@test.edu").first().id

    resp = client.post(
        "/organization/contributions",
        data={
            "user_id": s1_id,
            "event_id": ev_id,
            "contribution_type": "winning",
            "title": "Best Prototype",
            "points": 100,
        },
        follow_redirects=True,
    )
    assert b"Awarded 100 points" in resp.data

    resp = client.post(
        "/organization/certificates",
        data={"event_id": ev_id, "title": "Certificate of Excellence", "signatory": "Org Lead"},
        follow_redirects=True,
    )
    assert b"Issued 1 new certificate" in resp.data
    _logout(client)

    # Student downloads PDF certificate & verifies on public page
    _login(client, "s1@test.edu", "StudPass123")
    with app.app_context():
        cert = Certificate.query.filter_by(user_id=s1_id, event_id=ev_id).first()
        assert cert is not None
        cert_id = cert.id
        cert_code = cert.certificate_code
        total_pts = db.session.get(User, s1_id).total_points
        assert total_pts == 130  # 30 QR attendance + 100 winning

    pdf_resp = client.get(f"/student/certificates/{cert_id}/download")
    assert pdf_resp.status_code == 200
    assert pdf_resp.mimetype == "application/pdf"
    assert pdf_resp.data[:4] == b"%PDF"

    verify_resp = client.get(f"/verify-certificate?code={cert_code}")
    assert b"Authentic CampusSync Credential" in verify_resp.data


def test_role_based_authorization_and_admin_operations(app, client):
    with app.app_context():
        s = User(email="stud@test.edu", full_name="Stud User", role="student", is_active=True)
        s.set_password("StudPass123")
        o = User(email="org2@test.edu", full_name="Org Two", role="organization", is_active=True)
        o.set_password("OrgPass123")
        db.session.add_all([s, o])
        db.session.flush()
        org = Organization(user_id=o.id, name="Unverified Club", org_type="Club", is_verified=False)
        db.session.add(org)
        db.session.commit()
        org_id = org.id
        stud_id = s.id

    # 10. Student blocked from organization & admin routes
    _login(client, "stud@test.edu", "StudPass123")
    assert client.get("/organization/dashboard").status_code == 403
    assert client.get("/admin/dashboard").status_code == 403
    _logout(client)

    # 11. Admin verifies organization, toggles user active, creates category
    _login(client, "admin@test.edu", "AdminPass123")
    resp = client.post(f"/admin/organizations/{org_id}/verify", follow_redirects=True)
    assert b"is now verified" in resp.data

    resp = client.post(f"/admin/users/{stud_id}/toggle-active", follow_redirects=True)
    assert b"deactivated" in resp.data

    resp = client.post(
        "/admin/categories",
        data={"name": "Music & Drama", "icon": "bi-music-note", "color": "#EC4899"},
        follow_redirects=True,
    )
    assert b"Music &amp; Drama" in resp.data


def test_demo_buttons_hidden_when_debug_false_and_csrf_enforced(app, client):
    # TestingConfig has DEBUG=False -> demo quick-fill buttons must NOT be rendered
    resp = client.get("/auth/login")
    assert resp.status_code == 200
    assert b"Quick Demo Access" not in resp.data
    assert b"Student@123" not in resp.data

    # Verify CSRF protection rejects POST without token when enabled
    app.config["WTF_CSRF_ENABLED"] = True
    csrf_resp = client.post("/auth/login", data={"email": "a@b.com", "password": "pw"})
    assert csrf_resp.status_code == 400
    app.config["WTF_CSRF_ENABLED"] = False


def test_production_config_requires_env_secrets_and_normalizes_neon_url(monkeypatch):
    from config import normalize_database_url, ProductionConfig

    assert (
        normalize_database_url("postgres://user:pass@ep-demo.neon.tech/neondb?sslmode=require")
        == "postgresql+psycopg://user:pass@ep-demo.neon.tech/neondb?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://user:pass@ep-demo.neon.tech/neondb?sslmode=require")
        == "postgresql+psycopg://user:pass@ep-demo.neon.tech/neondb?sslmode=require"
    )

    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production")

    monkeypatch.setenv("SECRET_KEY", "a-very-strong-production-secret-key-1234")
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        create_app("production")

    monkeypatch.setenv("DATABASE_URL", "sqlite:///local.db")
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        ProductionConfig.validate()


def test_dynamic_qr_image_and_vercel_strip_api_prefix(app, client, monkeypatch):
    import sys

    monkeypatch.setattr("app.create_app", lambda *a, **kw: app)
    sys.modules.pop("api.index", None)
    from api.index import StripApiPrefix

    with app.app_context():
        cat = Category.query.first()
        org_user = User(email="qrorg@test.edu", full_name="QR Org", role="organization", is_active=True)
        org_user.set_password("OrgPass123")
        db.session.add(org_user)
        db.session.flush()
        org = Organization(user_id=org_user.id, name="QR Club", org_type="Club", is_verified=True)
        db.session.add(org)
        db.session.flush()
        ev = Event(
            organization_id=org.id,
            category_id=cat.id,
            title="QR Endpoint Event",
            slug="qr-endpoint-event",
            description="Testing dynamic QR PNG endpoint",
            venue="Auditorium",
            event_date=datetime.now(timezone.utc) + timedelta(days=5),
            registration_deadline=datetime.now(timezone.utc) + timedelta(days=4),
        )
        db.session.add(ev)
        db.session.commit()
        ev_id = ev.id

    qr_resp = client.get(f"/events/{ev_id}/qr.png")
    assert qr_resp.status_code == 200
    assert qr_resp.mimetype == "image/png"
    assert qr_resp.data[:8] == b"\x89PNG\r\n\x1a\n"

    captured = []

    def dummy_wsgi(environ, start_response):
        captured.append((environ["PATH_INFO"], environ.get("QUERY_STRING", "")))
        return [b"ok"]

    wrapped = StripApiPrefix(dummy_wsgi)
    # Vercel rewrite ?__path=... cases (preserving original query params)
    for raw_path, raw_qs, exp_path, exp_qs in [
        ("/api/index", "__path=/", "/", ""),
        ("/api/index", "__path=/auth/login", "/auth/login", ""),
        ("/api/index", "__path=/events&q=ai&category=tech-ai", "/events", "q=ai&category=tech-ai"),
        ("/api/index", "__path=/static/css/style.css", "/static/css/style.css", ""),
        ("/api/index", "", "/", ""),
        ("/api/index.py", "", "/", ""),
        ("/api/events", "", "/events", ""),
        ("/api/index/auth/login", "", "/auth/login", ""),
        ("/events", "status=upcoming", "/events", "status=upcoming"),
    ]:
        wrapped({"PATH_INFO": raw_path, "QUERY_STRING": raw_qs}, lambda *a: None)
        assert captured[-1] == (exp_path, exp_qs)


def test_public_auth_and_static_routes_render_distinct_content(client):
    home = client.get("/")
    assert home.status_code == 200
    assert b"One Campus." in home.data

    login = client.get("/auth/login")
    assert login.status_code == 200
    assert b"Welcome Back" in login.data
    assert b"name=\"email\"" in login.data
    assert b"Live Campus Telemetry" not in login.data  # Not homepage hero

    s_reg = client.get("/auth/register/student")
    assert s_reg.status_code == 200
    assert b"Create Your Student Profile" in s_reg.data

    o_reg = client.get("/auth/register/organization")
    assert o_reg.status_code == 200
    assert b"Register Your Organization" in o_reg.data

    events = client.get("/events")
    assert events.status_code == 200
    assert b"Explore Campus Events" in events.data

    comms = client.get("/communities")
    assert comms.status_code == 200
    assert b"Student Communities" in comms.data

    lb = client.get("/leaderboard")
    assert lb.status_code == 200
    assert b"Campus Engagement Leaderboard" in lb.data

    css = client.get("/static/css/style.css")
    assert css.status_code == 200
    assert b"--cs-primary" in css.data

    js = client.get("/static/js/main.js")
    assert js.status_code == 200
    assert b"campussync_theme" in js.data


def test_organization_password_change(app, client):
    with app.app_context():
        org_user = User(email="orgpw@test.edu", full_name="Org PW", role="organization", is_active=True)
        org_user.set_password("OldPass123")
        db.session.add(org_user)
        db.session.flush()
        db.session.add(Organization(user_id=org_user.id, name="PW Club", org_type="Club", is_verified=True))
        db.session.commit()

    _login(client, "orgpw@test.edu", "OldPass123")

    # Wrong current password
    resp = client.post(
        "/organization/settings/password",
        data={"current_password": "Wrong", "new_password": "NewPass123", "confirm_password": "NewPass123"},
        follow_redirects=True,
    )
    assert b"Current password is incorrect" in resp.data

    # Valid password change
    resp = client.post(
        "/organization/settings/password",
        data={"current_password": "OldPass123", "new_password": "NewPass123", "confirm_password": "NewPass123"},
        follow_redirects=True,
    )
    assert b"Organization password updated successfully" in resp.data
    _logout(client)

    # Verify login with new password works
    resp = _login(client, "orgpw@test.edu", "NewPass123")
    assert b"Welcome back, Org PW" in resp.data


def test_admin_category_edit_toggle_and_safe_delete(app, client):
    with app.app_context():
        cat = Category.query.first()
        org_user = User(email="orgcat@test.edu", full_name="Org Cat", role="organization", is_active=True)
        org_user.set_password("OrgPass123")
        db.session.add(org_user)
        db.session.flush()
        org = Organization(user_id=org_user.id, name="Cat Club", org_type="Club", is_verified=True)
        db.session.add(org)
        db.session.flush()
        ev = Event(
            organization_id=org.id,
            category_id=cat.id,
            title="Dep Event",
            slug="dep-event",
            description="Depends on category",
            venue="Hall",
            event_date=datetime.now(timezone.utc) + timedelta(days=5),
            registration_deadline=datetime.now(timezone.utc) + timedelta(days=4),
        )
        db.session.add(ev)
        db.session.commit()
        used_cat_id = cat.id

    _login(client, "admin@test.edu", "AdminPass123")

    # Edit category
    resp = client.post(
        f"/admin/categories/{used_cat_id}/edit",
        data={"name": "Tech & Systems", "icon": "bi-cpu", "color": "#4F46E5", "description": "Updated"},
        follow_redirects=True,
    )
    assert b"updated" in resp.data
    assert b"Tech &amp; Systems" in resp.data

    # Toggle category active/inactive
    resp = client.post(f"/admin/categories/{used_cat_id}/toggle", follow_redirects=True)
    assert b"deactivated" in resp.data

    # Safe deletion blocked when events depend on category
    resp = client.post(f"/admin/categories/{used_cat_id}/delete", follow_redirects=True)
    assert b"Cannot delete" in resp.data

    # Create unused category and delete safely
    client.post(
        "/admin/categories",
        data={"name": "Temp Category", "icon": "bi-stars", "color": "#10B981"},
        follow_redirects=True,
    )
    with app.app_context():
        temp_cat_id = Category.query.filter_by(name="Temp Category").first().id

    resp = client.post(f"/admin/categories/{temp_cat_id}/delete", follow_redirects=True)
    assert b"deleted" in resp.data
    with app.app_context():
        assert db.session.get(Category, temp_cat_id) is None
