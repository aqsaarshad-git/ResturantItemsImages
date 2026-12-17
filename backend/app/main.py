import logging
import shutil
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from .config import get_settings
from .db import Base, engine, get_db
from .models import GeneratedImageLog, Menu, MenuItem
from .schemas import MenuItemOut, MenuOut, MenuSummary
from .services import ingest, pipeline

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    # Anything still "in progress" at startup was interrupted by a restart.
    with Session(engine) as db:
        msg = "Interrupted by a server restart. Use Retry."
        db.execute(update(Menu).where(Menu.status.in_(["queued", "reading", "finding_images"]))
                   .values(status="failed", error=msg))
        db.execute(update(MenuItem).where(MenuItem.status.in_(["pending", "searching", "verifying", "generating"]))
                   .values(status="failed", error=msg))
        db.commit()
    yield


app = FastAPI(title="Restaurant Menu Image Automation", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
app.mount("/media", StaticFiles(directory=settings.media_dir), name="media")


def item_out(item: MenuItem) -> MenuItemOut:
    return MenuItemOut(
        id=item.id, position=item.position, section=item.section, name=item.name,
        description=item.description, price=item.price, status=item.status, error=item.error,
        image_url=f"/media/{item.image_path}" if item.image_path else None,
        image_source=item.image_source, image_source_url=item.image_source_url,
        verify_score=item.verify_score, verify_reason=item.verify_reason,
    )


def menu_out(menu: Menu) -> MenuOut:
    return MenuOut(
        id=menu.id, filename=menu.filename, source_type=menu.source_type,
        restaurant_name=menu.restaurant_name, currency=menu.currency, status=menu.status,
        error=menu.error, created_at=menu.created_at, items=[item_out(i) for i in menu.items],
    )


def get_menu_or_404(db: Session, menu_id: int) -> Menu:
    menu = db.scalar(select(Menu).where(Menu.id == menu_id).options(selectinload(Menu.items)))
    if menu is None:
        raise HTTPException(404, "Menu not found")
    return menu


@app.get("/api/status")
def status(db: Session = Depends(get_db)):
    start = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    used = db.scalar(select(func.count()).select_from(GeneratedImageLog).where(GeneratedImageLog.created_at >= start))
    return {
        "providers": {
            "reader": "mock" if settings.use_mock_gemini else settings.gemini_read_model,
            "verifier": "mock" if settings.use_mock_gemini else settings.gemini_verify_model,
            "search": "mock" if settings.use_mock_search else settings.image_search_provider,
            "generator": "mock" if settings.use_mock_generate else settings.openai_image_model,
        },
        "generated_today": used,
        "generation_cap": settings.max_generated_per_day,
        "max_upload_mb": settings.max_upload_mb,
    }


@app.post("/api/menus", response_model=MenuOut, status_code=201)
async def upload_menu(file: UploadFile, background: BackgroundTasks, db: Session = Depends(get_db)):
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    filename = Path(file.filename or "menu").name
    try:
        source_type = ingest.validate_upload(filename, data)
    except ingest.UploadError as exc:
        raise HTTPException(400, str(exc)) from exc

    menu = Menu(filename=filename, source_type=source_type, status="queued")
    db.add(menu)
    db.commit()
    path = pipeline.upload_path(menu)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

    background.add_task(pipeline.process_menu, menu.id)
    return menu_out(get_menu_or_404(db, menu.id))


@app.get("/api/menus", response_model=list[MenuSummary])
def list_menus(db: Session = Depends(get_db)):
    counts = (
        select(MenuItem.menu_id, func.count().label("n")).group_by(MenuItem.menu_id).subquery()
    )
    rows = db.execute(
        select(Menu, func.coalesce(counts.c.n, 0)).outerjoin(counts, counts.c.menu_id == Menu.id)
        .order_by(Menu.created_at.desc()).limit(100)
    ).all()
    return [
        MenuSummary(id=m.id, filename=m.filename, source_type=m.source_type,
                    restaurant_name=m.restaurant_name, status=m.status, created_at=m.created_at, item_count=n)
        for m, n in rows
    ]


@app.get("/api/menus/{menu_id}", response_model=MenuOut)
def get_menu(menu_id: int, db: Session = Depends(get_db)):
    return menu_out(get_menu_or_404(db, menu_id))


@app.post("/api/menus/{menu_id}/retry", response_model=MenuOut)
def retry_menu(menu_id: int, background: BackgroundTasks, db: Session = Depends(get_db)):
    menu = get_menu_or_404(db, menu_id)
    if menu.status in ("queued", "reading", "finding_images"):
        raise HTTPException(409, "This menu is still being processed")
    menu.status, menu.error = "queued", None
    db.commit()
    background.add_task(pipeline.process_menu, menu.id)
    return menu_out(menu)


@app.delete("/api/menus/{menu_id}", status_code=204)
def delete_menu(menu_id: int, db: Session = Depends(get_db)):
    menu = get_menu_or_404(db, menu_id)
    db.delete(menu)
    db.commit()
    for sub in ("menus", "uploads"):
        shutil.rmtree(settings.media_dir / sub / str(menu_id), ignore_errors=True)


class ItemUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    price: str | None = None
    section: str | None = None


@app.patch("/api/items/{item_id}", response_model=MenuItemOut)
def update_item(item_id: int, body: ItemUpdate, db: Session = Depends(get_db)):
    item = db.get(MenuItem, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    for k, v in body.model_dump(exclude_unset=True).items():
        v = (v or "").strip() or None
        if k == "name" and v is None:
            raise HTTPException(400, "Name cannot be empty")
        setattr(item, k, v)
    db.commit()
    return item_out(item)


@app.post("/api/items/{item_id}/retry", response_model=MenuItemOut)
def retry_item(item_id: int, background: BackgroundTasks, mode: str = "search", db: Session = Depends(get_db)):
    """mode=search reruns retrieve->verify->generate; mode=generate skips straight to GPT Image."""
    if mode not in ("search", "generate"):
        raise HTTPException(400, "mode must be 'search' or 'generate'")
    item = db.get(MenuItem, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    if item.status in ("searching", "verifying", "generating"):
        raise HTTPException(409, "This item is already being processed")
    item.status, item.error = "pending", None
    db.commit()
    background.add_task(pipeline.process_item, item.id, mode == "generate")
    return item_out(item)
