"""Listing + photo routes."""
from __future__ import annotations

import os
import shutil
from typing import List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse

from database import get_db
from .auth import get_current_user
from models import ListingCreate, ListingOut, PhotoOut

router = APIRouter(prefix="/listings", tags=["listings"])

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./data/uploads")
MAX_PHOTOS = int(os.getenv("MAX_PHOTOS", "10"))
BASE_URL = os.getenv("BASE_URL", "http://localhost:8000")


@router.post("", response_model=ListingOut)
def create_listing(
    name: str = Form(None),
    purpose: str = Form("listing-page"),
    style: str = Form("slow-push"),
    music_bed: str = Form("ambient"),
    use_viral_audio: str = Form("false"),
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    with db as conn:
        cur = conn.execute(
            """INSERT INTO listings (user_id, name, purpose, style, music_bed, use_viral_audio)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                current_user["id"],
                name,
                purpose,
                style,
                music_bed,
                1 if use_viral_audio == "true" else 0,
            ),
        )
        conn.commit()
        listing_id = cur.lastrowid
        cur = conn.execute(
            "SELECT id, name, purpose, style, music_bed, use_viral_audio, created_at FROM listings WHERE id = ?",
            (listing_id,),
        )
        row = cur.fetchone()
    return {
        "id": row[0],
        "name": row[1],
        "purpose": row[2],
        "style": row[3],
        "music_bed": row[4],
        "use_viral_audio": bool(row[5]),
        "photo_count": 0,
        "created_at": row[6],
    }


@router.get("", response_model=List[ListingOut])
def list_listings(db=Depends(get_db), current_user=Depends(get_current_user)):
    with db as conn:
        cur = conn.execute(
            """SELECT l.id, l.name, l.purpose, l.style, l.music_bed, l.use_viral_audio, l.created_at,
                        COUNT(p.id) as photo_count
                 FROM listings l LEFT JOIN photos p ON p.listing_id = l.id
                 WHERE l.user_id = ? GROUP BY l.id ORDER BY l.created_at DESC""",
            (current_user["id"],),
        )
        rows = cur.fetchall()
    return [
        {
            "id": r[0], "name": r[1], "purpose": r[2], "style": r[3],
            "music_bed": r[4], "use_viral_audio": bool(r[5]),
            "photo_count": r[6] or 0, "created_at": r[7],
        }
        for r in rows
    ]


@router.get("/{listing_id}", response_model=ListingOut)
def get_listing(listing_id: int, db=Depends(get_db), current_user=Depends(get_current_user)):
    with db as conn:
        cur = conn.execute(
            """SELECT l.id, l.name, l.purpose, l.style, l.music_bed, l.use_viral_audio, l.created_at,
                        COUNT(p.id) as photo_count
                 FROM listings l LEFT JOIN photos p ON p.listing_id = l.id
                 WHERE l.id = ? AND l.user_id = ? GROUP BY l.id""",
            (listing_id, current_user["id"]),
        )
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    return {
        "id": row[0], "name": row[1], "purpose": row[2],
        "style": row[3], "music_bed": row[4], "use_viral_audio": bool(row[5]),
        "photo_count": row[6] or 0, "created_at": row[7],
    }


@router.post("/{listing_id}/photos", response_model=List[PhotoOut])
def upload_photos(
    listing_id: int,
    files: List[UploadFile] = File(...),
    db=Depends(get_db),
    current_user=Depends(get_current_user),
):
    # Verify ownership
    with db as conn:
        cur = conn.execute("SELECT id FROM listings WHERE id = ? AND user_id = ?", (listing_id, current_user["id"]))
        if not cur.fetchone():
            raise HTTPException(status_code=404, detail="Listing not found")
        cur = conn.execute("SELECT COUNT(*) FROM photos WHERE listing_id = ?", (listing_id,))
        existing = cur.fetchone()[0]

    if existing + len(files) > MAX_PHOTOS:
        raise HTTPException(status_code=400, detail=f"Maximum {MAX_PHOTOS} photos per listing")

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    results = []
    for f in files:
        if not f.content_type or not f.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail=f"{f.filename} is not an image")
        storage_name = f"{listing_id}_{os.path.basename(f.filename)}"
        storage_path = os.path.join(UPLOAD_DIR, storage_name)
        with open(storage_path, "wb") as out:
            shutil.copyfileobj(f.file, out)

        with db as conn:
            cur = conn.execute(
                "INSERT INTO photos (listing_id, filename, storage_path) VALUES (?, ?, ?)",
                (listing_id, f.filename, storage_path),
            )
            conn.commit()
            photo_id = cur.lastrowid
        results.append(
            {"id": photo_id, "filename": f.filename, "url": f"{BASE_URL}/uploads/{storage_name}"}
        )
    return results


@router.get("/{listing_id}/photos", response_model=List[PhotoOut])
def list_photos(listing_id: int, db=Depends(get_db), current_user=Depends(get_current_user)):
    with db as conn:
        cur = conn.execute(
            "SELECT id, filename, storage_path FROM photos WHERE listing_id = ? ORDER BY id",
            (listing_id,),
        )
        rows = cur.fetchall()
    return [
        {"id": r[0], "filename": r[1], "url": f"{BASE_URL}/uploads/{os.path.basename(r[2])}"}
        for r in rows
    ]


@router.delete("/photos/{photo_id}")
def delete_photo(photo_id: int, db=Depends(get_db), current_user=Depends(get_current_user)):
    with db as conn:
        cur = conn.execute(
            """SELECT p.storage_path FROM photos p JOIN listings l ON l.id = p.listing_id
               WHERE p.id = ? AND l.user_id = ?""",
            (photo_id, current_user["id"]),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Photo not found")
        try:
            os.unlink(row[0])
        except OSError:
            pass
        conn.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
        conn.commit()
    return {"ok": True}
