"""Inquiry route: contact form."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from database import get_db
from models import InquiryCreate, InquiryOut

router = APIRouter(prefix="/inquiry", tags=["inquiry"])


@router.post("", response_model=InquiryOut)
def submit_inquiry(payload: InquiryCreate, db=Depends(get_db)):
    with db as conn:
        cur = conn.execute(
            "INSERT INTO inquiries (name, business, email, phone, problem, solution, volume) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (payload.name, payload.business, payload.email, payload.phone,
             payload.problem, payload.solution, payload.volume),
        )
        conn.commit()
        row = conn.execute("SELECT last_insert_rowid(), created_at FROM inquiries ORDER BY id DESC LIMIT 1").fetchone()
    return {"id": row[0], "created_at": row[1]}
