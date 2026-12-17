"""Runs the full flow for a menu: read -> per dish (retrieve -> verify -> select | generate) -> save."""

import logging
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..config import get_settings
from ..db import SessionLocal
from ..models import Menu, MenuItem
from . import generate, images, ingest, reader, search, verify

log = logging.getLogger(__name__)


def upload_path(menu: Menu) -> Path:
    return get_settings().media_dir / "uploads" / str(menu.id) / Path(menu.filename).name


def _short_error(exc: Exception) -> str:
    msg = str(exc) or exc.__class__.__name__
    return msg[:500]


def process_menu(menu_id: int) -> None:
    settings = get_settings()
    with SessionLocal() as db:
        menu = db.get(Menu, menu_id)
        if menu is None:
            return
        try:
            menu.status, menu.error = "reading", None
            db.commit()

            data = upload_path(menu).read_bytes()
            menu_input = ingest.to_menu_input(menu.source_type, data)
            extracted = reader.clean(reader.read_menu(menu_input))
            if not extracted.dishes:
                raise ValueError("No dishes were found in this menu.")

            menu.restaurant_name = extracted.restaurant_name
            menu.currency = extracted.currency
            menu.items.clear()
            for pos, dish in enumerate(extracted.dishes):
                menu.items.append(
                    MenuItem(
                        position=pos,
                        section=dish.section,
                        name=dish.name,
                        description=dish.description,
                        price=dish.price,
                    )
                )
            menu.status = "finding_images"
            db.commit()
            item_ids = [i.id for i in menu.items]
        except Exception as exc:
            log.exception("Reading menu %s failed", menu_id)
            db.rollback()
            menu.status, menu.error = "failed", _short_error(exc)
            db.commit()
            return

    with ThreadPoolExecutor(max_workers=settings.dish_workers) as pool:
        list(pool.map(process_item, item_ids))

    with SessionLocal() as db:
        menu = db.get(Menu, menu_id)
        menu.status = "done"
        db.commit()


def _set(db, item: MenuItem, **fields) -> None:
    for k, v in fields.items():
        setattr(item, k, v)
    db.commit()


def process_item(item_id: int, force_generate: bool = False) -> None:
    settings = get_settings()
    with SessionLocal() as db:
        item = db.get(MenuItem, item_id)
        if item is None:
            return
        try:
            _set(db, item, status="searching", error=None, image_path=None, image_source=None,
                 image_source_url=None, verify_score=None, verify_reason=None, candidates_checked=None)

            best = None
            if not force_generate:
                # Step 3: retrieve up to N candidates
                try:
                    found = search.search_images(item.name, item.description)
                    candidates = search.fetch_candidates(found, settings.candidates_per_dish)
                except Exception as exc:
                    log.warning("Search failed for %r: %s", item.name, exc)
                    candidates = []
                    item.verify_reason = f"Image search failed: {_short_error(exc)}"

                # Step 4: verify
                if candidates:
                    _set(db, item, status="verifying", candidates_checked=len(candidates))
                    verdicts = verify.verify_candidates(item.name, item.description, candidates)
                    best = verify.pick_best(verdicts, settings.verify_min_score)
                    top = max(verdicts, key=lambda v: v.score, default=None)
                    if best:
                        chosen = candidates[best.index]
                        rel = images.save(chosen.data, item.menu_id, item.id)
                        _set(db, item, status="done", image_path=rel, image_source="retrieved",
                             image_source_url=chosen.page_url or chosen.url,
                             verify_score=best.score, verify_reason=best.reason)
                        return
                    if top:
                        item.verify_score, item.verify_reason = top.score, f"No match passed: {top.reason}"

            # Step 5: fallback generation (capped per day)
            _set(db, item, status="generating")
            counts_to_cap = not settings.use_mock_generate  # mock images are free
            if counts_to_cap:
                try:
                    generate.reserve_generation_slot(db, item.id)
                except generate.DailyCapReached as exc:
                    _set(db, item, status="done", image_source="none", error=str(exc))
                    return
            try:
                data = generate.generate_image(item.name, item.description)
            except Exception:
                if counts_to_cap:
                    generate.release_generation_slot(db, item.id)
                raise
            rel = images.save(data, item.menu_id, item.id)
            _set(db, item, status="done", image_path=rel, image_source="generated",
                 image_source_url=None)
        except Exception as exc:
            log.exception("Processing item %s failed", item_id)
            db.rollback()
            _set(db, item, status="failed", error=_short_error(exc))
