"""Step 5 — fallback image generation with the GPT Image API."""

import base64
import io
import threading
from datetime import datetime

from openai import OpenAI
from PIL import Image, ImageDraw
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import GeneratedImageLog

_cap_lock = threading.Lock()

PROMPT = (
    "Professional restaurant menu photograph of {name}{desc}. "
    "Served on an appropriate plate or bowl, appetising, natural soft lighting, shallow depth of field, "
    "top-down or 45-degree angle, clean neutral background. Realistic food photography. "
    "No text, no logos, no watermarks, no people, no hands."
)


class DailyCapReached(Exception):
    pass


def release_generation_slot(db: Session, item_id: int) -> None:
    """Give the slot back when generation failed, so failures don't eat the cap."""
    row = db.scalar(
        select(GeneratedImageLog).where(GeneratedImageLog.item_id == item_id).order_by(GeneratedImageLog.id.desc())
    )
    if row:
        db.delete(row)
        db.commit()


def reserve_generation_slot(db: Session, item_id: int) -> None:
    """Record a generation against today's cap, or raise if the cap is used up."""
    settings = get_settings()
    start_of_day = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    with _cap_lock:
        used = db.scalar(
            select(func.count()).select_from(GeneratedImageLog).where(GeneratedImageLog.created_at >= start_of_day)
        )
        if used >= settings.max_generated_per_day:
            raise DailyCapReached(
                f"Daily limit of {settings.max_generated_per_day} generated images reached"
            )
        db.add(GeneratedImageLog(item_id=item_id))
        db.commit()


def generate_image(name: str, description: str | None) -> bytes:
    settings = get_settings()
    if settings.use_mock_generate:
        return _mock_image(name)

    desc = f" ({description})" if description else ""
    client = OpenAI(api_key=settings.openai_api_key, max_retries=3, timeout=120)
    result = client.images.generate(
        model=settings.openai_image_model,
        prompt=PROMPT.format(name=name, desc=desc),
        size=settings.openai_image_size,
        quality=settings.openai_image_quality,
        n=1,
    )
    image = result.data[0]
    if image.b64_json:
        return base64.b64decode(image.b64_json)
    raise RuntimeError("GPT Image API returned no image data")


def _mock_image(name: str) -> bytes:
    img = Image.new("RGB", (1024, 1024), "#f3e9dc")
    draw = ImageDraw.Draw(img)
    draw.ellipse((212, 212, 812, 812), fill="#ffffff", outline="#d9c7b0", width=12)
    draw.text((40, 40), f"MOCK generated image\n{name}", fill="#5a4632")
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()
