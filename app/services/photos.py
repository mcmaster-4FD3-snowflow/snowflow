"""Proof-of-service photos in Supabase Storage."""

from uuid import uuid4

from fastapi import HTTPException, UploadFile
from supabase import Client

from app.config import settings

MAX_PHOTO_BYTES = 10 * 1024 * 1024
ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/heic": ".heic",
    "image/heif": ".heif",
}


def read_photo(photo: UploadFile) -> tuple[bytes, str]:
    """Validate an uploaded photo and return its bytes and content type."""
    content_type = (photo.content_type or "").lower()
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=415,
            detail=f"Photo must be one of: {', '.join(sorted(ALLOWED_TYPES))}.",
        )

    # Read one byte past the limit so an oversized file is caught without loading all of it.
    data = photo.file.read(MAX_PHOTO_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="Photo is empty.")
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=413, detail="Photo is larger than 10 MB.")
    return data, content_type


def upload_stop_photo(db: Client, route_id: str, stop_id: str, data: bytes, content_type: str) -> tuple[str, str]:
    """Store the photo and return (storage path, public URL)."""
    path = f"{route_id}/{stop_id}/{uuid4().hex}{ALLOWED_TYPES[content_type]}"
    bucket = db.storage.from_(settings.STOP_PHOTO_BUCKET)
    try:
        bucket.upload(path, data, {"content-type": content_type, "upsert": "false"})
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Photo upload failed: {e}")
    return path, bucket.get_public_url(path)


def delete_stop_photo(db: Client, path: str) -> None:
    """Best-effort cleanup when the stop couldn't be marked done after uploading."""
    try:
        db.storage.from_(settings.STOP_PHOTO_BUCKET).remove([path])
    except Exception:
        pass
