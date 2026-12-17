"""Step 2 — read the menu with a vision LLM and return structured dishes."""

import re

from google.genai import types

from ..config import get_settings
from ..schemas import ExtractedDish, ExtractedMenu
from .gemini_client import generate_structured
from .ingest import MenuInput

READ_PROMPT = """You are reading a restaurant menu. Extract every orderable dish or drink.

Rules:
- Use the dish name exactly as printed (fix only obvious OCR-style breaks).
- `section` is the heading the dish appears under (e.g. "Starters", "Drinks"); null if none.
- `description` is the printed description; null if there is none. Do not invent one.
- `price` is the number as printed without the currency symbol; if several sizes are listed,
  join them like "S 450 / L 750". null if no price.
- `currency` is the currency symbol or code shown on the menu, if any.
- Skip headings, opening hours, addresses, taglines and add-on notes that are not dishes.
"""


def read_menu(menu_input: MenuInput) -> ExtractedMenu:
    settings = get_settings()
    if settings.use_mock_gemini:
        return _mock_read(menu_input)

    if menu_input.text is not None:
        contents = [READ_PROMPT, "Menu text:\n" + menu_input.text]
        return generate_structured(settings.gemini_read_model, contents, ExtractedMenu)

    # One request per page (as costed in the plan), merged in order.
    merged = ExtractedMenu(dishes=[])
    last_section: str | None = None
    for i, page in enumerate(menu_input.pages, start=1):
        note = f"This is page {i} of {len(menu_input.pages)}."
        if last_section:
            note += f' Dishes at the top of this page with no heading belong to "{last_section}".'
        contents = [
            types.Part.from_bytes(data=page.data, mime_type=page.mime_type),
            READ_PROMPT + "\n" + note,
        ]
        result = generate_structured(settings.gemini_read_model, contents, ExtractedMenu)
        merged.restaurant_name = merged.restaurant_name or result.restaurant_name
        merged.currency = merged.currency or result.currency
        for dish in result.dishes:
            dish.section = dish.section or last_section
            last_section = dish.section
            merged.dishes.append(dish)
    return merged


def clean(menu: ExtractedMenu) -> ExtractedMenu:
    """Validate model output: trim fields, drop empty names and exact duplicates."""
    seen: set[tuple[str, str | None]] = set()
    dishes: list[ExtractedDish] = []
    for d in menu.dishes:
        name = " ".join((d.name or "").split())
        if not name or len(name) > 200:
            continue
        key = (name.lower(), (d.section or "").lower())
        if key in seen:
            continue
        seen.add(key)
        dishes.append(
            ExtractedDish(
                section=(d.section or "").strip() or None,
                name=name,
                description=(d.description or "").strip() or None,
                price=(d.price or "").strip() or None,
            )
        )
    return ExtractedMenu(restaurant_name=menu.restaurant_name, currency=menu.currency, dishes=dishes)


# ---- Mock (no Gemini key) ----------------------------------------------------
_PRICE_LINE = re.compile(r"^(?P<name>.+?)[\s.\-–:|]+(?:Rs\.?|\$|PKR)?\s*(?P<price>\d[\d,.]*)\s*$", re.I)
_SAMPLE = [
    ("Starters", "Chicken Samosa", "Crispy pastry filled with spiced chicken", "350"),
    ("Starters", "Hummus with Pita", "Chickpea dip, olive oil, warm pita", "650"),
    ("Mains", "Chicken Biryani", "Fragrant basmati rice with spiced chicken", "950"),
    ("Mains", "Beef Burger", "Grilled beef patty, cheddar, lettuce, brioche bun", "1200"),
    ("Mains", "Margherita Pizza", "Tomato, mozzarella, basil", "1400"),
    ("Desserts", "Chocolate Lava Cake", "Warm cake with molten centre", "700"),
]


def _mock_read(menu_input: MenuInput) -> ExtractedMenu:
    if menu_input.text is None:
        dishes = [ExtractedDish(section=s, name=n, description=d, price=p) for s, n, d, p in _SAMPLE]
        return ExtractedMenu(restaurant_name="Sample Restaurant (mock)", currency="Rs", dishes=dishes)
    dishes, section = [], None
    for raw in menu_input.text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _PRICE_LINE.match(line)
        if m:
            dishes.append(ExtractedDish(section=section, name=m["name"].strip(), price=m["price"]))
        elif len(line) < 40:
            section = line.title()
    return ExtractedMenu(currency="Rs", dishes=dishes)
