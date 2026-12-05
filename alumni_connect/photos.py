"""Profile photos: uploaded, checked and re-encoded with Pillow, stored under the instance folder.

Re-encoding to a fresh JPEG drops EXIF data (such as GPS location) and anything hidden in the file.
Photos are served only to signed-in users, under random file names.
"""

import re
import secrets
from io import BytesIO
from pathlib import Path

from flask import Blueprint, abort, current_app, flash, redirect, request, send_from_directory, url_for
from flask_login import current_user, login_required
from PIL import Image, ImageOps, UnidentifiedImageError

from alumni_connect.extensions import db

bp = Blueprint("photos", __name__)
MAX_BYTES = 2 * 1024 * 1024
MAX_PIXELS = 40_000_000
SIZE = 400
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
NAME_PATTERN = re.compile(r"[a-f0-9]{32}\.jpg")


def avatar_folder():
    folder = Path(current_app.config.get("UPLOAD_FOLDER") or Path(current_app.instance_path) / "uploads") / "avatars"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def process(data):
    """Return JPEG bytes of a square-ish thumbnail, or raise ValueError with a message for the user."""
    if len(data) > MAX_BYTES:
        raise ValueError("The photo is larger than 2 MB.")
    try:
        with Image.open(BytesIO(data)) as probe:
            if probe.format not in ALLOWED_FORMATS:
                raise ValueError("Use a JPG, PNG or WebP image.")
            if probe.width * probe.height > MAX_PIXELS:
                raise ValueError("The image dimensions are too large.")
            probe.verify()
        with Image.open(BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image)
            image = ImageOps.fit(image.convert("RGB"), (SIZE, SIZE))
            output = BytesIO()
            image.save(output, "JPEG", quality=85, optimize=True)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError):
        raise ValueError("That file isn't a readable image.") from None


def delete_file(name):
    if name and NAME_PATTERN.fullmatch(name):
        (avatar_folder() / name).unlink(missing_ok=True)


@bp.post("/profile/photo")
@login_required
def upload():
    profile = current_user.profile
    if profile is None:
        abort(404)
    file = request.files.get("photo")
    if not file or not file.filename:
        flash("Choose a photo to upload.")
        return redirect(url_for("profile.edit"))
    try:
        jpeg = process(file.read(MAX_BYTES + 1))
    except ValueError as error:
        flash(str(error))
        return redirect(url_for("profile.edit"))
    name = f"{secrets.token_hex(16)}.jpg"
    (avatar_folder() / name).write_bytes(jpeg)
    delete_file(profile.photo)
    profile.photo = name
    db.session.commit()
    flash("Photo updated.")
    return redirect(url_for("profile.edit"))


@bp.post("/profile/photo/remove")
@login_required
def remove():
    profile = current_user.profile
    if profile is None:
        abort(404)
    delete_file(profile.photo)
    profile.photo = ""
    db.session.commit()
    flash("Photo removed.")
    return redirect(url_for("profile.edit"))


@bp.get("/avatars/<name>")
@login_required
def avatar(name):
    if not NAME_PATTERN.fullmatch(name):
        abort(404)
    return send_from_directory(avatar_folder(), name, mimetype="image/jpeg", max_age=3600)
