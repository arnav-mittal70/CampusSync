import os
import shutil
import tempfile
import pytest
from app import create_app
from app.extensions import db
from app.models import User, Category


@pytest.fixture()
def app():
    test_upload_dir = tempfile.mkdtemp(prefix="campussync_test_uploads_")
    application = create_app("testing")
    application.config["UPLOAD_FOLDER"] = test_upload_dir
    for sub in ("banners", "avatars", "qr"):
        os.makedirs(os.path.join(test_upload_dir, sub), exist_ok=True)

    with application.app_context():
        db.create_all()
        cat = Category(name="Technology", slug="tech", icon="bi-cpu", color="#4F46E5")
        admin = User(email="admin@test.edu", full_name="Test Admin", role="admin", is_active=True)
        admin.set_password("AdminPass123")
        db.session.add_all([cat, admin])
        db.session.commit()
        yield application
        db.session.remove()
        db.drop_all()

    shutil.rmtree(test_upload_dir, ignore_errors=True)


@pytest.fixture()
def client(app):
    return app.test_client()
