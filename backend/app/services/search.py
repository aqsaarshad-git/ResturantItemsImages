"""Step 3 — retrieve candidate dish images (Brave Image Search)."""

import io
import logging
from dataclasses import dataclass

import httpx
from PIL import Image, ImageDraw

from ..config import get_settings
from . import images

log = logging.getLogger(__name__)
BRAVE_URL = "https://api.search.brave.com/res/v1/images/search"
SERPAPI_URL = "https://serpapi.com/search.json"


@dataclass
class Candidate:
    url: str  # full-size image
    thumbnail_url: str | None
    title: str | None
    page_url: str | None
    data: bytes | None = None  # filled once downloaded


def build_query(name: str, description: str | None) -> str:
    query = f"{name} dish"
    if description:
        # A few description words help disambiguate (e.g. "Special Platter").
        query += " " + " ".join(description.split()[:6])
    return query


def search_images(name: str, description: str | None) -> list[Candidate]:
    settings = get_settings()
    if settings.use_mock_search:
        return _mock_candidates(name)
    if settings.image_search_provider == "serpapi":
        return _serpapi(name, description)
    return _brave(name, description)


def _serpapi(name: str, description: str | None) -> list[Candidate]:
    """Google Images results via SerpAPI (one search = one credit)."""
    params = {
        "engine": "google_images",
        "q": build_query(name, description),
        "safe": "active",
        "api_key": get_settings().serpapi_api_key,
    }
    r = httpx.get(SERPAPI_URL, params=params, timeout=30)
    body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if r.status_code != 200 or "error" in body:
        # Don't echo the URL: it contains the API key.
        raise RuntimeError(f"SerpAPI error {r.status_code}: {body.get('error', r.text[:200])}")
    return [
        Candidate(res.get("original") or res["thumbnail"], res.get("thumbnail"), res.get("title"), res.get("link"))
        for res in body.get("images_results", [])
        if res.get("original") or res.get("thumbnail")
    ]


def _brave(name: str, description: str | None) -> list[Candidate]:
    settings = get_settings()
    params = {
        "q": build_query(name, description),
        "count": 20,  # ask for extra so dead links don't leave us short of 5
        "safesearch": "strict",
    }
    headers = {"Accept": "application/json", "X-Subscription-Token": settings.brave_api_key}
    r = httpx.get(BRAVE_URL, params=params, headers=headers, timeout=15)
    r.raise_for_status()
    results = r.json().get("results", [])

    candidates: list[Candidate] = []
    for res in results:
        url = (res.get("properties") or {}).get("url")
        thumb = (res.get("thumbnail") or {}).get("src")
        if url or thumb:
            candidates.append(Candidate(url or thumb, thumb, res.get("title"), res.get("url")))
    return candidates


def fetch_candidates(candidates: list[Candidate], want: int) -> list[Candidate]:
    """Download candidates until `want` usable images are in hand."""
    ok: list[Candidate] = []
    for c in candidates:
        if len(ok) >= want:
            break
        if c.data is None:
            c.data = images.download(c.url)
            if c.data is None and c.thumbnail_url and c.thumbnail_url != c.url:
                c.data = images.download(c.thumbnail_url)  # Brave's proxied thumbnail
        if c.data is not None:
            ok.append(c)
    return ok


# ---- Mock (no Brave key) -------------------------------------------------------
def _mock_candidates(name: str) -> list[Candidate]:
    out = []
    for i, colour in enumerate(["#c0392b", "#d35400", "#27ae60", "#2980b9", "#8e44ad"]):
        img = Image.new("RGB", (600, 450), colour)
        draw = ImageDraw.Draw(img)
        draw.text((20, 20), f"MOCK candidate {i + 1}\n{name}", fill="white")
        buf = io.BytesIO()
        img.save(buf, format="JPEG")
        out.append(Candidate(f"mock://{name}/{i}", None, f"{name} mock {i}", None, buf.getvalue()))
    return out
