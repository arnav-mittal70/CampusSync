import os
import uuid
from PIL import Image
from flask import current_app
from werkzeug.utils import secure_filename


def allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})


def save_uploaded_image(file_storage, subfolder: str = "banners", max_size: tuple[int, int] = (1600, 900)) -> str | None:
    """Validate, sanitize, resize if needed, and save an uploaded image. Returns relative static path."""
    if not file_storage or not file_storage.filename:
        return None
    if not allowed_file(file_storage.filename):
        raise ValueError("Unsupported image format. Allowed: PNG, JPG, JPEG, WEBP.")

    upload_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(upload_dir, exist_ok=True)

    original = secure_filename(file_storage.filename)
    ext = original.rsplit(".", 1)[1].lower() if "." in original else "png"
    filename = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(upload_dir, filename)

    try:
        img = Image.open(file_storage.stream)
        img.verify()
        file_storage.stream.seek(0)
        img = Image.open(file_storage.stream)
        if img.mode in ("RGBA", "P") and ext in ("jpg", "jpeg"):
            img = img.convert("RGB")
        img.thumbnail(max_size, Image.Resampling.LANCZOS)
        img.save(filepath)
    except Exception as exc:
        raise ValueError("Invalid or corrupted image file.") from exc

    return f"uploads/{subfolder}/{filename}"
