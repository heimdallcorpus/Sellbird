"""Render job routes: create, status, download."""
from __future__ import annotations

import os
import uuid
import asyncio
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse

from database import get_db
from .auth import get_current_user
from models import RenderRequest, RenderJobOut
from services.video import render_walkthrough

router = APIRouter(prefix="/render", tags=["render"])

RENDER_DIR = os.getenv("RENDER_DIR", "./data/renders")
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./data/uploads")
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")


@router.post("", response_model=RenderJobOut)
def create_render(
    payload: RenderRequest,
    background_tasks: BackgroundTasks,
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    # Verify listing ownership and get photos
    with db as conn:
        cur = conn.execute(
            "SELECT name, purpose FROM listings WHERE id = ? AND user_id = ?",
            (payload.listing_id, current_user["id"]),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Listing not found")
        cur = conn.execute(
            "SELECT storage_path FROM photos WHERE listing_id = ? ORDER BY id",
            (payload.listing_id,),
        )
        photo_rows = cur.fetchall()

    if not photo_rows:
        raise HTTPException(status_code=400, detail="No photos uploaded for this listing")

    # Free tier: one preview limit
    if payload.tier == "free":
        with db as conn:
            cur = conn.execute(
                "SELECT COUNT(*) FROM render_jobs WHERE user_id = ? AND tier = 'free'",
                (current_user["id"],),
            )
            count = cur.fetchone()[0]
        if count >= 1:
            raise HTTPException(status_code=403, detail="Free preview limit reached. Unlock the master.")

    # Create job record
    with db as conn:
        cur = conn.execute(
            "INSERT INTO render_jobs (user_id, listing_id, status, tier) VALUES (?, ?, 'queued', ?)",
            (current_user["id"], payload.listing_id, payload.tier),
        )
        conn.commit()
        job_id = cur.lastrowid

    photo_paths = [r[0] for r in photo_rows]
    output_filename = f"walkthrough_{job_id}_{uuid.uuid4().hex[:8]}.mp4"

    background_tasks.add_task(
        _run_render, job_id, payload.listing_id, photo_paths,
        row[0], row[1], payload.tier, output_filename,
    )

    return {
        "id": job_id,
        "status": "queued",
        "tier": payload.tier,
        "output_url": None,
        "error": None,
        "created_at": "",
    }


@router.get("/{job_id}", response_model=RenderJobOut)
def render_status(job_id: int, db=Depends(get_db), current_user=Depends(get_current_user)):
    with db as conn:
        cur = conn.execute(
            "SELECT status, tier, output_path, error, created_at FROM render_jobs WHERE id = ? AND user_id = ?",
            (job_id, current_user["id"]),
        )
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Render job not found")
    output_url = f"{BASE_URL}/render/{job_id}/download" if row[2] else None
    return {
        "id": job_id,
        "status": row[0],
        "tier": row[1],
        "output_url": output_url,
        "error": row[3],
        "created_at": row[4],
    }


@router.get("/{job_id}/download")
def download_render(job_id: int, db=Depends(get_db), current_user=Depends(get_current_user)):
    with db as conn:
        cur = conn.execute(
            "SELECT output_path, tier, download_count FROM render_jobs WHERE id = ? AND user_id = ? AND status = 'done'",
            (job_id, current_user["id"]),
        )
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Render not found or not complete")
    output_path = row[0]
    if not output_path or not os.path.exists(output_path):
        raise HTTPException(status_code=404, detail="Render file not on disk")
    conn.execute(
        "UPDATE render_jobs SET download_count = download_count + 1 WHERE id = ?", (job_id,)
    )
    conn.commit()
    return FileResponse(output_path, media_type="video/mp4", filename=os.path.basename(output_path))


async def _run_render(
    job_id: int,
    listing_id: int,
    photo_paths: list,
    listing_name: str,
    listing_purpose: str,
    tier: str,
    output_filename: str,
):
    """Background render task (async so it doesn't block the API thread pool)."""
    import sqlite3 as _sqlite3

    try:
        output_path = await render_walkthrough(
            job_id=job_id,
            listing_id=listing_id,
            photo_paths=photo_paths,
            listing_name=listing_name or "Listing",
            listing_purpose=listing_purpose or "listing-page",
            tier=tier,
            output_filename=output_filename,
        )
        conn = _sqlite3.connect(DB_PATH if "DB_PATH" in globals() else os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./data/app.db").replace("sqlite+aiosqlite:///", ""))
        conn.execute(
            "UPDATE render_jobs SET status = 'done', output_path = ?, completed_at = datetime('now') WHERE id = ?",
            (output_path, job_id),
        )
        conn.commit()
        conn.close()
    except Exception as exc:
        conn = _sqlite3.connect(os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./data/app.db").replace("sqlite+aiosqlite:///", ""))
        conn.execute(
            "UPDATE render_jobs SET status = 'failed', error = ? WHERE id = ?",
            (str(exc)[:300], job_id),
        )
        conn.commit()
        conn.close()
