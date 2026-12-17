"""Step 4 — check with Gemini Vision whether each candidate shows the dish."""

import hashlib

from google.genai import types

from ..config import get_settings
from ..schemas import CandidateVerdict, VerificationResult
from . import images
from .gemini_client import generate_structured
from .search import Candidate

VERIFY_PROMPT = """You are choosing photos for a restaurant menu.

Dish: {name}
Description: {description}

Below are {n} candidate images numbered 0 to {last}. For EACH image decide whether it is a
photo of this dish, plated or served, that a customer would recognise as this item.

Reject (matches=false, low score) images that:
- show a different dish, raw ingredients only, a menu/text/logo, people, or a restaurant interior;
- are collages, cartoons, heavily watermarked or have large overlaid text.

Score 0-10: 10 = clearly this exact dish and appetising; 7 = good representative photo;
4 = related but wrong or poor; 0 = unrelated. Return one verdict per image."""


def verify_candidates(name: str, description: str | None, candidates: list[Candidate]) -> list[CandidateVerdict]:
    """One Gemini request per dish covering all its candidates (as in the plan)."""
    settings = get_settings()
    if not candidates:
        return []
    if settings.use_mock_gemini:
        return _mock_verify(name, candidates)

    contents: list = [
        VERIFY_PROMPT.format(
            name=name, description=description or "(none)", n=len(candidates), last=len(candidates) - 1
        )
    ]
    for i, c in enumerate(candidates):
        contents.append(f"Image {i}:")
        contents.append(
            types.Part.from_bytes(data=images.to_jpeg(c.data, images.VERIFY_SIDE), mime_type="image/jpeg")
        )
    result = generate_structured(settings.gemini_verify_model, contents, VerificationResult)
    return [v for v in result.verdicts if 0 <= v.index < len(candidates)]


def pick_best(verdicts: list[CandidateVerdict], min_score: int) -> CandidateVerdict | None:
    passing = [v for v in verdicts if v.matches and v.score >= min_score]
    return max(passing, key=lambda v: v.score, default=None)


# ---- Mock (no Gemini key) --------------------------------------------------------
def _mock_verify(name: str, candidates: list[Candidate]) -> list[CandidateVerdict]:
    # Deterministic: roughly 1 in 3 dishes "fails" so the generation fallback gets exercised.
    fail = int(hashlib.md5(name.encode()).hexdigest(), 16) % 3 == 0
    return [
        CandidateVerdict(
            index=i,
            matches=not fail,
            score=(3 if fail else 9 - i),
            reason="mock verdict (no Gemini key configured)",
        )
        for i in range(len(candidates))
    ]
