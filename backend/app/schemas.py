from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ---- Structured output returned by the vision LLM -------------------------
class ExtractedDish(BaseModel):
    section: str | None = Field(None, description="Menu section/category heading, e.g. 'Starters'")
    name: str = Field(description="Dish name exactly as written on the menu")
    description: str | None = Field(None, description="Dish description if present, else null")
    price: str | None = Field(None, description="Price as written, without currency symbol, e.g. '12.50'")


class ExtractedMenu(BaseModel):
    restaurant_name: str | None = None
    currency: str | None = Field(None, description="Currency symbol or code if shown, e.g. 'Rs', '$'")
    dishes: list[ExtractedDish]


class CandidateVerdict(BaseModel):
    index: int = Field(description="0-based index of the candidate image")
    matches: bool = Field(description="True if the image clearly shows this dish as food")
    score: int = Field(description="0-10 how well the image represents the dish")
    reason: str = Field(description="One short sentence")


class VerificationResult(BaseModel):
    verdicts: list[CandidateVerdict]


# ---- API responses ---------------------------------------------------------
class MenuItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int
    section: str | None
    name: str
    description: str | None
    price: str | None
    status: str
    error: str | None
    image_url: str | None
    image_source: str | None
    image_source_url: str | None
    verify_score: int | None
    verify_reason: str | None


class MenuSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    source_type: str
    restaurant_name: str | None
    status: str
    created_at: datetime
    item_count: int


class MenuOut(BaseModel):
    id: int
    filename: str
    source_type: str
    restaurant_name: str | None
    currency: str | None
    status: str
    error: str | None
    created_at: datetime
    items: list[MenuItemOut]
