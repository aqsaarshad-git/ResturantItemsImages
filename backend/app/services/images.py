"""Downloading, resizing and saving images to the media folder."""

import io
import uuid
from pathlib import Path

import httpx
from PIL import Image, ImageOps

from ..config import get_settings

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; MenuImageFetcher/1.0)", "Accept": "image/*"}
MAX_DOWNLOAD_BYTES = 8 * 1024 * 1024
VERIFY_SIDE = 768  # images sent to the verifier are downscaled to save tokens
SAVE_SIDE = 1024


def download(url: str, timeout: float = 10.0) -> bytes | None:
    """Fetch an image; returns None on any failure (dead links are common)."""
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, headers=HEADERS) as client:
            with client.stream("GET", url) as r:
                if r.status_code != 200:
                    return None
                chunks, size = [], 0
                for chunk in r.iter_bytes():
                    size += len(chunk)
                    if size > MAX_DOWNLOAD_BYTES:
                        return None
                    chunks.append(chunk)
        data = b"".join(chunks)
        return data if load(data) is not None else None
    except (httpx.HTTPError, ValueError):
        return None


def load(data: bytes) -> Image.Image | None:
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
        img = ImageOps.exif_transpose(img)
        if img.width < 120 or img.height < 120:  # icons / tracking pixels
            return None
        return img.convert("RGB")
    except Exception:
        return None


def to_jpeg(data: bytes, max_side: int, quality: int = 85) -> bytes:
    img = load(data)
    if img is None:
        raise ValueError("not an image")
    img.thumbnail((max_side, max_side))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=quality)
    return out.getvalue()


def save(data: bytes, menu_id: int, item_id: int) -> str:
    """Save as JPEG under media/menus/<menu_id>/ and return the relative path."""
    rel = Path("menus") / str(menu_id) / f"item-{item_id}-{uuid.uuid4().hex[:8]}.jpg"
    path = get_settings().media_dir / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(to_jpeg(data, SAVE_SIDE, quality=88))
    return rel.as_posix()
