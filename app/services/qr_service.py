from io import BytesIO
import os
import re
import uuid
import qrcode
from flask import current_app, url_for


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return f"{slug}-{uuid.uuid4().hex[:6]}"


def generate_qr_bytes(checkin_url: str) -> BytesIO:
    """Render a QR code PNG into an in-memory BytesIO buffer."""
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(checkin_url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#1E1B4B", back_color="#FFFFFF")

    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


def generate_event_qr(event) -> str:
    """Generate a QR code PNG for the given event's attendance check-in URL."""
    qr_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], "qr")
    os.makedirs(qr_dir, exist_ok=True)

    if not event.qr_token:
        event.qr_token = uuid.uuid4().hex

    checkin_url = url_for("student.qr_checkin", token=event.qr_token, _external=True)
    buf = generate_qr_bytes(checkin_url)

    filename = f"event_{event.id}_{event.qr_token[:8]}.png"
    filepath = os.path.join(qr_dir, filename)
    with open(filepath, "wb") as f:
        f.write(buf.getvalue())

    rel_path = f"uploads/qr/{filename}"
    event.qr_code_path = rel_path
    return rel_path
